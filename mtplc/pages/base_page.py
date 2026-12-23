"""Shared Page Object functionality.

Rules every page object in this package follows (see README → "Page object
conventions"):

* Locators are built with Playwright's user-facing APIs first
  (``get_by_role`` → ``get_by_label``/``get_by_placeholder`` →
  ``get_by_text`` → stable CSS attribute). XPath is not used.
* No fixed sleeps (``wait_for_timeout`` / ``time.sleep``). Wait for a
  condition with ``expect(...)`` instead.
* No retry loops around clicks and no ``force=True``. Playwright already
  waits for elements to be visible, stable, enabled and unobscured; forcing a
  click hides the real problem and can submit a form twice.
* Never branch on ``count()`` / ``is_visible()`` immediately after an action:
  the DOM may not have rendered yet. Use :meth:`BasePage.wait_for_first` to
  wait until one of the expected outcomes is on screen, then branch.
* Page objects do not assert business outcomes that belong in the test, but
  they *do* verify that their own action finished (e.g. a dialog closed).
"""
from __future__ import annotations

import logging
import re
import time
from pathlib import Path

from playwright.sync_api import Locator, Page, expect

from mtplc.config.settings import PROJECT_ROOT, settings

LOGGER = logging.getLogger(__name__)
SCREENSHOTS_DIR = PROJECT_ROOT / "reports" / "screenshots"

APPLICATION_DETAILS_URL = re.compile(r".*/admin/applications#/details/(\d+)/details/?")


class BasePage:
    """Base class for all page objects."""

    LOADING_OVERLAY = "div.loading-screen:visible"

    def __init__(self, page: Page) -> None:
        self.page = page
        self.settings = settings

    # ------------------------------------------------------------------ #
    # Navigation                                                         #
    # ------------------------------------------------------------------ #
    def goto(self, path: str = "") -> None:
        """Open ``path`` relative to the configured base URL."""
        url = settings.url(path)
        LOGGER.info("Navigating to %s", url)
        self.page.goto(url, wait_until="domcontentloaded")

    def current_application_id(self) -> str:
        """Return the numeric application ID from the current Details URL."""
        expect(self.page).to_have_url(APPLICATION_DETAILS_URL)
        match = APPLICATION_DETAILS_URL.match(self.page.url)
        assert match is not None, f"Not on an application Details page: {self.page.url}"
        return match.group(1)

    # ------------------------------------------------------------------ #
    # Synchronisation helpers                                            #
    # ------------------------------------------------------------------ #
    def wait_for_loading_to_finish(self, timeout: int | None = None) -> None:
        """Wait until the application's full-page loading overlay is gone."""
        expect(self.page.locator(self.LOADING_OVERLAY)).to_have_count(
            0, timeout=timeout or settings.long_timeout_ms
        )

    def wait_for_angular(self, timeout: int | None = None) -> None:
        """Wait until AngularJS has no pending ``$http`` requests.

        MyPLC is an AngularJS 1.x application. Asking Angular itself whether
        it is idle is far more reliable than sleeping or waiting for
        ``networkidle`` (which never settles while the app polls). Pages that
        are not Angular (or not bootstrapped yet) count as idle.
        """
        self.page.wait_for_function(
            """() => {
                try {
                    if (!window.angular) return true;
                    const root = document.querySelector('[ng-app],[data-ng-app]') || document.body;
                    const injector = window.angular.element(root).injector();
                    if (!injector) return true;
                    return injector.get('$http').pendingRequests.length === 0;
                } catch (e) {
                    return true;
                }
            }""",
            timeout=timeout or settings.long_timeout_ms,
        )

    def wait_for_first(self, *locators: Locator, timeout: int | None = None) -> int:
        """Wait until any of ``locators`` is visible and return its index.

        This replaces the race-prone pattern::

            if dialog.is_visible():   # evaluated before the dialog rendered
                ...

        with a deterministic wait for *one of the expected outcomes*.
        """
        if not locators:
            raise ValueError("wait_for_first() needs at least one locator")
        timeout_ms = timeout or settings.expect_timeout_ms
        deadline = time.monotonic() + timeout_ms / 1000
        while True:
            for index, locator in enumerate(locators):
                if any(element.is_visible() for element in locator.all()):
                    return index
            if time.monotonic() >= deadline:
                raise AssertionError(
                    f"None of the expected elements became visible within {timeout_ms} ms: "
                    + ", ".join(str(locator) for locator in locators)
                )
            # Short polling interval (not a fixed wait): returns as soon as
            # one of the outcomes is visible.
            self.page.wait_for_timeout(100)

    # ------------------------------------------------------------------ #
    # Evidence                                                           #
    # ------------------------------------------------------------------ #
    def take_screenshot(self, filename: str) -> Path:
        """Save a full-page screenshot under ``reports/screenshots``."""
        SCREENSHOTS_DIR.mkdir(parents=True, exist_ok=True)
        path = SCREENSHOTS_DIR / filename
        self.page.screenshot(path=str(path), full_page=True)
        LOGGER.info("Screenshot saved: %s", path)
        return path
