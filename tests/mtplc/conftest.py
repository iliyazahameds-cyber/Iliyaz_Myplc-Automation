"""MTPLC suite configuration: browser setup, preconditions and shared fixtures.

Test categories (every module declares one with ``pytestmark``):

``unit``       Pure Python (config parsing, report helpers). No browser.
``component``  Page objects exercised against small mocked HTML pages via
               ``page.route``/``set_content``. Needs a browser, never the
               network or credentials. Safe in every CI run.
``e2e``        Real end-to-end workflows against MyPLC QA. Need network
               access, role credentials and (some) test data. They create and
               change QA data.

How failures are reported (important for triage):

* **ERROR at setup** → a *precondition* is not met (environment down,
  credentials or test data missing). Fix the environment, not the code.
* **FAILED** → the test ran and an assertion or action failed: a product bug
  or a test defect that must be investigated.
"""
from __future__ import annotations

import logging
import urllib.error
import urllib.request
from typing import Generator

import pytest
from playwright.sync_api import Page, expect

from mtplc import reporting
from mtplc.config.settings import settings
from mtplc.flows.auth import AuthFlow
from mtplc.support.workflow import Workflow

LOGGER = logging.getLogger("mtplc")

# Reporting hooks (PDF/HTML workflow report) for this suite.
pytest_runtest_makereport = reporting.pytest_runtest_makereport
pytest_sessionfinish = reporting.pytest_sessionfinish
pytest_terminal_summary = reporting.pytest_terminal_summary


def pytest_configure(config: pytest.Config) -> None:
    reporting.pytest_configure(config)
    # One timeout policy for every web-first assertion in the suite.
    expect.set_options(timeout=settings.expect_timeout_ms)
    metadata = getattr(config, "_metadata", None)
    if metadata is not None:
        metadata["MTPLC Random Seed"] = str(settings.random_seed)
        metadata["MTPLC Environment"] = settings.environment


def pytest_report_header(config: pytest.Config) -> list[str]:
    return [
        f"mtplc: base_url={settings.base_url} env={settings.environment}",
        f"mtplc: random seed={settings.random_seed} "
        f"(replay with MTPLC_RANDOM_SEED={settings.random_seed})",
        "mtplc: timeouts action={a}ms expect={e}ms navigation={n}ms long={l}ms".format(
            a=settings.action_timeout_ms,
            e=settings.expect_timeout_ms,
            n=settings.navigation_timeout_ms,
            l=settings.long_timeout_ms,
        ),
    ]


# --------------------------------------------------------------------------- #
# Browser                                                                     #
# --------------------------------------------------------------------------- #
def _headed(config: pytest.Config) -> bool:
    try:
        return bool(config.getoption("--headed"))
    except ValueError:
        return False


@pytest.fixture(scope="session")
def browser_type_launch_args(browser_type_launch_args, pytestconfig):
    args = list(browser_type_launch_args.get("args", []))
    if _headed(pytestconfig):
        args.append("--start-maximized")
    return {**browser_type_launch_args, "args": args}


@pytest.fixture(scope="session")
def browser_context_args(browser_context_args, pytestconfig):
    """Same layout in every run.

    Headless runs previously used ``no_viewport`` too, which gives an
    800x600 window: the sidebar collapses, dialogs overflow and buttons end
    up off-screen. That was a major source of "passes on my machine, fails
    in CI". Headless now always uses a fixed 1920x1080 viewport; headed runs
    use the maximised window.
    """
    context_args = {**browser_context_args, "accept_downloads": True}
    if _headed(pytestconfig):
        context_args["no_viewport"] = True
    else:
        context_args["viewport"] = {
            "width": settings.viewport_width,
            "height": settings.viewport_height,
        }
    return context_args


@pytest.fixture
def page(page: Page) -> Generator[Page, None, None]:
    """pytest-playwright's ``page`` with suite-wide timeouts and browser logging."""
    page.set_default_timeout(settings.action_timeout_ms)
    page.set_default_navigation_timeout(settings.navigation_timeout_ms)

    page.on("pageerror", lambda error: LOGGER.warning("Browser JS error: %s", error))
    page.on(
        "console",
        lambda message: LOGGER.warning("Browser console error: %s", message.text)
        if message.type == "error"
        else None,
    )
    page.on(
        "requestfailed",
        lambda request: LOGGER.warning("Request failed: %s %s", request.url, request.failure),
    )
    yield page


# --------------------------------------------------------------------------- #
# Preconditions                                                               #
# --------------------------------------------------------------------------- #
_environment_status: dict[str, str | None] = {}


def _environment_problem() -> str | None:
    """Check once per session that BASE_URL answers. Returns an error or None."""
    if "result" not in _environment_status:
        try:
            with urllib.request.urlopen(settings.base_url, timeout=20) as response:
                status = response.status
            _environment_status["result"] = (
                None if status < 500 else f"{settings.base_url} answered HTTP {status}"
            )
        except urllib.error.HTTPError as exc:
            _environment_status["result"] = (
                None if exc.code < 500 else f"{settings.base_url} answered HTTP {exc.code}"
            )
        except Exception as exc:  # DNS, VPN, TLS, timeout ...
            _environment_status["result"] = f"{settings.base_url} is unreachable: {exc}"
    return _environment_status["result"]


@pytest.fixture(autouse=True)
def _preconditions(request: pytest.FixtureRequest) -> None:
    """Fail fast, at setup, when an e2e test cannot possibly pass.

    Raising here reports the test as ERROR (environment/data problem) rather
    than FAILED (product or test defect), and saves the 30+ seconds each test
    would otherwise spend timing out.
    """
    if request.node.get_closest_marker("e2e") is None:
        return

    problem = _environment_problem()
    if problem:
        pytest.fail(f"PRECONDITION: environment not available. {problem}", pytrace=False)

    roles_marker = request.node.get_closest_marker("roles")
    if roles_marker is not None:
        missing = settings.missing_roles(roles_marker.args)
        if missing:
            pytest.fail(
                "PRECONDITION: credentials missing for role(s) "
                f"{', '.join(missing)}. Set them in .env (see .env.example).",
                pytrace=False,
            )


# --------------------------------------------------------------------------- #
# Shared fixtures                                                             #
# --------------------------------------------------------------------------- #
@pytest.fixture
def workflow(request: pytest.FixtureRequest) -> Workflow:
    """Step recorder for the workflow PDF/HTML report."""
    return Workflow(request)


@pytest.fixture
def auth(page: Page) -> AuthFlow:
    """Log in / out as a business role: ``auth.login_as("vanessa")``."""
    return AuthFlow(page)
