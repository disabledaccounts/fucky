# CS2 Giveaway Assistant (Starter)

This repository now includes a runnable Python starter implementation based on `DESIGN.md`.

## Safety & compliance defaults

- `dry_run: true` by default (no actual submission).
- Per-site `allowed_by_tos` is required; if false, site is skipped.
- CAPTCHA handling is manual-only (human-in-the-loop prompt).

## Quick start

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
playwright install chromium
cp config.example.yaml config.yaml
python -m app.main --config config.yaml
```

## What it does

1. Loads profile/runtime/site config from YAML.
2. Skips disabled sites and sites not approved by ToS allowlist.
3. Prevents duplicate entries by checking SQLite records.
4. Runs Playwright form fill (unless `dry_run` enabled).
5. Logs outcomes to console and `app.log` and stores attempts in `entries.db`.

## Notes

- Keep explicit selectors per site for reliability.
- Update selectors as websites change.
- Use only where automation is explicitly permitted.
