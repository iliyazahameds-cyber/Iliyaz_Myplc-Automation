"""Page object for adding an Additional Company and its first model row."""

from __future__ import annotations

import logging

from playwright.sync_api import Page, expect

from mtplc.components.models import DraftModelRows, ModelSectionForm, ModelsActionBar
from mtplc.config.settings import settings
from mtplc.pages.base_page import BasePage


LOGGER = logging.getLogger(__name__)


class AdditionalCompanyPage(BasePage):
    """Create an Additional Company and save its associated model row."""

    ADDITIONAL_COMPANIES_TAB = "a[ng-click=\"aadc.selectTab('additional-companies')\"]"
    ADD_ADDITIONAL_COMPANY = "a[ng-click='aadc.addNewAddco()']"
    COMPANY_NAME = "input[placeholder='Enter Additional Company Name']"
    # A new Additional Company row is both a draft and not yet saved.
    DRAFT_ROW = "tbody tr.draft-product-row.unsaved-new-row"
    COMPANY_TABS = 'a[ng-click*="getselectedAddCoTab"]'

    def __init__(self, page: Page) -> None:
        super().__init__(page)
        self.section_form = ModelSectionForm(page)
        self.draft_rows = DraftModelRows(page)
        self.action_bar = ModelsActionBar(page)

    @property
    def company_form_save(self):
        return self.page.get_by_role("button", name="Save", exact=True).last

    def open_additional_company_form(self) -> None:
        """Open Additional Companies and click Add Additional Company."""
        tab = self.page.locator(self.ADDITIONAL_COMPANIES_TAB)
        expect(tab).to_be_visible(timeout=30000)
        expect(tab).to_be_enabled(timeout=15000)
        tab.click(timeout=15000)

        add_button = self.page.locator(self.ADD_ADDITIONAL_COMPANY)
        expect(add_button).to_be_visible(timeout=30000)
        expect(add_button).to_be_enabled(timeout=15000)
        add_button.click(timeout=15000)

        expect(
            self.page.locator(self.COMPANY_NAME)
        ).to_be_visible(timeout=30000)

        LOGGER.info("Add Additional Company form opened")

    def save_additional_company_details(
        self,
        company_name: str,
        brand_name: str,
        section_header: str,
        section_footer: str,
    ) -> None:
        """Save company details and wait for its draft model section."""
        company_input = self.page.locator(self.COMPANY_NAME)
        expect(company_input).to_be_visible(timeout=15000)
        company_input.fill(company_name)
        expect(company_input).to_have_value(company_name)

        self.section_form.fill(brand_name, section_header, section_footer)

        self.company_form_save.click()

        expect(company_input).to_be_hidden(timeout=30000)
        expect(self.page.locator(self.DRAFT_ROW)).to_be_visible(
            timeout=60000
        )

        LOGGER.info(
            "Additional Company form saved; draft model row is visible"
        )

    def fill_and_save_additional_company_model(
        self,
        main_model_number: str,
        additional_company_model_number: str,
        additional_company_description: str,
    ) -> None:
        """Fill, verify, and save the draft model row."""
        draft_row = self.page.locator(self.DRAFT_ROW)
        expect(draft_row).to_be_visible(timeout=settings.long_timeout_ms)

        # Column 2 is the main-model "Reference" input; columns 3 and 4 are
        # the Additional Company model number and description.
        main_model = draft_row.locator("td").nth(1).get_by_placeholder("Reference")
        expect(main_model).to_be_editable()
        main_model.fill(main_model_number)
        expect(main_model).to_have_value(main_model_number)

        self.draft_rows.fill_cell(3, additional_company_model_number, row=draft_row)
        self.draft_rows.fill_cell(4, additional_company_description, row=draft_row)

        LOGGER.info(
            "Verified draft row values: main=%s, additional=%s, "
            "description=%s",
            main_model_number,
            additional_company_model_number,
            additional_company_description,
        )

        self.action_bar.save_and_confirm()

        LOGGER.info("Additional Company model row saved")

    def validate_company_tab(self, company_name: str) -> None:
        """Open and verify the saved company tab."""
        tab = self.page.locator(self.ADDITIONAL_COMPANIES_TAB)
        expect(tab).to_be_visible(timeout=30000)
        tab.click(timeout=15000)

        company_tab = (
            self.page.locator(self.COMPANY_TABS)
            .filter(has_text=company_name)
        )
        expect(company_tab).to_have_count(1, timeout=60000)
        expect(company_tab).to_be_visible(timeout=30000)
        company_tab.click(timeout=15000)

        empty_state = self.page.get_by_text(
            "No additional companies for review.",
            exact=True,
        )
        expect(empty_state).to_be_hidden(timeout=30000)

        LOGGER.info("Additional Company tab opened: %s", company_name)

    def add_additional_company_with_model(
        self,
        company_name: str,
        brand_name: str,
        section_header: str,
        section_footer: str,
        main_model_number: str,
        additional_company_model_number: str,
        additional_company_description: str,
    ) -> None:
        """Create the company, save its model row, and verify the company."""
        self.open_additional_company_form()
        self.save_additional_company_details(
            company_name=company_name,
            brand_name=brand_name,
            section_header=section_header,
            section_footer=section_footer,
        )
        self.fill_and_save_additional_company_model(
            main_model_number=main_model_number,
            additional_company_model_number=(
                additional_company_model_number
            ),
            additional_company_description=(
                additional_company_description
            ),
        )
        self.validate_company_tab(company_name)