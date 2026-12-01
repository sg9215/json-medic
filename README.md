# JSON Medic

**An emergency room for broken JSON: triage, consent-gated surgery, and a
recovery report that accounts for every scalar. The original file is never
touched.**

[![CI](https://github.com/sg9215/json-medic/actions/workflows/ci.yml/badge.svg)](https://github.com/sg9215/json-medic/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/python-3.10%20%7C%203.11%20%7C%203.12%20%7C%203.13-blue)](https://www.python.org/)
[![Dependencies](https://img.shields.io/badge/dependencies-zero-success)](https://github.com/sg9215/json-medic)
[![License: MIT](https://img.shields.io/badge/license-MIT-informational)](LICENSE)

Broken JSON is a constant tax: LLM output cut off by a token limit, Python
dicts pasted as JSON, pandas exports full of `NaN`, single-quoted config,
truncated log lines. The popular existing repair tools are best-effort
libraries that silently guess a parse and hand you something - with no
record of what changed, no proof data survived, and no way to veto a risky
interpretation.

JSON Medic takes the opposite position: **a repair you cannot audit is a
data-loss event.** It is an emergency-room protocol around a tolerant
parser: it diagnoses 23 defect classes, auto-applies only syntax-level
treatments, refuses risky surgery until you sign a consent form, writes
only new files, and discharges a pathology report that accounts for every
single scalar.

```
$ python3 medic.py triage llm-output.json
  ...
  DIAGNOSIS
   [J12] truncated tail: containers closed, dangling token dropped  x1  (SAFE)
  verdict   : REPAIRABLE

$ python3 medic.py repair llm-output.json
  ...
  FIDELITY ACCOUNTING - every scalar accounted for
   scalars discovered : 4
   kept               : 4
   normalized         : 0
   dropped            : 0
   ledger balanced    : YES
  DISCHARGED : llm-output.repaired.json
  strict validation of the discharged file: PASS
```

## What makes it different

| | Best-effort repair libraries | JSON Medic |
|---|---|---|
| Risky fixes | always guessed silently | exit 4 + treatment plan until `--consent` |
| The original file | often parsed in place | never touched - checksum recorded before/after as proof |
| What changed | undocumented | a versioned report of every single treatment |
| Data survival | trust me | a ledger: kept + normalized + dropped == discovered, or the engine fails closed |
| Fabrication | empty input becomes `{}` | refused - empty stays empty, truncated numbers are dropped, not completed |
| Data vs garbage tail | cut silently | a tail that parses as JSON documents is refused as data (J19), a garbage tail needs consent to cut (J13) |
| JSONL | - | line-wise salvage: good lines pass through verbatim, broken lines are quarantined with line numbers |

The honesty has teeth: Python's `json.loads` silently accepts `NaN` and
silently keeps the last duplicate key - JSON Medic's strict gate rejects
both, so damaged exports are never waved through as healthy.

## Install

No install. One file, zero dependencies, Python >= 3.10:

```
git clone https://github.com/sg9215/json-medic.git
cd json-medic
python3 medic.py selfcheck
```

## Usage

```bash
# 1. Triage - read-only diagnosis, nothing is written
python3 medic.py triage broken.json -J        # -J = machine-readable

# 2. Repair - SAFE treatments only, writes broken.repaired.json
python3 medic.py repair broken.json
python3 medic.py repair broken.json -o out.json --report r.json

# 3. Risky treatments surface as exit 4 with an exact plan
python3 medic.py repair broken.json
#   CONSENT REQUIRED: consent required: J10, J13
python3 medic.py repair broken.json --consent J10,J13

# 4. JSONL rescue: good lines out, hopeless lines quarantined
python3 medic.py salvage log.jsonl            # -> log.repaired.jsonl + .quarantine.jsonl

# 5. Verify the discharged file against its report
python3 medic.py audit broken.repaired.json broken.repaired.report.json
```

Exit codes: `0` healthy/success - `1` operational error - `2` repaired -
`3` critical (refused, nothing written) - `4` consent required (nothing
written).

## What it repairs

Trailing commas, single and smart quotes, `//` `/* */` `#` comments,
unquoted keys and bareword values, missing commas and colons, `NaN` /
`Infinity`, duplicate keys (keep-last, losers accounted), hex and
leading-zero numbers, raw control characters, BOM / UTF-16 / UTF-32
transcodes, unterminated strings, truncated documents (dangling tokens
dropped and recorded, never fabricated), mismatched close brackets,
markdown code fences, and multi-document files (refused as data, with a
JSONL suggestion). The full taxonomy with tiers and contracts:
[references/defect-taxonomy.md](references/defect-taxonomy.md).

## Security model

- **Patient bytes are data, never instructions.** Prompt-injection
  payloads inside strings are repaired as strings - the engine has no
  execution surface (no `eval`/`exec`/`subprocess`, no network, stdlib
  only; tests scan the source for these).
- **The original is immutable.** Output goes to new paths only; the
  engine refuses to write through the input path or a symlink to it,
  refuses to clobber files without `--force`, and records the patient's
  checksum before and after the run as proof.
- **No fabrication.** Empty documents stay empty (exit 3), truncated
  numbers are dropped rather than completed, and nothing is invented.
- **Bounded resources.** 10 MiB default patient cap (100 MiB hard
  ceiling), nesting capped at 200, previews capped at 120 escaped
  characters, atomic writes via temp file + `os.replace`.

Full threat model: [references/engine-design.md](references/engine-design.md)
and [SECURITY.md](SECURITY.md).

## Testing

```bash
python3 -m unittest discover -s tests -v   # 143 tests
python3 medic.py selfcheck                 # 17 engine invariants
bash examples/make-examples.sh             # replay committed examples
```

CI runs the matrix on Python 3.10-3.13, the selfcheck, and the example
replay gate (committed examples must be byte-identical to engine output).

## Known limitations

- CSV / XML / YAML repair is out of scope by design.
- The J10 inner-quote heuristic cannot beat genuine ambiguity: when both
  boundary policies are defensible, the engine gates on consent instead
  of guessing; a missing comma directly between a string and a number
  inside arrays (`["a" 1]`) auto-fixes, but trickier variants surface as
  a J10 gate.
- Files damaged beyond syntax (reallocated bytes, encryption, partial
  overwrites) cannot be recovered; the engine refuses rather than
  inventing plausible content.
- Latin-1 fallback decoding needs `--consent J00` because the
  interpretation of high bytes is ambiguous.
- Line/column positions in treatments are best-effort on the normalized
  text; the before/after previews are authoritative.

## License

[MIT](LICENSE)
