"""End-to-end certificate PDF, File Certificate, and public PLD verification."""

from __future__ import annotations

import secrets
import time
from pathlib import Path

import pytest

from mtplc.config.settings import settings
from mtplc.pages.application_details_page import ApplicationDetailsPage
from mtplc.pages.applications_page import ApplicationsPage
from mtplc.pages.clients_page import ClientsPage
from mtplc.pages.file_certificate_verification_page import (
    FileCertificateVerificationPage,
)
from mtplc.pages.file_details_page import FileDetailsPage
from mtplc.pages.launch_page import LaunchPage
from mtplc.pages.login_page import LoginPage
from mtplc.pages.logout_page import LogoutPage
from mtplc.pages.models_add_section_page import ModelsAddSectionPage
from mtplc.pages.models_bulk_paste_page import ModelsBulkPastePage


SCENARIO_NAME = "Certificates_Verification_PDF"

MODEL_NUMBER_BASE = secrets.randbelow(90000) + 10000
MODEL_ROWS = [
    (
        f"HY-{MODEL_NUMBER_BASE + offset}",
        "Walk-in Air-jetted Bathtub",
    )
    for offset in range(5)
]

MODEL_NUMBERS = tuple(
    model_number for model_number, _ in MODEL_ROWS
)

SCENARIO_STEPS = [
    "Vanessa: log in successfully",
    "Vanessa: create a cUPC application and complete initial setup",
    "Vanessa: create a model section",
    "Vanessa: paste and save five model rows",
    "Anish.Desai: log in and reopen the application",
    "Anish.Desai: list all five models and set Staff Recommendation to List",
    "Anish.Desai: create and verify the Write Up Action Item",
    "Anish.Desai: change the application status to List",
    "Anish.Desai: confirm List and accept confirmation dialogs",
    "Anish.Desai: verify the models in Certificate Preview",
    "Anish.Desai: complete the application and verify the generated PDF",
    "R&T Plumbing Certification Admin: log in",
    "Admin: open the File associated with the application",
    "Admin: verify the five models in File Models",
    "Admin: verify the five models in the File Certificate tab",
    "Admin: open the public PLD certificate using the generated file number",
    "Admin: verify the five models on the public PLD certificate",
]


def _start_step(
    request: pytest.FixtureRequest,
    step_number: int,
) -> None:
    request.node.user_properties.append(
        ("workflow_step_started", step_number)
    )
    request.node.user_properties.append(
        (
            "workflow_step_timing_started",
            f"{step_number}::{time.perf_counter()}",
        )
    )


def _finish_step(
    request: pytest.FixtureRequest,
    step_number: int,
) -> None:
    request.node.user_properties.append(
        ("workflow_step_completed", step_number)
    )
    request.node.user_properties.append(
        (
            "workflow_step_timing_completed",
            f"{step_number}::{time.perf_counter()}",
        )
    )


def _capture_screenshot(
    page,
    request: pytest.FixtureRequest,
    application_id: str,
    step_number: int,
    screenshot_name: str,
) -> Path:
    screenshot_dir = Path("reports/screenshots/Certificates_Verification_PDF")
    screenshot_dir.mkdir(parents=True, exist_ok=True)

    screenshot_path = (
        screenshot_dir / f"{application_id}_{screenshot_name}.png"
    ).resolve()
    page.screenshot(
        path=str(screenshot_path),
        full_page=False,
    )

    request.node.user_properties.append(
        ("workflow_step_screenshot", f"{step_number}::{screenshot_path}")
    )
    return screenshot_path


@pytest.mark.regression
def test_certificates_verification_pdf(
    page,
    request: pytest.FixtureRequest,
) -> None:
    """Create an application, complete it, then verify its File and PLD."""
    request.node.user_properties.append(
        ("workflow_scenario_name", SCENARIO_NAME)
    )
    request.node.user_properties.append(
        ("workflow_scenario_steps", SCENARIO_STEPS)
    )
    request.node.user_properties.append(
        ("model_number_summary", ", ".join(MODEL_NUMBERS))
    )
    request.node.user_properties.append(
        ("workflow_full_size_evidence", True)
    )

    launch_page = LaunchPage(page)
    login_page = LoginPage(page)
    clients_page = ClientsPage(page)
    logout_page = LogoutPage(page)

    # Phase 1: Vanessa creates the application and adds five models.
    _start_step(request, 1)
    launch_page.open()
    login_page.validate_login_page()

    username, password = settings.credentials_for("vanessa")
    login_page.login(username=username, password=password)
    login_page.wait_for_login_navigation()
    login_page.validate_successful_login()
    _finish_step(request, 1)

    _start_step(request, 2)
    clients_page.open_client_applications(ClientsPage.CLIENT_ID)
    application_id = clients_page.start_new_file_application()

    request.node.user_properties.append(
        ("application_number", f"P-{application_id}")
    )

    details_page = ApplicationDetailsPage(page)
    details_page.validate_application_details(application_id)
    details_page.complete_initial_application_setup()
    _finish_step(request, 2)

    _start_step(request, 3)
    models_page = ModelsAddSectionPage(page)
    models_page.open_add_section()
    models_page.fill_and_save_section(
        brand_name="Copy Paste Model Brand",
        section_header="Models added by copy and paste",
        section_footer="Copy paste scenario footer",
    )
    _finish_step(request, 3)

    _start_step(request, 4)
    bulk_paste_page = ModelsBulkPastePage(page)
    bulk_paste_page.paste_model_rows(MODEL_ROWS)

    applications_page = ApplicationsPage(page)
    applications_page.click_save()
    applications_page.confirm_save()
    applications_page.validate_models_update_success()
    _finish_step(request, 4)

    # Phase 2: Anish.Desai lists and completes the application.
    _start_step(request, 5)
    logout_page.click_logout()
    page.locator(LoginPage.USERNAME).wait_for(
        state="visible",
        timeout=30000,
    )

    launch_page.open()
    login_page.validate_login_page()
    username, password = settings.credentials_for("engineer")
    login_page.login(username=username, password=password)
    login_page.wait_for_login_navigation()
    login_page.validate_successful_login()

    page.goto(
        f"{settings.base_url.rstrip('/')}/admin/applications"
        f"#/details/{application_id}/details/",
        wait_until="domcontentloaded",
        timeout=60000,
    )
    details_page = ApplicationDetailsPage(page)
    details_page.validate_application_details(application_id)
    _finish_step(request, 5)

    _start_step(request, 6)
    details_page.click_models_tab()
    details_page.list_all_unrecommended_models(MODEL_NUMBERS)
    details_page.click_details_tab()
    details_page.set_application_recommendation_list()
    _finish_step(request, 6)

    _start_step(request, 7)
    details_page.click_action_items_tab()
    details_page.create_write_up_action_item()
    details_page.validate_write_up_action_item()
    _finish_step(request, 7)

    _start_step(request, 8)
    details_page.change_application_status("List")
    details_page.reload_application_details()
    details_page.wait_until_list_action_enabled()
    _finish_step(request, 8)

    _start_step(request, 9)
    details_page.list_application()
    _finish_step(request, 9)

    _start_step(request, 10)
    details_page.open_certificate_preview(application_id)
    details_page.validate_models_in_certificate_preview(MODEL_NUMBERS)
    _finish_step(request, 10)

    _start_step(request, 11)
    pdf_path = details_page.complete_application(
        download_directory=Path("reports/downloads"),
        application_id=application_id,
    )
    details_page.wait_for_application_completion()

    assert pdf_path.is_file(), (
        f"Completion PDF was not saved: {pdf_path}"
    )
    assert pdf_path.stat().st_size > 0, (
        f"Completion PDF is empty: {pdf_path}"
    )
    _finish_step(request, 11)

    # Phase 3: R&T Plumbing Certification Admin verifies the File and PLD.
    _start_step(request, 12)
    logout_page.click_logout()
    page.locator(LoginPage.USERNAME).wait_for(
        state="visible",
        timeout=30000,
    )

    launch_page.open()
    login_page.validate_login_page()
    username, password = settings.credentials_for("admin")
    login_page.login(username=username, password=password)
    login_page.wait_for_login_navigation()
    login_page.validate_successful_login()
    _finish_step(request, 12)

    _start_step(request, 13)
    page.goto(
        f"{settings.base_url.rstrip('/')}/admin/applications"
        f"#/details/{application_id}/details/",
        wait_until="domcontentloaded",
        timeout=60000,
    )

    details_page = ApplicationDetailsPage(page)
    details_page.validate_application_details(application_id)

    file_page = FileDetailsPage(page)
    file_page.open_from_application()

    certificate_page = FileCertificateVerificationPage(page)
    file_number = certificate_page.get_file_number()
    request.node.user_properties.append(
        ("file_number", file_number)
    )
    _finish_step(request, 13)

    _start_step(request, 14)
    file_page.click_models_tab()
    file_page.validate_model_numbers_visible(MODEL_NUMBERS)
    _capture_screenshot(
        page,
        request,
        application_id,
        14,
        "admin_file_models",
    )
    _finish_step(request, 14)

    _start_step(request, 15)
    certificate_page.verify_admin_certificate_models(MODEL_NUMBERS)
    _capture_screenshot(
        page,
        request,
        application_id,
        15,
        "admin_file_certificate",
    )
    _finish_step(request, 15)

    _start_step(request, 16)
    certificate_page.open_public_pld_certificate(
        base_url=settings.base_url,
        file_number=file_number,
    )
    _finish_step(request, 16)

    _start_step(request, 17)
    certificate_page.verify_public_pld_models(MODEL_NUMBERS)
    _capture_screenshot(
        page,
        request,
        application_id,
        17,
        "public_pld_certificate",
    )
    _finish_step(request, 17)

    # The pytest Playwright page/context is closed by the fixture after the
    # test completes.