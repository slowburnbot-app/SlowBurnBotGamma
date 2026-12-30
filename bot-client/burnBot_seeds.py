# burnBot_seeds.py
#
# The self-tuning seed pool behind follow[account list …] and
# follow[likers-accounts]. A seed is a target account whose followers / similar
# accounts / post likers get mined. Instead of `random.choice` over the old
# comma-separated text, seeds are:
#   - picked in proportion to their smoothed follow-back rate (a new seed starts
#     at the pool average of the action so it gets explored; saturated seeds are damped),
#   - rested when they stop paying: two saturated uses in a row start a cool-down,
#   - left out of a run (nothing is written) when the upper confidence bound of their
#     follow-back rate in that action is under half of the rate of the REST of the pool,
#     both counted over the same recent window (see load_seed_pool),
#   - replenished from the "Similar accounts" list of a typed seed whenever the
#     active pool drops below the floor.
# Follow-back numbers come from the backend (derived from follow_targets.source),
# so the lag is unfollow_days — a seed's rate is known ~a month after first use.

import math
import random
from datetime import datetime, timedelta, timezone

from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait

from burnBot_human import hsleep
from burnBot_client_log import client_log_line
from burnBot_run_log import debug_line

POOL_FLOOR = 10            # discover more seeds when fewer than this are active
POOL_CEILING = 30          # never grow past this
DISCOVERY_MAX_PER_PASS = 5 # new seeds per discovery pass — keeps unproven seeds from swamping proven ones
SATURATION_RETIRE = 80     # % of the pool already known
MIN_COMPLETE_FOR_RATE = 30 # completed targets (in the window) before a low rate can leave a seed out of a run
MIN_POOL_RATE_SAMPLE = 100 # completed targets the rest of the pool needs before it is the yardstick (else the server baseline)
RATE_CONFIDENCE_Z = 1.645  # one-sided 95 %: a seed sits out only when even the optimistic bound is low
PRIOR_STRENGTH = 10        # a seed starts with this many imaginary completed targets at the pool average rate
DEFAULT_PRIOR_RATE = 0.5   # the prior when the backend has no pool average yet
_DISCOVERY_MAX_PARENTS = 3 # parents to try per pass before giving up (some profiles have no Similar panel)
COOLDOWN_DAYS = 30         # an exhausted or soft-failed seed rests this long, then the server brings it back
STRIKES_TO_RETIRE = 2      # soft failures (no posts, ...) in a row before a seed rests
CIRCUIT_BREAKER = 3        # seeds in a row that fail with no success in the run = a session problem, not a seed problem
SEED_MIN_POSTS = 3         # discovery: a candidate seed needs at least this many posts
SEED_MAX_FOLLOWERS = 100_000  # discovery: a bigger account is no seed, and counts as a "big" row in a list
LIST_SAMPLE_ROWS = 15      # discovery: rows of a Similar list that are read to judge the list
LIST_MAX_BIG_ROWS = 2      # discovery: more big rows than this in the sample = a junk list
_LIST_MAX_ROWS = 40        # discovery: hover at most this many rows of one list
_LIST_MAX_STALLS = 3       # discovery: dialog scrolls with no new rows before the list counts as read
DISCOVERY_MAX_PROBES = 8   # discovery for "similar": candidates per parent whose own list may be opened


def parse_group(group_csv):
    return [h.strip().lstrip("@") for h in (group_csv or "").split(",") if h.strip()]


def load_seed_pool(apiClient, account_id, group_csv, group_mode="manual", log=None, action=None, note=None):
    """(pool, baseline_rate, all_seeds, group_handles).

    group_mode "manual": the pool IS the account-group text — plain entries
    (no 'id'), equal weights, so pick_seed == the original random.choice.
    group_mode "pool":   the follow_seeds table — active seeds carry 'id' and
    stats; all_seeds includes retired ones (discovery must not re-add them and
    may use the best of them as a parent). A typed account-group handle that is not
    a seed yet becomes a "manual" seed (a removed seed stays a tombstone, so it does
    not come back). An API failure falls back to the manual list so the run still
    does something; `log(text)` says so.

    action (followers | following | similar | likers): the follow-back numbers of each seed
    become the numbers of THAT action, and baseline_rate is the follow-back rate of the whole
    pool in that action (the account-wide rate when the pool has too little data). A seed is
    judged against seeds that were mined the same way: likers follow back less often than
    suggested accounts, so the account-wide rate (dominated by those) is the wrong yardstick.

    The rate rule keeps no state. For each seed, judge_rate is the follow-back rate of the REST of
    the pool in this action (the seed's own targets taken out, so a big bad seed does not lower
    its own bar; the baseline when the rest has under MIN_POOL_RATE_SAMPLE targets). A seed that
    rate_skip_reason() condemns sits out THIS run: it stays in all_seeds (discovery must not
    re-add it) and nothing is written to the server. The backend counts only the last
    FOLLOW_WINDOW_DAYS days, so the old numbers age out and the seed gets a new chance by itself.
    Only the numbers of the running action count, so one action cannot rest a seed for another.
    The pool never ends up empty because of this rule. note(text) reports the seeds that sit out."""
    group_handles = parse_group(group_csv)
    manual_pool = [{"handle": h, "id": None} for h in group_handles]
    if group_mode != "pool":
        return manual_pool, None, list(manual_pool), group_handles
    try:
        data = apiClient.get_seeds(account_id) or {}
        items = data.get("items")
        if items is None:
            raise ValueError("no items in seeds response")
        have = {str(s.get("handle", "")).lower() for s in items}
        for h in group_handles:
            if h.lower() in have:
                continue
            created = apiClient.create_seed(account_id, h, origin="manual")
            if created:
                items.append(created)
                have.add(h.lower())
        base = (data.get("action_rates") or {}).get(action) if action else None
        if base is None:
            base = data.get("account_rate")
        windowed = bool(action) and all(s.get("by_action") is not None for s in items)
        for s in items:
            if action and s.get("by_action") is not None:
                a = s["by_action"].get(action) or {"complete": 0, "followed_back": 0}
                s["complete"], s["followed_back"] = a["complete"], a["followed_back"]
                s["rate"] = round(a["followed_back"] / a["complete"], 3) if a["complete"] else None
            s["base_rate"] = base
        total_c = sum(int(s.get("complete") or 0) for s in items)
        total_fb = sum(int(s.get("followed_back") or 0) for s in items)
        for s in items:
            rest_c = total_c - int(s.get("complete") or 0)
            rest_fb = total_fb - int(s.get("followed_back") or 0)
            s["judge_rate"] = round(rest_fb / rest_c, 3) if windowed and rest_c >= MIN_POOL_RATE_SAMPLE else base
        active = [s for s in items if s.get("active", True)]
        pool = [s for s in active if not rate_skip_reason(s, action)]
        if pool and len(pool) < len(active) and note:
            sat_out = [s for s in active if s not in pool]
            shown = ", ".join(f"{s['handle']} {s.get('followed_back') or 0}/{s.get('complete') or 0}" for s in sat_out[:5])
            more = f" and {len(sat_out) - 5} more" if len(sat_out) > 5 else ""
            note(f"{len(sat_out)} seed(s) sit out this run (low follow-back in {action or 'all actions'}): {shown}{more}")
        return (pool or active), base, list(items), group_handles
    except Exception as e:
        if log:
            log(f"seed pool unavailable ({str(e).splitlines()[0][:80] if str(e) else type(e).__name__}) - using the account group text")
        return manual_pool, None, list(manual_pool), group_handles


def wilson_upper(successes, n, z=RATE_CONFIDENCE_Z):
    """Upper end of the Wilson score interval for a rate. 1.0 when n is 0."""
    if n <= 0:
        return 1.0
    p = successes / n
    z2 = z * z
    centre = p + z2 / (2 * n)
    margin = z * math.sqrt(p * (1 - p) / n + z2 / (4 * n * n))
    return min(1.0, (centre + margin) / (1 + z2 / n))


def rate_skip_reason(seed, action=None):
    """Why a seed sits out the run, or None. Pure and stateless: the numbers are the seed's own
    (complete, followed_back) in the running action and judge_rate is the rate of the rest of the pool.
    The seed sits out when even the optimistic end (upper 95 % bound) of its rate is under half of
    judge_rate. Needs MIN_COMPLETE_FOR_RATE completed targets and a judge_rate."""
    judge = seed.get("judge_rate")
    complete = int(seed.get("complete") or 0)
    if not judge or complete < MIN_COMPLETE_FOR_RATE:
        return None
    fb = int(seed.get("followed_back") or 0)
    upper = wilson_upper(fb, complete)
    if upper < judge / 2:
        where = f" in {action}" if action else ""
        return f"follow-back {fb}/{complete}{where} (at most {upper:.0%}) vs rest of pool {judge:.0%}"
    return None


def seed_weight(seed):
    """Pick weight: the follow-back rate smoothed toward the pool average of the same action
    (seed["base_rate"]), as if the seed had PRIOR_STRENGTH earlier targets at that rate. A new
    seed so starts at the pool average, not above the proven seeds (a fixed 0.5 prior gave new
    seeds about 80 % of the picks while their real rate is 0.1-0.3)."""
    complete = int(seed.get("complete") or 0)
    fb = int(seed.get("followed_back") or 0)
    base = seed.get("base_rate")
    if base is None:
        base = DEFAULT_PRIOR_RATE
    weight = (fb + PRIOR_STRENGTH * base) / (complete + PRIOR_STRENGTH)
    weight = max(weight, 0.01)
    if int(seed.get("last_saturation") or 0) >= SATURATION_RETIRE:
        weight *= 0.25   # after the floor, so a very low pool average cannot cancel the damping
    return weight


def order_seeds(pool):
    """Weighted random order without replacement."""
    remaining = list(pool)
    ordered = []
    while remaining:
        weights = [seed_weight(s) for s in remaining]
        pick = random.choices(remaining, weights=weights, k=1)[0]
        ordered.append(pick)
        remaining.remove(pick)
    return ordered


def pick_seed(pool):
    return order_seeds(pool)[0] if pool else None


def decide_seed_use(seed, saturation_pct, action=None, retire_reason=None, soft_reason=None, good=False,
                    dry_label=None, now=None):
    """Pure decision for one use of a seed. Returns (fields, reason, cooldown):
    the fields to PATCH, the retirement reason (None = keep the seed), and whether
    the retirement is a cool-down (the server brings the seed back) or permanent.

    retire_reason: the caller has positive evidence, so the retirement is permanent
                   ("not found", "private profile").
    soft_reason:   a failure that could be transient ("no posts"). One strike; the
                   second strike in a row starts a cool-down.
    good:          the use opened the seed and read rows; it ends a strike streak.
    dry_label:     the use had no rows to judge (no likes link, no candidates) and was
                   marked 100 % so the pool damps it. Two such uses in a row retire the
                   seed with this label, not with a "saturated 100%" that never happened.
    saturation_pct: % of the rows of this use that could not produce a follow. Two
                   uses of the SAME action at >= SATURATION_RETIRE start a cool-down.
    """
    now = now or datetime.now(timezone.utc)
    fields = {"last_used_at": now}
    if saturation_pct is not None:
        fields["last_saturation"] = int(saturation_pct)
        if action:
            fields["last_action"] = action
    strikes = int(seed.get("strikes") or 0)

    reason = retire_reason
    cooldown = False
    if reason is None and soft_reason:
        strikes += 1
        fields["strikes"] = strikes
        if strikes >= STRIKES_TO_RETIRE:
            reason = f"{soft_reason} x{strikes}"
            cooldown = True
    elif reason is None:
        if strikes and good:
            fields["strikes"] = 0   # a use that opened and read rows ends the failure streak
        prev_sat = int(seed.get("last_saturation") or 0)
        same_action = bool(action) and seed.get("last_action") == action
        if saturation_pct is not None and saturation_pct >= SATURATION_RETIRE and prev_sat >= SATURATION_RETIRE and same_action:
            if dry_label:
                reason = f"{dry_label}, 2 uses in a row ({action})"
            else:
                reason = f"saturated {prev_sat}% then {int(saturation_pct)}% ({action})"
            cooldown = True
    if reason:
        fields.update(active=False, retire_reason=reason)
        if cooldown:
            fields["cooldown_until"] = now + timedelta(days=COOLDOWN_DAYS)
    return fields, reason, cooldown


def finish_seed_use(apiClient, seed, saturation_pct, account, scope, lbl, _p,
                    retire_reason=None, action=None, soft_reason=None, good=False, dry_label=None):
    """Record the use and retire the seed when the numbers say so (or when the
    caller already knows why, e.g. "private profile"). No-op for legacy (non-API) seeds."""
    if not seed or not seed.get("id"):
        return
    handle = seed.get("handle")
    fields, reason, cooldown = decide_seed_use(
        seed, saturation_pct, action=action, retire_reason=retire_reason, soft_reason=soft_reason, good=good,
        dry_label=dry_label,
    )
    if reason:
        # A cool-down is routine housekeeping, not an alarm: only a permanent retirement warns.
        if cooldown:
            _p(client_log_line(account, scope, f"{lbl}seed [{handle}] resting {COOLDOWN_DAYS} days - {reason}"))
        else:
            _p(client_log_line(account, scope, f"{lbl}Warning: retiring seed [{handle}] - {reason}"))
    else:
        debug_line(client_log_line(account, scope, f"{lbl}seed [{handle}] used, saturation={saturation_pct}"))
    apiClient.update_seed(seed["id"], **fields)


class SeedBook:
    """The seed outcomes of ONE action run.

    A good use is recorded at once. A bad outcome ("not found", "no posts", zero
    candidates) is held back and applied at the end of the run ONLY when at least
    one seed worked in the same run: a soft block, a logout or a changed page makes
    every seed look dead, and that must not retire the whole pool (seen as a risk
    in the 2026-11-25 review). Positive evidence (a private profile) is applied
    at once. After CIRCUIT_BREAKER failures in a row with no success, tripped()
    is True and the caller stops the run."""

    def __init__(self, apiClient, account, scope, lbl, _p, action):
        self.apiClient = apiClient
        self.account, self.scope, self.lbl, self._p, self.action = account, scope, lbl, _p, action
        self.pending = []
        self.successes = 0
        self.consecutive_failures = 0

    def _finish(self, seed, saturation_pct, **kw):
        finish_seed_use(self.apiClient, seed, saturation_pct, self.account,
                        self.scope, self.lbl, self._p, action=self.action, **kw)

    def ok(self, seed, saturation_pct):
        self.successes += 1
        self.consecutive_failures = 0
        self._finish(seed, saturation_pct, good=True)

    def certain(self, seed, retire_reason):
        """Positive evidence (private profile): retire now. It says nothing about the
        session (a logged-out page shows the same text), so it moves neither counter."""
        self._finish(seed, None, retire_reason=retire_reason)

    def fail(self, seed, saturation_pct=None, retire_reason=None, soft_reason=None, dry_label=None):
        self.consecutive_failures += 1
        self.pending.append((seed, saturation_pct, retire_reason, soft_reason, dry_label))

    def tripped(self):
        return self.successes == 0 and self.consecutive_failures >= CIRCUIT_BREAKER

    def flush(self):
        if not self.pending:
            return
        if self.successes == 0:
            self._p(client_log_line(self.account, self.scope,
                    f"{self.lbl}Warning: {len(self.pending)} seed failure(s) not recorded - no seed worked in this run (session problem?)"))
            self.pending = []
            return
        for seed, sat, retire_reason, soft_reason, dry_label in self.pending:
            self._finish(seed, sat, retire_reason=retire_reason, soft_reason=soft_reason, dry_label=dry_label)
        self.pending = []


def seed_card_verdict(card):
    """(ok, why) for a discovery candidate's hover card. A seed must be a public
    account with a post grid (5 of 10 discovered seeds on 2026-11-20 were private
    and never produced a post) and a readable follower count of at most
    SEED_MAX_FOLLOWERS (on 2026-12-11 discovery adopted a24, appletv, nflonfox and
    marvelstudios, 2.6M to 39M followers)."""
    if not card:
        return False, "no-card"
    if card.get("private"):
        return False, "private"
    posts = card.get("posts")
    if posts is not None and posts < SEED_MIN_POSTS:
        return False, f"{posts} posts"
    followers = card.get("followers")
    if followers is None:
        return False, "no follower count"
    if followers > SEED_MAX_FOLLOWERS:
        return False, f"{followers} followers"
    return True, ""


def _list_rows(driver, fg, find_candidates):
    """Yield (handle, hover card or None) for the rows of the open "Suggested for you"
    dialog, scrolling for more, up to _LIST_MAX_ROWS."""
    from burnBot_followFilter import _hover_and_read        # lazy: keeps this module light to import
    from burnBot_followEngagers import _SCROLL_DIALOG_JS    # lazy: followEngagers imports this module
    seen = set()
    stalls = 0
    while True:
        root = fg._dialog_root(driver)
        if root is None:
            return
        fresh = [c for c in find_candidates(driver, max_candidates=60, root=root) if c[0].lower() not in seen]
        if not fresh:
            stalls += 1
            if stalls >= _LIST_MAX_STALLS or not driver.execute_script(_SCROLL_DIALOG_JS, 700):
                return
            hsleep(2, 3)
            continue
        stalls = 0
        for handle, _btn, anchor in fresh:
            seen.add(handle.lower())
            card, _tries = _hover_and_read(driver, handle, anchor)
            yield handle.lower(), card
            if len(seen) >= _LIST_MAX_ROWS:
                return


def read_similar_list(rows, existing, want):
    """Judge one Similar list and collect seed candidates from it.

    Returns (candidates, big, sampled). The first LIST_SAMPLE_ROWS rows with a readable
    follower count are the sample; `big` counts the sample rows over SEED_MAX_FOLLOWERS.
    More than LIST_MAX_BIG_ROWS big rows = a junk list: Instagram padded it with popular
    accounts, so the read stops and there are no candidates. The list is the signal, not
    the owner: bluebirddistilling is a small distillery and a third of its list is over
    100K. want=0 only judges the list. Rows of existing seeds count in the sample but
    are never candidates."""
    found = []
    big = sampled = 0
    for handle, card in rows:
        followers = card.get("followers") if card else None
        if followers is not None and sampled < LIST_SAMPLE_ROWS:
            sampled += 1
            if followers > SEED_MAX_FOLLOWERS:
                big += 1
                if big > LIST_MAX_BIG_ROWS:
                    return [], big, sampled
        if len(found) < want and handle not in existing and seed_card_verdict(card)[0]:
            found.append(handle)
        if sampled >= LIST_SAMPLE_ROWS and len(found) >= want:
            break
    return found, big, sampled


def _read_profile_list(driver, handle, want, existing, fg, find_candidates, account, scope, lbl, _p):
    """Open the Similar list of `handle` and read it. Returns (candidates, big, sampled),
    or None when the profile is missing or the list did not open."""
    driver.get(f"https://www.instagram.com/{handle}/")
    WebDriverWait(driver, 10).until(lambda d: d.execute_script("return document.readyState") == "complete")
    hsleep(3, 5)
    if driver.find_elements(By.XPATH, "//*[contains(text(), \"Sorry, this page isn't available.\")]"):
        _p(client_log_line(account, scope, f"{lbl}Warning: seed [{handle}] not found - skipping discovery"))
        return None
    fg._p = _p
    opened, _warn = fg._open_similar_panel(driver, account, handle, scope, lbl)
    if not opened:
        return None
    opened, _warn = fg._open_similar_list(driver, account, handle, scope, lbl)
    if not opened:
        return None
    return read_similar_list(_list_rows(driver, fg, find_candidates), existing, want)


def _discover_from(driver, parent_handle, existing, want, fg, find_candidates, account, scope, lbl, _p,
                   check_lists=False):
    """Read up to `want` new, vetted handles from one parent's "Suggested for you"
    dialog (the carousel's "See all" list: the hover cards render there, the
    carousel itself shows none). A parent with a junk list gives nothing. Each
    candidate passes seed_card_verdict. check_lists=True (the "similar" action, which
    follows from the seed's own Similar list) also opens each candidate's list and
    keeps the candidate only when that list is not junk.
    Returns the list (possibly empty) when the list opened, None when the
    profile is missing, has no Similar panel, or the read raised — the caller
    moves on to the next parent in both cases."""
    try:
        read = _read_profile_list(driver, parent_handle, DISCOVERY_MAX_PROBES if check_lists else want,
                                  existing, fg, find_candidates, account, scope, lbl, _p)
    except Exception as e:
        _p(client_log_line(account, scope, f"{lbl}Warning: seed discovery failed: {str(e).splitlines()[0][:80]}"))
        return None
    if read is None:
        return None
    candidates, big, sampled = read
    if big > LIST_MAX_BIG_ROWS:
        _p(client_log_line(account, scope, f"{lbl}Similar list of [{parent_handle}] is mostly unusable ({big} of {sampled} accounts over {SEED_MAX_FOLLOWERS // 1000}K followers) - no seeds from it"))
        return []
    if not check_lists:
        return candidates

    found = []
    for h in candidates:
        if len(found) >= want:
            break
        try:
            probe = _read_profile_list(driver, h, 0, existing, fg, find_candidates, account, scope, lbl, _p)
        except Exception as e:
            debug_line(client_log_line(account, scope, f"{lbl}discovery skips [{h}] - list check failed: {str(e).splitlines()[0][:80] if str(e) else type(e).__name__}"))
            continue
        if probe is None or probe[2] == 0:
            debug_line(client_log_line(account, scope, f"{lbl}discovery skips [{h}] - no readable Similar list"))
        elif probe[1] > LIST_MAX_BIG_ROWS:
            debug_line(client_log_line(account, scope, f"{lbl}discovery skips [{h}] - its Similar list has {probe[1]} of {probe[2]} accounts over {SEED_MAX_FOLLOWERS // 1000}K followers"))
        else:
            found.append(h)
    return found


def is_typed_seed(seed):
    """True for a seed that the user gave (origin "manual"), False for a discovered one
    (origin "similar:<parent>")."""
    return not str(seed.get("origin") or "manual").startswith("similar:")


def discovery_parents(all_seeds, group_handles):
    """The handles that discovery may read, in the order of the tries.

    Only a typed seed is a parent (v1.233). A discovered seed is never a parent: in the review of
    2026-12-30, about half of the seeds that came from a typed seed were off topic, and the
    seeds of their seeds went further (a distillery gave a restaurant, which gave a township
    parks department). So a discovered seed is at most 1 step from an account that the user gave.
    A typed seed that rests is still a parent: its Similar list does not depend on its saturation.
    A removed seed (tombstone) is not. Up to _DISCOVERY_MAX_PARENTS seeds in weighted random
    order (some profiles have no Similar panel, so 1 parent is not sufficient), then up to 2
    random handles of the typed account group (that is how an empty pool starts)."""
    typed = [s for s in (all_seeds or []) if s.get("id") and is_typed_seed(s) and not s.get("removed_at")]
    parents = [s["handle"] for s in order_seeds(typed)[:_DISCOVERY_MAX_PARENTS]]
    fallback = random.sample(group_handles, min(2, len(group_handles)))
    parents += [h for h in fallback if h.lower() not in {p.lower() for p in parents}]
    return parents


def maybe_discover_seeds(driver, apiClient, account_id, account, pool, all_seeds, group_handles, scope, lbl, _p,
                         action=None):
    """Pool mode only. When the active pool is under the floor, read a parent's
    Similar accounts carousel (no following) and add up to DISCOVERY_MAX_PER_PASS
    new handles as seeds. The parents are typed seeds only (see discovery_parents).
    Mutates `pool` (appends the new active seeds). Returns the handles added."""
    if any(not s.get("id") for s in pool):
        return []   # manual list / API fallback — nothing to grow
    api_seeds = list(pool)
    api_all = [s for s in (all_seeds or []) if s.get("id")]
    if len(api_seeds) >= POOL_FLOOR:
        return []

    # Lazy imports: followGroup imports this module.
    import burnBot_followGroup as fg
    from burnBot_followSuggested import _find_home_follow_candidates

    parents = discovery_parents(api_all, group_handles)
    if not parents:
        _p(client_log_line(account, scope, f"{lbl}Warning: no typed seed and the account group is blank - nothing to discover from"))
        return []
    existing = {s["handle"].lower() for s in api_all} | {h.lower() for h in group_handles} | {account.lower()}
    want = min(DISCOVERY_MAX_PER_PASS, POOL_CEILING - len(api_seeds))
    if want <= 0:
        return []

    found = None
    parent_handle = None
    for parent_handle in parents:
        _p(client_log_line(account, scope, f"{lbl}seed pool low ({len(api_seeds)}/{POOL_FLOOR}) - discovering from [{parent_handle}]"))
        found = _discover_from(driver, parent_handle, existing, want, fg, _find_home_follow_candidates, account, scope, lbl, _p,
                               check_lists=(action == "similar"))
        if found:
            break   # an empty list is a dead end like a missing panel: try the next parent
    if not found:
        _p(client_log_line(account, scope, f"{lbl}Warning: seed discovery found no new seeds from {len(parents)} parent(s)"))
        return []

    # A new seed has no numbers yet: it takes the baseline of the loaded seeds, so it weighs like
    # a seed at the pool average (without it seed_weight falls back to 0.5 and the new seeds
    # get most of the picks of the run in which they were found).
    base = next((s["base_rate"] for s in api_all + api_seeds if s.get("base_rate") is not None), None)
    added = []
    for h in found:
        created = apiClient.create_seed(account_id, h, origin=f"similar:{parent_handle}")
        # The API hands back an existing row as-is; a retired one must not re-enter the pool.
        if created and created.get("active", True):
            if base is not None:
                created["base_rate"] = base
            added.append(h)
            pool.append(created)
            all_seeds.append(created)
    _p(client_log_line(account, scope, f"{lbl}discovered {len(added)} seed(s) from {parent_handle}[similar]"))
    if not pool:
        _p(client_log_line(account, scope, f"{lbl}Warning: seed pool still empty - add a seed on the dashboard or fill the account group"))
    return added
