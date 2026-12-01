#!/usr/bin/env bash
# Regenerate every committed example artifact from the engine.
# CI replays this and fails if the committed files differ (drift gate).
set -euo pipefail
cd "$(dirname "$0")"

M="../medic.py"

# Clean the generated artifacts first: the engine (correctly) refuses to
# clobber existing files without --force, so a replay would otherwise fail.
rm -f triage-chart.md repair-chart.md python-dict-chart.md \
      consent-gate.md garbage-tail-chart.md salvage-chart.md \
      audit-proofs.md \
      llm-truncated.repaired.json llm-truncated.report.json \
      python-dict.repaired.json python-dict.report.json \
      garbage-tail.repaired.json garbage-tail.report.json \
      sensor-log.repaired.jsonl sensor-log.repaired.quarantine.jsonl \
      sensor-log.repaired.report.json

# run EXPECTED_EXIT cmd...  - engine exit codes are semantic, so capture
# stdout to the file named by $OUT and assert the exit code.
run() {
  local expect="$1"; shift
  local got=0
  python3 "$M" "$@" > "$OUT" || got=$?
  if [ "$got" -ne "$expect" ]; then
    echo "expected exit $expect, got $got for: $*" >&2
    exit 1
  fi
}

# ---------------------------------------------------------------- patients
# 1. LLM output truncated by a token limit mid-string.
cat > llm-truncated.json <<'EOF'
{"model": "gpt-x", "choices": [{"index": 0, "message": {"role": "assistant", "content": "The top three causes are"}, "finish_reason": "length"}, {"index": 1, "message": {"role": "assistant", "content": "Sure! Let me walk through the analysis step by ste
EOF

# 2. A Python dict pasted as "JSON" (quotes, comments, barewords, NaN).
cat > python-dict.json <<'EOF'
# experiment config, do not edit by hand
{'name': 'resnet-baseline', 'epochs': 50, 'lr': 0.001,
 'augment': True, 'tags': ['vision', 'baseline'],
 'metrics': {'loss': 0.42, 'val_loss': NaN}}
EOF

# 3. A valid-looking file with a garbage tail (J13 needs consent).
cat > garbage-tail.json <<'EOF'
{"run_id": 917, "status": "ok", "samples": 1204} @@ cleanup marker @@
EOF

# 4. A JSONL log with good, repairable and hopeless lines.
cat > sensor-log.jsonl <<'EOF'
{"ts": "2026-12-01T10:00:00Z", "temp": 21.4, "ok": true}
{"ts": "2026-12-01T10:01:00Z", "temp": 21.6, "ok": true}
{"ts": "2026-12-01T10:02:00Z", "temp": 21.9, "ok":}
{"ts": "2026-12-01T10:03:00Z", "temp": NaN}
{"ts": "2026-12-01T10:05:00Z", "temp": 22.3, "ok": true}
EOF

# ---------------------------------------------------------------- artifacts
# 1. truncated LLM output: triage chart (exit 2 = repairable), repair,
#    treatment report, repaired output.
OUT=triage-chart.md   run 2 triage  llm-truncated.json
OUT=repair-chart.md   run 2 repair  llm-truncated.json \
    -o llm-truncated.repaired.json --report llm-truncated.report.json

# 2. python dict: compound SAFE damage, no consent needed (exit 2).
OUT=python-dict-chart.md run 2 repair python-dict.json \
    -o python-dict.repaired.json --report python-dict.report.json

# 3. garbage tail: the consent gate first (exit 4, nothing written),
#    then the consented cut (exit 2).
OUT=consent-gate.md   run 4 repair  garbage-tail.json \
    -o garbage-tail.repaired.json
OUT=garbage-tail-chart.md run 2 repair garbage-tail.json \
    -o garbage-tail.repaired.json --report garbage-tail.report.json \
    --consent J13

# 4. JSONL salvage: quarantine sidecar + report (exit 2).
OUT=salvage-chart.md  run 2 salvage sensor-log.jsonl \
    -o sensor-log.repaired.jsonl --report sensor-log.repaired.report.json

# 5. audit proofs for every discharge (exit 0 each).
{
  echo "# Audit proofs"
  for f in llm-truncated python-dict garbage-tail; do
    echo
    echo "\$ python3 medic.py audit $f.repaired.json $f.report.json"
    python3 "$M" audit "$f.repaired.json" "$f.report.json"
  done
  echo
  echo "\$ python3 medic.py audit sensor-log.repaired.jsonl sensor-log.repaired.report.json"
  python3 "$M" audit sensor-log.repaired.jsonl sensor-log.repaired.report.json
} > audit-proofs.md

echo "examples regenerated"
