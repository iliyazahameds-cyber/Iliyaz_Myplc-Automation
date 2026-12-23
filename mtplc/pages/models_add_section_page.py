"""Page object for adding a model section and its first model."""

from __future__ import annotations

import logging

from playwright.sync_api import Locator, Page, expect

from mtplc.components.models import (
    DraftModelRows,
    ModelSectionForm,
    ModelsActionBar,
)
from mtplc.components.navigation import exact_text
from mtplc.config.settings import settings
from mtplc.pages.applications_page import ApplicationsPage
from mtplc.pages.base_page import BasePage


LOGGER = logging.getLogger(__name__)


class ModelsAddSectionPage(BasePage):
    """Add a section, then save its first model row."""

    def __init__(self, page: Page) -> None:
        super().__init__(page)
        self.applications_page = ApplicationsPage(page)
        self.section_form = ModelSectionForm(page)
        self.draft_rows = DraftModelRows(page)
        self.action_bar = ModelsActionBar(page)

    @property
    def add_section_button(self) -> Locator:
        return self.page.locator(
            "xpath=//button[normalize-space()='Add Section']"
        )

    @property
    def add_section_or_suffix_menu(self) -> Locator:
        return self.page.locator(
            "button[title='Add Section or Suffix']"
        )

    @property
    def add_section_after_option(self) -> Locator:
        return self.page.locator("a").filter(
            has_text=exact_text("Add Section After")
        )

    def open_add_section(self) -> None:
        """Open Models → All Models → Add Section."""
        self.applications_page.click_models()
        self.applications_page.click_all_models()

        expect(self.add_section_button).to_be_visible(
            timeout=settings.long_timeout_ms
        )
        expect(self.add_section_button).to_be_enabled(
            timeout=settings.long_timeout_ms
        )
        self.add_section_button.click(
            timeout=settings.long_timeout_ms
        )

        expect(self.section_form.brand_name).to_be_visible(
            timeout=settings.long_timeout_ms
        )
        LOGGER.info("Add Section form opened")

    def fill_and_save_section(
        self,
        brand_name: str,
        section_header: str,
        section_footer: str,
    ) -> None:
        """Fill Brand Name, Header and Footer, save, and wait for the draft row."""
        self.section_form.fill(
            brand_name,
            section_header,
            section_footer,
        )
        self.section_form.save()

        expect(self.draft_rows.last).to_be_visible(
            timeout=settings.long_timeout_ms
        )
        LOGGER.info(
            "Section %s saved; draft model row is visible",
            brand_name,
        )

    def fill_and_save_model(
        self,
        model_number: str,
        description: str,
    ) -> None:
        self.draft_rows.fill_row(
            model_number=model_number,
            description=description,
        )
        self.action_bar.save_and_confirm()
        LOGGER.info("Model row saved: %s", model_number)

    def add_section_with_first_model(
        self,
        brand_name: str,
        section_header: str,
        section_footer: str,
        model_number: str,
        description: str,
    ) -> None:
        self.open_add_section()
        self.fill_and_save_section(
            brand_name,
            section_header,
            section_footer,
        )
        self.fill_and_save_model(model_number, description)

    def click_add_section_after(self) -> None:
        """Open the section menu and choose Add Section After."""
        menu_button = self.add_section_or_suffix_menu.last
        expect(menu_button).to_be_visible(
            timeout=settings.long_timeout_ms
        )
        menu_button.click(timeout=settings.long_timeout_ms)

        option = self.add_section_after_option.last
        expect(option).to_be_visible(timeout=settings.long_timeout_ms)
        option.click(timeout=settings.long_timeout_ms)

        expect(self.section_form.brand_name).to_be_visible(
            timeout=settings.long_timeout_ms
        )
        LOGGER.info("Add Section After form opened")

    def add_section_after_with_model(
        self,
        brand_name: str,
        section_header: str,
        section_footer: str,
        model_number: str,
        description: str,
    ) -> None:
        self.click_add_section_after()
        self.fill_and_save_section(
            brand_name,
            section_header,
            section_footer,
        )
        self.fill_and_save_model(model_number, description)