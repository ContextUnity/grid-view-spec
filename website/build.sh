#!/usr/bin/env bash
# Usage: website/build.sh [build|check|serve] [zola options]
# themes/contextunity is the shared theme from ContextUnity/contextunity-theme (templates/zola).
set -euo pipefail

cd "$(dirname "$0")"

if [[ ! -e themes/contextunity/theme.toml ]]; then
  theme="${CU_THEME_ROOT:-../../contextunity-theme/templates/zola}"
  if [[ ! -e "$theme/theme.toml" ]]; then
    echo "Shared theme not found at $theme. Clone ContextUnity/contextunity-theme or set CU_THEME_ROOT." >&2
    exit 1
  fi
  mkdir -p themes
  ln -sfn "$(realpath "$theme")" themes/contextunity
fi

python3 sync-docs.py

command="${1:-build}"
shift || true
case "$command" in
  serve) zola serve "$@" ;;
  check)
    zola build "$@"
    zola check --skip-external-links
    ;;
  build) zola build "$@" ;;
  *)
    echo "Usage: website/build.sh [build|check|serve] [zola options]" >&2
    exit 2
    ;;
esac
