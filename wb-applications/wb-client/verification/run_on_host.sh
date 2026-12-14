#!/bin/sh
# Review and manually copy this entire selected edition outside Sandbox mounts
# BEFORE running. This launcher does not install, update, infer approval or prove
# a Host-only location. First argument: explicit Host-only venv Python path.
set -eu
if [ "$#" -lt 2 ]; then
    echo 'Usage after review/approval: sh run_on_host.sh /host-only/venv/bin/python read|submit|result [explicit options]' >&2
    exit 2
fi
case "$1" in
    /*) wb_probe_python="$1" ;;
    *) echo 'Select an absolute Host Python path.' >&2; exit 2 ;;
esac
shift
wb_probe_directory=$(CDPATH= cd -P "$(dirname "$0")" && pwd)
exec "$wb_probe_python" -I -B "$wb_probe_directory/host_probe.py" "$@"
