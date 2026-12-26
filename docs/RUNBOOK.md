# Day two: the repairs line runbook (chapter 28)

Short on purpose: what to do, in order, when something changes or goes wrong. Every step names the command.

## Who decides

| Action | Who | Safe default if nobody answers |
|---|---|---|
| Merge a change (code, instruction, rubric) | a named reviewer, after CI passes | not merged |
| Accept an improvement-loop proposal | a named person (`python -m improve.approve ... --by NAME`) | not applied |
| Close a hazard job | a surveyor (sign-off pause) | escalated to the duty manager, job stays open |
| Turn the agent off (kill switch) | the duty manager | the line answers "a person will call you back" |

## Upgrading ADK (or any pinned package)

1. Never float a version. `pyproject.toml` pins `google-adk[...]==2.17.1` and `requirements.lock` pins the rest.
2. Read the release notes between the two versions. Look for: session or event schema changes, renamed fields
   (the API returns camelCase JSON, events in Python are snake_case: chapter 12), changes to confirmations,
   RequestInput, plugins, evals, and the deploy commands.
3. On a branch: bump the pin, `pip install -e ".[dev]"`, then run, in this order, and keep the outputs:
   - `ruff check .` and `python -m pytest -q`;
   - `python scripts/eval_gate.py` (deterministic cases);
   - the model-calling evals: `adk eval evals/policy_agent evals/hitl.evalset.json --config_file_path
     evals/gate.config.json`, and the held-out set `evals/heldout.evalset.json`;
   - the human-in-the-loop labs: `labs/ch12/run.sh` (approve, reject, time-out from new processes) and, on Google
     Cloud, `labs/ch24/run.sh`.
4. Compare with the recorded outputs. A case that passed before and fails now blocks the upgrade, even if the new
   failure "looks like caution": failing safe has hidden real faults in this repository four times.
5. Deploy to a new revision or a new Agent Runtime version (below), send one real request (a deploy that succeeds can
   still fail its first request: chapter 23), then move traffic.

## Changing an instruction or a rubric

Only through a pull request (or the improvement loop, chapter 29). CI must pass. Rubric changes are run against
cases known to be good before they are adopted (chapter 20: a stricter rubric failed good behaviour).

## Rolling back

**Cloud Run** keeps every revision:

```bash
gcloud run revisions list --service=wrenfield-triage --region=europe-west2
gcloud run services update-traffic wrenfield-triage --region=europe-west2 --to-revisions=<previous-revision>=100
```

The ADK API server on Cloud Run keeps sessions in memory: a rollback (any new revision) loses paused jobs. Keep
sessions in Agent Runtime Sessions or PostgreSQL in production (chapters 7 and 24), never `memory://`.

**Agent Runtime** updates an engine in place; there is no traffic split. Roll back by deploying the previous
commit to the same engine: check out the last good tag, then
`adk deploy agent_engine --agent_engine_id=<id> --service_account=<sa> --extra_packages=wrenfield cloud/triage_app`
(about 2.5 minutes). Sessions and memories stay, because they belong to the engine, not to the code. Tag every
release so "the last good commit" is one command away.

**An instruction or rubric** rolls back with `git revert` of its commit (the approval record stays in history).

## Kill switch and override

- Kill switch: `wrenfield/killswitch.py`, a plugin put FIRST in the app's plugin list. It reads the switch before
  every model call and every tool call, so it takes effect mid-conversation, without a redeploy:

  ```bash
  python -m wrenfield.killswitch on --by duty-manager-1 --why "wrong priorities in this morning's calls"
  python -m wrenfield.killswitch queue     # every conversation it stopped, and every action it refused
  python -m wrenfield.killswitch off --by duty-manager-1 --why "fix deployed"
  ```

  While it is on, no tool runs (no job is raised or closed), the model is not called, and every tenant gets one fixed
  message saying a person will call back today (with the gas and 999 safety line). Nothing is dropped: each stopped
  conversation, with card and NI numbers masked, goes to the hand-over queue (`out/handovers.jsonl`); work through
  it before switching off. The switch is a flag file (`WRENFIELD_KILL_SWITCH_FILE`) or `WRENFIELD_KILL_SWITCH=on`;
  on Cloud Run or Agent Runtime every instance must read the same flag (a mounted file or a lookup), not its own
  disk. It covers agents (model and tool calls); a graph's function nodes need their own check in the first node.
  Live run: `labs/ch28/killswitch.out.txt`.
- Override: a person can always reopen, reassign or close a job by hand; the audit trail (chapter 18) records who.

## Weekly review

Every week a named person reads a random sample of closed jobs (at least 20, plus every job closed by a time-out
escalation) end to end: what the tenant said, what the agent did, who signed off. Anything wrong becomes a record
for the improvement loop (`python -m improve.capture`), so it turns into an eval case.

## When the model provider has a bad day

429 and 5xx move to the next model in the chain (chapter 5); a 404 does not (it is our mistake). Watch the fallback
rate. On the free tier, pace by model calls, not conversations (chapter 19).
