==============================================================
  JSON-MEDIC  v1.0.0            patient chart
==============================================================
  patient   : python-dict.json  (191 bytes, utf-8, json)
  integrity : original immutable -> YES
  verdict   : REPAIRED

  DIAGNOSIS
   [J03] non-standard string delimiter (single/smart quote)  x11  (SAFE)
   [J04] comment block removed  x1  (SAFE)
   [J05] non-standard literal (NaN/Infinity) -> null  x1  (SAFE)
   [J14] unquoted bareword value quoted as string  x1  (SAFE)

  TREATMENTS APPLIED (14)
   [J04] hash comment removed
        before: # experiment config, do not edit by hand
        after : (removed)
   [J03] non-standard delimiter replaced with double quote
        before: 'name'
        after : "name"
   [J03] non-standard delimiter replaced with double quote
        before: 'resnet-baseline'
        after : "resnet-baseline"
   [J03] non-standard delimiter replaced with double quote
        before: 'epochs'
        after : "epochs"
   [J03] non-standard delimiter replaced with double quote
        before: 'lr'
        after : "lr"
   [J03] non-standard delimiter replaced with double quote
        before: 'augment'
        after : "augment"
   [J03] non-standard delimiter replaced with double quote
        before: 'tags'
        after : "tags"
   [J03] non-standard delimiter replaced with double quote
        before: 'vision'
        after : "vision"
   [J03] non-standard delimiter replaced with double quote
        before: 'baseline'
        after : "baseline"
   [J03] non-standard delimiter replaced with double quote
        before: 'metrics'
        after : "metrics"
   [J03] non-standard delimiter replaced with double quote
        before: 'loss'
        after : "loss"
   [J03] non-standard delimiter replaced with double quote
        before: 'val_loss'
        after : "val_loss"
   [J14] bareword value quoted as string
        before: True
        after : "True"
   [J05] non-standard literal normalized to null  *value-affecting*
        before: NaN
        after : null

  FIDELITY ACCOUNTING - every scalar accounted for
   scalars discovered : 8
   kept               : 7
   normalized         : 1
   dropped            : 0
   ledger balanced    : YES
   keys discovered    : 8  (quoted: 0, dup-dropped: 0, dangling: 0)

  DISCHARGED : python-dict.repaired.json  (189 bytes, sha256 a1905436a4803c01...)
  strict validation of the discharged file: PASS
==============================================================
