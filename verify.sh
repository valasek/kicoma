#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
export DJANGO_SETTINGS_MODULE=config.settings.test DJANGO_SQLITE_PATH="$work/test.sqlite3"
export KICOMA_DEMO_MODE=False DJANGO_READ_DOT_ENV_FILE=False COVERAGE_FILE="$work/.coverage"
python=.venv/bin/python
for language in cs_CZ en_US; do
    localedef --no-archive -i "$language" -f UTF-8 "$work/$language.utf8"
done
export LOCPATH="$work${LOCPATH:+:$LOCPATH}"
export COVERAGE_CORE=ctrace
"$python" manage.py check
"$python" manage.py makemigrations --check --dry-run
"$python" -m coverage run -m pytest --create-db -q --tb=short || status=$?
"$python" -m coverage report --omit='*/migrations/*,*/tests/*,*/tests.py,*/test_*.py'
exit "${status:-0}"
