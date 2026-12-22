#!/usr/bin/env bash
# Recompute into a temporary directory, using only the archived inputs.
set -euo pipefail
cd "$(dirname "$0")"
base="$PWD"
cache="${1:-$base/.cache}"
if [[ ! -d "$cache" ]]; then
  echo '找不到本地快照。请参阅 docs/data-and-reproduction.md。' >&2
  exit 1
fi
cache="$(cd "$cache" && pwd)"
(cd "$cache" && sha256sum --quiet --check "$base/docs/sources.sha256")
echo '公开来源文件校验通过'
work="$(mktemp -d)"
trap 'rm -rf -- "$work"' EXIT
cp materials/placeholder/{audit.py,focus35.csv} "$work/"
unset PYTHONOPTIMIZE
python3 -B materials/demo.py > "$work/example.json"
cmp materials/example.json "$work/example.json"
echo 'digits 示例与存档一致'
python3 -B "$work/audit.py" --cache "$cache"
for table in sri_curve_leads.csv correction_check.csv agent_inventory.csv; do
  cmp "materials/placeholder/$table" "$work/$table"
  echo "$table 与存档一致"
done
