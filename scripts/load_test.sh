#!/usr/bin/env bash
set -euo pipefail

if [[ "${1:-}" == "-h" || "${1:-}" == "--help" || $# -lt 1 ]]; then
	echo "Usage: $0 <url> [total_requests=50] [concurrency=10]"
	echo "Example: $0 http://localhost:8000/api/async-io/?duration_ms=200 200 20"
	exit 1
fi

URL="${1}"
TOTAL="${2:-50}"
CONCURRENCY="${3:-10}"

echo "Target: ${URL}"
echo "Total requests: ${TOTAL}"
echo "Concurrency: ${CONCURRENCY}"
echo

run_one() {
	local idx="$1"
	curl -s -o /dev/null -w "%{http_code},%{time_total}\n" "${URL}"
}
export -f run_one
export URL

time seq 1 "${TOTAL}" | xargs -n1 -P"${CONCURRENCY}" bash -lc 'run_one "$@"' _ 2>/dev/null | \
	awk -F',' -v total="${TOTAL}" '
		function print_summary(prefix,   c, avg) {
			printf "%sCompleted: %d/%d\n", prefix, count, total;
			for (c in codes) printf "%sHTTP %s: %d\n", prefix, c, codes[c];
			avg = (count ? sum/count : 0);
			printf "%sLatency (s): avg=%.4f min=%.4f max=%.4f\n", prefix, avg, (min?min:0), max;
		}
		{
			count++;
			codes[$1]++;
			sum += $2;
			if ($2 < min || min == 0) min = $2;
			if ($2 > max) max = $2;
		}
		END {
			print_summary("");
		}
	'


