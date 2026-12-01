# Audit proofs

$ python3 medic.py audit llm-truncated.repaired.json llm-truncated.report.json
  AUDIT PASS: output parses strictly; checksums, accounting and immutability verified

$ python3 medic.py audit python-dict.repaired.json python-dict.report.json
  AUDIT PASS: output parses strictly; checksums, accounting and immutability verified

$ python3 medic.py audit garbage-tail.repaired.json garbage-tail.report.json
  AUDIT PASS: output parses strictly; checksums, accounting and immutability verified

$ python3 medic.py audit sensor-log.repaired.jsonl sensor-log.repaired.report.json
  AUDIT PASS: output parses strictly; checksums, accounting and immutability verified
