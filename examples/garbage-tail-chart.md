==============================================================
  JSON-MEDIC  v1.0.0            patient chart
==============================================================
  patient   : garbage-tail.json  (70 bytes, utf-8, json)
  integrity : original immutable -> YES
  verdict   : REPAIRED

  DIAGNOSIS
   [J13] trailing garbage beyond the first top-level value  x1  (RISKY)

  TREATMENTS APPLIED (1)
   [J13] trailing garbage cut with consent  *value-affecting*
        before: @@ cleanup marker @@\n
        after : (removed)

  FIDELITY ACCOUNTING - every scalar accounted for
   scalars discovered : 3
   kept               : 3
   normalized         : 0
   dropped            : 0
   ledger balanced    : YES
   keys discovered    : 3  (quoted: 0, dup-dropped: 0, dangling: 0)

  DISCHARGED : garbage-tail.repaired.json  (57 bytes, sha256 759cd93c19a53656...)
  strict validation of the discharged file: PASS
==============================================================
