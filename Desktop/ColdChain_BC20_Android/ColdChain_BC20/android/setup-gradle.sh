#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
v=8.9; root="${HOME}/.cache/coldchain-gradle"; mkdir -p "$root"
url="https://services.gradle.org/distributions/gradle-${v}-bin.zip"
if [[ ! -x "$root/gradle-$v/bin/gradle" ]]; then
 curl -fL "$url" -o "$root/gradle.zip"
 expected=$(curl -fsSL "$url.sha256" | tr -d '\r\n ')
 actual=$(sha256sum "$root/gradle.zip" | cut -d' ' -f1)
 [[ "$actual" == "$expected" ]] || { echo 'checksum mismatch'; exit 1; }
 unzip -oq "$root/gradle.zip" -d "$root"
fi
"$root/gradle-$v/bin/gradle" wrapper --gradle-version "$v" --distribution-type bin
