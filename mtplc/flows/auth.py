"""Login / logout as a business role."""
from __future__ import annotations

import logging

from playwright.sync_api import Page

from mtplc.pages.launch_page import LaunchPage
from mtplc.pages.login_page import LoginPage
from mtplc.pages.logout_page import LogoutPage

LOGGER = logging.getLogger(__name__)


class AuthFlow:
    """``auth.login_as("vanessa")`` … ``auth.logout()``.

    Roles: ``vanessa`` (certification staff), ``engineer`` (R&T engineer),
    ``admin`` (R&T Plumbing Certification Admin). Credentials come from
    ``.env``; see ``.env.example``.
    """

    def __init__(self, page: Page) -> None:
        self.page = page
        self.launch_page = LaunchPage(page)
        self.login_page = LoginPage(page)
        self.logout_page = LogoutPage(page)
        self.current_role: str | None = None

    def login_as(self, role: str) -> None:
        self.launch_page.open()
        self.login_page.login_as(role)
        self.current_role = role

    def logout(self) -> None:
        self.logout_page.logout()
        LOGGER.info("Logged out (%s)", self.current_role)
        self.current_role = None

    def switch_to(self, role: str) -> None:
        if self.current_role is not None:
            self.logout()
        self.login_as(role)


# Function helpers kept for the existing multi-role tests.
def login_as_role(launch_page: LaunchPage, login_page: LoginPage, role: str) -> None:
    launch_page.open()
    login_page.login_as(role)


def logout(logout_page: LogoutPage) -> None:
    logout_page.logout()
    logout_page.validate_successful_logout()
