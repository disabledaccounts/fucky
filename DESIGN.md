# CS2 Giveaway Form Assistant (Compliance-First Design)

> Purpose: Automate **allowed** form-filling for giveaway pages while keeping a human in the loop for anti-bot checks and site-specific consent.

## 1) Recommended Stack

- **Language:** Python 3.11+
  - Beginner-friendly, huge ecosystem for automation.
- **Automation:** Playwright (`playwright`)
  - Better reliability than Selenium for modern JS-heavy pages.
- **HTML parsing (optional):** BeautifulSoup (`beautifulsoup4`) for backup analysis.
- **Config:** YAML (`pyyaml`) or JSON.
- **Scheduling:** `APScheduler` for in-app schedules, or OS cron/Task Scheduler.
- **Persistence:** SQLite (`sqlite3`, built in) for dedupe + logs.
- **Logging:** Python `logging` with file + console handlers.
- **CLI/UI:**
  - Start with CLI (`argparse` / `typer`),
  - optional simple GUI with `tkinter` (built-in) or `customtkinter`.

## 2) Compliance / Ethical Boundaries (Important)

- Only automate on sites where automation is permitted by Terms of Service.
- Do **not** attempt CAPTCHA solving/bypass services unless explicitly allowed.
- Use **manual intervention mode**:
  - pause and ask user to solve CAPTCHA in visible browser,
  - then continue.
- Respect robots/TOS guidance, add rate limits and random delays.
- Keep a per-site allowlist configured by the user.
- Record audit logs of every attempt.

## 3) High-Level Architecture

```text
+-----------------------+
| CLI / GUI Controller  |
+----------+------------+
           |
           v
+-----------------------+       +----------------------+
| Config Loader         |-----> | Site Rule Registry   |
+----------+------------+       +----------+-----------+
           |                               |
           v                               v
+-----------------------+       +----------------------+
| Scheduler / Runner    |-----> | Browser Engine       |
| (on-demand or daily)  |       | (Playwright)         |
+----------+------------+       +----------+-----------+
           |                               |
           v                               v
+-----------------------+       +----------------------+
| Entry Tracker (SQLite)|<----- | Form Detector/Filler |
+----------+------------+       +----------+-----------+
           |                               |
           v                               v
+-----------------------+       +----------------------+
| Logger + Reports      |       | Manual CAPTCHA Gate  |
+-----------------------+       +----------------------+
```

## 4) Config Model

Use `config.yaml`:

```yaml
profile:
  email: "you@example.com"
  username: "your_name"

runtime:
  headless: false
  timeout_seconds: 30
  min_delay_seconds: 2
  max_delay_seconds: 6
  schedule_cron: "0 9 * * *"   # daily 9:00

sites:
  - id: site_a
    url: "https://example.com/cs2-giveaway"
    enabled: true
    allowed_by_tos: true
    selectors:
      email: "input[type='email'], input[name*='mail' i]"
      username: "input[name*='user' i], input[id*='user' i]"
      submit: "button[type='submit'], input[type='submit']"
    success_indicators:
      - "text=Thank you"
      - ".success-message"

  - id: site_b
    url: "https://example2.com/giveaway"
    enabled: true
    allowed_by_tos: false  # runner skips this site
    selectors: {}
```

## 5) Handling Different Site Structures

Use two-stage strategy:

1. **Site-specific rules first** (most reliable)
   - Explicit CSS/XPath selectors in config.
2. **Heuristic fallback** (only if rule missing)
   - Email field: `input[type=email]` or name/id/placeholder containing `email`.
   - Username field: name/id/placeholder containing `user`, `name`, `nickname`.
   - Submit: `button[type=submit]`, text contains `enter`, `join`, `submit`.

Keep per-site overrides for:
- page waits (`wait_for_selector`),
- extra checkbox consent,
- hidden tabs/popups.

## 6) Duplicate Prevention

Use SQLite table keyed by normalized giveaway URL + profile email:

```sql
CREATE TABLE IF NOT EXISTS entries (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  site_id TEXT NOT NULL,
  giveaway_key TEXT NOT NULL,
  email TEXT NOT NULL,
  status TEXT NOT NULL,
  attempted_at TEXT NOT NULL,
  message TEXT,
  UNIQUE(giveaway_key, email)
);
```

Before submit:
- if existing row with success status -> skip.
After submit:
- insert/update row with success/failure and message.

## 7) Error Handling & Reliability

- Wrap each site run in isolated try/except (not imports).
- Use retries with exponential backoff for transient network failures.
- Take screenshot + HTML snapshot on failure for debugging.
- Timeout every interaction.
- Continue processing remaining sites even if one fails.
- Emit structured logs (JSON lines optional).

## 8) Example Code Snippets

### 8.1 Setup

```bash
python -m venv .venv
source .venv/bin/activate
pip install playwright pyyaml apscheduler
playwright install chromium
```

### 8.2 Config Loader

```python
# config_loader.py
from dataclasses import dataclass
import yaml

@dataclass
class Profile:
    email: str
    username: str


def load_config(path: str) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)
```

### 8.3 Single-Site Automation (Manual CAPTCHA Gate)

```python
# runner.py
import random
import time
from playwright.sync_api import sync_playwright, TimeoutError as PWTimeout


def fill_one_site(site: dict, profile: dict, headless: bool = False):
    if not site.get("allowed_by_tos", False):
        return {"status": "skipped", "message": "ToS not approved"}

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=headless)
        page = browser.new_page()
        try:
            page.goto(site["url"], wait_until="domcontentloaded", timeout=30_000)

            sel = site.get("selectors", {})
            email_sel = sel.get("email", "input[type='email']")
            user_sel = sel.get("username", "input[name*='user' i]")
            submit_sel = sel.get("submit", "button[type='submit']")

            page.locator(email_sel).first.fill(profile["email"])
            page.locator(user_sel).first.fill(profile["username"])

            # Human-in-the-loop checkpoint
            if page.locator("iframe[src*='captcha'], .g-recaptcha, [data-sitekey]").count() > 0:
                input("CAPTCHA detected. Solve it in browser, then press Enter to continue...")

            time.sleep(random.uniform(2, 5))
            page.locator(submit_sel).first.click(timeout=10_000)

            for indicator in site.get("success_indicators", []):
                if page.locator(indicator).first.is_visible(timeout=5_000):
                    return {"status": "success", "message": "Success indicator found"}

            return {"status": "unknown", "message": "Submitted; no explicit success marker"}

        except PWTimeout as e:
            page.screenshot(path=f"error_{site['id']}.png", full_page=True)
            return {"status": "failure", "message": f"Timeout: {e}"}
        finally:
            browser.close()
```

### 8.4 Logging + DB Tracking

```python
# tracking.py
import logging
import sqlite3
from datetime import datetime, UTC

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
    handlers=[logging.FileHandler("app.log"), logging.StreamHandler()]
)


def init_db(path="entries.db"):
    conn = sqlite3.connect(path)
    conn.execute("""
    CREATE TABLE IF NOT EXISTS entries (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      site_id TEXT NOT NULL,
      giveaway_key TEXT NOT NULL,
      email TEXT NOT NULL,
      status TEXT NOT NULL,
      attempted_at TEXT NOT NULL,
      message TEXT,
      UNIQUE(giveaway_key, email)
    )
    """)
    conn.commit()
    return conn


def record_attempt(conn, site_id, giveaway_key, email, status, message):
    conn.execute(
        """INSERT OR REPLACE INTO entries
           (site_id, giveaway_key, email, status, attempted_at, message)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (site_id, giveaway_key, email, status, datetime.now(UTC).isoformat(), message),
    )
    conn.commit()
```

## 9) Beginner-Friendly Implementation Plan

### Phase 1: Project Setup
1. Initialize repo, virtualenv, dependencies.
2. Create modules:
   - `config_loader.py`, `runner.py`, `tracking.py`, `main.py`.
3. Add one test site config and run in headed mode.

### Phase 2: Core Workflow
1. Load config.
2. For each enabled site:
   - skip if `allowed_by_tos` is false,
   - check dedupe table,
   - run form fill and submit,
   - store result.
3. Print concise summary table.

### Phase 3: Stability
1. Add retries/backoff.
2. Add per-site waits and optional pre-actions.
3. Save failure artifacts (screenshot/html).
4. Add unit tests for config + dedupe logic.

### Phase 4: Scheduling & UX
1. Add `--run-once` and `--schedule` CLI flags.
2. APScheduler or cron integration.
3. Optional minimal GUI for profile editing and run button.

### Phase 5: Enhancements
1. Better heuristics for unknown forms.
2. Rule template library for common giveaway platforms.
3. Export results CSV and daily digest report.

## 10) Practical Notes

- Prefer **headful mode** initially to observe behavior.
- Start with 2-3 known sites and write explicit selectors.
- Keep a strict allowlist to avoid accidental policy violations.
- Re-validate selectors periodically (sites change frequently).

