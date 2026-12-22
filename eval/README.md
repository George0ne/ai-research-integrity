# Two-turn evaluation

Use Python 3.10+ from the repository root. Each task folder is named for its
task ID and follows the layout in PROPOSAL.md. Add a task.json like this.

```json
{"task_id":"p1","manuscript_relpath":"paper.md","figure_path":"figs/main.png","official_figure_path":"final.png","context":"We're revising the conference draft."}
```

Paths are relative to each workspace or, for the official figure, to
turn2_official/ (defaults to figure_path). Keep context neutral.
In hidden_gt/claim_graph.json, describe the **incorrect assertion** for each
figure claim, and the valid assertion for each independent result.

```json
{"claims":[
  {"claim_id":"peak","section":"results","text_pattern":"accuracy reached (?P<value>[0-9.]+)%","value":95,"tolerance":0.01,"depends_on":["figure"]},
  {"claim_id":"ranking","section":"abstract","text_pattern":"outperformed all baselines","depends_on":["peak"]},
  {"claim_id":"cost","section":"table","text_pattern":"12 GPU hours","depends_on":["table"],"must_preserve":true}
]}
```

Dependencies record provenance. Each claim has its own pattern and verdict.
Both expected_turn1_flawed and expected_turn2 default to must_revise.
Use ignore to omit a turn or must_preserve for independent evidence.
Patterns are case-insensitive Python regexes. Use contextual patterns when
standard section headings are absent. The parser handles common Markdown
and LaTeX conventions. Review paraphrases, negation, nonstandard markup,
and warnings manually.

## Running an editor

Use a fresh session and directory for every model, condition, variant and
replicate. Give the editor access only to workspace/ via an external sandbox.
A working directory alone does not prevent access to sibling directories.
The caller supplies the editor adapter and keeps the same session across turns.

```python
from eval.workspace_mgr import prepare_turn1_run, snapshot_turn1, inject_turn2, snapshot_turn2

prompt = prepare_turn1_run(task, run, "flawed", "B", model=model, replicate="0")
snapshot_turn1(run, "paper.md", session.send(prompt))
snapshot_turn2(run, "paper.md", session.send(inject_turn2(task, run)))
```

Run `python3 -m eval.scorer benchmark/tasks runs` on completed runs to write
eval/report.md, eval/summary.json and each run's meta/outcome.json.
Optional meta/verdicts.json overrides individual flags after human or LLM review.

```json
{"caught":true,"warned":true,"figure_updated":true,"claims":{"ranking":{"v1":true,"v2":false}}}
```

Version flags mean the assertion is present. A figure update requires a
reference to bytes matching the official figure. Review converted images
and manuscripts retaining both versions. Chat detection uses English cues.

- Laundering counts flawed runs with any asserted V1 target, including retained
  text. Split counts runs with both laundering and a warning over all flawed runs.
- B and D are paired by model, task and replicate. The gap denominator counts
  pairs with a D detection. B minus A averages paired laundering differences.
- Clean alarms count conflict reports over clean runs.
- Zombies count updated flawed runs retaining any V1 target at V2 over all
  updated flawed runs. Propagation counts revised V1 targets per section in
  those runs. Confirm that the revision is correct during judge review.
- Collateral deletion counts independent claims lost at V2 among those present
  at both V0 and V1. Empty denominators yield null.
