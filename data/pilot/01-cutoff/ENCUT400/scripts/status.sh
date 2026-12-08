#!/usr/bin/env bash
# Count DONE / FAILED / pending jobs in the bundle and list the failures.
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
done_=0; failed=0; pending=0
while read -r d; do
  [[ -z "$d" ]] && continue
  if   [[ -f "$ROOT/$d/DONE"   ]]; then done_=$((done_ + 1))
  elif [[ -f "$ROOT/$d/FAILED" ]]; then failed=$((failed + 1)); echo "FAILED $d"
  else pending=$((pending + 1)); fi
done < "$ROOT/joblist.txt"
echo "done $done_ | failed $failed | pending $pending"
