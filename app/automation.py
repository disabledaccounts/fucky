from __future__ import annotations

import logging
import random
import time
from dataclasses import dataclass

from app.config_loader import Profile, Runtime, SiteRule

logger = logging.getLogger(__name__)


@dataclass
class RunResult:
    status: str
    message: str


def _pick_selector(site: SiteRule, key: str, fallback: str) -> str:
    selector = site.selectors.get(key)
    return selector if selector else fallback


def run_site(site: SiteRule, profile: Profile, runtime: Runtime) -> RunResult:
    if not site.allowed_by_tos:
        return RunResult(status="skipped", message="Site not approved by ToS allowlist")

    if runtime.dry_run:
        return RunResult(status="dry_run", message="Dry run enabled; browser automation skipped")

    try:
        from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
        from playwright.sync_api import sync_playwright
    except ImportError:
        return RunResult(status="failure", message="Playwright is not installed")

    email_sel = _pick_selector(site, "email", "input[type='email'], input[name*='mail' i]")
    username_sel = _pick_selector(site, "username", "input[name*='user' i], input[id*='user' i]")
    submit_sel = _pick_selector(site, "submit", "button[type='submit'], input[type='submit']")

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=runtime.headless)
        page = browser.new_page()
        try:
            page.goto(site.url, wait_until="domcontentloaded", timeout=runtime.timeout_seconds * 1000)
            page.locator(email_sel).first.fill(profile.email)
            page.locator(username_sel).first.fill(profile.username)

            captcha_seen = page.locator("iframe[src*='captcha'], .g-recaptcha, [data-sitekey]").count() > 0
            if captcha_seen:
                logger.info("CAPTCHA detected for %s. Waiting for manual solve.", site.id)
                input("CAPTCHA detected. Solve it in the browser and press Enter to continue...")

            time.sleep(random.uniform(runtime.min_delay_seconds, runtime.max_delay_seconds))
            page.locator(submit_sel).first.click(timeout=10_000)

            for indicator in site.success_indicators:
                if page.locator(indicator).first.is_visible(timeout=5_000):
                    return RunResult(status="success", message="Success indicator found")

            return RunResult(status="unknown", message="Submitted but no success marker matched")
        except PlaywrightTimeoutError as err:
            page.screenshot(path=f"error_{site.id}.png", full_page=True)
            return RunResult(status="failure", message=f"Timeout: {err}")
        except Exception as err:
            page.screenshot(path=f"error_{site.id}.png", full_page=True)
            return RunResult(status="failure", message=f"Unhandled error: {err}")
        finally:
            browser.close()
