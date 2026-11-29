#!/bin/sh
set -eu
cd "$(dirname "$0")"
sh demo.sh
exec python3 tools/serve.py --open "$@"
