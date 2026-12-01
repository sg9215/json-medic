==============================================================
  JSON-MEDIC  v1.0.0            patient chart
==============================================================
  patient   : sensor-log.jsonl  (267 bytes, utf-8, jsonl)
  integrity : original immutable -> YES
  verdict   : REPAIRED

  DIAGNOSIS
   [J05] non-standard literal (NaN/Infinity) -> null  x1  (SAFE)

  TREATMENTS APPLIED (1)
   [J05] non-standard literal normalized to null  *value-affecting*
        before: NaN
        after : null

  FIDELITY ACCOUNTING - every scalar accounted for
   scalars discovered : 2
   kept               : 1
   normalized         : 1
   dropped            : 0
   ledger balanced    : YES
   keys discovered    : 2  (quoted: 0, dup-dropped: 0, dangling: 0)

  JSONL SALVAGE
   kept        : 3 lines (passed through)
   repaired   : 1 lines
   quarantined: 1 lines -> sensor-log.repaired.quarantine.jsonl
     line 3 [J18]: {\"ts\": \"2026-12-01T10:02:00Z\", \"temp\": 21.9, \"o
   blank lines dropped: 0

  DISCHARGED : sensor-log.repaired.jsonl  (216 bytes, sha256 6e1d76a56107fc3e...)
  strict validation of the discharged file: PASS
==============================================================
