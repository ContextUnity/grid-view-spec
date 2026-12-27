# Shared paths. WORK holds the browser, Playwright, and every output; nothing is written elsewhere.
export WORK=${WORK:-/tmp/browser-check}
KIT=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P); export KIT
REPO=$(cd "$KIT/../.." && pwd -P); export REPO
ROOT=$(dirname "$REPO"); export ROOT
UV_PYTHON=$HOME/.local/share/uv/python
NODE=$(readlink -f "$(command -v node)")
NODE_ROOT=$(dirname "$(dirname "$NODE")")
# No network, no home directory, no secrets of the shell.
BOX=(bwrap --unshare-all --die-with-parent --ro-bind / / --dev /dev --proc /proc
  --tmpfs /run --tmpfs /home --tmpfs /tmp --ro-bind "$UV_PYTHON" "$UV_PYTHON")
if [[ $NODE_ROOT == /home/* ]]; then BOX+=(--ro-bind "$NODE_ROOT" "$NODE_ROOT"); fi
BOX_ENV=(--clearenv --setenv HOME /tmp --setenv LANG C.UTF-8 --setenv BROWSER_CMD "$BROWSER_CMD"
  --setenv NODE_PATH "$WORK/bin/pw" --setenv LIGHTPANDA_DISABLE_TELEMETRY true
  --setenv PYTHONDONTWRITEBYTECODE 1)
