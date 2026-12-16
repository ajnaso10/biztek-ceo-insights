#!/usr/bin/env bash
# Per-boot: MariaDB, then bench start (web, socketio, workers, bench Redis).
set -euo pipefail

export PATH="/usr/local/bin:${HOME}/.local/bin:${PATH}"

BENCH="${BENCH_PATH:-/home/ubuntu/frappe-bench}"

if ss -ltn | grep -q ':8000'; then
	echo "bench web is already listening on port 8000"
	exit 0
fi

sudo /etc/init.d/mariadb start
cd "${BENCH}"
exec bench start
