#!/usr/bin/env bash
set -euo pipefail

source_file=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)/selinux/coneale_ingress.te
out=${1:-/tmp/coneale_ingress.pp}
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
checkmodule -M -m -o "$tmp/coneale_ingress.mod" "$source_file"
semodule_package -o "$out" -m "$tmp/coneale_ingress.mod"
chmod 0644 "$out"
echo "Built SELinux module artifact at $out"
