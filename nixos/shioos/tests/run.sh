#!/bin/sh
set -eu
tests=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
src=$(dirname "$tests")
SHIO_M4_SOURCE="$src" python3 -IB "$tests/test_readiness.py"
python3 -IB "$tests/test_ylp_session.py"
python3 -IB "$tests/test_quick.py"
# Mirror packaging with shioYlpReadiness disabled: no adjacent probe module.
tmp=$(mktemp -d)
trap 'rm -r -- "$tmp"' EXIT
mkdir "$tmp/tests"
cp "$src/shioctl.py" "$tmp/"
cp "$tests/test_m1_regression.py" "$tmp/tests/"
python3 -B "$tmp/tests/test_m1_regression.py"
(cd "$tests/m6" && python3 -B -m unittest test_m6.py)
