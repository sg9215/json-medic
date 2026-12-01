# Examples

Real artifacts from real engine runs - every chart, report, repaired
output and quarantine file below was produced by `make-examples.sh` and
replays byte-identically (CI fails on drift).

## Patients (inputs)

| File | Damage |
|---|---|
| `llm-truncated.json` | LLM output cut off by a token limit mid-string (J09, J11, J12) |
| `python-dict.json` | a Python dict pasted as JSON: `#` comment, single quotes, `True`, `NaN` (J03, J04, J05, J14) |
| `garbage-tail.json` | valid document followed by a garbage marker (J13, consent-gated) |
| `sensor-log.jsonl` | JSONL log: good lines, a repairable NaN line, a hopeless line (J05, J20) |

## Artifacts

| File | What it shows |
|---|---|
| `triage-chart.md` | read-only triage of the truncated LLM output (exit 2, repairable) |
| `repair-chart.md` | the repair: treatments, fidelity accounting, discharge |
| `llm-truncated.repaired.json` with `llm-truncated.report.json` | the recovered data and its full treatment report |
| `python-dict-chart.md`, `python-dict.repaired.json` | compound SAFE damage fixed with no consent needed |
| `consent-gate.md` | the refusal: exit 4, nothing written, plan only |
| `garbage-tail-chart.md`, `garbage-tail.repaired.json` | the consented J13 cut, with both tail scalars accounted as dropped |
| `salvage-chart.md`, `sensor-log.repaired.jsonl` | JSONL salvage: good lines verbatim, NaN line repaired, hopeless line quarantined |
| `sensor-log.repaired.quarantine.jsonl` | the quarantined line, original bytes preserved |
| `audit-proofs.md` | `audit` re-parsing and verifying every discharge |

## Replay

```bash
bash make-examples.sh
git diff --exit-code -- examples/
```

The script asserts each run's exit code (2, 4, 0... are semantic), cleans
its own artifacts first (the engine refuses to clobber existing files -
a feature, not a bug), and regenerates everything deterministically.
