"""Settings: config.yaml (thresholds, weights, prices) + .env (secrets).

Config is kept as a plain nested dict on purpose: every value in config.yaml must be
readable without code changes. The few values the plumbing depends on are exposed as
typed properties so a missing key fails loudly at startup, not mid-run.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[2]


class ConfigError(RuntimeError):
    pass


@dataclass(frozen=True)
class Settings:
    raw: dict[str, Any]
    root: Path

    def get(self, dotted: str, default: Any = ...) -> Any:
        node: Any = self.raw
        for part in dotted.split("."):
            if not isinstance(node, dict) or part not in node:
                if default is ...:
                    raise ConfigError(f"missing config key: {dotted}")
                return default
            node = node[part]
        return node

    def path(self, dotted: str) -> Path:
        p = Path(self.get(dotted)).expanduser()
        return p if p.is_absolute() else self.root / p

    @property
    def db_file(self) -> Path:
        return self.path("paths.db_file")

    @property
    def raw_dir(self) -> Path:
        return self.path("paths.raw_dir")

    @staticmethod
    def secret(name: str, required: bool = False) -> str | None:
        value = os.environ.get(name) or None
        if required and not value:
            raise ConfigError(f"missing secret {name} in .env")
        return value

    @property
    def user_agent(self) -> str:
        email = self.secret("CONTACT_EMAIL")
        if not email:
            # SPEC §3.1 wants a contact email; until .env has one, identify the tool only.
            return "Blindspot-research/0.1 (personal research; contact email not yet set)"
        return self.get("crawl.user_agent_template").format(contact_email=email)


def load_settings(config_file: Path | None = None, root: Path | None = None) -> Settings:
    root = root or PROJECT_ROOT
    load_dotenv(root / ".env", override=False)
    config_file = config_file or root / "config.yaml"
    with open(config_file) as fh:
        raw = yaml.safe_load(fh) or {}
    return Settings(raw=raw, root=root)


@lru_cache(maxsize=1)
def settings() -> Settings:
    return load_settings()
