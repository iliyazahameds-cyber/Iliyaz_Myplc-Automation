"""Create and reposition Models and Additional Company data."""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, replace

from playwright.sync_api import Locator, Page, expect

from mtplc.components.models import DraftModelRows
from mtplc.pages.application_details_page import ApplicationDetailsPage
from mtplc.pages.applications_page import ApplicationsPage
from mtplc.pages.base_page import BasePage


ACTION_TIMEOUT = 15_000
LOAD_TIMEOUT = 30_000


LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True)
class Suffix:
    name: str
    rows: tuple[tuple[str, str], ...]
    description: str = ""

    def reorder(self) -> Suffix:
        first, second, third = self.rows
        return replace(self, rows=(first, third, second))


@dataclass(frozen=True)
class Section:
    brand: str
    header: str
    models: tuple[tuple[str, ...], ...]
    suffixes: tuple[Suffix, ...]

    def swap(self) -> Section:
        first, second = self.suffixes
        return replace(self, suffixes=(second, first))


class ModelsSuffixRepositionPage(BasePage):
    """Manage section setup, suffix rows, and repositioning in both tabs."""

    def __init__(self, page: Page) -> None:
        super().__init__(page)
        self.applications_page = ApplicationsPage(page)
        self.draft_models = DraftModelRows(page)

    def _sections(self, addco: bool) -> Locator:
        prefix = (
            "model-section-addco-section-"
            if addco
            else "model-section-section-"
        )
        return self.page.locator(
            f"div[id^='{prefix}']:not(.ng-enter):not(.ng-leave):visible"
        )

    def _section(self, brand: str, addco: bool = False) -> Locator:
        section = self._sections(addco).filter(has_text=brand)
        expect(section).to_have_count(1, timeout=LOAD_TIMEOUT)
        return section

    def _draft(self) -> Locator:
        return self.page.locator(".model-section-draft:visible")

    def _action_bar(self) -> Locator:
        return self.page.locator(".selected-rows-action-bar:visible")

    def _saved_row(self, scope: Locator, label: str) -> Locator:
        row = (
            scope.get_by_role("row")
            .or_(scope.locator("tr:visible"))
            .filter(has=self.page.get_by_text(label, exact=True))
        )
        expect(row).to_have_count(1, timeout=ACTION_TIMEOUT)
        return row

    def _row_checkbox(self, row: Locator) -> Locator:
        # The selection checkbox is separate from the SM and Classified controls.
        return row.locator(
            "td.selected-row-checkbox-cell"
        ).get_by_role("checkbox")

    def _form(self) -> Locator:
        return self.page.locator(".section-add-modal:visible")

    @staticmethod
    def _visible_button(scope: Page | Locator, label: str) -> Locator:
        return scope.locator("button:visible").filter(
            has_text=re.compile(rf"^\s*{re.escape(label)}\s*$")
        )

    def _save_form(self, form: Locator) -> None:
        # The footer can sit beside the form, and the icon can alter the accessible name.
        save_text = re.compile(r"^\s*Save\s*$")
        save = self._visible_button(form, "Save")

        if not save.count():
            save = self.page.locator(
                "button:visible:has(i.fa-save), "
                "button[ng-click='sac.save()']:visible"
            ).filter(has_text=save_text)

        expect(save).to_be_visible(timeout=ACTION_TIMEOUT)
        save.click(timeout=ACTION_TIMEOUT)

    def _click_section_menu(self, section: Locator, option: str) -> None:
        self.wait_for_angular(timeout=LOAD_TIMEOUT)
        plus_title = "Add Section or Suffix"
        menu = section.locator(".section-suffix-action-menu").filter(
            has=self.page.get_by_title(plus_title, exact=True)
        )
        plus = menu.get_by_title(plus_title, exact=True)
        expect(plus).to_be_visible(timeout=ACTION_TIMEOUT)

        options = menu.locator("ul.dropdown-menu:visible")
        if not options.is_visible():
            plus.click(timeout=ACTION_TIMEOUT)

        link = options.locator("a:visible").filter(
            has_text=re.compile(rf"^\s*{re.escape(option)}\s*$")
        )
        if option == "Add Suffix":
            link = link.or_(options.locator(
                'a[ng-click="$event.preventDefault(); satc.addSuffix(section)"]:visible'
            ))
        expect(link, f"{option} in the selected section's menu").to_be_visible(
            timeout=ACTION_TIMEOUT
        )
        link.click(timeout=ACTION_TIMEOUT)
        expect(self._form(), f"{option} form after selection").to_be_visible(
            timeout=LOAD_TIMEOUT
        )

    def _fill_editor(
        self,
        form: Locator,
        field: str,
        value: str,
    ) -> None:
        # CKEditor iframes have no stable accessible label for these bindings.
        editor = form.locator(
            f"ck-editor[content='{field}'] "
            "iframe.cke_wysiwyg_frame"
        )
        body = editor.content_frame.locator("body")
        if field.startswith("sac.suffixText."):
            # CKEditor can keep visible text without publishing it to Angular.
            # Send key events and leave the editor so its change handler runs.
            body.fill("", timeout=LOAD_TIMEOUT)
            body.press_sequentially(value, timeout=LOAD_TIMEOUT)
            body.press("Tab", timeout=ACTION_TIMEOUT)
            expect(body).to_have_text(value, timeout=ACTION_TIMEOUT)
        else:
            body.fill(value, timeout=LOAD_TIMEOUT)

    def _save_section(
        self,
        brand: str,
        header: str,
        footer: str,
        company: str = "",
    ) -> None:
        form = self._form()
        form.get_by_placeholder(
            "Enter Brand Name",
            exact=True,
        ).fill(brand, timeout=LOAD_TIMEOUT)

        company_input = form.get_by_placeholder(
            "Enter Additional Company Name",
            exact=True,
        )
        if company and company_input.is_visible():
            company_input.fill(company, timeout=ACTION_TIMEOUT)

        for field, value in (("header", header), ("footer", footer)):
            binding = f"aamc.{field}.description"
            if (
                not company
                or not form.locator(
                    f"ck-editor[content='{binding}']"
                ).count()
            ):
                binding = f"sac.{field}.description"

            self._fill_editor(form, binding, value)

        self._save_form(form)
        expect(
            self._draft().get_by_text("Not saved yet")
        ).to_be_visible(timeout=LOAD_TIMEOUT)

    def _save_rows(self, container: Locator) -> None:
        self._visible_button(container, "Save").click(
            timeout=ACTION_TIMEOUT
        )

        prompt = self.page.get_by_text(
            "Are you sure you want to save row changes?",
            exact=True,
        )
        expect(prompt).to_be_visible(timeout=ACTION_TIMEOUT)
        self._visible_button(self.page, "Yes").click(
            timeout=ACTION_TIMEOUT
        )
        expect(prompt).to_be_hidden(timeout=LOAD_TIMEOUT)
        self.applications_page.validate_models_update_success()

    def _select_row(
        self,
        row: Locator,
    ) -> None:
        checkbox = self._row_checkbox(row)
        checkbox.check(timeout=ACTION_TIMEOUT)

        expect(self._action_bar()).to_be_visible(
            timeout=ACTION_TIMEOUT
        )

    def _insert_after(
        self,
        row: Locator,
        *,
        suffix_block: Locator | None = None,
    ) -> None:
        self._select_row(row)
        bar = self._action_bar()
        self._visible_button(bar, "Add Row").click(
            timeout=ACTION_TIMEOUT
        )

        handler = (
            "addSuffixItemDraftRow"
            if suffix_block is not None
            else "addProductDraftRow"
        )
        menu = bar.locator("ul.dropdown-menu:visible")
        after = menu.locator(
            f"a[ng-click=\"satc.{handler}("
            "satc.selectedActionBarSection, 'After')\"]"
        ).filter(has_text=re.compile(r"^\s*After\s*$"))
        after.click(timeout=ACTION_TIMEOUT)

        if suffix_block is not None:
            # Use the original block directly. The saved row may be re-rendered.
            expect(self._suffix_field(suffix_block, "Suffix Key")).to_be_editable(
                timeout=LOAD_TIMEOUT
            )
        else:
            expect(self.page.locator("tr.draft-product-row:visible")).to_be_visible(
                timeout=LOAD_TIMEOUT
            )

    def add_first_section(
        self,
        brand_name: str,
        header: str,
        footer: str,
    ) -> None:
        add_section = self.page.locator("button:visible").filter(
            has_text=re.compile(r"^\s*\+?\s*Add Section\s*$")
        )
        expect(add_section).to_be_visible(timeout=60_000)
        add_section.click(timeout=60_000)
        self._save_section(brand_name, header, footer)

    def add_section_after(
        self,
        anchor_brand_name: str,
        brand_name: str,
        header: str,
        footer: str,
    ) -> None:
        self._click_section_menu(
            self._section(anchor_brand_name),
            "Add Section After",
        )
        self._save_section(brand_name, header, footer)

    def save_first_model(
        self,
        model_number: str,
        description: str,
        *,
        new_section: bool = False,
    ) -> None:
        self.applications_page.enter_draft_model_number(model_number)
        self.applications_page.enter_draft_description(description)
        self._save_rows(
            self._draft() if new_section else self._action_bar()
        )

    def add_model_row_after(
        self,
        section_brand_name: str,
        after_model_number: str,
        model_number: str,
        description: str,
    ) -> None:
        section = self._section(section_brand_name)
        self._insert_after(
            self._saved_row(section, after_model_number)
        )
        self.save_first_model(model_number, description)

    def _suffix_field(self, scope: Page | Locator, label: str) -> Locator:
        """Build the alternatives once, then scope them to the active block."""
        standard = self.page.get_by_placeholder(label, exact=True).and_(
            self.page.locator("input:visible")
        )
        rich = self.page.locator(
            f'div[contenteditable="true"][data-placeholder="{label}"]:visible'
        )
        field = standard.or_(rich)
        return field if scope is self.page else scope.locator(field)

    def _fill_suffix_row(
        self,
        scope: Locator,
        key: str,
        value: str,
    ) -> None:
        for label, text in (("Suffix Key", key), ("Suffix Value", value)):
            field = self._suffix_field(scope, label)
            expect(field, f"Missing draft {label} for {key}").to_be_visible(
                timeout=LOAD_TIMEOUT
            )
            field.fill(text, timeout=ACTION_TIMEOUT)
            if field.get_attribute("contenteditable") == "true":
                expect(field).to_have_text(text, timeout=ACTION_TIMEOUT)
            else:
                expect(field).to_have_value(text, timeout=ACTION_TIMEOUT)
            # The grid commits rich-text edits through its blur handler.
            field.blur(timeout=ACTION_TIMEOUT)

    def _create_suffix(
        self,
        section: Locator,
        name: str,
        description: str,
        key: str,
        value: str,
    ) -> None:
        self._click_section_menu(section, "Add Suffix")
        self._save_suffix(section, name, description, key, value)

    def _save_suffix(
        self, section: Locator, name: str, description: str, key: str, value: str
    ) -> None:

        form = self._form()
        self._fill_editor(form, "sac.suffixText.text", name)
        self._fill_editor(form, "sac.suffixText.description", description)
        self._save_form(form)

        boundary = section.locator(".suffix-boundary:visible").filter(
            has=self._suffix_field(self.page, "Suffix Key")
        )
        expect(boundary, f"Expected one active suffix draft for {key}").to_have_count(
            1, timeout=LOAD_TIMEOUT
        )
        expect(
            boundary.get_by_text(name, exact=True),
            f"Suffix name did not reach the draft for {key}",
        ).to_be_visible(timeout=LOAD_TIMEOUT)
        self._fill_suffix_row(boundary, key, value)
        self._save_rows(boundary)

        saved = section.locator(".suffix-boundary:visible").filter(
            has=self.page.get_by_text(key, exact=True)
        )
        expect(
            saved.get_by_text(name, exact=True),
            f"Saved suffix name is missing for {key}",
        ).to_be_visible(timeout=LOAD_TIMEOUT)

    def _add_suffix_after(
        self,
        section: Locator,
        after: str,
        key: str,
        value: str,
    ) -> None:
        suffix = section.locator(".suffix-boundary").filter(
            has=self.page.get_by_text(after, exact=True)
        )
        self._insert_after(
            self._saved_row(suffix, after),
            suffix_block=suffix,
        )
        self._fill_suffix_row(suffix, key, value)
        self._save_rows(self._action_bar())

    def add_suffix(
        self,
        section_brand_name: str,
        suffix_name: str,
        suffix_description: str,
        suffix_key: str,
        suffix_value: str,
    ) -> None:
        self._create_suffix(
            self._section(section_brand_name),
            suffix_name,
            suffix_description,
            suffix_key,
            suffix_value,
        )

    def add_suffix_row_after(
        self,
        section_brand_name: str,
        after_suffix_key: str,
        suffix_key: str,
        suffix_value: str,
    ) -> None:
        self._add_suffix_after(
            self._section(section_brand_name),
            after_suffix_key,
            suffix_key,
            suffix_value,
        )

    def _fill_addco_model(
        self,
        section: Locator,
        main: str,
        model: str,
        description: str,
    ) -> None:
        row = section.locator(
            "tr.draft-product-row.unsaved-new-row:visible"
        )
        reference = self.draft_models.cell(2, row).get_by_placeholder(
            "Reference", exact=True,
        )
        reference.fill(main, timeout=ACTION_TIMEOUT)
        expect(reference).to_have_value(main, timeout=ACTION_TIMEOUT)
        reference.blur(timeout=ACTION_TIMEOUT)

        self.draft_models.fill_cell(3, model, row=row)
        self.draft_models.fill_cell(4, description, row=row)

        # Check every field again after the editors commit their values.
        expect(reference, f"{model}: draft main-model reference").to_have_value(
            main, timeout=ACTION_TIMEOUT,
        )
        for column, value in ((3, model), (4, description)):
            expect(
                self.draft_models.cell(column, row),
                f"{model}: draft column {column}",
            ).to_have_text(value, timeout=ACTION_TIMEOUT)

    def _verify_saved_addco_model(
        self, section: Locator, main: str, model: str, description: str,
    ) -> None:
        row = self._saved_row(section, model)
        for column, value in enumerate((main, model, description), start=2):
            expect(
                self.draft_models.cell(column, row),
                f"{model}: saved column {column}",
            ).to_have_text(value, timeout=LOAD_TIMEOUT)

    def _create_addco_section(
        self,
        company: str,
        brand: str,
        header: str,
        footer: str,
        rows: list[tuple[str, str, str]],
    ) -> None:
        if not rows:
            raise ValueError("At least one Additional Company model is required.")

        self._save_section(brand, header, footer, company)
        self._fill_addco_model(self._draft(), *rows[0])
        self._save_rows(self._draft())

        section = self._section(brand, addco=True)
        self._verify_saved_addco_model(section, *rows[0])
        for previous, current in zip(rows, rows[1:]):
            self._insert_after(
                self._saved_row(section, previous[1]),
            )
            self._fill_addco_model(section, *current)
            self._save_rows(self._action_bar())
            self._verify_saved_addco_model(section, *current)

    def addco_first_company_section(
        self,
        company_name: str,
        brand_name: str,
        header: str,
        footer: str,
        rows: list[tuple[str, str, str]],
    ) -> None:
        self.page.get_by_text(
            "Add Additional Company",
            exact=True,
        ).click(timeout=LOAD_TIMEOUT)
        self._create_addco_section(
            company_name,
            brand_name,
            header,
            footer,
            rows,
        )

    def addco_section_after(
        self,
        anchor_brand: str,
        company_name: str,
        brand_name: str,
        header: str,
        footer: str,
        rows: list[tuple[str, str, str]],
    ) -> None:
        self._click_section_menu(
            self._section(anchor_brand, addco=True),
            "Add Section After",
        )
        self._create_addco_section(
            company_name,
            brand_name,
            header,
            footer,
            rows,
        )

    def addco_suffix(
        self,
        brand_name: str,
        suffix_name: str,
        suffix_description: str,
        rows: list[tuple[str, str]],
    ) -> None:
        if not rows:
            raise ValueError("At least one Addco suffix row is required.")

        section = self._section(brand_name, addco=True)
        self._create_suffix(
            section,
            suffix_name,
            suffix_description,
            *rows[0],
        )

        for previous, current in zip(rows, rows[1:]):
            self._add_suffix_after(
                section,
                previous[0],
                *current,
            )

    def reposition_suffix_third_row_to_second(
        self,
        section_brand_name: str,
        second_row_key: str,
        third_row_key: str,
        *,
        addco: bool = False,
    ) -> None:
        section = self._section(section_brand_name, addco)
        third_label = self.page.get_by_text(
            third_row_key,
            exact=True,
        )
        suffix = section.locator(".suffix-boundary").filter(
            has=third_label
        )
        rows = suffix.locator(
            "tbody[dnd-list] "
            "tr[ng-repeat*='suffix.suffixItems']"
        )

        expect(rows).to_have_count(3, timeout=ACTION_TIMEOUT)
        expect(rows.nth(1)).to_contain_text(
            second_row_key,
            timeout=ACTION_TIMEOUT,
        )

        source = rows.nth(2).filter(has=third_label)
        self._row_checkbox(source).check(timeout=ACTION_TIMEOUT)
        expect(source).to_have_attribute(
            "draggable",
            "true",
            timeout=ACTION_TIMEOUT,
        )

        source.locator("span.drag-handle[dnd-handle]").drag_to(
            rows.nth(1),
            target_position={"x": 12, "y": 2},
            timeout=20_000,
        )
        expect(rows.nth(1)).to_contain_text(
            third_row_key,
            timeout=LOAD_TIMEOUT,
        )
        expect(rows.nth(2)).to_contain_text(
            second_row_key,
            timeout=ACTION_TIMEOUT,
        )

    def reposition_section_to_top(
        self,
        section_brand_name: str,
        *,
        addco: bool = False,
    ) -> None:
        sections = self._sections(addco)
        target = self._section(section_brand_name, addco)
        before = sections.evaluate_all("(cards) => cards.map(card => card.id)")
        target_id = target.get_attribute("id", timeout=ACTION_TIMEOUT)
        if not before or not target_id or target_id not in before:
            raise AssertionError("Could not read the current section order.")

        first_id = before[0]
        expected = [target_id, *(section_id for section_id in before if section_id != target_id)]
        if target_id != first_id:
            up = target.get_by_title("Move Before", exact=True)
            up.click(timeout=ACTION_TIMEOUT)
            menu = target.locator(".section-suffix-action-menu").filter(
                has=self.page.get_by_title("Move Before", exact=True)
            )
            label = f"Section {first_id.rsplit('-', 1)[-1]}"
            menu.locator("ul.dropdown-menu:visible").get_by_text(
                label, exact=True,
            ).click(timeout=ACTION_TIMEOUT)
            expect(sections.first).to_have_attribute("id", target_id, timeout=LOAD_TIMEOUT)

            # The old first card now has a Move Before button. Angular disables
            # it while satc.isMovingSection is true.
            former_first = sections.and_(self.page.locator(f'[id="{first_id}"]'))
            expect(
                former_first.get_by_title("Move Before", exact=True),
                f"{section_brand_name}: section move is still pending",
            ).to_be_enabled(timeout=LOAD_TIMEOUT)

        # The immediate sort can be optimistic. Reopen this view and check
        # the saved order before the next tab or write can mask the failure.
        self.page.reload(wait_until="domcontentloaded")
        if addco:
            ApplicationDetailsPage(self.page).click_additional_companies_tab()
        else:
            self.applications_page.click_models()
            self.applications_page.click_all_models()

        expect(sections).to_have_count(len(expected), timeout=LOAD_TIMEOUT)
        for index, section_id in enumerate(expected):
            expect(
                sections.nth(index),
                f"{section_brand_name}: saved section at position {index + 1} after reload",
            ).to_have_attribute("id", section_id, timeout=LOAD_TIMEOUT)
        LOGGER.info("Verified saved section order after reload for %s", section_brand_name)

    def add_neighbor(
        self, brand: str, extra: Suffix, *, addco: bool = False
    ) -> None:
        """Insert one block relative to the existing block, then add its second row."""
        section = self._section(brand, addco)
        blocks = section.locator(".suffix-boundary:visible")
        expect(blocks).to_have_count(1, timeout=LOAD_TIMEOUT)
        plus = blocks.get_by_title("Add Suffix Before or After", exact=True)
        expect(plus).to_have_count(1, timeout=ACTION_TIMEOUT)
        plus.click(timeout=ACTION_TIMEOUT)
        option = "Add Before" if addco else "Add After"
        blocks.locator(".suffix-insert-menu ul.dropdown-menu:visible").get_by_text(
            option, exact=True
        ).click(timeout=ACTION_TIMEOUT)
        first, second = extra.rows
        self._save_suffix(section, extra.name, extra.description, *first)
        expect(blocks).to_have_count(2, timeout=LOAD_TIMEOUT)
        self._add_suffix_after(section, first[0], *second)
        expect(blocks.nth(0 if addco else 1).get_by_text(
            second[0], exact=True
        )).to_be_visible(timeout=LOAD_TIMEOUT)

    def swap_last(self, expected: Section, *, addco: bool = False) -> None:
        """Move the second block above the first without reordering its rows."""
        last = self._sections(addco).last
        expect(last).to_contain_text(expected.brand, timeout=LOAD_TIMEOUT)
        blocks = last.locator(".suffix-boundary:visible")
        expect(blocks).to_have_count(2, timeout=LOAD_TIMEOUT)
        first, second = expected.suffixes
        for index, suffix in enumerate((first, second)):
            expect(blocks.nth(index)).to_contain_text(suffix.name, timeout=LOAD_TIMEOUT)

        lower = blocks.nth(1)
        # The suffix heading row can repeat the same arrow as the title bar.
        up = lower.locator(".legend-option-title-bar").locator(
            "button[ng-click*=updateSectionSuffixOrder]:has(.fa-arrow-up):visible"
        )
        expect(up).to_have_count(1, timeout=ACTION_TIMEOUT)
        up.click(timeout=ACTION_TIMEOUT)

        # Some order controls offer a destination menu even with two blocks.
        destination = self.page.locator("ul.dropdown-menu:visible").get_by_text(
            re.compile(r"^Suffix\s*:?\s*\d+$", re.I)
        )
        moved = blocks.first.get_by_text(second.name, exact=True)
        expect(destination.or_(moved).first).to_be_visible(timeout=LOAD_TIMEOUT)
        if destination.is_visible():
            destination.click(timeout=ACTION_TIMEOUT)
        expect(blocks.first).to_contain_text(second.name, timeout=LOAD_TIMEOUT)
        expect(blocks.last).to_contain_text(first.name, timeout=LOAD_TIMEOUT)
        LOGGER.info("Swapped suffix blocks in %s", expected.brand)

    def preview_grid(self) -> Locator:
        dialog = self.page.get_by_role("dialog").filter(
            has=self.page.get_by_role("heading", name="Certificate Preview", exact=True)
        )
        tab = dialog.get_by_role("tab", name="Preview Certificate", exact=True).or_(
            dialog.locator("li").get_by_text("Preview Certificate", exact=True)
        )
        expect(tab.first).to_be_visible(timeout=LOAD_TIMEOUT)
        tab.first.click(timeout=LOAD_TIMEOUT)
        grid = dialog.locator("#fullCertificatePreview:visible")
        # The tab's hash can also be managed by Angular without a matching ID.
        table = dialog.get_by_role("row").filter(has_text="REPOSITION_MODEL_").first
        expect(table).to_be_visible(timeout=60_000)
        return grid if grid.is_visible() else dialog

    def check_recommendations(self, sections: tuple[Section, ...]) -> None:
        """List is the first radio after SM for models and suffix rows on both tabs."""
        for section in sections:
            keys = [row[-2] for row in section.models]
            keys.extend(key for suffix in section.suffixes for key, _ in suffix.rows)
            group = self._section(section.brand, addco=len(section.models[0]) == 3)
            for key in keys:
                row = group.get_by_text(key, exact=True).and_(
                    self.page.locator(":visible")
                ).locator("xpath=ancestor::tr[1]")
                expect(row, f"Missing or duplicate record {key}").to_have_count(
                    1, timeout=LOAD_TIMEOUT
                )
                expect(row.get_by_role("radio").first, f"List not selected for {key}").to_be_checked(
                    timeout=LOAD_TIMEOUT
                )

    def snapshot(
        self, expected: tuple[Section, ...], stage: str, *,
        preview: Locator | None = None, company: str = ""
    ) -> tuple[Section, ...]:
        """Read visible business data in DOM order. Ignore regenerated database IDs."""
        if company:
            expect(self.page.get_by_text(company, exact=True).first).to_be_visible(
                timeout=LOAD_TIMEOUT
            )

        settled = self.page.locator(
            ":visible:not(.ng-enter, .ng-leave, .ng-enter *, .ng-leave *)"
        )
        last_section = expected[-1]
        last_suffix = last_section.suffixes[-1]
        if preview is None and "/admin/applications" in self.page.url.casefold():
            # Angular can briefly keep two rendered copies of the same section.
            addco = len(last_section.models[-1]) == 3
            scope = self._sections(addco).and_(settled)
            expect(scope, f"{stage}: section count").to_have_count(
                len(expected), timeout=LOAD_TIMEOUT,
            )
            last = scope.filter(has_text=last_section.brand)
            suffix = last.locator(".suffix-boundary").filter(
                has=self.page.get_by_text(last_suffix.rows[-1][0], exact=True)
            ).and_(settled)
            name = suffix.get_by_text(last_suffix.name, exact=True).and_(settled)
        else:
            # File Details and the preview can use different section markup.
            scope = last = preview if preview is not None else self.page
            name = scope.get_by_text(last_suffix.name, exact=True).and_(settled)

        last_key = last_section.models[-1][-2]
        expect(last.get_by_text(last_key, exact=True).and_(settled).first).to_be_visible(
            timeout=LOAD_TIMEOUT,
        )
        expect(name, f"{stage}: last suffix {last_suffix.name}").to_have_count(
            1, timeout=LOAD_TIMEOUT,
        )

        # Use one ordered locator for both kinds of record and their group labels.
        # This catches a row moved across a group boundary even if row order is unchanged.
        labels = scope.get_by_text(re.compile(
            r"^(?:(?:\{Brand Name\}\s*)?(?:Reposition|Addco) Brand |"
            r"(?:Main|Addco) (?:Header|Footer) |(?:Main|Addco) suffix (?:one|two|three|ext|description) )"
        ))
        known = scope.get_by_role("row").filter(
            has=self.page.get_by_text(re.compile(
                r"^(?:REPOSITION_MODEL_|ADDCO_MODEL_|MAIN_SUFFIX_|ADDCO_SUFFIX_)"
            ))
        ).and_(scope.locator("tr:not(:has(tr))"))
        # Include unrecognised rows from the same data groups, so an extra
        # row with a different naming convention cannot silently pass.
        peers = known.locator("xpath=../tr[td and not(.//tr)]").filter(
            has_not_text=re.compile(
                r"Model Number|^\s*(?:Suffix\s*:|(?:Main|Addco) suffix |SM\s*List)"
            )
        )
        records = known.or_(peers)
        ordered = labels.or_(records).and_(settled)
        lines = [
            " ".join(text.split()) for text in ordered.all_inner_texts() if text.strip()
        ]
        return self._compare(lines, expected, stage, preview is not None)

    @staticmethod
    def _compare(
        lines: list[str], expected: tuple[Section, ...], stage: str, preview: bool
    ) -> tuple[Section, ...]:
        position = 0

        def take(wanted: str, context: str, alternative: str = "") -> str:
            nonlocal position
            actual = lines[position] if position < len(lines) else "<missing>"
            if actual != wanted and not (alternative and actual == alternative):
                raise AssertionError(
                    f"{stage}, {context}, entry {position + 1}: "
                    f"expected {wanted!r}, found {actual!r}"
                )
            position += 1
            return actual

        captured = []
        for section in expected:
            brand = section.brand
            if position < len(lines):
                lines[position] = re.sub(r"^\{Brand Name\}\s*", "", lines[position])
            if not preview or (position < len(lines) and " Brand " in lines[position]):
                take(brand, "section order")
            header = take(section.header, brand)
            models = []
            for row in section.models:
                # Certificates can omit the internal main-model reference on Addco rows.
                short = " ".join(row[-2:]) if preview and len(row) == 3 else ""
                actual = take(" ".join(row), brand, short)
                models.append((*row[:-1], actual.split(row[-2], 1)[1].strip()))
            footer = header.replace(" Header ", " Footer ")
            footer_seen = position < len(lines) and " Footer " in lines[position]
            if footer_seen:
                take(footer, brand)
            blocks = []
            for suffix in section.suffixes:
                label = take(suffix.name, brand)
                if position < len(lines) and " suffix description " in lines[position]:
                    take(suffix.description, f"{brand} / {label} description")
                rows = []
                for key, value in suffix.rows:
                    actual = take(f"{key} {value}", f"{brand} / {label}")
                    rows.append(tuple(actual.split(" ", 1)))
                blocks.append(replace(suffix, name=label, rows=tuple(rows)))
            if not footer_seen and position < len(lines) and " Footer " in lines[position]:
                take(footer, brand)
            captured.append(Section(brand, header, tuple(models), tuple(blocks)))
        if position != len(lines):
            raise AssertionError(f"{stage}: unexpected extra entries {lines[position:]!r}")
        LOGGER.info("%s verified %d ordered entries", stage, position)
        return tuple(captured)
