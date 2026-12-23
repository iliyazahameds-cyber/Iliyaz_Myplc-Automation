"""Create a Mexico application, upload its model workbook, and complete it."""

from __future__ import annotations

import logging
from pathlib import Path

import pytest
from playwright.sync_api import expect

from mtplc.config.settings import settings
from mtplc.pages.application_details_page import ApplicationDetailsPage
from mtplc.pages.applications_page import ApplicationsPage
from mtplc.pages.file_details_page import FileDetailsPage
from mtplc.pages.launch_page import LaunchPage
from mtplc.pages.login_page import LoginPage
from mtplc.pages.logout_page import LogoutPage
from mtplc.pages.model_template_upload_page import ModelTemplateUploadPage
from mtplc.pages.mx_clients_page import MXClientsPage
from mtplc.flows.auth import login_as_role as _login_as_role
from mtplc.flows.auth import logout as _logout


pytestmark = [pytest.mark.e2e, pytest.mark.roles("vanessa", "engineer", "admin")]


LOGGER = logging.getLogger(__name__)


MODEL_WORKBOOK_PATH = (
    Path(__file__).resolve().parents[1]
    / "data"
    / "ZHEJIANG LONGDA WATER TECHNOLOGIES CO., LTD.-P-255931.xlsx"
)


@pytest.mark.smoke
@pytest.mark.regression
def test_create_mx_application_upload_template_and_complete(
    page,
    request: pytest.FixtureRequest,
) -> None:
    """Create an MX application, upload the workbook, and verify the File."""
    if not MODEL_WORKBOOK_PATH.is_file():
        pytest.fail(
            "Model workbook not found. Check this path and filename: "
            f"{MODEL_WORKBOOK_PATH}"
        )

    launch_page = LaunchPage(page)
    login_page = LoginPage(page)
    applications_page = ApplicationsPage(page)
    details_page = ApplicationDetailsPage(page)
    logout_page = LogoutPage(page)
    model_upload_page = ModelTemplateUploadPage(page)

    # Phase 0: Vanessa creates the application with International → Mexico.
    _login_as_role(launch_page, login_page, "vanessa")

    mx_clients_page = MXClientsPage(page)
    mx_clients_page.open_client_applications(settings.client_id("mexico"))

    application_id = mx_clients_page.start_new_mx_file_application()
    application_number = f"P-{application_id}"

    request.node.user_properties.append(
        ("application_number", application_number)
    )

    metadata = getattr(request.config, "_metadata", None)
    if metadata is not None:
        metadata["Application Number"] = application_number
        metadata["Application Type"] = "MX / Mexico"

    details_page.validate_application_details(application_id)
    details_page.complete_initial_application_setup()
    _logout(logout_page)

    # Copy the source workbook to a filename containing this new app number.
    generated_workbook, model_numbers = (
        model_upload_page.create_application_workbook(
            source_workbook=MODEL_WORKBOOK_PATH,
            application_number=application_number,
        )
    )

    request.node.user_properties.append(
        ("model_template_path", str(generated_workbook))
    )
    request.node.user_properties.append(
        ("model_number_summary", ", ".join(model_numbers))
    )

    # Phase 1: Engineer reopens this application and uploads the workbook.
    _login_as_role(launch_page, login_page, "engineer")

    page.goto(
        settings.application_details_url(application_id),
        wait_until="domcontentloaded",
        timeout=60000,
    )
    details_page.validate_application_details(application_id)

    details_page.click_models_tab()
    model_upload_page.upload_workbook_and_verify_models(
        application_details_page=details_page,
        workbook_path=generated_workbook,
        model_numbers=model_numbers,
    )

    if not details_page.models_are_recommendable(model_numbers):
        details_page.list_all_unrecommended_models(model_numbers)
    else:
        for model_number in model_numbers:
            details_page.validate_model_recommendable(model_number)

    details_page.click_details_tab()
    details_page.set_application_recommendation_list()

    details_page.click_additional_companies_tab()
    details_page.validate_additional_companies()

    _logout(logout_page)

    # Phase 2: Vanessa creates the Action Item and completes the application.
    _login_as_role(launch_page, login_page, "vanessa")

    page.goto(
        settings.application_details_url(application_id),
        wait_until="domcontentloaded",
        timeout=60000,
    )
    details_page.validate_application_details(application_id)

    details_page.click_action_items_tab()
    details_page.create_write_up_action_item()

    # Reload so the saved Action Item is displayed.
    details_page.reload_application_details()
    details_page.click_action_items_tab()
    details_page.validate_write_up_action_item()

    details_page.click_details_tab()
    details_page.change_application_status("List")
    expect(details_page.application_status_value()).to_have_text(
        "List",
        timeout=60000,
    )

    details_page.wait_until_list_action_enabled()
    details_page.list_application()
    expect(details_page.application_status_value()).to_have_text(
        "List",
        timeout=60000,
    )

    details_page.return_to_application_details(application_id)
    expect(details_page.application_status_value()).to_have_text(
        "List",
        timeout=30000,
    )

    pdf_path = details_page.complete_application(
        download_directory=Path("reports/application-completion"),
        application_id=application_id,
    )
    details_page.wait_for_application_completion(timeout=120000)
    assert pdf_path.is_file(), f"Completion PDF was not saved: {pdf_path}"

    _logout(logout_page)

    # Phase 3: Admin verifies completion and the models in the associated File.
    _login_as_role(launch_page, login_page, "admin")

    applications_page.open_application_from_all(application_number)
    details_page.validate_application_details(application_id)

    expect(details_page.application_status_value()).to_have_text(
        "Complete",
        timeout=60000,
    )
    expect(page.locator(".alert-danger:visible")).to_have_count(0)

    file_page = FileDetailsPage(page)
    file_page.open_from_application()
    file_page.click_models_tab()
    file_page.validate_model_numbers_visible(model_numbers)

    _logout(logout_page)