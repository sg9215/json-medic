# Contributing to JSON Medic

Thanks for joining the ER.

## Ground rules

- Quality over quantity, evidence over claims. This repo's whole point
  is auditable repair; a PR that fakes a green build or hides a data
  change is the ultimate irony and will be closed.
- MIT license; by contributing you agree your contribution is MIT
  licensed.

## Reporting bugs

We practice what we preach, so a good bug report is a patient chart:

1. The broken JSON (the patient) - redact secrets, keep the defect.
2. What you expected, what happened.
3. The command(s) that ran, and `python3 medic.py triage FILE -J`
   output if possible.
4. If the engine misbehaved: `python3 medic.py selfcheck` and the
   treatment report.

## Development setup

```bash
git clone https://github.com/sg9215/json-medic
cd json-medic
python3 -m unittest discover -s tests   # 143 tests
python3 medic.py selfcheck              # 17 invariants
```

Python >= 3.10, standard library only. **Do not add dependencies** -
zero-dependency is a security feature here.

## What good changes look like

- **New defect class**: add the code to `DEFECT_CATALOGUE` in
  `medic.py` (codes are append-only, never renumbered), implement the
  treatment with its tier, document it in
  `references/defect-taxonomy.md`, and pin it in `tests/`. SAFE tiers
  need before/after tests plus accounting coverage; RISKY tiers need
  the consent-gate test too.
- **Behavior changes**: every change ships with a test. If a repair
  outcome changes, add or update the pin in
  `tests/test_regressions.py` and update `references/engine-design.md`
  and the CHANGELOG in the same PR.
- **Examples**: the committed artifacts in `examples/` must replay
  byte-identically. Run
  `bash examples/make-examples.sh && git diff --exit-code -- examples/`
  before submitting; regenerate examples in the same PR when engine
  output legitimately changes.
- **No silent data changes**: a treatment that changes or deletes
  data must set `value_affecting` and be covered by an accounting
  assertion. If a fix would drop data without a ledger entry, it is a
  bug, not a feature.

## Commit style

`feat:`, `fix:`, `docs:`, `test:`, `ci:` prefixes; imperative mood;
one logical change per commit.

## Security

See [SECURITY.md](SECURITY.md). Do not open issues with live payloads
against systems you do not own.
