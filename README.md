# stale-proof-agent

CI 心跳新鲜度断言 CLI：多流水线沉默死亡→必报警（纯 stdlib 零常驻）。

> English: a heartbeat-freshness assertion CLI for CI pipelines — when any
> pipeline dies silently, `check` names it and exits non-zero. Pure Python
> stdlib, zero resident daemons.

**Status: open-source beta, free to use. Hosted version is in preparation.**
（开源内测免费，托管版筹备中。）

## The problem

You have many pipelines: nightly build, data sync, report job, agent
workflow. Most CI systems only tell you a run *failed*. They stay silent
when a pipeline:

- is never triggered again (cron died, branch renamed, scheduler off),
- succeeded its last run three weeks ago and nobody noticed,
- was quietly disabled and nobody re-enabled it.

Success three weeks ago looks identical to "dead" — unless someone asserts
freshness. That is exactly what `staleproof` does, in one line of CI.

## Install

Clone the repo. Python 3.8+ standard library only — nothing to install.

```sh
git clone https://github.com/theBigGavin/stale-proof-agent.git
cd stale-proof-agent
```

## 30-second quickstart

```sh
# at the end of each successful pipeline: record a heartbeat
python3 staleproof.py mark --pipeline nightly-build --file heartbeats.log

# on a schedule (cron / separate workflow): assert freshness
python3 staleproof.py check \
    --pipeline nightly-build \
    --pipeline data-sync \
    --max-age-minutes 1440 \
    --file heartbeats.log
```

`check` exits `0` when every registered pipeline has a heartbeat younger
than the threshold. Otherwise it names each stale pipeline with its age and
last-success timestamp and exits `1` — which fails the cron job / workflow
run and triggers whatever alerting you already have.

```
$ python3 staleproof.py check --pipeline nightly-build --pipeline weekly-report --max-age-minutes 120 --file demo/heartbeats.log
STALE weekly-report: age 18960.0 min > threshold 120.0 min; last success 2026-12-01T00:00:00Z
(exit 1)
```

## How it works

- `mark` appends one JSON line (`pipeline` + UTC timestamp) per successful
  run. Append-only, so multiple pipelines share one heartbeat log safely.
- `check` keeps only the newest heartbeat per pipeline, computes its age in
  minutes, and asserts `age <= --max-age-minutes` for every pipeline you
  register. A pipeline that never reported is stale by definition.
- Exit codes: `0` fresh, `1` stale (with names printed), `2` usage or
  unreadable data.

No daemon. No queue. No account. The heartbeat log is one JSON-lines file
you can commit, ship as a CI artifact, or keep on shared storage.

## Demo

See [`demo/`](demo/) — a scripted end-to-end walkthrough
(`bash demo/run_demo.sh`) plus ready-to-copy cron and GitHub Actions
integration snippets.

## CI integration

**cron** (checks every pipeline hourly, 24h threshold):

```cron
0 * * * * cd /opt/stale-checks && python3 /opt/stale-proof-agent/staleproof.py check --pipeline nightly-build --pipeline data-sync --max-age-minutes 1440 --file /opt/stale-checks/heartbeats.log || MAIL_TO=yousomeone@example.com ./alert.sh
```

See `demo/cron.example` for the full version.

**GitHub Actions** — a scheduled workflow that fails (and emails you) when a
heartbeat goes stale. See `demo/github-action.example.yml`.

Heartbeats across *different* repositories arrive via a small push step:
each producer pipeline runs `mark`, then uploads the log as an artifact or
commits it back; the checker workflow downloads it. The `demo/` scripts show
the single-host version; cross-repo is one artifact step away.

## Why not just CI status badges?

Badges show the *last run's* result. `staleproof` asserts *recency*: "did
this pipeline succeed within the last N minutes", which catches the never-
triggered / quietly-disabled failure modes badges cannot see.

## License

MIT — see `LICENSE`.

## Disclaimer

This program is provided "as is", without warranty of any kind.
