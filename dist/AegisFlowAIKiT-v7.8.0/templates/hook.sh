#!/bin/sh
set -eu
dir=$(dirname "$0")
name=$(basename "$0")
for cmd in python python3 py; do
    if command -v "$cmd" >/dev/null 2>&1 && "$cmd" -c 'import sys; sys.exit(sys.version_info < (3,10))' >/dev/null 2>&1; then
        exec "$cmd" -X utf8 "$dir/check.py" "$name" "$@"
    fi
done
echo "AI Kit needs Python 3.10+ on PATH." >&2
exit 1

