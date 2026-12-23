"""Mexico-specific client application page object."""
from __future__ import annotations

import logging

from playwright.sync_api import Locator, expect

from mtplc.components.navigation import exact_text
from mtplc.pages.clients_page import ClientsPage

LOGGER = logging.getLogger(__name__)


class MXClientsPage(ClientsPage):
    """Start a new application with International → Mexico selected."""

    @property
    def international_heading(self) -> Locator:
        return self.page.locator("h3").filter(has_text=exact_text("International"))

    @property
    def mexico_checkbox(self) -> Locator:
        return self.certification_checkbox("Mexico")

    def select_mexico(self) -> None:
        """Expand International if it is collapsed, then select Mexico."""
        # Wait until the form shows either the Mexico option or its section
        # heading, then decide whether the section needs expanding.
        if self.wait_for_first(self.mexico_checkbox, self.international_heading) == 1:
            self.international_heading.click()
        self.mexico_checkbox.check()
        expect(self.mexico_checkbox).to_be_checked()
        LOGGER.info("Mexico certification selected")

    def start_new_mx_file_application(self) -> str:
        """Start a Mexico application and return its numeric ID."""
        self.click_new_file_application()
        self.select_mexico()
        self.click_start_application()
        application_id = self._wait_for_new_application()
        LOGGER.info("New Mexico File Application %s started", application_id)
        return application_id
