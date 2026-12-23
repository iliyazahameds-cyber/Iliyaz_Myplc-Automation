"""Verify Mexico Type 1 from workbook upload through completed File Details."""

from __future__ import annotations

import logging
import re
from calendar import monthrange
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest
from playwright.sync_api import Error as PlaywrightError, Locator, expect

from mtplc.config.settings import settings
from mtplc.pages.file_details_page import FileDetailsPage
from mtplc.pages.model_template_upload_page import ModelTemplateUploadPage
from mtplc.pages.mx_application_flow_model_upload_Type1_page import (
    ENGLISH, SPANISH, MXApplicationType1Page, MXFileType1Page, MexicoWorkbook, ModelRows,
    clean, field_entries, field_text, model_rows, standard_identifier,
)
from mtplc.pages.mx_clients_page import MXClientsPage
from mtplc.support.workflow import Workflow


pytestmark = [pytest.mark.e2e, pytest.mark.roles("vanessa", "engineer")]
LOGGER = logging.getLogger(__name__)
IST = timezone(timedelta(hours=5, minutes=30), "IST")
SOURCE = Path(__file__).resolve().parents[1] / "data" / "Mexico Template-applicationno..xlsx"
STEPS = (
    "Vanessa creates an MX application and saves randomized setup data",
    "Vanessa uploads the workbook and saves Certification Type 1",
    "Anish creates the Write Up, recommends all models and moves to List",
    "Vanessa lists the application and compares Certificate Preview",
    "Vanessa completes the application and verifies the certificate PDF",
    "Validate File Details fields, Models and Certificate, then verify after refresh",
)


class Validation:
    def __init__(self, workflow: Workflow) -> None:
        self.workflow = workflow
        self.errors: list[str] = []

    @contextmanager
    def check(self, label: str) -> Iterator[None]:
        try:
            yield
        except (AssertionError, PlaywrightError) as exc:
            details = str(exc).strip().splitlines()
            message = f"{label} - {details[0]}" if details else f"{label} failed"
            self.errors.append(message)
            self.workflow.note_failure(message)
            LOGGER.error("%s: %s", label, exc)
        else:
            LOGGER.info("%s passed", label)

    def finish(self) -> None:
        if self.errors:
            pytest.fail("\n".join(self.errors), pytrace=False)


def expiration(effective: date) -> date:
    year = effective.year + 1
    anniversary = effective.replace(year=year, day=min(effective.day, monthrange(year, effective.month)[1]))
    return anniversary - timedelta(days=1)


def equal(actual: object, expected: object) -> None:
    assert actual == expected, f"expected {expected!r}, actual {actual!r}"


def recognitions(scope: Locator, label: str) -> tuple[str, ...]:
    return tuple(
        value for value in field_entries(scope, label)
        if not re.fullmatch(r"Add Additional Recognitions?(?:\(s\))?", value, re.I)
    )


def compare_designations(actual: tuple[str, ...], expected: tuple[str, ...]) -> None:
    actual_ids = sorted(map(standard_identifier, actual))
    expected_ids = sorted(map(standard_identifier, expected))
    assert actual_ids == expected_ids, (
        f"expected {expected_ids!r} from {expected!r}, actual {actual_ids!r} from {actual!r}"
    )


def check_models(
    validation: Validation, scope: Locator, label: str, columns: tuple[str, ...], expected: ModelRows,
) -> None:
    # Certificates can omit the brand column when the localized workbook has no brands.
    empty_brand = (columns[1],) if all(not row[1] for row in expected) else ()
    with validation.check(f"{label} model rows, count and order"):
        actual = model_rows(scope, columns, optional_empty=empty_brand)
        equal(len(actual), len(expected))
        equal(actual, expected)


def check_file_header(
    validation: Validation, file: MXFileType1Page, header_expected: dict[str, str],
    standards: tuple[str, ...], expected_recognitions: tuple[str, ...], number: str, stage: str,
) -> None:
    scope = file.page.locator("body")
    heading = file.file_heading()
    actual = None
    with validation.check(f"{stage} heading visible"):
        expect(heading).to_be_visible()
        actual = clean(heading.inner_text())
    if actual is not None:
        parts = (actual.split() + [""] * 4)[:4]
        for field_name, index, expected in (("country", 0, "Mexico"), ("number", 1, number), ("type", 3, "Type1")):
            with validation.check(f"{stage} {field_name}"):
                equal(parts[index], expected)
        with validation.check(f"{stage} heading format"):
            equal(actual, f"Mexico {number} — Type1")
    for label, expected in header_expected.items():
        with validation.check(f"{stage} {label}"):
            equal(field_text(scope, label), expected)
    for label in ("Current standard(s)", "File Standard(s)"):
        with validation.check(f"{stage} {label}"):
            compare_designations(field_entries(scope, label), standards)
    with validation.check(f"{stage} Additional Recognitions"):
        actual = recognitions(scope, "Additional Recognitions")
        expected_ids = sorted(map(standard_identifier, expected_recognitions))
        actual_ids = sorted(map(standard_identifier, actual))
        reason = (
            "Additional Recognitions saved on the application were missing from File Details."
            if not actual
            else "Additional Recognitions on File Details differed from the saved application values."
        )
        assert actual_ids == expected_ids, (
            f"{reason} "
            f"Expected {', '.join(expected_recognitions) or 'none'}. "
            f"Displayed {', '.join(actual) or 'none'}."
        )


@pytest.mark.regression
def test_mx_application_flow_model_upload_type1(page, auth, workflow, tmp_path: Path) -> None:
    expected = MexicoWorkbook.read(SOURCE)
    model_numbers = tuple(row[0] for row in expected.english)
    validation = Validation(workflow)
    details = MXApplicationType1Page(page)
    file = MXFileType1Page(page)
    application_scope = page.locator("body")
    app_models = page.locator("div[id^='model-section-section-']:not(.ng-enter, .ng-leave):visible")
    workflow.begin("Mexico Certification Type 1 with model workbook", STEPS)

    with workflow.step(1):
        auth.login_as("vanessa")
        clients = MXClientsPage(page)
        clients.open_client_applications(settings.client_id("mexico"))
        application_id = clients.start_new_mx_file_application()
        number = f"P-{application_id}"
        workflow.note("application_number", number)
        details.validate_application_details(application_id)
        details.complete_initial_application_setup()
        selected_recognitions = details.add_random_recognitions()
        client = details.client_name(number)
        products = {label: field_text(application_scope, label) for label in ("Product Code", "Product Description")}
        assert all(products.values()), f"Incomplete product details: {products!r}"
        standards = field_entries(application_scope, "Application Standard(s)")
        assert standards and "Assign Standard(s)" not in standards, (
            f"No application standards for product {products['Product Code']!r}: {standards!r}"
        )
        saved_recognitions = recognitions(application_scope, "Additional Recognition(s)")
        compare_designations(saved_recognitions, selected_recognitions)
        LOGGER.info("Saved application recognitions before upload: %s", saved_recognitions)
        received = field_text(application_scope, "Received Date")
        lab = field_text(application_scope, "Testing Lab")
        file_link = page.locator(FileDetailsPage.APPLICATION_FILE_LINK)
        expect(file_link).to_have_text(re.compile(r"^\s*MX-\d+\s*$"))
        file_number = clean(file_link.inner_text())
        workflow.note("product_code", products["Product Code"])
        workflow.note("testing_lab", lab)
        workflow.note("additional_recognitions", ", ".join(saved_recognitions))
        LOGGER.info("Application %s, client %s, received %s, lab %s", number, client, received, lab)

    with workflow.step(2):
        generated = expected.copy_for_application(SOURCE, tmp_path, client, number)
        workflow.note("model_template_path", str(generated))
        workflow.note("model_number_summary", ", ".join(model_numbers))
        details.click_models_tab()
        ModelTemplateUploadPage(page).upload_workbook_and_verify_models(details, generated, model_numbers)
        equal(model_rows(app_models, ENGLISH), expected.english)
        equal(model_rows(app_models, SPANISH), expected.spanish)
        details.save_type_1()

    with workflow.step(3):
        auth.switch_to("engineer")
        details.open_for_review(application_id)
        details.click_action_items_tab()
        details.create_write_up_action_item()
        page.reload(wait_until="domcontentloaded")
        details.click_action_items_tab()
        details.validate_write_up_action_item()
        details.click_models_tab()
        details.list_all_unrecommended_models(model_numbers)
        for status in ("Second-Review", "List"):
            details.change_application_status(status)
            expect(details.application_status_value(), f"Application status {status}").to_have_text(status)

    with workflow.step(4):
        auth.switch_to("vanessa")
        page.goto(settings.application_details_url(application_id), wait_until="domcontentloaded")
        details.validate_application_details(application_id)
        expect(details.application_status_value()).to_have_text("List")
        details.verify_type_1()
        details.wait_until_list_action_enabled()
        details.list_application()
        preview = None
        with validation.check("Certificate Preview navigation"):
            preview = details.preview_models(application_id)
            expect(preview).to_be_visible()
        if preview is not None:
            with validation.check("Certificate Preview Type 1"):
                expect(preview.get_by_text(re.compile(r"\b(?:Tipo|Type)\s+(?:I|1)\b")).first).to_be_visible()
            check_models(validation, preview, "Certificate Preview", SPANISH, expected.spanish)

    with workflow.step(5):
        pdf = details.complete_application(Path("reports/application-completion"), application_id)
        details.wait_for_application_completion()
        completed_on = datetime.now(IST).date()
        assert pdf.is_file(), f"Certificate PDF missing: {pdf}"
        page.goto(settings.application_details_url(application_id), wait_until="domcontentloaded")
        details.validate_application_details(application_id)
        expect(details.application_status_value()).to_have_text("Complete")
        workflow.note("file_number", file_number)

    with workflow.step(6):
        with validation.check("Associated File number"):
            equal(file.open_from_application(), file_number)
        if "/admin/projects#" in page.url:
            attributes = {
                **products,
                "Created Date": completed_on.strftime("%m/%d/%Y"),
                "Revised Date": "Assign Date",
                "Effective Date": completed_on.strftime("%m/%d/%Y"),
                "Expiration Date": expiration(completed_on).strftime("%m/%d/%Y"),
            }
            check_file_header(validation, file, attributes, standards, saved_recognitions, file_number, "File Details")
            with validation.check("File Details Revised Date action"):
                expect(page.get_by_text("Assign Date", exact=True).and_(page.locator(":visible"))).to_be_visible()
            with validation.check("File Details Models navigation"):
                file.click_models_tab()
            check_models(validation, file.models(), "File Details", ENGLISH, expected.english)
            check_models(validation, file.models(), "File Details", SPANISH, expected.spanish)
            certificate = None
            with validation.check("File Details Certificate navigation"):
                certificate = file.certificate_models()
            if certificate is not None:
                check_models(validation, certificate, "File Details Certificate", SPANISH, expected.spanish)
            with validation.check("File Details refresh"):
                page.reload(wait_until="domcontentloaded")
                expect(file.file_heading()).to_be_visible()
            check_file_header(validation, file, attributes, standards, saved_recognitions, file_number, "Refreshed File")
            with validation.check("Refreshed File Models navigation"):
                file.click_models_tab()
            check_models(validation, file.models(), "Refreshed File", ENGLISH, expected.english)
            check_models(validation, file.models(), "Refreshed File", SPANISH, expected.spanish)
        validation.finish()
