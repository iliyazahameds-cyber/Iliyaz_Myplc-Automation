"""Logout page object for MTPLC."""
from __future__ import annotations

import logging
import re

from playwright.sync_api import Page, expect

from mtplc.components.navigation import TopBar
from mtplc.config.settings import settings
from mtplc.pages.base_page import BasePage
from mtplc.pages.login_page import LoginPage

LOGGER = logging.getLogger(__name__)


class LogoutPage(BasePage):
    """Log out and verify the user is back on the login form."""

    def __init__(self, page: Page) -> None:
        super().__init__(page)
        self.top_bar = TopBar(page)
        self._login = LoginPage(page)

    def locate_logout(self):
        return self.top_bar.logout_link

    def click_logout(self) -> None:
        LOGGER.info("Clicking Log out")
        self.top_bar.logout_link.click()

    def wait_for_logout_completion(self) -> None:
        """Logout is complete when the login form is shown again.

        (``networkidle`` was used before; it never settles on pages with
        polling requests and is discouraged by Playwright.)
        """
        self._login.validate_login_page()

    def validate_successful_logout(self) -> None:
        expect(self.page).to_have_url(
            re.compile(rf"{re.escape(settings.base_url)}/?(\?.*)?$", re.IGNORECASE)
        )
        LOGGER.info("Successful logout validated")

    def logout(self) -> None:
        """Click Log out and wait until the login form is back."""
        self.click_logout()
        self.wait_for_logout_completion()
