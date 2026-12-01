# Treatment Report Schema (`json-medic/report@v1`)

Every `repair` / `salvage` run writes a machine-readable treatment report
next to the output (default `<output>.report.json`). The schema is
versioned; `audit` refuses reports with a different schema string.

```json
{
  "schema": "json-medic/report@v1",
  "engine_version": "1.0.0",
  "patient": {
    "path": "export.json",
    "bytes": 1021,
    "sha256_before": "…",
    "sha256_after": "…",
    "immutable": true,
    "encoding": "utf-8",
    "format": "json"
  },
  "verdict": "repaired",
  "diagnosis": {
    "defects": [
      {"code": "J02", "name": "trailing comma…", "tier": "SAFE", "count": 3}
    ]
  },
  "treatments": [
    {
      "code": "J15",
      "tier": "SAFE",
      "line": 3,
      "col": 14,
      "before": "007",
      "after": "7",
      "reason": "number literal normalized",
      "value_affecting": false
    }
  ],
  "accounting": {
    "scalars_discovered": 42,
    "kept": 40,
    "normalized": 1,
    "dropped": 1,
    "balanced": true,
    "drops": [{"code": "J12", "preview": "12."}],
    "keys_discovered": 11,
    "keys_quoted_from_barewords": 2,
    "keys_dropped_duplicates": 0,
    "keys_dropped_dangling": 1
  },
  "output": {
    "path": "export.repaired.json",
    "bytes": 890,
    "sha256": "…",
    "validates_strictly": true
  },
  "pending_treatments": {
    "consent_required": ["J10", "J13"],
    "apply_with": "--consent J10,J13"
  },
  "quarantine": {
    "path": "log.repaired.quarantine.jsonl",
    "kept": 214,
    "repaired": 3,
    "lines": [{"line": 88, "codes": ["J16"], "preview": "{\"bad\": }"}]
  },
  "lines": {
    "blank_dropped": 2,
    "kept": 214,
    "repaired": 3,
    "quarantined": 1
  },
  "notes": ["every line parses as its own JSON document…"]
}
```

## Field contracts

- `patient.sha256_before` / `sha256_after` — checksum of the patient
  before and after the run; `immutable` MUST be `true`. A `false` value
  means an engine bug; `audit` fails the report.
- `patient.path`, `output.path` — base names only, never absolute paths.
- `verdict` — one of `healthy`, `repairable` (triage), `repaired`,
  `salvaged`, `dry-run`, `consent-required`, `critical`.
- `treatments[].line` / `col` — best-effort position of the defect in
  the source text (1-based). Positions are advisory; the before/after
  previews are authoritative.
- `treatments[].before` / `after` — length-capped (120 chars),
  control-escaped previews. They are inert data: any prompt-injection
  payload inside the patient appears escaped and truncated, never as
  executable or followable text.
- `accounting.balanced` — `kept + normalized + dropped ==
  scalars_discovered`. The engine refuses to write output when the
  ledger does not balance (internal error, exit 1).
- `accounting.drops` — every dropped scalar, capped at 200 entries with
  an explicit continuation marker; the `dropped` count is always exact.
- `pending_treatments` — present only for `consent-required` verdicts;
  lists the RISKY codes awaiting `--consent`.
- `output.validates_strictly` — the serialized output was re-parsed
  with a strict decoder (`NaN`/`Infinity` and duplicate keys rejected)
  before the file was written.
- `notes` — machine-generated hints (e.g. the JSONL suggestion);
  advisory only.

## Exit codes

| Code | Meaning |
|---|---|
| 0 | healthy / success |
| 1 | operational error (I/O, caps, path policy, internal failure) |
| 2 | recoverable (treatments applied, or repairable in triage) |
| 3 | critical - unrecoverable, nothing written |
| 4 | consent required - risky treatments pending, nothing written |

## Limits and defaults

- Patient size cap: 10 MiB default (`--max-bytes`), 100 MiB hard ceiling.
- Treatment previews capped at 120 characters.
- Nesting depth capped at 200 containers.
- Treatment records capped at 5000 per report (diagnosis counts remain
  exact).
