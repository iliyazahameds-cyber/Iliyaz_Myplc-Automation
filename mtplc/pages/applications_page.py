"""Applications listing and the application Models tab.

Handles:
    Applications → Incomplete / All Applications → open application
    Models → All Models → select model → Add Row → After → draft row → Save

The previous implementation wrapped every click in 3–8 attempt retry loops
with ``force=True`` and fixed sleeps. Those loops hid timing problems, made
failures slow and could save a row twice. Every action below is a single
Playwright action followed by a web-first assertion of its outcome.
"""
from __future__ import annotations

import logging
import re

from playwright.sync_api import Locator, Page, expect

from mtplc.components.models import (
    CAL_GREEN_COLUMN,
    DESCRIPTION_COLUMN,
    IAPMO_WESTAND_COLUMN,
    LEED_COLUMN,
    MODEL_NUMBER_COLUMN,
    DraftModelRows,
    ModelsActionBar,
    model_link,
)
from mtplc.components.navigation import SideNavigation, exact_text
from mtplc.config.settings import settings
from mtplc.pages.base_page import APPLICATION_DETAILS_URL, BasePage

LOGGER = logging.getLogger(__name__)


class ApplicationsPage(BasePage):
    """Page Object for MTPLC Applications / Models functionality."""

    INCOMPLETE_PATH = "Admin/applications/incomplete#/incomplete"
    ALL_APPLICATIONS_PATH = "Admin/applications#/all-applications"

    def __init__(self, page: Page) -> None:
        super().__init__(page)
        self.navigation = SideNavigation(page)
        self.draft_rows = DraftModelRows(page)
        self.action_bar = ModelsActionBar(page)

    # ------------------------------------------------------------------ #
    # Locators                                                           #
    # ------------------------------------------------------------------ #
    @property
    def show_entries(self) -> Locator:
        return self.page.get_by_role("combobox", name="Show entries")

    @property
    def models_tab(self) -> Locator:
        return self.page.locator("a[ng-click=\"aadc.selectTab('products')\"]")

    @property
    def all_models_button(self) -> Locator:
        return self.page.locator("button:visible").filter(has_text="All Models").first

    @property
    def add_row_button(self) -> Locator:
        return self.page.locator("button:visible").filter(has_text="Add Row").first

    @property
    def open_dropdown(self) -> Locator:
        return self.page.locator("ul.dropdown-menu:visible")

    def application_link(self, application_number: str) -> Locator:
        return self.page.get_by_role("link", name=application_number, exact=True)

    def model_row(self, model_number: str) -> Locator:
        return self.page.locator("tr").filter(has=model_link(self.page, model_number))

    # ------------------------------------------------------------------ #
    # Applications listing                                               #
    # ------------------------------------------------------------------ #
    def click_applications(self) -> None:
        """Expand the Applications menu in the side navigation."""
        LOGGER.info("Opening Applications menu")
        self.navigation.expand_applications()

    def click_incomplete(self) -> None:
        LOGGER.info("Opening Incomplete applications")
        self.navigation.incomplete_applications.click()
        expect(self.show_entries).to_be_visible()

    def open_incomplete_applications(self) -> None:
        """Open the Incomplete Applications route without using the sidebar."""
        self.page.goto(settings.url(self.INCOMPLETE_PATH), wait_until="commit")
        expect(self.page).to_have_url(re.compile(r".*/Admin/applications/incomplete#/incomplete/?"))
        expect(self.show_entries).to_be_visible(timeout=settings.navigation_timeout_ms)
        LOGGER.info("Incomplete Applications table is ready")

    def open_all_applications(self) -> None:
        """Open the All Applications route without using the sidebar."""
        self.page.goto(settings.url(self.ALL_APPLICATIONS_PATH), wait_until="commit")
        expect(self.page).to_have_url(re.compile(r".*/Admin/applications#/all-applications/?"))
        expect(self.show_entries).to_be_visible(timeout=settings.navigation_timeout_ms)
        LOGGER.info("All Applications table is ready")

    def _show_all_entries(self) -> None:
        expect(self.show_entries).to_be_visible()
        self.show_entries.select_option(label="All")

    def open_application(self, application_number: str) -> None:
        """Open ``application_number`` from the currently displayed listing."""
        LOGGER.info("Opening application %s", application_number)
        self._show_all_entries()
        link = self.application_link(application_number)
        expect(
            link,
            f"Application {application_number} is not in this listing. "
            "Check the test data (it may have been completed or deleted).",
        ).to_be_visible(timeout=settings.long_timeout_ms)
        link.click()
        expect(self.page).to_have_url(APPLICATION_DETAILS_URL)

    def open_application_from_all(self, application_number: str) -> None:
        self.open_all_applications()
        self.open_application(application_number)

    # ------------------------------------------------------------------ #
    # Models tab                                                         #
    # ------------------------------------------------------------------ #
    def click_models(self) -> None:
        LOGGER.info("Opening Models tab")
        self.models_tab.click()
        expect(self.all_models_button).to_be_visible()

    def click_all_models(self) -> None:
        LOGGER.info("Selecting All Models view")
        button = self.all_models_button
        button.click()
        expect(button).to_have_class(re.compile(r"\bmanage-models-view-active\b"))

    def select_model(self, model_number: str) -> None:
        LOGGER.info("Selecting model %s", model_number)
        row = self.model_row(model_number)
        expect(row, f"Model {model_number} is not listed on this application.").to_have_count(1)
        checkbox = row.locator("input[type='checkbox']")
        checkbox.check()
        expect(checkbox).to_be_checked()

    # ------------------------------------------------------------------ #
    # Add Row → After → draft row                                        #
    # ------------------------------------------------------------------ #
    def click_add_row(self) -> None:
        LOGGER.info("Opening Add Row menu")
        self.add_row_button.click()
        expect(self.open_dropdown.first).to_be_visible()

    def click_after(self) -> None:
        """Choose After from the open Add Row menu and wait for the new draft row."""
        rows_before = self.draft_rows.rows.count()
        after = self.open_dropdown.locator("a").filter(has_text=exact_text("After")).first
        after.click()
        expect(self.draft_rows.rows).to_have_count(rows_before + 1)
        expect(self.draft_rows.last).to_be_visible()
        LOGGER.info("Draft row added after the selected model")

    def enter_draft_model_number(self, model_number: str) -> None:
        self.draft_rows.fill_cell(MODEL_NUMBER_COLUMN, model_number)

    def enter_draft_description(self, description: str = "By Automation Test") -> None:
        self.draft_rows.fill_cell(DESCRIPTION_COLUMN, description)

    def enter_draft_iapmo_westand(self, value: str = "Test") -> None:
        self.draft_rows.fill_cell(IAPMO_WESTAND_COLUMN, value)

    def enter_draft_cal_green(self, value: str = "Test") -> None:
        self.draft_rows.fill_cell(CAL_GREEN_COLUMN, value)

    def enter_draft_leed(self, value: str = "Test") -> None:
        self.draft_rows.fill_cell(LEED_COLUMN, value)

    def enter_draft_row_data(
        self,
        model_number: str,
        description: str = "By Automation Test",
        iapmo_westand: str = "Test",
        cal_green: str = "Test",
        leed: str = "Test",
    ) -> None:
        self.draft_rows.fill_row(
            model_number=model_number,
            description=description,
            iapmo_westand=iapmo_westand,
            cal_green=cal_green,
            leed=leed,
        )
        LOGGER.info("Draft row data entered for model %s", model_number)

    # ------------------------------------------------------------------ #
    # Save                                                               #
    # ------------------------------------------------------------------ #
    def click_save(self) -> None:
        self.action_bar.save()

    def confirm_save(self) -> None:
        self.action_bar.confirm()

    def validate_models_update_success(self) -> None:
        self.action_bar.expect_success()
        LOGGER.info("'Models data updated successfully' displayed")

    def add_model_after(
        self,
        model_number: str,
        description: str = "By Automation Test",
        iapmo_westand: str = "Test",
        cal_green: str = "Test",
        leed: str = "Test",
    ) -> None:
        """Add Row → After → fill → Save → Yes → success."""
        self.click_add_row()
        self.click_after()
        self.enter_draft_row_data(model_number, description, iapmo_westand, cal_green, leed)
        self.action_bar.save_and_confirm()
