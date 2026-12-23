"""Bootstrap/AngularJS confirmation dialogs used across MTPLC."""
from __future__ import annotations

import logging
import re

from playwright.sync_api import Locator, Page, expect

from mtplc.config.settings import settings

LOGGER = logging.getLogger(__name__)


class ConfirmationDialog:
    """A modal with a Yes / Confirm button.

    ``accept()`` waits for the modal, clicks the button (no ``force``) and then
    waits for the modal to close, so the caller never races the fade-out
    animation or clicks the next control while the backdrop still covers it.
    """

    ACCEPT_NAME = re.compile(r"^\s*(Yes|Confirm)\s*$", re.IGNORECASE)

    def __init__(self, page: Page, text: str | re.Pattern[str] | None = None) -> None:
        self.page = page
        dialog = page.get_by_role("dialog")
        self.dialog = dialog.filter(has_text=text) if text else dialog

    @property
    def accept_button(self) -> Locator:
        return self.dialog.get_by_role("button", name=self.ACCEPT_NAME).last

    def accept(self, timeout: int | None = None) -> None:
        button = self.accept_button
        expect(button).to_be_visible(timeout=timeout or settings.expect_timeout_ms)
        expect(button).to_be_enabled()
        button.click()
        expect(button).to_be_hidden(timeout=settings.long_timeout_ms)
        LOGGER.info("Accepted confirmation dialog")


def yes_button(page: Page) -> Locator:
    """The visible "Yes" button of whichever confirmation is open."""
    return page.get_by_role("button", name="Yes", exact=True).last
