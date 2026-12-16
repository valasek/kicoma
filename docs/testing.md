# Local and CI verification

Use Linux with glibc, Bash, uv, a C compiler, Graphviz development headers,
Pango and locale sources for cs_CZ and en_US. Ubuntu packages are listed in
[the PR workflow](../.github/workflows/tests.yml). From the repository root run

```bash
uv sync --frozen --extra dev
bash verify.sh
```

uv reads .python-version and uv.lock. The dev extra includes pytest-django,
coverage and the Django template plugin. The script selects config.settings.test,
disables dotenv loading and demo mode, and points SQLite at temporary storage.
It builds both locales locally because kitchen/apps.py skips collation registration
if either is missing. A missing cs_collate can otherwise cause many unrelated failures.

The script runs Django checks, detects missing migrations without writing them,
then recreates the pytest databases and reports coverage with the C tracer
for template support. It returns a failure if tests fail. Temporary coverage
and database files are removed on exit. CI uses the same commands on pull
requests and manual runs. No secrets or customer data are required.

For browser changes, exercise the affected role in both languages on a local
demo with synthetic data. Check save, cancel and invalid input. Record the steps
and results alongside automated tests. Django form tests alone cannot verify
JavaScript interactions.

## Initial local baseline

On 2026-12-16, application revision d962d60 with Python 3.15.2 passed Django
checks and the migration check. Pytest reported 188 passed, 95 subtests passed
and 94 warnings. The Django template coverage plugin disabled itself during the run, so template coverage is unverified. Statement coverage was 87% under the repository coverage
configuration and the exclusions in verify.sh. This is a comparison point,
not an enforced minimum.
