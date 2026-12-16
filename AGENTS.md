# KiCoMa contributor guide

- Start with [architecture and current rules](docs/project.md). Follow existing Django patterns and check the relevant model, permissions, forms, views and templates together.
- For a business change, copy [the feature templates](docs/features/_template/) into a named folder under docs/features. Capture the user's examples without personal data. Separate confirmed decisions from proposals. Review intent with the owner before design, then agree on the specification before changing behavior. A small fix can use a regression test and a short description.
- Preserve Decimal arithmetic, stock history and role checks. Identify implications for existing records, demo languages, backup and restore, and migrations. Flag changes to these rules for review.
- Keep user-facing text translatable. Check Czech and English catalogs and both kitchen changelogs for user-visible changes. Avoid unrelated lockfile updates.
- Follow [verification](docs/testing.md). Map each acceptance criterion to a test or manual check. Report failures, skipped checks and remaining decisions. Turn confirmed regressions into tests.
- Use isolated test data. Keep secrets and customer databases out of examples and logs. Obtain explicit authorization before deployment, resets or customer data operations.
