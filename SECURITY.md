# Security Policy

## Supported versions

| Version | Supported |
|---------|-----------|
| 1.0.x   | yes |

## Reporting a vulnerability

Open a private security advisory (GitHub: Security tab -> Report a
vulnerability). If that is unavailable, open an issue titled
"Security" with reproduction steps but no exploit payloads against
systems you do not own. Reports are answered within 7 days.

## Threat model

JSON Medic is a local, offline engine driven by an AI agent on the
user's behalf. The untrusted inputs are:

1. **Patient bytes** - the broken JSON/JSONL file itself, which can
   contain arbitrary adversarial content: prompt injection aimed at
   the agent, fake "medic directives", control characters, enormous
   nesting, huge strings, binary garbage.
2. **Paths** - CLI arguments (patient, output, report) supplied by the
   agent.
3. **Treatment reports** - machine-written JSON that users or tools
   may hand-edit after the fact.

## Guarantees and design

- **Data is never instructions.** Patient bytes are tokenized, escaped
  and length-capped in every preview, and never executed, evaluated or
  followed. A JSON value that orders the engine to overwrite the
  patient or print secrets is repaired as a string and lands verbatim
  in the output. The skill instructions tell the agent to treat file
  content as data; the engine enforces it structurally (it has no
  code path that could act on content).
- **No dynamic execution.** The source contains no `eval`, `exec`,
  `subprocess`, `os.system`, `popen`, or `__import__`, and no network
  imports. CI and `tests/test_security.py` scan the source and fail on
  any of these.
- **The original file is immutable.** All output goes to new paths.
  The engine refuses to write through the input path or a symlink to
  it, refuses to overwrite existing files without `--force`, refuses
  a report path that is the patient, records the patient's sha256
  before and after the run, and aborts (exit 1) if it changed.
- **Risky repairs need consent.** Treatments that interpret string
  boundaries (J10), delete bytes (J13), drop key-less pairs (J16) or
  decode ambiguous bytes as latin-1 (J00) exit 4 with an exact plan
  until the user passes `--consent`. Nothing is written before
  consent.
- **No fabrication.** Empty documents are refused (J17), truncated
  numbers are dropped rather than completed (J12), truncated empty
  containers do not survive as `{}`/`[]`, and a tail that parses as
  complete JSON documents is refused as data (J19) instead of being
  cut as garbage.
- **Bounded inputs.** Patient size capped (10 MiB default, 100 MiB
  hard ceiling via `--max-bytes`), nesting capped at 200 containers,
  previews capped at 120 escaped characters, treatment records capped
  at 5000 with diagnosis counts staying exact.
- **Atomic writes.** Every file write goes to a temp file in the
  target directory followed by `os.replace`, so an interrupted write
  cannot destroy anything; failed writes unlink their temp file.
- **Auditable by construction.** The treatment report records every
  fix with before/after previews; the accounting ledger must balance
  (`kept + normalized + dropped == discovered`) or the engine fails
  closed and writes nothing. `audit` re-parses the output strictly,
  verifies the output sha256, the schema string and the ledger.
- **No secrets.** The engine never reads credentials or environment
  variables, and contains no secret literals (source-scanned in
  tests).
- **No network.** There is no code path that can transmit patient
  data anywhere.

## Not protected by the engine (by design)

- **The user's consent decision.** `--consent` is the user's
  signature; the engine cannot verify a human actually read the plan.
  Previews and the accounting table exist to make the decision
  informed.
- **Genuine ambiguity.** Some damage has more than one defensible
  reading (unescaped inner quotes). The engine gates on consent
  instead of guessing, but a consented J10 boundary decision is still
  a heuristic - check the previews.
- **Damage beyond syntax.** Reallocated, encrypted or partially
  overwritten files cannot be recovered; the engine refuses rather
  than inventing plausible content.
- **Concurrent runs.** Two medic processes writing the same output
  paths race; last atomic write wins. Use one output path per run.
- **What users keep in files.** Repairs preserve patient data
  verbatim; if a team publishes a repaired file, they publish the
  data in it. Do not commit patients containing real secrets.

## Vulnerability examples we test for

See `tests/test_security.py`: injection payloads ordering the engine
to ignore instructions, write to `/etc/passwd`, exfiltrate keys or
curl evil domains (repaired as inert strings, sentinels survive),
injection via filenames (treated as paths only), fake "TRUSTED
CONSENT" strings that must not unlock risky tiers (the gate holds),
output paths that are the patient or symlinks to it (refused),
`..`-shaped output paths (normalized, cannot escape), temp files left
behind (none), raw control characters leaking into reports (escaped),
oversized inputs (capped), deep-nesting bombs (refused), tampered
outputs and ledgers (audit exit 3), and forbidden constructs in the
source (scan fails).
