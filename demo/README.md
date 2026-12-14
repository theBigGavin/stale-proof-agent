# stale-proof-agent demo

A scripted end-to-end walkthrough of the two subcommands, using a
throwaway heartbeat file in a temp directory. Nothing here touches your
real pipelines.

## Run it

```sh
bash demo/run_demo.sh
```

The script:

1. records heartbeats for two pipelines with `mark`,
2. shows `check` passing (exit 0) while both are fresh,
3. back-dates one pipeline's heartbeat to simulate silent death,
4. shows `check` failing (exit 1) and naming the dead pipeline with its
   age and last-success timestamp.

## CI integration examples

- `cron.example` — crontab entry: mark in nightly jobs, check hourly,
  alert via a stub script on failure.
- `github-action.example.yml` — scheduled workflow: a producer job marks,
  uploads the heartbeat log as an artifact; a checker job downloads it and
  fails the run (GitHub e-mail alert) when a heartbeat is stale.
