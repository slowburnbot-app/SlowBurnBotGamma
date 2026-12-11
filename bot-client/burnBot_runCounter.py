# burnBot_runCounter.py
# Local run counter that persists across script restarts

import json
import os
import random
from datetime import datetime


class RunCounter:
    """
    Manages daily run counts for accounts, stored locally in JSON file.
    Automatically resets counts at midnight.
    """
    
    def __init__(self, storage_file="burnBot_runs.json"):
        """
        Initialize run counter with storage file.
        
        Args:
            storage_file: Path to JSON file for storing run counts
        """
        self.storage_file = storage_file
        self.data = self._load_data()
        self._cleanup_old_dates()
    
    def _load_data(self):
        """Load run count data from JSON file."""
        if os.path.exists(self.storage_file):
            try:
                with open(self.storage_file, 'r') as f:
                    return json.load(f)
            except (json.JSONDecodeError, IOError):
                # File exists but is corrupted/empty - start fresh
                return {}
        return {}
    
    def _save_data(self):
        """Save run count data to JSON file."""
        try:
            with open(self.storage_file, 'w') as f:
                json.dump(self.data, f, indent=2)
        except IOError as e:
            print(f"[RunCounter]: WARNING - Failed to save run counts: {e}")
    
    def _cleanup_old_dates(self):
        """Remove entries older than today."""
        today = datetime.now().strftime('%Y-%m-%d')
        accounts_to_remove = []
        
        for account, account_data in self.data.items():
            if account_data.get('date') != today:
                accounts_to_remove.append(account)
        
        for account in accounts_to_remove:
            del self.data[account]
        
        if accounts_to_remove:
            self._save_data()

    def get_last_run_time(self, account):
        """
        Get the last run timestamp for an account today.
        Stored as ISO string under 'last_run_iso' in the JSON file.
        
        Args:
            account: Account username
            
        Returns:
            datetime|None: Last run time (local time) if present for today, else None
        """
        today = datetime.now().strftime('%Y-%m-%d')
        
        if account not in self.data:
            return None
        
        account_data = self.data.get(account, {})
        if account_data.get('date') != today:
            return None
        
        iso_value = account_data.get('last_run_iso')
        if not iso_value:
            return None
        
        try:
            dt = datetime.fromisoformat(str(iso_value))
            if dt.tzinfo is None:
                dt = dt.astimezone()
            return dt
        except Exception:
            return None

    def get_next_run_time(self, account):
        """
        Get the persisted next scheduled run time for an account today.

        Persisting this (not just last_run) is what stops a client reload
        from resetting the countdown for accounts that haven't run yet today
        — for those, last_run is None and the scheduler would otherwise
        re-anchor next_run to process start time on every restart.

        Returns:
            datetime|None: Next run time (local, tz-aware) if present for today.
        """
        today = datetime.now().strftime('%Y-%m-%d')
        account_data = self.data.get(account, {})
        if account_data.get('date') != today:
            return None
        iso_value = account_data.get('next_run_iso')
        if not iso_value:
            return None
        try:
            dt = datetime.fromisoformat(str(iso_value))
            if dt.tzinfo is None:
                dt = dt.astimezone()
            return dt
        except Exception:
            return None

    def set_next_run_time(self, account, run_time):
        """
        Persist (or clear, with run_time=None) the next scheduled run time
        for an account today. Preserves the entry's other fields.
        """
        today = datetime.now().strftime('%Y-%m-%d')
        existing = self.data.get(account, {})
        if existing.get('date') != today:
            existing = {}
        self.data[account] = {
            'date': today,
            'count': int(existing.get('count', 0) or 0),
            'last_run_iso': existing.get('last_run_iso'),
            'last_action': existing.get('last_action'),
            'next_run_iso': run_time.isoformat(timespec='seconds') if run_time else None,
            'roll': existing.get('roll'),
        }
        self._save_data()

    def get_or_roll_daily(self, account, max_base, max_rng, delay_random, rng=random):
        """
        Return today's random offsets for an account: (max_offset, start_offset).

        The roll is saved with the run count, so a client restart on the same day gets the
        same daily maximum and the same start offset. Without this, each start rolled a new
        maximum, and an account that was at its maximum could run again (2026-12-11).
        The saved roll is used only if it was made with the same max_base and max_rng
        (a change of these settings rolls again). A new day has no entry, so it rolls again.

        Args:
            account: Account username
            max_base: max_runs_per_day of the settings
            max_rng: max_runs_random_per_day of the settings (the offset is 1..max_rng)
            delay_random: delay_random_minutes of the settings (the start offset is 0..this)
            rng: object with uniform() and randint() (a test passes a fake)

        Returns:
            tuple: (max_offset int, start_offset float)
        """
        today = datetime.now().strftime('%Y-%m-%d')
        max_base = int(max_base or 0)
        max_rng = int(max_rng or 0)
        entry = self.data.get(account, {})
        if entry.get('date') != today:
            entry = {}
        roll = entry.get('roll')
        if isinstance(roll, dict) and roll.get('base') == max_base and roll.get('rng') == max_rng:
            try:
                return int(roll['max_offset']), float(roll['start_offset'])
            except (KeyError, TypeError, ValueError):
                pass  # a broken roll: roll again below

        start_offset = rng.uniform(0, delay_random) if delay_random and delay_random > 0 else 0
        max_offset = rng.randint(1, max_rng) if max_rng > 0 else 0
        self.data[account] = {
            'date': today,
            'count': int(entry.get('count', 0) or 0),
            'last_run_iso': entry.get('last_run_iso'),
            'last_action': entry.get('last_action'),
            'next_run_iso': entry.get('next_run_iso'),
            'roll': {'base': max_base, 'rng': max_rng,
                     'max_offset': max_offset, 'start_offset': start_offset},
        }
        self._save_data()
        return max_offset, start_offset

    def get_last_action(self, account):
        """Return the persisted last_action string for account today, or None."""
        today = datetime.now().strftime('%Y-%m-%d')
        account_data = self.data.get(account, {})
        if account_data.get('date') != today:
            return None
        return account_data.get('last_action') or None

    def set_last_run_time(self, account, run_time=None, last_action=None):
        """
        Persist the last run timestamp (and optionally last_action) for an account today.

        Args:
            account: Account username
            run_time: datetime (defaults to now)
            last_action: action label string to persist alongside the timestamp
        """
        today = datetime.now().strftime('%Y-%m-%d')
        if run_time is None:
            run_time = datetime.now().astimezone()
        elif run_time.tzinfo is None:
            run_time = run_time.astimezone()

        # Ensure account exists and is on today's date (preserve count if already tracked today)
        existing_count = 0
        existing_action = None
        existing_next_run = None
        existing_roll = None
        if account in self.data and self.data.get(account, {}).get('date') == today:
            existing_count = int(self.data.get(account, {}).get('count', 0) or 0)
            existing_action = self.data.get(account, {}).get('last_action')
            existing_next_run = self.data.get(account, {}).get('next_run_iso')
            existing_roll = self.data.get(account, {}).get('roll')

        self.data[account] = {
            'date': today,
            'count': existing_count,
            'last_run_iso': run_time.isoformat(timespec='seconds'),
            'last_action': last_action if last_action is not None else existing_action,
            'next_run_iso': existing_next_run,
            'roll': existing_roll,
        }
        self._save_data()
    
    def get_run_count(self, account):
        """
        Get current run count for an account today.
        
        Args:
            account: Account username
            
        Returns:
            int: Number of runs completed today
        """
        today = datetime.now().strftime('%Y-%m-%d')
        
        if account not in self.data:
            return 0
        
        account_data = self.data[account]
        if account_data.get('date') != today:
            return 0
        
        return account_data.get('count', 0)
    
    def increment_run_count(self, account):
        """
        Increment run count for an account.
        
        Args:
            account: Account username
            
        Returns:
            int: New run count after increment
        """
        today = datetime.now().strftime('%Y-%m-%d')
        
        if account not in self.data or self.data[account].get('date') != today:
            # New day or new account - reset to 1. last_run_iso/last_action
            # are explicitly None (not omitted) so the schema is consistent
            # with set_last_run_time's dict shape and get_last_action()'s
            # "blank until today's first run" behavior is intentional rather
            # than an accident of a missing key.
            self.data[account] = {
                'date': today,
                'count': 1,
                'last_run_iso': None,
                'last_action': None,
                'next_run_iso': None,
            }
        else:
            # Increment existing count
            self.data[account]['count'] += 1
        
        self._save_data()
        return self.data[account]['count']
    
    def reset_account(self, account):
        """
        Reset run count for a specific account.
        
        Args:
            account: Account username
        """
        if account in self.data:
            del self.data[account]
            self._save_data()
    
    def reset_all(self):
        """Reset all run counts."""
        self.data = {}
        self._save_data()
