"""Page object for viewing a file and its persisted model rows."""

from __future__ import annotations

import logging
import re

from playwright.sync_api import Page, expect

from mtplc.pages.base_page import BasePage


LOGGER = logging.getLogger(__name__)


class FileDetailsPage(BasePage):
    """Open an application's file and verify its model listing."""

    APPLICATION_FILE_LINK = "a[ng-href^='/admin/projects#/details/']"
    MODELS_TAB = "a[ng-click=\"dc.selectTab('products')\"]"
    MODELS_PANEL = 'div.tab-pane[ng-show*="dc.userCanReadProducts"]:visible'
    ADDITIONAL_COMPANIES_TAB = "a[ng-click=\"dc.selectTab('additional-companies')\"]"

    def __init__(self, page: Page) -> None:
        super().__init__(page)

    def open_from_application(self) -> str:
        """Open the associated File from an application's details page."""
        file_link = self.page.locator(self.APPLICATION_FILE_LINK)
        expect(file_link).to_have_count(1, timeout=30000)
        expect(file_link).to_be_visible(timeout=30000)

        file_number = file_link.inner_text().strip()
        if not file_number:
            raise AssertionError(
                "The application's associated File link has no file number."
            )

        file_link.click(timeout=15000)
        expect(self.page).to_have_url(
            re.compile(r".*/admin/projects#/details/\d+/applications/?"),
            timeout=30000,
        )
        LOGGER.info("Opened associated File %s", file_number)
        return file_number

    def click_models_tab(self) -> None:
        """Open the Models tab on the admin File details page."""
        models_tab = self.page.locator(self.MODELS_TAB)
        expect(models_tab).to_be_visible(timeout=30000)
        models_tab.click(timeout=15000)
        expect(self.page).to_have_url(
            re.compile(r".*/admin/projects#/details/\d+/products/?"),
            timeout=30000,
        )
        LOGGER.info("Opened Models tab on the admin File page")

    def validate_model_numbers_visible(
        self,
        model_numbers: tuple[str, ...],
    ) -> None:
        """Verify each expected model number in the File's Models tab."""
        models = self.page.locator(self.MODELS_PANEL)
        expect(models).to_be_visible()
        for model_number in model_numbers:
            model = models.get_by_text(model_number, exact=True).and_(self.page.locator(":visible"))
            expect(model.first, f"File Details Models: {model_number}").to_be_visible(timeout=60000)
            LOGGER.info(
                "Model number %s is visible on the File",
                model_number,
            )

    def click_additional_companies_tab(self) -> None:
        """Open Additional Companies on the admin File details page."""
        additional_companies_tab = self.page.locator(
            self.ADDITIONAL_COMPANIES_TAB
        )
        expect(additional_companies_tab).to_be_visible(timeout=30000)
        additional_companies_tab.click(timeout=15000)
        LOGGER.info("Opened Additional Companies tab on the admin File page")

    def validate_additional_company_model_visible(
        self,
        model_number: str,
    ) -> None:
        """Scroll to and verify the Additional Company model on the File."""
        model = self.page.get_by_text(model_number, exact=True).first
        expect(model).to_be_visible(timeout=60000)
        model.scroll_into_view_if_needed(timeout=15000)
        expect(model).to_be_visible(timeout=15000)
        LOGGER.info(
            "Additional Company model number %s is visible on the File",
            model_number,
        )
