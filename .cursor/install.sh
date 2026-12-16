#!/usr/bin/env bash
# Idempotent Frappe v16 bench: Insights version-3, ERPNext + HRMS (the CEO
# workbook queries those doctypes), this app, and a ceo.localhost site.
set -euo pipefail

export PATH="/usr/local/bin:${HOME}/.local/bin:${PATH}"
export NODE_OPTIONS="${NODE_OPTIONS:---max-old-space-size=3072}"

BENCH="${BENCH_PATH:-/home/ubuntu/frappe-bench}"
SITE="${FRAPPE_SITE:-ceo.localhost}"
SECRETS="${HOME}/.config/biztek-ceo-insights/secrets.env"

if [ -d /agent/repos/biztek-ceo-insights ]; then
	APP_SRC=/agent/repos/biztek-ceo-insights
elif [ -d /workspace/biztek_ceo_insights ]; then
	APP_SRC=/workspace
else
	echo "biztek-ceo-insights checkout not found" >&2
	exit 1
fi

if [ ! -f "${SECRETS}" ]; then
	install -d -m 700 "$(dirname "${SECRETS}")"
	db_root="$(openssl rand -hex 16)"
	admin_pw="$(openssl rand -hex 16)"
	umask 077
	cat >"${SECRETS}" <<EOF
MARIADB_ROOT_PASSWORD=${db_root}
SITE_ADMIN_PASSWORD=${admin_pw}
EOF
	chmod 600 "${SECRETS}"
fi

set -a
# shellcheck disable=SC1090
source "${SECRETS}"
set +a

sudo /etc/init.d/mariadb start

sudo mariadb --protocol=socket <<SQL
ALTER USER 'root'@'localhost' IDENTIFIED VIA unix_socket OR mysql_native_password USING PASSWORD('${MARIADB_ROOT_PASSWORD}');
FLUSH PRIVILEGES;
SQL

if ! grep -q 'ceo.localhost' /etc/hosts; then
	echo '127.0.0.1 ceo.localhost' | sudo tee -a /etc/hosts >/dev/null
fi

if [ ! -d "${BENCH}/apps/frappe" ]; then
	bench init \
		--frappe-branch version-16 \
		--python /usr/local/bin/python3.14 \
		--skip-assets \
		--dev \
		"${BENCH}"
fi

cd "${BENCH}"

# Bench Redis (cache 13000, queue 11000) must be up before install-app.
# The image's policy-rc.d blocks `service`, and bench start is the web process.
if [ -f config/redis_cache.conf ] && ! ss -ltn | grep -q ':13000'; then
	redis-server config/redis_cache.conf --daemonize yes
fi
if [ -f config/redis_queue.conf ] && ! ss -ltn | grep -q ':11000'; then
	redis-server config/redis_queue.conf --daemonize yes
fi

get_app() {
	local dest="$1"
	local branch="$2"
	local url="$3"
	if [ ! -d "apps/${dest}" ]; then
		bench get-app --skip-assets --branch "${branch}" "${url}"
	fi
}

get_app erpnext version-16 https://github.com/frappe/erpnext
get_app hrms version-16 https://github.com/frappe/hrms
get_app insights version-3 https://github.com/frappe/insights

if [ ! -e apps/biztek_ceo_insights ]; then
	bench get-app --skip-assets --soft-link "${APP_SRC}"
fi
./env/bin/pip install -e apps/biztek_ceo_insights

if [ ! -d "sites/${SITE}" ]; then
	bench new-site "${SITE}" \
		--admin-password "${SITE_ADMIN_PASSWORD}" \
		--mariadb-root-password "${MARIADB_ROOT_PASSWORD}" \
		--db-root-username root \
		--set-default
fi

install_app() {
	# install-app is a no-op when the app is already on the site, and still
	# exits 0. A list-apps pre-check skipped HRMS after a failed first attempt.
	bench --site "${SITE}" install-app "$1"
}

install_app erpnext
install_app hrms
install_app insights
install_app biztek_ceo_insights

bench --site "${SITE}" migrate

bench --site "${SITE}" set-config developer_mode 1
bench --site "${SITE}" set-config allow_tests true
bench --site "${SITE}" set-config host_name "http://ceo.localhost:8000"
bench set-config -g serve_default_site true
bench set-config -g redis_cache redis://127.0.0.1:13000
bench set-config -g redis_queue redis://127.0.0.1:11000
bench set-config -g redis_socketio redis://127.0.0.1:13000
bench set-config -g socketio_port 9000
bench set-config -g webserver_port 8000

if [ ! -f "${BENCH}/.assets-built" ]; then
	bench build
	touch "${BENCH}/.assets-built"
fi

if [ ! -f "sites/${SITE}/.ceo_sample_seeded" ]; then
	./env/bin/python "${APP_SRC}/.cursor/seed_ceo_sample_data.py"
	touch "sites/${SITE}/.ceo_sample_seeded"
fi

echo "Bench ready at ${BENCH}, site ${SITE}"
echo "Admin password is in ${SECRETS} (SITE_ADMIN_PASSWORD)"
