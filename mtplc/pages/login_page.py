"""Login page object for MTPLC."""
from __future__ import annotations

import logging
import re

from playwright.sync_api import Page, expect

from mtplc.config.settings import settings
from mtplc.pages.base_page import BasePage

LOGGER = logging.getLogger(__name__)

HOME_URL = re.compile(r".*/admin/home.*", re.IGNORECASE)


class LoginPage(BasePage):
    """Encapsulates MTPLC login interactions and validations."""

    # Stable element IDs are kept as CSS selectors (kept as constants because
    # other modules and tests reference them).
    USERNAME = "#userUserName"
    PASSWORD = "#userLogInPassword"
    LOGIN_BUTTON = "button[type='submit']"

    def __init__(self, page: Page) -> None:
        super().__init__(page)
        self.username = page.locator(self.USERNAME)
        self.password = page.locator(self.PASSWORD)
        self.login_button = page.locator(self.LOGIN_BUTTON)
        # Shown only to authenticated users; proves the SPA finished booting.
        self.authenticated_navigation = page.locator("span[data-i18n='nav.clients']")

    def open(self) -> "LoginPage":
        self.goto()
        self.validate_login_page()
        return self

    def validate_login_page(self) -> None:
        """The login form is rendered and ready for input."""
        expect(self.username).to_be_visible(timeout=settings.navigation_timeout_ms)
        expect(self.password).to_be_visible()
        expect(self.login_button).to_be_enabled()
        LOGGER.info("Login page is ready")

    def enter_username(self, username: str | None = None) -> None:
        self.username.fill(username or settings.username)

    def enter_password(self, password: str | None = None) -> None:
        self.password.fill(password or settings.password)

    def click_login(self) -> None:
        self.login_button.click()

    def login(self, username: str | None = None, password: str | None = None) -> None:
        """Submit the login form (does not wait for the home page)."""
        LOGGER.info("Logging in as %s", username or settings.username)
        self.enter_username(username)
        self.enter_password(password)
        self.click_login()

    def login_as(self, role: str) -> None:
        """Log in with the credentials configured for ``role`` and wait for home."""
        username, password = settings.credentials_for(role)
        self.login(username, password)
        self.wait_for_login_navigation()
        LOGGER.info("Logged in as role '%s'", role)

    def wait_for_login_navigation(self) -> None:
        """Wait until the authenticated home route and app navigation are ready."""
        expect(self.page).to_have_url(HOME_URL, timeout=settings.navigation_timeout_ms)
        expect(self.authenticated_navigation).to_be_visible(
            timeout=settings.navigation_timeout_ms
        )

    def validate_successful_login(self) -> None:
        expect(self.page).to_have_url(HOME_URL)
        LOGGER.info("Successful login validated")
