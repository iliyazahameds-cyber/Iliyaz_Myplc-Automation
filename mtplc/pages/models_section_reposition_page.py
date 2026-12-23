"""Create model sections and reposition sections and model rows."""

from __future__ import annotations

import logging
import re
from typing import Iterable

from playwright.sync_api import Page, expect

from mtplc.components.models import ModelSectionForm, ModelsActionBar
from mtplc.components.navigation import exact_text
from mtplc.pages.applications_page import ApplicationsPage
from mtplc.pages.base_page import BasePage


LOGGER = logging.getLogger(__name__)


class ModelsSectionRepositionPage(BasePage):
    """Manage model sections and reposition their sections and models."""

    SECTION_CARDS = "div[id^='model-section-section-']:not(.ng-leave)"
    DRAFT_MODEL_ROW = "tr.draft-product-row"

    def __init__(self, page: Page) -> None:
        super().__init__(page)
        self.applications_page = ApplicationsPage(page)
        self.section_form = ModelSectionForm(page)
        self.action_bar = ModelsActionBar(page)

    def section_order(self) -> list[str]:
        """Return section IDs in the order currently displayed."""
        cards = self.page.locator(self.SECTION_CARDS)
        expect(cards.first).to_be_visible(timeout=30000)

        section_ids: list[str] = []
        for index in range(cards.count()):
            section_id = cards.nth(index).get_attribute("id")
            if not section_id:
                raise AssertionError(
                    f"Section at displayed position {index} has no ID."
                )
            section_ids.append(section_id)

        return section_ids

    def _section(self, brand_name: str):
        """Find a section using its unique brand name."""
        section = self.page.locator(self.SECTION_CARDS).filter(
            has_text=brand_name
        )
        expect(section).to_have_count(1, timeout=30000)
        expect(section).to_be_visible(timeout=15000)
        return section

    def _open_section_form(
        self,
        placement: str,
        anchor_brand: str | None = None,
    ) -> None:
        """Open the Add Section form at the requested location."""
        if placement == "first":
            add_section = self.page.locator("button:visible").filter(
                has_text=re.compile(r"^\s*\+?\s*Add Section\s*$")
            )
            expect(add_section).to_be_visible(timeout=30000)
            add_section.click(timeout=15000)

        elif placement in {"before", "after"}:
            if not anchor_brand:
                raise ValueError(
                    "anchor_brand is required for before/after placement."
                )

            anchor = self._section(anchor_brand)
            add_menu_button = anchor.locator(
                "button[title='Add Section or Suffix']"
            )
            expect(add_menu_button).to_be_visible(timeout=15000)
            add_menu_button.click(timeout=15000)

            menu = self.page.locator(
                "div.btn-group.section-suffix-action-menu.open"
            )
            expect(menu).to_be_visible(timeout=15000)
            placement_link = menu.locator("a").filter(
                has_text=exact_text(f"Add Section {placement.title()}")
            )
            expect(placement_link).to_be_visible(timeout=15000)
            expect(placement_link).to_be_enabled(timeout=15000)
            placement_link.click(timeout=15000)

        else:
            raise ValueError(f"Unknown section placement: {placement!r}")

        expect(self.section_form.brand_name).to_be_visible()

    def _fill_and_save_section(
        self,
        brand_name: str,
        section_header: str,
        section_footer: str,
    ) -> None:
        self.section_form.fill(brand_name, section_header, section_footer)
        self.section_form.save()
        expect(
            self.page.locator(self.DRAFT_MODEL_ROW).last
        ).to_be_visible(timeout=30000)

    def _paste_and_save_model_rows(
        self,
        rows: Iterable[tuple[str, str]],
        brand_name: str,
    ) -> None:
        """Paste tab-separated model and description rows, then save."""
        model_rows = list(rows)
        if not model_rows:
            raise ValueError("At least one model row is required.")

        clipboard_text = "\n".join(
            f"{model_number}\t{description}"
            for model_number, description in model_rows
        )

        origin = self.page.url.split("/admin/")[0]
        self.page.context.grant_permissions(
            ["clipboard-read", "clipboard-write"],
            origin=origin,
        )
        self.page.evaluate(
            "(text) => navigator.clipboard.writeText(text)",
            clipboard_text,
        )

        # First draft row of the newest section, Model Number column.
        draft_model_cell = (
            self.page.locator(f"tbody:has({self.DRAFT_MODEL_ROW})").last
            .locator(self.DRAFT_MODEL_ROW).first
            .locator("td").nth(1)
            .locator(":scope > div").first
        )
        expect(draft_model_cell).to_be_visible(timeout=30000)
        draft_model_cell.click()
        self.page.keyboard.press("ControlOrMeta+V")

        draft_rows = self.page.locator(self.DRAFT_MODEL_ROW)
        expect(draft_rows).to_have_count(
            len(model_rows),
            timeout=30000,
        )
        for index, (model_number, description) in enumerate(model_rows):
            row = draft_rows.nth(index)
            expect(row.locator("td").nth(1)).to_contain_text(
                model_number,
                timeout=15000,
            )
            expect(row.locator("td").nth(2)).to_contain_text(
                description,
                timeout=15000,
            )

        self.action_bar.save_and_confirm()

        section = self._section(brand_name)
        for model_number, description in model_rows:
            expect(section).to_contain_text(model_number, timeout=30000)
            expect(section).to_contain_text(description, timeout=30000)

        LOGGER.info("Pasted and saved %d models in %s", len(model_rows), brand_name)

    def add_section_with_models(
        self,
        *,
        placement: str,
        brand_name: str,
        section_header: str,
        section_footer: str,
        model_rows: Iterable[tuple[str, str]],
        anchor_brand: str | None = None,
    ) -> None:
        """Create a section and paste its model rows."""
        self._open_section_form(placement, anchor_brand)
        self._fill_and_save_section(
            brand_name=brand_name,
            section_header=section_header,
            section_footer=section_footer,
        )
        self._paste_and_save_model_rows(model_rows, brand_name)
        expect(self._section(brand_name)).to_be_visible(timeout=30000)

    def _select_section_from_move_menu(
        self,
        target_section_id: str,
    ) -> None:
        menu = self.page.locator("ul.dropdown-menu:visible").last
        expect(menu).to_be_visible(timeout=15000)

        short_id = target_section_id.removeprefix(
            "model-section-section-"
        )
        target = menu.get_by_role(
            "link",
            name=f"Section {short_id}",
            exact=True,
        )
        expect(target).to_be_visible(timeout=15000)
        target.click(timeout=15000)

    def _reload_models_view(self) -> None:
        self.page.reload(wait_until="domcontentloaded")
        self.applications_page.click_models()
        self.applications_page.click_all_models()
        expect(self.page.locator(self.SECTION_CARDS).first).to_be_visible(
            timeout=30000
        )

    def _assert_section_order(self, expected: list[str]) -> None:
        cards = self.page.locator(self.SECTION_CARDS)
        expect(cards).to_have_count(len(expected), timeout=30000)

        for index, section_id in enumerate(expected):
            expect(cards.nth(index)).to_have_attribute(
                "id",
                section_id,
                timeout=30000,
            )

    def move_section_after(self, brand_name: str) -> None:
        """Move a section down one position."""
        before = self.section_order()
        section = self._section(brand_name)
        section_id = section.get_attribute("id")

        if section_id not in before:
            raise AssertionError(
                f"Section for {brand_name!r} is not in the displayed order."
            )

        index = before.index(section_id)
        if index == len(before) - 1:
            raise AssertionError(
                f"Section {brand_name!r} is already the last section."
            )

        target_id = before[index + 1]
        expected = before.copy()
        expected[index], expected[index + 1] = (
            expected[index + 1],
            expected[index],
        )

        move_button = section.locator("button[title='Move After']")
        expect(move_button).to_be_visible(timeout=15000)
        expect(move_button).to_be_enabled(timeout=15000)
        move_button.click(timeout=15000)
        self._select_section_from_move_menu(target_id)

        self._reload_models_view()
        self._assert_section_order(expected)

    def move_section_before(self, brand_name: str) -> None:
        """Move a section up one position."""
        before = self.section_order()
        section = self._section(brand_name)
        section_id = section.get_attribute("id")

        if section_id not in before:
            raise AssertionError(
                f"Section for {brand_name!r} is not in the displayed order."
            )

        index = before.index(section_id)
        if index == 0:
            raise AssertionError(
                f"Section {brand_name!r} is already the first section."
            )

        target_id = before[index - 1]
        expected = before.copy()
        expected[index - 1], expected[index] = (
            expected[index],
            expected[index - 1],
        )

        move_button = section.locator("button[title='Move Before']")
        expect(move_button).to_be_visible(timeout=15000)
        expect(move_button).to_be_enabled(timeout=15000)
        move_button.click(timeout=15000)
        self._select_section_from_move_menu(target_id)

        self._reload_models_view()
        self._assert_section_order(expected)

    def move_model_after(
        self,
        *,
        brand_name: str,
        model_number: str,
        target_model_number: str,
    ) -> None:
        """Drag a model row below another row in the same section."""
        section = self._section(brand_name)

        source_row = section.locator("tbody tr").filter(
            has_text=model_number
        )
        target_row = section.locator("tbody tr").filter(
            has_text=target_model_number
        )
        expect(source_row).to_have_count(1, timeout=15000)
        expect(target_row).to_have_count(1, timeout=15000)

        source_checkbox = source_row.locator(
            "td.selected-row-checkbox-cell input[type='checkbox']"
        )
        expect(source_checkbox).to_be_enabled(timeout=15000)
        source_checkbox.check()
        expect(source_checkbox).to_be_checked(timeout=15000)

        source_handle = source_row.locator(
            "span.drag-handle[dnd-handle]"
        )
        expect(source_handle).to_be_visible(timeout=15000)
        expect(source_row).to_have_attribute(
            "draggable",
            "true",
            timeout=15000,
        )

        # The row directly after the target ("+ tr" = next sibling row).
        next_row = section.locator(f'tbody tr:has-text("{target_model_number}") + tr')
        for attempt in range(2):
            if (
                next_row.count()
                and model_number in next_row.inner_text()
            ):
                break

            if attempt:
                LOGGER.warning(
                    "Model %s did not move after %s on the first drag; retrying",
                    model_number,
                    target_model_number,
                )

            if not source_checkbox.is_checked():
                source_checkbox.check()
            expect(source_row).to_have_attribute(
                "draggable",
                "true",
                timeout=15000,
            )
            source_handle.scroll_into_view_if_needed(timeout=15000)
            target_row.scroll_into_view_if_needed(timeout=15000)
            expect(target_row).to_be_visible(timeout=15000)
            target_box = target_row.bounding_box()
            if target_box is None:
                raise AssertionError(
                    f"Target model {target_model_number!r} is not rendered."
                )
            source_handle.drag_to(
                target_row,
                target_position={
                    "x": target_box["width"] // 2,
                    "y": int(target_box["height"] * 0.8),
                },
                timeout=15000,
            )
            try:
                expect(next_row).to_contain_text(model_number, timeout=5000)
                break
            except AssertionError:
                if attempt:
                    raise

        self._reload_models_view()
        section = self._section(brand_name)
        target_row = section.locator("tbody tr").filter(
            has_text=target_model_number
        )
        next_row = section.locator(f'tbody tr:has-text("{target_model_number}") + tr')
        expect(next_row).to_contain_text(model_number, timeout=30000)

        LOGGER.info(
            "Repositioned model %s after %s",
            model_number,
            target_model_number,
        )