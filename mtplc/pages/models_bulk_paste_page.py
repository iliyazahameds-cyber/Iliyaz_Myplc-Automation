"""Page object for pasting multiple model rows into a draft section."""

from __future__ import annotations

import logging
from urllib.parse import urlsplit

from playwright.sync_api import expect

from mtplc.pages.base_page import BasePage


LOGGER = logging.getLogger(__name__)


class ModelsBulkPastePage(BasePage):
    """Paste and verify multiple model number and description rows."""

    DRAFT_ROWS = "tbody tr.draft-product-row"


    def paste_model_rows(
        self,
        rows: list[tuple[str, str]],
    ) -> None:
        """Paste tab-separated model rows into the first draft model cell."""
        if not rows:
            raise ValueError("Provide at least one model row to paste.")

        for model_number, description in rows:
            if not model_number.strip():
                raise ValueError("Model numbers cannot be empty.")
            if not description.strip():
                raise ValueError(
                    f"Description cannot be empty for {model_number!r}."
                )

        clipboard_text = "\n".join(
            f"{model_number}\t{description}"
            for model_number, description in rows
        )

        parsed_url = urlsplit(self.page.url)
        origin = f"{parsed_url.scheme}://{parsed_url.netloc}"

        self.page.context.grant_permissions(
            ["clipboard-read", "clipboard-write"],
            origin=origin,
        )
        self.page.evaluate(
            "(text) => navigator.clipboard.writeText(text)",
            clipboard_text,
        )

        draft_rows = self.page.locator(self.DRAFT_ROWS)
        expect(draft_rows.first).to_be_visible(timeout=30000)

        # Model Number is the 2nd column; its first <div> is the editable cell.
        first_cell = draft_rows.first.locator("td").nth(1).locator(":scope > div").first
        expect(first_cell).to_be_visible(timeout=15000)
        first_cell.click(timeout=15000)
        self.page.keyboard.press("ControlOrMeta+V")

        # The grid should expand the pasted data into one draft row per record.
        expect(draft_rows).to_have_count(len(rows), timeout=30000)

        # Verify both pasted cells on every row before saving.
        for index, (model_number, description) in enumerate(rows):
            row = draft_rows.nth(index)
            model_cell = row.locator("td").nth(1).locator(":scope > div").first
            description_cell = row.locator("td").nth(2).locator(":scope > div").first

            expect(model_cell).to_have_text(model_number, timeout=15000)
            expect(description_cell).to_have_text(
                description,
                timeout=15000,
            )

        LOGGER.info("Pasted and verified %s model rows", len(rows))