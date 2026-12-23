"""Open the MTPLC application at its login page."""
from __future__ import annotations

import logging

from playwright.sync_api import Page

from mtplc.config.settings import settings
from mtplc.pages.base_page import BasePage
from mtplc.pages.login_page import LoginPage

LOGGER = logging.getLogger(__name__)


class LaunchPage(BasePage):
    """Navigate to the base URL and wait for the login form.

    Browser console errors, page errors and failed requests are logged once
    per page by the ``page`` fixture in ``tests/mtplc/conftest.py``; failure
    screenshots, traces and videos are captured by pytest-playwright. This page
    object therefore only navigates and waits.
    """

    def __init__(self, page: Page) -> None:
        super().__init__(page)
        self._login = LoginPage(page)

    def open(self) -> None:
        LOGGER.info("Launching application: %s", settings.base_url)
        response = self.page.goto(settings.base_url, wait_until="domcontentloaded")
        if response is not None and response.status >= 400:
            raise AssertionError(
                f"{settings.base_url} answered HTTP {response.status}. "
                "The environment is down or the URL is wrong (check BASE_URL)."
            )
        self._login.validate_login_page()

    def validate_login_page(self) -> None:
        self._login.validate_login_page()
