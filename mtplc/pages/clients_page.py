"""Clients module: open a client and start a New File Application."""
from __future__ import annotations

import logging
import re

from playwright.sync_api import Locator, Page, expect

from mtplc.components.navigation import SideNavigation, exact_text
from mtplc.config.settings import settings
from mtplc.pages.base_page import APPLICATION_DETAILS_URL, BasePage

LOGGER = logging.getLogger(__name__)


class ClientsPage(BasePage):
    """Page Object for MTPLC Clients functionality."""

    # Kept for backwards compatibility; prefer settings.client_id("cupc").
    CLIENT_ID = settings.data("clients", {}).get("cupc", "")

    def __init__(self, page: Page) -> None:
        super().__init__(page)
        self.navigation = SideNavigation(page)

    # ------------------------------------------------------------------ #
    # Locators                                                           #
    # ------------------------------------------------------------------ #
    @property
    def applications_tab(self) -> Locator:
        return self.page.locator("a[ng-click=\"dc.selectTab('applications')\"]")

    @property
    def new_file_application_button(self) -> Locator:
        return self.page.locator("a.btn-edit").filter(has_text="New File Application")

    @property
    def start_application_button(self) -> Locator:
        return self.page.get_by_role("button", name=re.compile(r"Start Application", re.I))

    @property
    def include_canadian(self) -> Locator:
        return self.page.get_by_text("Include Canadian?")

    def client_link(self, client_name: str) -> Locator:
        return self.page.locator("a").filter(has_text=exact_text(client_name))

    def certification_label(self, name: str) -> Locator:
        return self.page.locator("label").filter(has_text=exact_text(name))

    def certification_checkbox(self, name: str) -> Locator:
        return self.certification_label(name).locator("input[type='checkbox']")

    # ------------------------------------------------------------------ #
    # Navigation                                                         #
    # ------------------------------------------------------------------ #
    def click_clients(self) -> None:
        self.navigation.clients.click()
        expect(self.page).to_have_url(re.compile(r".*/admin/clients.*", re.I))

    def open_client(self, client_name: str) -> None:
        link = self.client_link(client_name)
        expect(link).to_have_count(1)
        link.click()
        expect(self.page).to_have_url(re.compile(r".*/admin/clients#/details/\d+/details/.*"))
        LOGGER.info("Client opened: %s", client_name)

    def validate_client_details(self, client_id: str) -> None:
        expect(self.page).to_have_url(
            re.compile(rf".*/admin/clients#/details/{re.escape(client_id)}/details/.*")
        )

    def open_client_applications(self, client_id: str | None = None) -> None:
        """Open a client's Applications route directly (defaults to the cUPC client)."""
        client_id = client_id or settings.client_id("cupc")
        if not client_id.isdigit():
            raise ValueError(f"Client ID must contain only digits, not {client_id!r}.")
        LOGGER.info("Opening Applications for client ID %s", client_id)
        self.goto(f"admin/clients#/details/{client_id}/applications/")
        expect(self.page).to_have_url(
            re.compile(rf".*/admin/clients#/details/{re.escape(client_id)}/applications/?")
        )
        expect(
            self.new_file_application_button,
            f"Client {client_id} did not load its Applications tab. "
            "Check that the client exists in this environment.",
        ).to_be_visible(timeout=settings.navigation_timeout_ms)

    def click_applications_tab(self) -> None:
        self.applications_tab.click()
        expect(self.new_file_application_button).to_be_visible()

    # ------------------------------------------------------------------ #
    # New File Application                                               #
    # ------------------------------------------------------------------ #
    def click_new_file_application(self) -> None:
        LOGGER.info("Clicking New File Application")
        self.new_file_application_button.click()
        # The certification form is rendered once Start Application exists.
        expect(self.start_application_button).to_be_visible()

    def _check_certification(self, label: Locator, checkbox: Locator) -> None:
        expect(checkbox).to_have_count(1)
        if not checkbox.is_checked():
            # The input can sit outside the overlay's viewport; its label is
            # always visible and toggles it.
            label.click()
        expect(checkbox).to_be_checked()

    def select_cupc(self) -> None:
        """Select cUPC (some environments label the same option "UPC").

        Waits for one of the two labels to render *before* deciding which one
        to use. The previous version called ``count()`` immediately, so on a
        slow render it picked the wrong label and failed intermittently.
        """
        cupc, upc = self.certification_label("cUPC"), self.certification_label("UPC")
        chosen = "cUPC" if self.wait_for_first(cupc, upc) == 0 else "UPC"
        if chosen == "UPC":
            LOGGER.info("The form labels cUPC as UPC; selecting the UPC checkbox")
        self._check_certification(
            self.certification_label(chosen), self.certification_checkbox(chosen)
        )
        LOGGER.info("%s selected", chosen)

    def select_include_canadian(self) -> None:
        self.include_canadian.click()

    def click_start_application(self) -> None:
        LOGGER.info("Clicking Start Application")
        self.start_application_button.click()

    def _wait_for_new_application(self) -> str:
        expect(self.page).to_have_url(APPLICATION_DETAILS_URL, timeout=settings.long_timeout_ms)
        match = APPLICATION_DETAILS_URL.match(self.page.url)
        assert match is not None, f"Unexpected URL after Start Application: {self.page.url}"
        return match.group(1)

    def start_new_file_application(self) -> str:
        """Start a cUPC application and return its numeric ID."""
        self.click_new_file_application()
        self.select_cupc()
        self.click_start_application()
        application_id = self._wait_for_new_application()
        LOGGER.info("New cUPC File Application %s started", application_id)
        return application_id
