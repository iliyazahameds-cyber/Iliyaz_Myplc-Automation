"""Page objects for the Mexico Type 1 application and its File Details."""

from __future__ import annotations

import logging
import re
import shutil
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from openpyxl import load_workbook
from playwright.sync_api import Locator, TimeoutError as PlaywrightTimeoutError, expect

from mtplc.pages.file_details_page import FileDetailsPage
from mtplc.pages.new_additional_company_page import AdditionalCompanyApplicationDetailsPage
from mtplc.support.random_data import rng


LOGGER = logging.getLogger(__name__)
TYPE = "Type 1"
ENGLISH = ("Model Number", "Brand", "Model Name")
SPANISH = ("Número de Modelo", "Marca", "Nombre de Modelo")
ModelRows = tuple[tuple[str, ...], ...]


def clean(value: object) -> str:
    return " ".join(str(value if value is not None else "").split())


def model_table(scope: Locator, columns: tuple[str, ...]) -> Locator:
    header = scope.page.locator("thead").get_by_text(columns[0], exact=True)
    return scope.get_by_role("table").filter(has=header).and_(
        scope.page.locator("table:not(:has(table)):visible")
    )


def model_rows(
    scope: Locator, columns: tuple[str, ...], *, optional_empty: tuple[str, ...] = (),
) -> ModelRows:
    tables = model_table(scope, columns)
    expect(tables.first, f"Table with {columns[0]} column").to_be_visible()
    result = []
    for table in tables.all():
        header = table.locator("thead tr").filter(has=scope.page.get_by_text(columns[0], exact=True))
        headers = [clean(text) for text in header.locator("th, td").all_inner_texts()]
        missing = [column for column in columns if column not in headers and column not in optional_empty]
        assert not missing, f"Missing model columns {missing!r}. Found {headers!r}"
        indices = [headers.index(column) if column in headers else None for column in columns]
        last_index = max(index for index in indices if index is not None)
        for row in table.locator("tbody > tr:visible").all():
            cells = row.get_by_role("cell").all_inner_texts()
            if not cells:
                continue
            assert len(cells) > last_index, f"Incomplete model row: {cells!r}"
            result.append(tuple(clean(cells[index]) if index is not None else "" for index in indices))
    return tuple(result)


@dataclass(frozen=True)
class MexicoWorkbook:
    english: ModelRows
    spanish: ModelRows

    @classmethod
    def read(cls, source: Path) -> MexicoWorkbook:
        workbook = load_workbook(source, read_only=True, data_only=True)
        try:
            sheet = workbook["Product Data"]
            rows = sheet.values
            headings = tuple(clean(value) for value in next(rows))
            indices = tuple(headings.index(name) for name in (*ENGLISH, *SPANISH))
            data = [
                tuple(clean(row[index]) for index in indices)
                for row in rows if clean(row[indices[0]])
            ]
        finally:
            workbook.close()
        for offset, language in ((0, "English"), (3, "Spanish")):
            numbers = [row[offset] for row in data]
            assert numbers and all(numbers), f"Missing {language} workbook model numbers"
            assert len(numbers) == len(set(numbers)), f"Duplicate {language} model numbers: {numbers!r}"
        return cls(tuple(row[:3] for row in data), tuple(row[3:] for row in data))

    @staticmethod
    def copy_for_application(source: Path, destination: Path, client: str, number: str) -> Path:
        safe_client = re.sub(r'[<>:"/\\|?*]', "_", client)
        assert safe_client and re.fullmatch(r"P-\d+", number), (client, number)
        target = destination / f"{safe_client}_{number}.xlsx"
        return Path(shutil.copy2(source, target))


def field(scope: Locator, label: str) -> Locator:
    caption = scope.get_by_text(re.compile(rf"^\s*{re.escape(label)}\s*:\s*$")).and_(
        scope.page.locator(":visible")
    )
    # MyPLC renders summary captions and values as neighboring columns.
    return caption.locator(
        "xpath=ancestor-or-self::*[following-sibling::*[normalize-space()]][1]"
        "/following-sibling::*[normalize-space()][1]"
    ).and_(scope.page.locator(":visible"))


def field_text(scope: Locator, label: str) -> str:
    value = field(scope, label)
    expect(value, f"{label} value").to_be_visible()
    return clean(value.inner_text())


def field_entries(scope: Locator, label: str) -> tuple[str, ...]:
    value = field(scope, label)
    expect(value, f"{label} values").to_be_visible()
    lines = re.split(r"\n|;|,\s+(?=[A-Z]{2,}\s)", value.inner_text())
    return tuple(sorted(clean(line) for line in lines if clean(line)))


def standard_identifier(value: str) -> str:
    """Keep the designation through its edition year, before display qualifiers."""
    text = clean(value)
    designation = re.match(r"^(.+?-\d{2,4})(?=$|[\s(/])", text)
    if designation:
        return designation.group(1).casefold()
    return re.split(r"\s*\((?:R\d{4}|Superseded|Harmonized)\b", text, maxsplit=1, flags=re.I)[0].strip().casefold()


class MXApplicationType1Page(AdditionalCompanyApplicationDetailsPage):
    """Reuse the application lifecycle and add Mexico certificate interactions."""

    def client_name(self, number: str) -> str:
        header = self.page.locator("#applicationHeader")
        expect(header.get_by_text("Mexico", exact=True).and_(self.page.locator(":visible"))).to_be_visible()
        title = re.compile(rf"^Applications#\s*{re.escape(number)}\b")
        expect(header.get_by_role("heading", name=title)).to_be_visible()
        client = header.get_by_role("link").and_(self.page.locator('a[href*="/admin/clients#/details/"]:visible'))
        expect(client, "Client link in the application header").to_be_visible()
        name = clean(client.inner_text())
        assert name, "The application header did not display a client name"
        return name

    def open_for_review(self, application_id: str) -> None:
        self.goto(f"admin/applications/mexico#/details/{application_id}/details/")
        expect(self.application_status_heading()).to_be_visible()
        self._wait_for_application_update()

    def complete_initial_application_setup(self) -> None:
        self._assign_and_verify("Product Code", "Assign Product Code", self._assign_random_product_code)
        self._assign_received_date()
        self._assign_random_engineer()
        self._assign_and_verify("Testing Lab", "Assign Testing Lab", self._assign_random_testing_lab)

    def _assign_and_verify(self, label: str, placeholder: str, assign: Callable[..., str | None]) -> None:
        rejected: set[str] = set()
        scope = self.page.locator("body")
        for _ in range(3):
            selected = assign(excluded_options=frozenset(rejected))
            self.page.reload(wait_until="domcontentloaded")
            self._wait_for_application_update()
            actual = field_text(scope, label)
            if actual and actual != placeholder:
                LOGGER.info("Saved %s: %s", label, actual)
                return
            assert selected, f"{label} was not assigned: {actual!r}"
            rejected.add(selected)
            LOGGER.warning("%s choice %r did not persist after reload", label, selected)
        raise AssertionError(f"Could not save {label} after three choices: {sorted(rejected)!r}")

    def add_random_recognitions(self) -> tuple[str, ...]:
        label = "Additional Recognition(s)"
        scope = self.page.locator("body")
        add = field(scope, label).get_by_text("Add Additional Recognition(s)", exact=True)
        dialog = self.page.get_by_role("dialog").filter(
            has=self.page.get_by_role("heading", name=re.compile(r"^Additional Recognition\(s\)"))
        )
        selector = dialog.get_by_role("button", name="Select Additional Recognition", exact=True)
        save = dialog.get_by_text("Save", exact=True).and_(
            self.page.locator('button[ng-click="marmc.saveAdditionalRecognitions()"]')
        )
        options = dialog.get_by_role("option").or_(
            dialog.locator(".dropdown-menu:visible li > a, .dropdown-menu:visible li > button")
        ).and_(self.page.locator(
            ":visible:not(.disabled, .disabled *, [aria-disabled=true], [aria-disabled=true] *)"
        ))
        rejected: set[str] = set()

        for _ in range(3):
            add.click()
            expect(dialog).to_be_visible()
            selected: dict[str, str] = {}
            for _ in range(2):
                selector.click()
                self._wait_for_application_update()
                if not selected:
                    expect(options.first, "Selectable Additional Recognitions").to_be_visible()
                choices = {}
                for option in options.all():
                    name = clean(option.inner_text())
                    identifier = standard_identifier(name)
                    if identifier and identifier not in rejected and identifier not in selected and option.is_enabled():
                        choices[identifier] = (name, option)
                if not choices:
                    selector.click()
                    break
                identifier = rng.choice(list(choices))
                name, choice = choices[identifier]
                choice.click()
                expect(dialog.get_by_role("cell", name=name, exact=True), f"Selected recognition {name}").to_be_visible()
                selected[identifier] = name

            assert selected, f"No eligible Additional Recognitions remain. Rejected: {sorted(rejected)!r}"
            expect(save, "Additional Recognitions Save button").to_be_visible()
            expect(save, "Additional Recognitions Save button").to_be_enabled()
            save.click()
            self._wait_for_application_update()
            self.page.reload(wait_until="domcontentloaded")
            self._wait_for_application_update()
            if field_text(scope, label) != "Add Additional Recognition(s)":
                return tuple(selected.values())
            LOGGER.warning("Recognition choices %s did not persist after reload", tuple(selected.values()))
            rejected.update(selected)

        raise AssertionError(f"Could not save Additional Recognitions after three attempts: {sorted(rejected)!r}")

    def click_manage_models(self) -> None:
        self.page.get_by_text("Manage Models", exact=True).and_(
            self.page.locator("button:visible")
        ).click()

    def _model_row(self, number: str) -> Locator:
        # MX grids can show the same model number in English and Spanish cells.
        sections = self.page.locator("div[id^='model-section-section-']:not(.ng-enter, .ng-leave):visible")
        return sections.get_by_role("row").filter(
            has=self.page.get_by_role("cell", name=number, exact=True)
        )

    def is_model_uploaded(self, model_number: str) -> bool:
        expect(self._model_row(model_number), f"Uploaded model {model_number}").to_have_count(1)
        return True

    def validate_upload_success(self, expected_model_number: str | None = None) -> None:
        super().validate_upload_success()
        if expected_model_number:
            self.is_model_uploaded(expected_model_number)

    def validate_model_recommendable(self, model_number: str) -> None:
        row = self._model_row(model_number)
        expect(row, f"Model row for {model_number}").to_have_count(1)
        header = row.locator("xpath=ancestor::table[1]").locator("thead tr").filter(
            has=self.page.get_by_text("List", exact=True)
        )
        headers = [clean(text) for text in header.locator("th, td").all_inner_texts()]
        assert headers.count("List") == 1, f"{model_number}: expected one List column, found {headers!r}"
        radio = row.get_by_role("cell").nth(headers.index("List")).get_by_role("radio")
        expect(radio, f"List recommendation for {model_number}").to_be_checked()

    def _certificate_type_controls(self) -> tuple[Locator, Locator]:
        self.page.get_by_text("Certificate Details", exact=True).and_(
            self.page.locator(":visible")
        ).click()
        label = self.page.get_by_text("Mexico Certification Type:", exact=True).and_(
            self.page.locator(":visible")
        )
        expect(label).to_be_visible()
        panel = label.locator("xpath=ancestor::form[1]")
        selector = panel.get_by_role(
            "button", name=re.compile(r"^(?:Not Set|Type [1-4])$")
        )
        return panel, selector

    def save_type_1(self) -> None:
        panel, selector = self._certificate_type_controls()
        expect(selector).to_be_visible()
        if clean(selector.inner_text()) != TYPE:
            selector.click()
            panel.get_by_text(TYPE, exact=True).and_(self.page.locator(":visible")).click()
        expect(selector).to_have_text(TYPE)
        panel.get_by_text("Save", exact=True).and_(self.page.locator("button:visible")).click()
        expect(self.page.get_by_text("Certificate details updated.", exact=True)).to_be_visible()
        self.page.reload(wait_until="domcontentloaded")
        self.verify_type_1()

    def verify_type_1(self) -> None:
        _, selector = self._certificate_type_controls()
        expect(selector, "Saved Mexico Certification Type").to_have_text(TYPE)

    def _accept_application_validation_override_if_present(self) -> bool:
        dialog = self.page.get_by_role("dialog").filter(
            has=self.page.get_by_role("heading", name=re.compile(r"^Application Validations Override\b"))
        )
        try:
            dialog.wait_for(state="visible", timeout=5_000)
        except PlaywrightTimeoutError:
            return False
        text = clean(dialog.inner_text())
        warning = re.search(
            r"Following validations are violated on this application:\s*(.*?)\s*"
            r"Are you sure you want to continue\?", text, re.I
        )
        allowed = "New applications must include at least one manufacturing location."
        assert warning and warning.group(1) == allowed, f"Unexpected application validation: {text}"
        dialog.get_by_role("button", name="Yes", exact=True).click()
        expect(dialog).to_be_hidden()
        return True

    def preview_models(self, application_id: str) -> Locator:
        self.open_certificate_preview(application_id)
        self._accept_application_validation_override_if_present()
        dialog = self._certificate_preview_dialog()
        tab = dialog.get_by_role("tab", name="Preview Certificate", exact=True).or_(
            dialog.locator("li").get_by_text("Preview Certificate", exact=True)
        )
        tab.click()
        return dialog.locator("#fullCertificatePreview:visible")


class MXFileType1Page(FileDetailsPage):
    def file_heading(self) -> Locator:
        return self.page.get_by_role("heading", name=re.compile(r"\bMX-\d+\b")).and_(
            self.page.locator(":visible")
        )

    def models(self) -> Locator:
        return self.page.locator(self.MODELS_PANEL)

    def certificate_models(self) -> Locator:
        tab = self.page.get_by_role("tab", name=re.compile(r"^Certificate$", re.I)).or_(
            self.page.locator('a[ng-click="dc.selectTab(\'certificate\')"]:visible')
        )
        tab.click()
        expect(self.page).to_have_url(re.compile(r"#/details/\d+/certificate/?$"))
        return self.page.locator('div.tab-pane[ng-show*="dc.userCanReadCertificates"]:visible')
