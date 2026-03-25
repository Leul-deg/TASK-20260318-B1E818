#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT_DIR"

echo "Running unit tests and API tests..."

UNIT_LOG="/tmp/unit_tests.log"
API_LOG="/tmp/api_tests.log"

unit_rc=0
api_rc=0

docker compose up -d > /dev/null 2>&1
docker compose exec -T app sh -c "rm -rf /app/unit_tests /app/API_tests /app/pytest.ini && mkdir -p /app/unit_tests /app/API_tests"
docker compose cp "unit_tests/." app:/app/unit_tests > /dev/null 2>&1
docker compose cp "API_tests/." app:/app/API_tests > /dev/null 2>&1
docker compose cp "pytest.ini" app:/app/pytest.ini > /dev/null 2>&1
docker compose cp "src/." app:/app/src > /dev/null 2>&1

docker compose exec -T app sh -c "PYTHONPATH=/app pytest -q unit_tests" > "$UNIT_LOG" 2>&1 || unit_rc=$?
docker compose exec -T app sh -c "PYTHONPATH=/app pytest -q API_tests" > "$API_LOG" 2>&1 || api_rc=$?

cat "$UNIT_LOG"
cat "$API_LOG"

summary_line() {
  local log_file="$1"
  local label="$2"
  local passed failed total

  passed=$(python3 -c "import re,sys; txt=open(sys.argv[1]).read(); m=re.search(r'(\\d+) passed', txt); print(m.group(1) if m else '0')" "$log_file")
  failed=$(python3 -c "import re,sys; txt=open(sys.argv[1]).read(); m=re.search(r'(\\d+) failed', txt); print(m.group(1) if m else '0')" "$log_file")

  total=$((passed + failed))
  echo "$label: total=$total passed=$passed failed=$failed"
}

echo ""
echo "Test Summary"
summary_line "$UNIT_LOG" "unit_tests"
summary_line "$API_LOG" "API_tests"

if [[ $unit_rc -eq 0 && $api_rc -eq 0 ]]; then
  echo "All tests passed."
  exit 0
else
  echo "Some tests failed."
  exit 1
fi
