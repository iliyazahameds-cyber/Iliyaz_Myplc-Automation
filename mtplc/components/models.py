"""Reusable pieces of the application Models tab.

The same section form, draft-row grid and Save/Yes action bar appear in the
main Models tab, in Additional Companies and in suffix workflows. Previously
each page object carried its own copy of these locators and helpers; they now
live here once.
"""
from __future__ import annotations

import logging
import re

from playwright.sync_api import Locator, Page, expect

from mtplc.components.dialogs import yes_button
from mtplc.config.settings import settings

LOGGER = logging.getLogger(__name__)

# Column positions in the models grid (1-based, as shown on screen).
MODEL_NUMBER_COLUMN = 2
DESCRIPTION_COLUMN = 3
IAPMO_WESTAND_COLUMN = 4
CAL_GREEN_COLUMN = 5
LEED_COLUMN = 6

EDITABLE = "div[contenteditable='true'], input, textarea"


class ModelSectionForm:
    """Brand Name + Header/Footer rich-text editors + Save."""

    def __init__(self, page: Page) -> None:
        self.page = page

    @property
    def brand_name(self) -> Locator:
        return self.page.get_by_placeholder("Enter Brand Name", exact=True).last

    @property
    def save_button(self) -> Locator:
        # The section Save button is the button carrying the floppy-disk icon.
        return self.page.locator("button").filter(has=self.page.locator("i.fa-save")).last

    def _editor_body(self, index: int) -> Locator:
        return self.page.frame_locator("iframe:visible").nth(index).locator("body")

    def fill_rich_text(self, index: int, value: str) -> None:
        """Fill the Header (index 0) or Footer (index 1) editor."""
        expect(self.page.locator("iframe:visible")).to_have_count(2)
        body = self._editor_body(index)
        expect(body).to_be_visible()
        body.fill(value)

    def fill(self, brand_name: str, header: str | None = None, footer: str | None = None) -> None:
        expect(self.brand_name).to_be_editable()
        self.brand_name.fill(brand_name)
        expect(self.brand_name).to_have_value(brand_name)
        if header is not None:
            self.fill_rich_text(0, header)
        if footer is not None:
            self.fill_rich_text(1, footer)

    def save(self) -> None:
        brand = self.brand_name
        self.save_button.click()
        expect(brand).to_be_hidden(timeout=settings.long_timeout_ms)


class DraftModelRows:
    """Unsaved (draft) rows in a models grid."""

    def __init__(self, page: Page, scope: Locator | None = None) -> None:
        self.page = page
        self.scope = scope

    @property
    def rows(self) -> Locator:
        root = self.scope if self.scope is not None else self.page
        return root.locator("tbody tr.draft-product-row")

    @property
    def last(self) -> Locator:
        return self.rows.last

    def cell(self, column: int, row: Locator | None = None) -> Locator:
        """Return a grid cell by its 1-based on-screen column number."""
        target_row = row if row is not None else self.last
        return target_row.locator("td").nth(column - 1)

    def editor(self, column: int, row: Locator | None = None) -> Locator:
        return self.cell(column, row).locator(EDITABLE).first

    def fill_cell(self, column: int, value: str, row: Locator | None = None) -> None:
        """Type into a draft cell and blur it so AngularJS commits the value.

        Draft cells are ``contenteditable`` divs whose ``ng-blur`` handler
        copies the text into the model. Without the blur the value is shown
        on screen but not saved.
        """
        editor = self.editor(column, row)
        expect(editor).to_be_editable()
        editor.fill(value)
        is_input = editor.evaluate("el => el.tagName === 'INPUT' || el.tagName === 'TEXTAREA'")
        if is_input:
            expect(editor).to_have_value(value)
        else:
            expect(editor).to_have_text(value)
        editor.press("Tab")

    def fill_row(
        self,
        model_number: str,
        description: str | None = None,
        iapmo_westand: str | None = None,
        cal_green: str | None = None,
        leed: str | None = None,
        row: Locator | None = None,
    ) -> None:
        expect(row if row is not None else self.last).to_be_visible()
        values = (
            (MODEL_NUMBER_COLUMN, model_number),
            (DESCRIPTION_COLUMN, description),
            (IAPMO_WESTAND_COLUMN, iapmo_westand),
            (CAL_GREEN_COLUMN, cal_green),
            (LEED_COLUMN, leed),
        )
        for column, value in values:
            if value is not None:
                self.fill_cell(column, value, row)


class ModelsActionBar:
    """Bottom action bar: Save → "Yes" confirmation → success toast."""

    SUCCESS_TEXT = "Models data updated successfully"

    def __init__(self, page: Page) -> None:
        self.page = page

    @property
    def save_button(self) -> Locator:
        # Only one visible green Save button exists at a time; hidden copies
        # (ng-hide) are excluded by :visible.
        return self.page.locator("button.btn.btn-success.btn-sm:visible").first

    @property
    def success_message(self) -> Locator:
        return self.page.get_by_text(self.SUCCESS_TEXT).first

    def save(self) -> None:
        expect(self.save_button).to_be_enabled()
        self.save_button.click()

    def confirm(self) -> None:
        yes = yes_button(self.page)
        expect(yes).to_be_visible()
        yes.click()

    def expect_success(self) -> None:
        expect(self.success_message).to_be_visible(timeout=settings.long_timeout_ms)

    def save_and_confirm(self) -> None:
        """Save, accept the confirmation and wait for the success toast."""
        self.save()
        self.confirm()
        self.expect_success()
        LOGGER.info("Models data saved")


def model_link(page: Page | Locator, model_number: str) -> Locator:
    """The link that shows a saved model number in a models grid."""
    return page.locator("a").filter(has_text=re.compile(rf"^\s*{re.escape(model_number)}\s*$"))
