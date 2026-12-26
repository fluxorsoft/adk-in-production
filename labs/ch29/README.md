# Chapter 29: the agent that gets better

One cycle of the improvement loop on the open path and the free tier. Needs the Compose stack, the policies loaded
(`bash labs/ch15/run.sh`) and a Gemini API key. About 15 minutes; the free tier's per-minute limits set the pace.

```bash
bash labs/ch29/run.sh 2>&1 | tee labs/ch29/my-run.txt
```

| Step | Who | What | Where it writes |
|---|---|---|---|
| 1. capture | a plugin | rejections, hand-overs, guardrail blocks, failed evals become records | `out/improve/records.jsonl` |
| 2. make a case | a script | every record becomes an eval case | `evals/loop.evalset.json`, `evals/gate/loop.jsonl` |
| 3. propose | an agent | a new instruction or rubric text, nothing else | `out/improve/candidates/`, `improve/proposals.jsonl` |
| 4. gate | a script | the whole eval set and a held-out set the loop never sees, before and after: passed, failed or inconclusive | `improve/gates.jsonl` |
| 5. approve | a person | accept or reject, by name, with a reason | `improve/approvals.jsonl` and the real file |
| 6. measure | a script | acceptance rate, time from fault to test, time to an accepted change | the screen |

The seed records in `improve/seed_records.jsonl` are real faults from the earlier labs: the policy agent citing a
policy it never retrieved (chapter 20), the repairs line asking again after a person rejected the job (chapter 6), and
an eval that passed against an empty index (chapter 20).

A case whose model call failed (a 429 or a stalled request on the free tier) has no result. The gate runs it again
after a pause; if it still has none, the verdict is **inconclusive**, never passed: run `python -m improve.gate <id>`
again later (after the daily cap resets at midnight Pacific time).

`improve/guard.py` is the fence: the proposer may change `wrenfield/instructions/*.txt`, or the rubric text inside
`evals/*.config.json` and nothing else in it. Tests, eval sets, the held-out set, thresholds, the gate, the guard
itself, scripts and workflows are refused, and `tests/test_improve_guard.py` keeps it that way.

## The decision is yours

`run.sh` stops before the decision. Read each proposal, its diff and its gate result, then decide:

```bash
python -m improve.ls all                                   # proposal ids
python -m improve.approve <id>                             # show the diff and the gate result
python -m improve.approve <id> --by your-name --accept --why "..."   # only if its gate passed
python -m improve.approve <id> --by your-name --reject --why "..."
python -m improve.measure
```

An accepted change is applied only by `approve`, after the guard checks it again and its sha256 matches the candidate
the gate ran. Commit the changed file together with `improve/approvals.jsonl`. `approve.out.txt` and
`measure.out.txt` here are the recorded decisions.

**Who made the recorded decisions.** No human did. The lab's build process ran `approve` itself, standing in for the
person, under the placeholder name `lab-author`, so that one complete cycle could be recorded. The decisions and their
reasons are kept exactly as made, including the acceptance that turned out wrong (below). In your own system the
approver must be a named person on a list of allowed approvers, checked before any accepted change is deployed (this
lab does not have that check); a stand-in's approval is only a draft, and a stand-in never uses a real person's name.

## Did the accepted change work?

`bash labs/ch29/empty-index.sh` empties the policy index and judges the must-answer cases under the rubric before
prop-6890cf and under the accepted one (`empty-index.out.txt`). Recorded result: it did NOT catch the fault. With
nothing retrieved, the agent handed every question over, and the accepted rubric passed all four cases (the old one
passed three). The judge sees the conversation, not the policies, so it cannot know a policy covers the question.
Only the deterministic `cites_when_expected` metric, which checks against the reference answer, failed all four. A
gate that passes and a person who approves are not proof that a change fixed its fault: test the fault itself.
