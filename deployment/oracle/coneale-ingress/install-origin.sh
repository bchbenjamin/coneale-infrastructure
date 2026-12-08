#!/usr/bin/env bash
set -euo pipefail

if [[ ${EUID} -ne 0 ]]; then
  echo 'Run this installer with sudo.' >&2
  exit 1
fi

source_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
for binary in nginx curl systemctl ss; do
  command -v "$binary" >/dev/null || { echo "Required runtime binary missing: $binary" >&2; exit 1; }
done

if ! id nginx >/dev/null 2>&1; then
  echo 'The Oracle Linux Nginx package account is missing; install nginx first.' >&2
  exit 1
fi
if command -v getenforce >/dev/null 2>&1 && [[ $(getenforce) == Enforcing ]] && \
   ! semodule -l | awk '$1 == "coneale_ingress" { found=1 } END { exit !found }'; then
  echo 'Install the narrowly scoped SELinux policy first: see install-selinux-policy.sh.' >&2
  exit 1
fi

backup_root=/var/backups/coneale-ingress
stamp=$(date -u +%Y%m%dT%H%M%SZ)
install -d -o root -g root -m 0700 "$backup_root/$stamp"
if [[ -d /etc/coneale-ingress ]]; then
  cp -a /etc/coneale-ingress "$backup_root/$stamp/"
fi
for unit in coneale-origin-proxy.service coneale-cloudflared.service; do
  if [[ -e "/etc/systemd/system/$unit" ]]; then
    cp -a "/etc/systemd/system/$unit" "$backup_root/$stamp/"
  fi
done
printf '%s\n' "$stamp" > "$backup_root/latest"
chmod 0600 "$backup_root/latest"

install -d -o root -g root -m 0755 /etc/coneale-ingress
install -o root -g nginx -m 0640 "$source_dir/nginx.conf" /etc/coneale-ingress/nginx.conf
install -o root -g nginx -m 0640 "$source_dir/proxy-oauth-headers.conf" /etc/coneale-ingress/proxy-oauth-headers.conf
install -o root -g root -m 0644 "$source_dir/coneale-origin-proxy.service" /etc/systemd/system/coneale-origin-proxy.service
install -o root -g root -m 0644 "$source_dir/coneale-cloudflared.service" /etc/systemd/system/coneale-cloudflared.service

if ! id cloudflared >/dev/null 2>&1; then
  useradd --system --home-dir /var/lib/cloudflared --create-home --shell /sbin/nologin cloudflared
fi
systemctl daemon-reload
systemctl enable --now coneale-origin-proxy.service

if [[ -s /etc/coneale-ingress/tunnel.token && -x /usr/bin/cloudflared ]]; then
  chown root:cloudflared /etc/coneale-ingress/tunnel.token
  chmod 0640 /etc/coneale-ingress/tunnel.token
  systemctl enable --now coneale-cloudflared.service
else
  systemctl disable --now coneale-cloudflared.service >/dev/null 2>&1 || true
  if [[ ! -x /usr/bin/cloudflared ]]; then
    echo 'Oracle local origin installed; install the official cloudflared package before enabling the connector.'
  else
    echo 'Oracle local origin installed; Cloudflare connector remains disabled until an owner-provisioned tunnel token is installed.'
  fi
fi

"$source_dir/verify-origin.sh"
systemctl --no-pager --full status coneale-origin-proxy.service | sed -n '1,12p'
