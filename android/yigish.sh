#!/usr/bin/env bash
# APK yig‘ish: bash yigish.sh [kod papkasi]. Dasturlar faqat birinchi marta o‘rnatiladi. Tafsilotlar CLAUDE.md da.
set -euo pipefail
code=(); [ $# = 0 ] || code=("$(realpath "$1")")
cd "$(dirname "$0")"
root=""; [ "$(id -u)" = 0 ] || root=sudo
tools=(aapt apksigner zipalign dalvik-exchange openjdk-8-jdk-headless openjdk-21-jdk-headless python3-venv ca-certificates)
if ! dpkg -s "${tools[@]}" >/dev/null 2>&1; then
  $root apt-get update -q || true # begona manba ishlamasa ham davom etadi
  $root env DEBIAN_FRONTEND=noninteractive apt-get install -y -q "${tools[@]}"
fi
cache="${DEUTSCHMASTER_CACHE:-$HOME/.cache/deutschmaster_apk}"
mkdir -p "$cache"
# Telefon ichidagi Python 3.11, Ubuntu 24.04 da esa 3.12: 3.11 uv orqali olinadi
if [ ! -x "$cache/python/bin/python" ]; then
  python3 -m venv "$cache/uv"
  "$cache/uv/bin/pip" install --quiet uv
  "$cache/uv/bin/uv" venv --quiet --seed --python 3.11 "$cache/python"
fi
"$cache/python/bin/python" sync_core.py "${code[@]}"
"$cache/python/bin/python" build_apk.py
