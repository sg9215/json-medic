# Engine Design

Single file, `medic.py`, zero dependencies, Python >= 3.10 stdlib only.
No network, no dynamic execution, no subprocesses, atomic writes.

## Pipeline

```
bytes ──> read_patient (size cap, binary sniff) ──> resolve_encoding (J00)
      ──> strict gate: strict_loads (rejects NaN/Infinity + duplicate keys)
      ──> repair_text
             ├─ strip_code_fence (J22)
             └─ for policy in (structural, value-lookahead):   ← escalation
                  ├─ normalize_strings  (J03 J04 J09 J10 J11)
                  ├─ tokenize            (policy-threaded)
                  └─ RepairParser       (J01 J02 J05 J07 J08 J12
                                         J14 J15 J16 J21 + accounting)
      ──> serialize (indent 2, ensure_ascii=False, allow_nan=False)
      ──> strict validation gate (output must parse cleanly)
      ──> accounting gate (ledger must balance)
      ──> atomic_write + verify_untouched (checksum proof)
```

### The strict gate

Python's `json.loads` silently accepts `NaN` / `Infinity` and silently
keeps the last of duplicate keys. json-medic's gate (`strict_loads`)
rejects both, so damaged exports are never waved through as "healthy",
and duplicate-key documents route through the J06 treatment with full
accounting instead of a silent overwrite.

### Boundary-policy escalation (J10)

The unescaped-inner-quote class has no single correct reading, so the
engine computes two deterministic interpretations:

- **A (structural)** — an inner quote closes the string only before
  `,}]:([{` or EOF. Correct for prose.
- **B (value-lookahead)** — a quote also closes before a value start
  (digit, `"`, `-`). Correct for `{"a" 1}`-class structural damage.

A runs first and stands when it is unambiguous. When A produces J10
candidates, B is computed and replaces A only if B needs no
interpretation guesses (zero J10 and zero J01 value-to-key conversions).
Rejected scratch work (treatments, diagnosis, accounting) is discarded
entirely; only the accepted interpretation is committed. This resolves
`{"a" 1, "b" [2]}` and `["a" 1]` to the intended reading while
`"He said "6 feet" tall"` keeps its prose reading behind the J10
consent gate.

### Accounting

Every scalar (string, number, boolean, null) discovered in the token
stream gets an explicit disposition:

- `kept` — survives byte-identical (after syntax-only repairs),
- `normalized` — value changed by a recorded treatment (J05),
- `dropped` — deleted by a recorded treatment (J06 duplicate losers,
  J12 dangling tail, J13 garbage cuts, J20 quarantine).

The summary must satisfy `kept + normalized + dropped ==
scalars_discovered` or the run fails closed (exit 1) and writes
nothing. Object keys have their own parallel counters. The duplicate-key
flip (`Accountant.flip_range`) marks exactly the losing value's scalar
range, never the winner.

### Truncation recovery (J12)

At EOF mid-structure the parser drops the dangling partial token (a
partial key, an incomplete number, a pair whose value was cut) and
closes every open container, recording each closure. Containers that
completed zero members cascade a `_MISSING` sentinel upward so no
fabricated `{}` / `[]` survives. A truncated number (`12.` cut from
`12.5`) is dropped rather than completed, because completing it would
invent digits that may never have existed.

### JSONL salvage

`--format jsonl` / `salvage` processes line by line: lines that parse
strictly pass through verbatim; broken lines re-enter the pipeline with
an empty consent set (SAFE tier only - risky line repairs are
quarantined, never guessed); hopeless lines move to
`<output>.quarantine.jsonl` with their original bytes, line numbers and
defect codes recorded in the report.

## Threat model

The engine is driven by an AI agent on the user's behalf. Untrusted
inputs:

1. **Patient bytes** - arbitrary, possibly adversarial content: prompt
   injection, fake "medic directives", control characters, enormous
   nesting. Countermeasures: content is tokenized, never executed;
   previews are escaped (`json.dumps` string escaping) and capped at
   120 characters; nesting capped at 200; patient size capped; the
   engine never follows file content.
2. **Paths** - CLI arguments from the agent. Countermeasures: output is
   validated (never the patient, never a symlink to it, never an
   existing file without `--force`, parent directory must exist),
   normalized (`normpath`) before any syscall, and written atomically
   (temp file in the target directory + `os.replace`).
3. **Treatment reports** - hand-edited after the fact. Countermeasures:
   `audit` re-parses the output strictly, verifies the output sha256
   against the report, checks the ledger arithmetic, requires the
   pinned schema string, and fails closed on mismatch.

### Failure handling

- Every `OSError` on patient output becomes a clean exit-1 message with
  no traceback and no partial files (temp files are unlinked).
- The patient checksum is verified after the run; any change aborts
  before the report is written.
- Exit 1 for operational errors, 3 for critical damage, 4 for pending
  consent - failures are loud, never silent success.

## Verification

- `medic.py selfcheck` - 17 engine invariants (healthy passthrough,
  every tier gate, truncation, accounting balance, immutability on
  disk, injection inertness, audit round-trip).
- `python3 -m unittest discover -s tests` - 143 tests: engine (defect
  matrix), validation (CLI, path policy, exit codes, reports),
  security (injection, immutability, source scans, resource bounds),
  regressions (one pinned test per bug found during development).
- `examples/make-examples.sh` regenerates every committed example from
  the engine and fails on drift; CI replays it.
