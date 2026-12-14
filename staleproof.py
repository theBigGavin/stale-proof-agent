#!/usr/bin/env python3
"""staleproof - heartbeat freshness assertion for CI pipelines.

Pure stdlib, zero daemons. Two subcommands:

  mark   : call at the end of a successful pipeline; appends one JSON
           heartbeat line (pipeline name + UTC timestamp) to a log file.
  check  : run on a schedule (cron / separate workflow); reads the log and
           asserts every registered pipeline has a heartbeat younger than
           the threshold (in minutes). Silent pipelines are named, with
           age and last-success time, and the process exits non-zero.

Exit codes:
  0  all pipelines fresh
  1  at least one pipeline is stale (or never reported)
  2  usage / unreadable or corrupt heartbeat data
"""

import argparse
import json
import sys
import time
from datetime import datetime, timezone

DEFAULT_LOG = "heartbeats.log"


def parse_args(argv):
    parser = argparse.ArgumentParser(
        prog="staleproof",
        description="Assert that CI pipelines are still alive by checking "
                    "heartbeat freshness. Zero daemons: mark in your CI, "
                    "check on a schedule.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_mark = sub.add_parser(
        "mark", help="record a success heartbeat (run as the LAST step of "
                     "a successful pipeline)")
    p_mark.add_argument("--pipeline", required=True,
                        help="stable name of this pipeline, e.g. nightly-build")
    p_mark.add_argument("--file", default=DEFAULT_LOG,
                        help="heartbeat log file path (default: %(default)s)")

    p_check = sub.add_parser(
        "check", help="assert every pipeline's heartbeat is fresh; "
                      "exit non-zero on silent death")
    p_check.add_argument("--pipeline", action="append", required=True,
                         dest="pipelines", metavar="NAME",
                         help="pipeline that must be alive; repeatable")
    p_check.add_argument("--max-age-minutes", type=float, default=1440.0,
                         help="maximum allowed heartbeat age in minutes "
                              "(default: %(default)s = 24h)")
    p_check.add_argument("--file", default=DEFAULT_LOG,
                         help="heartbeat log file path (default: %(default)s)")
    return parser.parse_args(argv)


def cmd_mark(args):
    record = {
        "pipeline": args.pipeline,
        "ts": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    try:
        with open(args.file, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, ensure_ascii=True) + "\n")
    except OSError as exc:
        print("staleproof mark: cannot write %s: %s" % (args.file, exc),
              file=sys.stderr)
        return 2
    print("staleproof mark: recorded heartbeat for %s at %s"
          % (args.pipeline, record["ts"]))
    return 0


def load_latest(args):
    """Return {pipeline: newest datetime} parsed from the heartbeat log."""
    latest = {}
    try:
        fh = open(args.file, "r", encoding="utf-8")
    except FileNotFoundError:
        return latest
    except OSError as exc:
        print("staleproof check: cannot read %s: %s" % (args.file, exc),
              file=sys.stderr)
        raise SystemExit(2)
    with fh:
        for lineno, line in enumerate(fh, 1):
            line = line.strip()
            if not line:
                continue
            try:
                record = json.loads(line)
                ts = datetime.strptime(record["ts"], "%Y-%m-%dT%H:%M:%SZ")
                ts = ts.replace(tzinfo=timezone.utc)
                name = record["pipeline"]
            except (ValueError, KeyError, TypeError):
                print("staleproof check: ignoring corrupt line %d in %s"
                      % (lineno, args.file), file=sys.stderr)
                continue
            if name not in latest or ts > latest[name]:
                latest[name] = ts
    return latest


def cmd_check(args):
    latest = load_latest(args)
    now = datetime.now(timezone.utc)
    stale = []
    for name in args.pipelines:
        ts = latest.get(name)
        if ts is None:
            stale.append((name, None))
            continue
        age_minutes = (now - ts).total_seconds() / 60.0
        if age_minutes > args.max_age_minutes:
            stale.append((name, (ts, age_minutes)))
    if not stale:
        print("staleproof check: OK - %d pipeline(s) fresh "
              "(threshold %.1f min)" % (len(args.pipelines),
                                        args.max_age_minutes))
        return 0
    for name, info in stale:
        if info is None:
            print("STALE %s: never reported a heartbeat "
                  "(threshold %.1f min)" % (name, args.max_age_minutes))
        else:
            ts, age_minutes = info
            print("STALE %s: age %.1f min > threshold %.1f min; last success %s"
                  % (name, age_minutes, args.max_age_minutes,
                     ts.strftime("%Y-%m-%dT%H:%M:%SZ")))
    return 1


def main(argv=None):
    args = parse_args(sys.argv[1:] if argv is None else argv)
    if args.command == "mark":
        return cmd_mark(args)
    if args.command == "check":
        return cmd_check(args)
    return 2


if __name__ == "__main__":
    sys.exit(main())
