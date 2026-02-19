from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml


@dataclass
class Profile:
    email: str
    username: str


@dataclass
class Runtime:
    headless: bool = False
    timeout_seconds: int = 30
    min_delay_seconds: float = 1.5
    max_delay_seconds: float = 4.0
    dry_run: bool = True


@dataclass
class SiteRule:
    id: str
    url: str
    enabled: bool = True
    allowed_by_tos: bool = False
    selectors: dict[str, str] = field(default_factory=dict)
    success_indicators: list[str] = field(default_factory=list)


@dataclass
class AppConfig:
    profile: Profile
    runtime: Runtime
    sites: list[SiteRule]


def _require(raw: dict[str, Any], key: str) -> Any:
    if key not in raw:
        raise ValueError(f"Missing required config key: {key}")
    return raw[key]


def load_config(path: str | Path) -> AppConfig:
    with open(path, "r", encoding="utf-8") as fh:
        raw = yaml.safe_load(fh) or {}

    profile_raw = _require(raw, "profile")
    runtime_raw = raw.get("runtime", {})
    sites_raw = _require(raw, "sites")

    profile = Profile(
        email=_require(profile_raw, "email"),
        username=_require(profile_raw, "username"),
    )
    runtime = Runtime(**runtime_raw)

    sites: list[SiteRule] = []
    for item in sites_raw:
        sites.append(
            SiteRule(
                id=_require(item, "id"),
                url=_require(item, "url"),
                enabled=item.get("enabled", True),
                allowed_by_tos=item.get("allowed_by_tos", False),
                selectors=item.get("selectors", {}),
                success_indicators=item.get("success_indicators", []),
            )
        )

    return AppConfig(profile=profile, runtime=runtime, sites=sites)
