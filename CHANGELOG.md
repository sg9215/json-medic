# Changelog

All notable changes to this project are documented here. The format is
based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and
this project adheres to [Semantic Versioning](https://semver.org/).

## [1.0.0] - 2026-12-01

### Added

- ER protocol for broken JSON: `triage`, `repair`, `salvage`, `audit`,
  `selfcheck` subcommands with machine-readable reports (`-J`).
- 23-code defect taxonomy (J00-J22) with three consent tiers
  (SAFE auto, RISKY consent-gated, CRITICAL refused).
- Boundary-policy escalation for unescaped inner quotes (J10): a
  structural interpretation and a value-lookahead interpretation,
  with the safer one chosen automatically and the ambiguous case gated
  on `--consent`.
- Fidelity accounting: every scalar accounted as kept / normalized /
  dropped-with-reason; the engine fails closed when the ledger does
  not balance.
- Original-file immutability: new-file outputs, path policy (patient,
  symlinks, `..`, existing files, directories), atomic writes,
  checksum proof before and after every run.
- Strict gate that rejects what Python's `json.loads` silently accepts
  (`NaN`/`Infinity`, duplicate keys), so damaged documents route
  through treatment with a record instead of a silent pass.
- JSONL salvage with quarantine sidecar: good lines pass through
  verbatim, SAFE-repairable lines are fixed, hopeless lines are
  quarantined with line numbers and defect codes.
- No-fabrication refusals: empty documents (J17), binary/prose (J18),
  data tails (J19) stay refused instead of becoming guessed output.
- 143 unit tests (engine, validation, security, regressions) and a
  17-invariant selfcheck; CI matrix on Python 3.10-3.13 plus an
  example-replay drift gate.

[1.0.0]: https://github.com/sg9215/json-medic/releases/tag/v1.0.0
