from __future__ import annotations

import argparse
import logging
from urllib.parse import urlsplit, urlunsplit

from app.automation import run_site
from app.config_loader import load_config
from app.tracking import Attempt, already_successful, open_db, save_attempt


def setup_logging(verbose: bool) -> None:
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
        handlers=[logging.FileHandler("app.log"), logging.StreamHandler()],
    )


def normalized_key(url: str) -> str:
    parsed = urlsplit(url)
    return urlunsplit((parsed.scheme, parsed.netloc, parsed.path.rstrip("/"), "", ""))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Compliance-first giveaway form assistant")
    parser.add_argument("--config", default="config.yaml", help="Path to config YAML")
    parser.add_argument("--db", default="entries.db", help="Path to sqlite DB")
    parser.add_argument("--verbose", action="store_true", help="Enable debug logs")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    setup_logging(args.verbose)
    logger = logging.getLogger("main")

    config = load_config(args.config)
    conn = open_db(args.db)

    logger.info("Loaded %s site rules", len(config.sites))

    for site in config.sites:
        if not site.enabled:
            logger.info("[%s] skipped (disabled)", site.id)
            continue

        giveaway_key = normalized_key(site.url)
        if already_successful(conn, giveaway_key, config.profile.email):
            logger.info("[%s] skipped (already entered successfully)", site.id)
            continue

        result = run_site(site, config.profile, config.runtime)
        logger.info("[%s] %s - %s", site.id, result.status, result.message)

        save_attempt(
            conn,
            Attempt(
                site_id=site.id,
                giveaway_key=giveaway_key,
                email=config.profile.email,
                status=result.status,
                message=result.message,
            ),
        )

    conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
