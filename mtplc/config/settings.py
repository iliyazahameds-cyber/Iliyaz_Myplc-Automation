"""MTPLC runtime settings.

Single source of truth for everything the MTPLC suite needs at runtime:
URLs, role credentials, timeouts, reproducible randomness and test data.

Precedence (highest first):
    1. Environment variables / ``.env``
    2. ``config/environments/<TEST_ENV>.yaml`` (via the master settings)
    3. ``mtplc/config/test_data/<TEST_ENV>.json`` (test data only)
    4. Defaults defined in this module

Nothing in this module talks to the browser, so it is safe to import during
pytest collection without credentials.
"""
from __future__ import annotations

import json
import os
import random
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from config.settings import settings as master_settings


TEST_DATA_DIR = Path(__file__).resolve().parent / "test_data"
PROJECT_ROOT = Path(__file__).resolve().parents[2]

ROLES = ("vanessa", "engineer", "admin")


class ConfigurationError(RuntimeError):
    """Raised when a required MTPLC setting or role credential is missing."""


def _env(name: str, fallback: str = "") -> str:
    return os.getenv(name, fallback).strip()


def _env_int(name: str, fallback: int, *legacy_names: str) -> int:
    for key in (name, *legacy_names):
        raw = _env(key)
        if raw:
            try:
                return int(raw)
            except ValueError as exc:
                raise ConfigurationError(
                    f"{key} must be an integer number of milliseconds, got {raw!r}."
                ) from exc
    return fallback


def _role_password(name: str) -> str:
    return _env(name) or _env("MTPLC_PASSWORD")


def _load_test_data(environment: str) -> dict[str, Any]:
    """Load environment-specific test data, falling back to ``default.json``."""
    data: dict[str, Any] = {}
    for name in ("default", environment):
        path = TEST_DATA_DIR / f"{name}.json"
        if path.is_file():
            data.update(json.loads(path.read_text(encoding="utf-8")))
    return data


def _resolve_seed() -> int:
    raw = _env("MTPLC_RANDOM_SEED")
    if raw:
        try:
            return int(raw)
        except ValueError as exc:
            raise ConfigurationError(
                f"MTPLC_RANDOM_SEED must be an integer, got {raw!r}."
            ) from exc
    # A fresh seed per session, always logged and written to the report so
    # any failing run can be replayed with MTPLC_RANDOM_SEED=<seed>.
    return random.SystemRandom().randint(1, 2**31 - 1)


@dataclass(frozen=True)
class Settings:
    environment: str
    base_url: str

    # Role credentials ---------------------------------------------------
    username: str
    password: str
    engineer_username: str
    engineer_password: str
    vanessa_username: str
    vanessa_password: str
    admin_username: str
    admin_password: str

    # Browser -------------------------------------------------------------
    browser: str
    headless: bool
    viewport_width: int
    viewport_height: int

    # Timeouts (milliseconds) --------------------------------------------
    # action:     click / fill / check  (page.set_default_timeout)
    # expect:     web-first assertions   (expect.set_options)
    # navigation: goto / reload          (page.set_default_navigation_timeout)
    # long:       server-side jobs (upload, list, complete, PDF generation)
    action_timeout_ms: int
    expect_timeout_ms: int
    navigation_timeout_ms: int
    long_timeout_ms: int

    # Test data -----------------------------------------------------------
    random_seed: int
    workbook_dir: Path
    download_dir: Path
    test_data: dict[str, Any] = field(default_factory=dict)

    # Backwards compatibility: some modules still read ``timeout_ms``.
    @property
    def timeout_ms(self) -> int:
        return self.action_timeout_ms

    def url(self, path: str = "") -> str:
        """Build an absolute URL from a path relative to ``base_url``."""
        if not path:
            return self.base_url
        return f"{self.base_url}/{path.lstrip('/')}"

    def application_details_url(self, application_id: str) -> str:
        return self.url(f"admin/applications#/details/{application_id}/details/")

    def credentials_for(self, role: str) -> tuple[str, str]:
        credentials = {
            "engineer": (self.engineer_username, self.engineer_password),
            "vanessa": (self.vanessa_username, self.vanessa_password),
            "admin": (self.admin_username, self.admin_password),
        }
        try:
            username, password = credentials[role]
        except KeyError as exc:
            raise ValueError(
                f"Unknown application role {role!r}. Known roles: {', '.join(ROLES)}."
            ) from exc
        if not username or not password:
            raise ConfigurationError(
                f"Credentials for the '{role}' role are not configured. "
                "Set the corresponding MTPLC variables in .env (see .env.example)."
            )
        return username, password

    def missing_roles(self, roles: tuple[str, ...] | list[str]) -> list[str]:
        """Return the roles from ``roles`` that have no usable credentials."""
        missing = []
        for role in roles:
            try:
                self.credentials_for(role)
            except ConfigurationError:
                missing.append(role)
        return missing

    def client_id(self, kind: str = "cupc") -> str:
        """Return the client used to create applications of ``kind``.

        Override per run with ``MTPLC_CLIENT_ID_<KIND>`` (e.g.
        ``MTPLC_CLIENT_ID_MEXICO=6265``); ``MTPLC_CLIENT_ID`` overrides ``cupc``.
        """
        override = _env(f"MTPLC_CLIENT_ID_{kind.upper()}")
        if not override and kind == "cupc":
            override = _env("MTPLC_CLIENT_ID")
        value = override or str(self.test_data.get("clients", {}).get(kind, ""))
        if not value.isdigit():
            raise ConfigurationError(
                f"No numeric client ID is configured for '{kind}'. Set "
                f"MTPLC_CLIENT_ID_{kind.upper()} or clients.{kind} in "
                f"mtplc/config/test_data/{self.environment}.json."
            )
        return value

    def data(self, key: str, default: Any = None) -> Any:
        """Read a value from the environment's test-data JSON."""
        return self.test_data.get(key, default)


def _build_settings() -> Settings:
    environment = master_settings.environment
    test_data = _load_test_data(environment)

    workbook_dir_raw = _env("MTPLC_WORKBOOK_DIR")
    download_dir_raw = _env("MTPLC_DOWNLOAD_DIR")

    return Settings(
        environment=environment,
        base_url=str(master_settings.base_url).rstrip("/"),
        username=_env("MTPLC_USERNAME"),
        password=_env("MTPLC_PASSWORD"),
        engineer_username=_env("R_AND_T_ENGINEER_USERNAME") or _env("MTPLC_USERNAME"),
        engineer_password=_role_password("R_AND_T_ENGINEER_PASSWORD"),
        vanessa_username=_env("VANESSA_USERNAME"),
        vanessa_password=_role_password("VANESSA_PASSWORD"),
        admin_username=_env("R_AND_T_ADMIN_USERNAME"),
        admin_password=_role_password("R_AND_T_ADMIN_PASSWORD"),
        browser=master_settings.browser,
        headless=master_settings.headless,
        viewport_width=master_settings.viewport_width,
        viewport_height=master_settings.viewport_height,
        action_timeout_ms=_env_int("MTPLC_ACTION_TIMEOUT_MS", 15_000, "PLAYWRIGHT_TIMEOUT_MS"),
        expect_timeout_ms=_env_int("MTPLC_EXPECT_TIMEOUT_MS", 30_000),
        navigation_timeout_ms=_env_int("MTPLC_NAVIGATION_TIMEOUT_MS", 60_000),
        long_timeout_ms=_env_int("MTPLC_LONG_TIMEOUT_MS", 120_000),
        random_seed=_resolve_seed(),
        workbook_dir=(
            Path(workbook_dir_raw).expanduser()
            if workbook_dir_raw
            else Path.home() / "Downloads"
        ),
        download_dir=(
            Path(download_dir_raw).expanduser()
            if download_dir_raw
            else PROJECT_ROOT / "reports" / "downloads"
        ),
        test_data=test_data,
    )


settings = _build_settings()
