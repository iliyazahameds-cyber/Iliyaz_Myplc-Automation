"""Application chrome that is present on every authenticated page."""
from __future__ import annotations

import logging
import re

from playwright.sync_api import Locator, Page, expect

LOGGER = logging.getLogger(__name__)


def exact_text(text: str) -> re.Pattern[str]:
    """Regex matching an element whose whole (trimmed) text is ``text``."""
    return re.compile(rf"^\s*{re.escape(text)}\s*$")


class SideNavigation:
    """Left-hand navigation menu."""

    def __init__(self, page: Page) -> None:
        self.page = page

    @property
    def applications(self) -> Locator:
        return self.page.locator("a[href='#/'] span.nav-label").filter(
            has_text=exact_text("Applications")
        )

    @property
    def incomplete_applications(self) -> Locator:
        return self.page.locator("a[href='/Admin/applications/incomplete#/incomplete']")

    @property
    def all_applications(self) -> Locator:
        return self.page.locator("a[href='/Admin/applications#/all-applications']")

    @property
    def clients(self) -> Locator:
        # data-i18n is a translation key: stable across UI copy changes.
        return self.page.locator("span[data-i18n='nav.clients']")

    def expand_applications(self) -> None:
        if not self.incomplete_applications.is_visible():
            self.applications.click()
        expect(self.incomplete_applications).to_be_visible()


class TopBar:
    """Header controls (currently only Log out)."""

    def __init__(self, page: Page) -> None:
        self.page = page

    @property
    def logout_link(self) -> Locator:
        return self.page.locator("a").filter(has_text=exact_text("Log out"))
