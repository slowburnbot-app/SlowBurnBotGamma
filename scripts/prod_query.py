#!/usr/bin/env python3
"""Read-only SQL against the production database, for developer review.

The connection is opened read-only (the server refuses INSERT, UPDATE, DELETE and DDL).
Run it through Railway so the credential is injected at runtime and never stored here:

    railway run --service SlowBurnBotGamma -- python3 scripts/prod_query.py "SELECT count(*) FROM accounts"
    railway run --service SlowBurnBotGamma -- python3 scripts/prod_query.py --file query.sql --json

The SQL comes from the argument, from --file, or from stdin ("-"). Output is a tab-separated
table with a header line, or a JSON list of objects with --json. --limit (default 200) caps
the rows that are printed; it does not change the SQL. Do not print secrets: do not select
credential columns.
"""
import argparse
import json
import os
import sys

import psycopg2


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("sql", nargs="?", help='SQL text, or "-" to read stdin')
    ap.add_argument("--file", help="read the SQL from this file")
    ap.add_argument("--json", action="store_true", help="print a JSON list of objects")
    ap.add_argument("--limit", type=int, default=200, help="max rows to print (default 200)")
    args = ap.parse_args()

    if args.file:
        with open(args.file) as f:
            sql = f.read()
    elif args.sql == "-":
        sql = sys.stdin.read()
    elif args.sql:
        sql = args.sql
    else:
        ap.error("give the SQL, --file, or '-' for stdin")

    url = os.environ.get("DATABASE_PUBLIC_URL") or os.environ.get("DATABASE_URL")
    if not url:
        print("DATABASE_PUBLIC_URL not set - run via: railway run --service SlowBurnBotGamma -- "
              "python3 scripts/prod_query.py ...", file=sys.stderr)
        return 1

    conn = psycopg2.connect(url)
    try:
        conn.set_session(readonly=True, autocommit=False)
        cur = conn.cursor()
        cur.execute(sql)
        if cur.description is None:
            print("(statement returned no rows)")
            return 0
        cols = [d[0] for d in cur.description]
        rows = cur.fetchmany(args.limit + 1)
        more = len(rows) > args.limit
        rows = rows[:args.limit]
        if args.json:
            print(json.dumps([dict(zip(cols, r)) for r in rows], default=str, indent=1))
        else:
            print("\t".join(cols))
            for r in rows:
                print("\t".join("" if v is None else str(v) for v in r))
        if more:
            print(f"... output cut at {args.limit} rows (use --limit)", file=sys.stderr)
    finally:
        conn.rollback()
        conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
