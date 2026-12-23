"""Page object for moving, adding, editing, and deleting model sections."""

from __future__ import annotations

import logging
import re
from dataclasses import replace

from playwright.sync_api import Locator, Page, expect

from mtplc.components.models import DraftModelRows, ModelSectionForm, ModelsActionBar
from mtplc.components.dialogs import ConfirmationDialog, yes_button
from mtplc.config.settings import settings
from mtplc.pages.applications_page import ApplicationsPage
from mtplc.pages.base_page import BasePage
from mtplc.pages.models_suffix_reposition_page import (
    LOAD_TIMEOUT,
    ModelsSuffixRepositionPage,
    Section,
)


LOGGER = logging.getLogger(__name__)


class ModelsSectionCrudPage(BasePage):
    """Manage model sections and their first model rows."""

    # Angular can render the entering and leaving copies with the same ID.
    SECTION_CARDS = "div[id^='model-section-section-']:not(.ng-enter, .ng-leave):visible"

    ADD_SECTION_OR_SUFFIX = "button[title='Add Section or Suffix']"

    def __init__(self, page: Page) -> None:
        super().__init__(page)
        self.applications_page = ApplicationsPage(page)
        self.section_form = ModelSectionForm(page)
        self.draft_rows = DraftModelRows(page)
        self.action_bar = ModelsActionBar(page)

    def section_order(self) -> list[str]:
        """Return the section IDs in their displayed order."""
        cards = self.page.locator(self.SECTION_CARDS)
        count = cards.count()

        if count == 0:
            raise AssertionError("No model section cards are visible.")

        section_ids: list[str] = []
        for index in range(count):
            section_id = cards.nth(index).get_attribute("id")
            if not section_id:
                raise AssertionError(
                    f"Section card {index} has no id attribute."
                )
            section_ids.append(section_id)

        return section_ids

    def _section_by_brand(self, brand_name: str):
        """Find a section card by its displayed Brand Name."""
        section = (
            self.page.locator(self.SECTION_CARDS)
            .filter(has_text=brand_name)
        )
        expect(section).to_have_count(1, timeout=30000)
        expect(section).to_be_visible(timeout=15000)
        return section

    def wait_for_saved_model(self, brand_name: str, model_number: str) -> str:
        """Wait for the model's saved row in its server-created section."""
        section = self._section_by_brand(brand_name)
        # MyPLC renders the model number in an Angular anchor without href.
        model_text = self.page.get_by_text(model_number, exact=True)
        row = section.get_by_role("row").filter(has=model_text).and_(
            self.page.locator("tr:not(.draft-product-row, .ng-enter, .ng-leave):visible")
        )
        saved_model = row.get_by_text(model_number, exact=True).and_(self.page.locator(":visible"))
        expect(saved_model, f"Expected one saved model {model_number} in section {brand_name}").to_have_count(
            1, timeout=LOAD_TIMEOUT
        )
        section_id = section.get_attribute("id")
        if not section_id:
            raise AssertionError(f"Saved section {brand_name!r} has no ID")
        return section_id

    def reload_and_verify_section_order(self, expected_ids: list[str]) -> None:
        """Reload the All Models view and verify the persisted section IDs in order."""
        self.page.reload(wait_until="domcontentloaded")
        self.applications_page.click_models()
        self.applications_page.click_all_models()
        self._wait_for_section_order(expected_ids)

    def _wait_for_section_order(
        self,
        expected_ids: list[str],
    ) -> None:
        """Wait for the expected section order to render."""
        cards = self.page.locator(self.SECTION_CARDS)
        expect(cards).to_have_count(len(expected_ids), timeout=30000)

        for index, expected_id in enumerate(expected_ids):
            expect(cards.nth(index)).to_have_attribute(
                "id",
                expected_id,
                timeout=30000,
            )

    def _select_move_target(self, target_section_id: str) -> None:
        """Select a section from the open move menu."""
        menu = self.page.locator("ul.dropdown-menu:visible").last
        expect(menu).to_be_visible(timeout=15000)

        target = menu.get_by_text(
            f"Section {target_section_id.removeprefix('model-section-section-')}",
            exact=True,
        )
        expect(target).to_be_visible(timeout=15000)
        target.click(timeout=15000)

    def move_section_after(self, brand_name: str) -> None:
        """Move a section down one position."""
        before = self.section_order()
        section = self._section_by_brand(brand_name)
        section_id = section.get_attribute("id")

        if section_id not in before:
            raise AssertionError(
                f"Section for brand {brand_name!r} was not in the section list."
            )

        index = before.index(section_id)
        if index >= len(before) - 1:
            raise AssertionError(
                f"Section {brand_name!r} is already the last section."
            )

        target_section_id = before[index + 1]
        expected = before.copy()
        expected[index], expected[index + 1] = (
            expected[index + 1],
            expected[index],
        )

        move_button = section.locator("button[title='Move After']")
        expect(move_button).to_be_visible(timeout=15000)
        expect(move_button).to_be_enabled(timeout=15000)
        move_button.click(timeout=15000)
        self._select_move_target(target_section_id)

        self._wait_for_section_order(expected)
        expect(section.get_by_title("Move Before", exact=True)).to_be_enabled(timeout=LOAD_TIMEOUT)
        self.reload_and_verify_section_order(expected)
        LOGGER.info(
            "Moved section %s down and verified after reload",
            brand_name,
        )

    def move_section_before(self, brand_name: str) -> None:
        """Move the identified section up by one position."""
        before = self.section_order()
        section = self._section_by_brand(brand_name)
        section_id = section.get_attribute("id")

        if section_id not in before:
            raise AssertionError(
                f"Section for brand {brand_name!r} was not in the section list."
            )

        index = before.index(section_id)
        if index == 0:
            raise AssertionError(
                f"Section {brand_name!r} is already the first section."
            )

        target_section_id = before[index - 1]
        move_button = section.locator("button[title='Move Before']")
        expect(move_button).to_be_visible(timeout=15000)
        expect(move_button).to_be_enabled(timeout=15000)
        move_button.click(timeout=15000)
        self._select_move_target(target_section_id)

        expected = before.copy()
        expected[index - 1], expected[index] = (
            expected[index],
            expected[index - 1],
        )

        self._wait_for_section_order(expected)
        expect(section.get_by_title("Move After", exact=True)).to_be_enabled(timeout=LOAD_TIMEOUT)
        self.reload_and_verify_section_order(expected)
        LOGGER.info("Moved section %s up", brand_name)

    def _save_section_form(
        self,
        brand_name: str,
        section_header: str,
        section_footer: str,
    ) -> None:
        """Fill and save a section form, then wait for its draft model row."""
        self.section_form.fill(brand_name, section_header, section_footer)
        self.section_form.save()
        expect(self.draft_rows.last).to_be_visible(timeout=settings.long_timeout_ms)

    def add_section_before(
        self,
        anchor_brand_name: str,
        new_brand_name: str,
        section_header: str,
        section_footer: str,
        model_number: str,
        description: str,
    ) -> None:
        """Add and populate a section before the identified section."""
        anchor = self._section_by_brand(anchor_brand_name)
        before = self.section_order()
        anchor_index = before.index(anchor.get_attribute("id"))

        action_button = anchor.locator(self.ADD_SECTION_OR_SUFFIX)
        expect(action_button).to_be_visible(timeout=15000)
        expect(action_button).to_be_enabled(timeout=15000)
        action_button.click(timeout=15000)

        menu = self.page.locator(
            "div.btn-group.section-suffix-action-menu.open"
        )
        expect(menu).to_have_count(1, timeout=15000)
        expect(menu).to_be_visible(timeout=15000)
        add_before = menu.locator("li").first.locator("a")
        expect(add_before).to_be_visible(timeout=15000)
        add_before.click(timeout=15000)

        expect(self.section_form.brand_name).to_be_visible()

        self._save_section_form(
            brand_name=new_brand_name,
            section_header=section_header,
            section_footer=section_footer,
        )

        self.draft_rows.fill_row(model_number=model_number, description=description)
        self.action_bar.save_and_confirm()

        saved_id = self.wait_for_saved_model(new_brand_name, model_number)
        before.insert(anchor_index, saved_id)
        self.reload_and_verify_section_order(before)

        LOGGER.info(
            "Added section %s before %s with model %s",
            new_brand_name,
            anchor_brand_name,
            model_number,
        )

    def edit_section_brand(
        self,
        old_brand_name: str,
        edited_brand_name: str,
    ) -> None:
        """Edit a section's Brand Name and save the section."""
        section = self._section_by_brand(old_brand_name)
        edit_button = section.locator("button").filter(
            has=self.page.locator("i.fa-pencil")
        )
        expect(edit_button).to_be_visible(timeout=15000)
        expect(edit_button).to_be_enabled(timeout=15000)
        edit_button.click(timeout=15000)

        self.section_form.fill(edited_brand_name)
        self.section_form.save()
        expect(
            self._section_by_brand(edited_brand_name)
        ).to_be_visible(timeout=30000)

        LOGGER.info(
            "Edited section brand from %s to %s",
            old_brand_name,
            edited_brand_name,
        )

    def delete_section(self, brand_name: str) -> None:
        """Delete the identified section and confirm the prompt."""
        section = self._section_by_brand(brand_name)
        delete_button = section.locator("button").filter(
            has=self.page.locator("i.fa-trash")
        )
        expect(delete_button).to_be_visible(timeout=15000)
        expect(delete_button).to_be_enabled(timeout=15000)
        delete_button.click(timeout=15000)

        yes = yes_button(self.page)
        expect(yes).to_be_enabled()
        yes.click()

        expect(section).to_have_count(0, timeout=60000)
        LOGGER.info("Deleted section %s", brand_name)


class ModelsRowCrudPage(ModelsSuffixRepositionPage):
    """Edit saved rows and compare their ordered contents across the CRUD workflow."""

    def edit_row_key(
        self, brand: str, old: str, new: str, *, addco: bool = False, suffix: bool = False
    ) -> None:
        section = self._section(brand, addco)
        self._select_row(self._saved_row(section, old))
        bar = self._action_bar()
        bar.get_by_role("button", name="Edit", exact=True).click()

        draft = section.get_by_role("row").filter(
            has=self.page.get_by_text("Row 1", exact=True)
        )
        column = 3 if addco and not suffix else 2
        self.draft_models.fill_cell(column, new, row=draft)
        self._save_rows(bar)
        self._saved_row(section, new)
        self.assert_excluded(section, (old,), f"Edited row in {brand}")
        expect(bar).to_be_hidden(timeout=LOAD_TIMEOUT)

    def delete_model(self, brand: str, number: str, *, addco: bool = False) -> None:
        section = self._section(brand, addco)
        self._select_row(self._saved_row(section, number))
        bar = self._action_bar()
        bar.get_by_role("button", name="Delete/Delist", exact=True).click()
        ConfirmationDialog(self.page, "Delete/Delist Models").accept(timeout=LOAD_TIMEOUT)
        self.assert_excluded(section, (number,), f"Delete/Delist in {brand}")
        expect(bar).to_be_hidden(timeout=LOAD_TIMEOUT)

    def assert_unlinked_model(self, brand: str, main: str, number: str) -> None:
        row = self._saved_row(self._section(brand, addco=True), number)
        reference = row.get_by_role("cell").nth(1)
        expect(reference, f"Main Model reference for unlinked AddCo row {number}").to_have_text(main)
        expect(row.get_by_role("radio"), f"{number} must be excluded from recommendation").to_have_count(0)
        is_red = reference.evaluate(
            """cell => {
                const closestColor = [cell, cell.closest('tr')]
                    .map(element => getComputedStyle(element).backgroundColor)
                    .find(color => color !== 'transparent' && color !== 'rgba(0, 0, 0, 0)');
                if (!closestColor) return false;
                const [red, green, blue] = closestColor.match(/\\d+(?:\\.\\d+)?/g).map(Number);
                return red > green && red > blue;
            }"""
        )
        assert is_red, f"AddCo model {number} should appear red after deleting Main model {main}"

    def _company_tab(self, name: str) -> Locator:
        # Legacy Angular tab anchors do not always expose a tab role.
        navigation = self.page.locator(
            'a[ng-click*="getselectedAddCoTab"], a[ng-click="dc.getSelectedAddCo(addco)"]'
        )
        tab = self.page.get_by_role("tab", name=name, exact=True).or_(
            navigation.filter(has_text=re.compile(rf"^\s*{re.escape(name)}\s*$"))
        )
        return tab.and_(self.page.locator(":visible"))

    def select_company(self, name: str) -> None:
        self._company_tab(name).click(timeout=LOAD_TIMEOUT)

    def snapshot_rows(
        self,
        expected: tuple[Section, ...],
        stage: str,
        *,
        company: str = "",
        preview: Locator | None = None,
    ) -> tuple[Section, ...]:
        """Compare business rows in DOM order, including sections without suffixes."""
        if company:
            expect(self._company_tab(company), f"{stage}: company tab {company}").to_be_visible(
                timeout=LOAD_TIMEOUT
            )

        settled = self.page.locator(":visible:not(.ng-enter, .ng-leave, .ng-enter *, .ng-leave *)")
        in_application = preview is None and "/admin/applications" in self.page.url.casefold()
        scope = preview if preview is not None else self.page
        if preview is None and (in_application or company):
            scope = self._sections(addco=bool(company)).and_(settled)
            expect(scope, f"{stage}: section count").to_have_count(len(expected), timeout=LOAD_TIMEOUT)

        for section in expected:
            for key in (section.models[-1][-2], *(suffix.rows[-1][0] for suffix in section.suffixes)):
                expect(
                    scope.get_by_text(key, exact=True).and_(settled).first,
                    f"{stage}: waiting for {key} in {section.brand}",
                ).to_be_visible(timeout=LOAD_TIMEOUT)
            if in_application:
                for suffix in section.suffixes:
                    expect(scope.get_by_text(suffix.description, exact=True).and_(settled)).to_be_visible(
                        timeout=LOAD_TIMEOUT
                    )

        labels = scope.get_by_text(re.compile(
            r"^(?:(?:\{Brand Name\}\s*)?(?:CRUD (?:Base|Second) Brand|Addco Brand) |"
            r"(?:Main|Addco) (?:Header|Footer) |(?:Main|Addco) suffix (?:one|description) )"
        ))
        rows = scope.get_by_role("row").filter(
            has=self.page.get_by_text(re.compile(
                r"^(?:CRUD_(?:BASE|SECOND)_|REPOSITION_MODEL_|ADDCO_MODEL_|MAIN_SUFFIX_|ADDCO_SUFFIX_)"
            ))
        ).and_(scope.locator("tr:not(:has(tr))"))
        peers = rows.locator("xpath=../tr[td and not(.//tr)]").filter(
            has_not_text=re.compile(r"Model Number|^\s*(?:Suffix\s*:|(?:Main|Addco) suffix |SM\s*List)")
        )
        ordered = labels.or_(rows).or_(peers).and_(settled)
        lines = [" ".join(text.split()) for text in ordered.all_inner_texts() if text.strip()]
        captured = self._compare(lines, expected, stage, preview is not None)
        # The shared comparison matches each full suffix row, then splits at
        # the first space. Keep the verified key and value boundaries here.
        return tuple(
            replace(actual, suffixes=wanted.suffixes)
            for actual, wanted in zip(captured, expected, strict=True)
        )

    def assert_excluded(self, scope: Page | Locator, numbers: tuple[str, ...], stage: str) -> None:
        for number in numbers:
            expect(
                scope.get_by_text(number, exact=True).and_(self.page.locator(":visible")),
                f"{stage}: {number} should be absent",
            ).to_have_count(0, timeout=LOAD_TIMEOUT)
