#!/usr/bin/env bash
# Long-lived toolchain for a Frappe v16 bench. Versions are pinned.
# Runs from anywhere; system packages land on the default PATH.
set -euo pipefail

cd /tmp
export DEBIAN_FRONTEND=noninteractive
export PATH="/usr/local/bin:${PATH}"
# sudo drops the exported frontend, and MariaDB's postinst asks about telemetry.
APT="sudo DEBIAN_FRONTEND=noninteractive apt-get"

UV_VERSION=0.13.15
NODE_VERSION=24.24.0
PYTHON_VERSION=3.14.2
YARN_VERSION=1.22.22
BENCH_VERSION=5.31.1

$APT update
$APT install -y --no-install-recommends \
	apt-transport-https \
	ca-certificates \
	curl \
	gnupg \
	git \
	build-essential \
	pkg-config \
	libffi-dev \
	libssl-dev \
	redis-server \
	cron \
	openssl

sudo mkdir -p /etc/apt/keyrings
sudo curl -fsSL -o /etc/apt/keyrings/mariadb-keyring.pgp \
	https://mariadb.org/mariadb_release_signing_key.pgp
sudo tee /etc/apt/sources.list.d/mariadb.sources >/dev/null <<'EOF'
X-Repolib-Name: MariaDB
Types: deb
URIs: https://dlm.mariadb.com/repo/mariadb-server/11.8/repo/ubuntu
Suites: noble
Components: main
Signed-By: /etc/apt/keyrings/mariadb-keyring.pgp
EOF

echo "mariadb-server mariadb-server/feedback boolean false" | sudo debconf-set-selections
$APT update
$APT install -y --no-install-recommends \
	mariadb-server \
	mariadb-client \
	libmariadb-dev

# MariaDB 11.8 ships mariadb* binaries. Bench still calls mysql, mysqladmin, mysqldump.
sudo ln -sfn /usr/bin/mariadb /usr/local/bin/mysql
sudo ln -sfn /usr/bin/mariadb-admin /usr/local/bin/mysqladmin
sudo ln -sfn /usr/bin/mariadb-dump /usr/local/bin/mysqldump
sudo ln -sfn /usr/bin/mariadb_config /usr/local/bin/mysql_config

sudo tee /etc/mysql/mariadb.conf.d/99-frappe.cnf >/dev/null <<'EOF'
[mysqld]
character-set-client-handshake = FALSE
character-set-server = utf8mb4
collation-server = utf8mb4_unicode_ci
bind-address = 127.0.0.1
innodb_buffer_pool_size = 512M
innodb_flush_log_at_trx_commit = 2

[mysql]
default-character-set = utf8mb4
EOF

if ! /usr/local/bin/node -v 2>/dev/null | grep -qx "v${NODE_VERSION}"; then
	curl -fsSL -o /tmp/node.tar.xz \
		"https://nodejs.org/dist/v${NODE_VERSION}/node-v${NODE_VERSION}-linux-x64.tar.xz"
	sudo tar -xJf /tmp/node.tar.xz -C /usr/local --strip-components=1
	rm -f /tmp/node.tar.xz
fi

if ! yarn -v 2>/dev/null | grep -qx "${YARN_VERSION}"; then
	sudo npm install -g "yarn@${YARN_VERSION}"
fi

if ! uv --version 2>/dev/null | grep -q "${UV_VERSION}"; then
	curl -fsSL -o /tmp/uv.tar.gz \
		"https://github.com/astral-sh/uv/releases/download/${UV_VERSION}/uv-x86_64-unknown-linux-gnu.tar.gz"
	sudo tar -xzf /tmp/uv.tar.gz -C /usr/local/bin --strip-components=1
	rm -f /tmp/uv.tar.gz
fi

if ! /usr/local/bin/python3.14 -V 2>/dev/null | grep -q "Python ${PYTHON_VERSION}"; then
	uv python install "${PYTHON_VERSION}"
	py_bin="$(uv python find "${PYTHON_VERSION}")"
	sudo ln -sfn "${py_bin}" /usr/local/bin/python3.14
fi

if ! bench --version 2>/dev/null | grep -q "${BENCH_VERSION}"; then
	uv tool install --python /usr/local/bin/python3.14 "frappe-bench==${BENCH_VERSION}"
	sudo ln -sfn "${HOME}/.local/bin/bench" /usr/local/bin/bench
fi

python3.14 -V
node -v
yarn -v
uv --version
bench --version
mariadb --version
redis-server --version
