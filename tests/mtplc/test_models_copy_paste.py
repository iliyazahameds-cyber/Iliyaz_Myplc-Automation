"""End-to-end test for copying and pasting multiple model rows."""

from __future__ import annotations

from pathlib import Path

import pytest

from mtplc.config.settings import settings
from mtplc.pages.application_details_page import ApplicationDetailsPage
from mtplc.pages.applications_page import ApplicationsPage
from mtplc.pages.clients_page import ClientsPage
from mtplc.pages.file_details_page import FileDetailsPage
from mtplc.pages.launch_page import LaunchPage
from mtplc.pages.login_page import LoginPage
from mtplc.pages.logout_page import LogoutPage
from mtplc.pages.models_add_section_page import ModelsAddSectionPage
from mtplc.pages.models_bulk_paste_page import ModelsBulkPastePage
from mtplc.support.workflow import record_workflow_step as _record_workflow_step
from mtplc.support.workflow import start_workflow_step as _start_workflow_step


pytestmark = [pytest.mark.e2e, pytest.mark.roles("vanessa", "engineer", "admin")]


SCENARIO_NAME = "Copy and Paste Multiple Models, Then Complete Application"

MODEL_ROWS = [
    ("HY-1202", "Walk-in Air-jetted Bathtub"),
    ("HY-1203", "Walk-in Air-jetted Bathtub"),
    ("HY-1204", "Walk-in Air-jetted Bathtub"),
    ("HY-1205", "Walk-in Air-jetted Bathtub"),
    ("HY-1206", "Walk-in Air-jetted Bathtub"),
]

MODEL_NUMBERS = tuple(model_number for model_number, _ in MODEL_ROWS)

SCENARIO_STEPS = [
    "Vanessa: log in successfully",
    "Vanessa: create a cUPC application and complete initial setup",
    "Vanessa: create a model section",
    "Vanessa: paste five model and description rows, then save",
    "Vanessa: log out successfully",
    "Anish.Desai: log in successfully",
    "Anish.Desai: reopen the same application and verify its details",
    "Anish.Desai: list all five models",
    "Anish.Desai: create and verify the Write Up Action Item",
    "Anish.Desai: change application status to List and save",
    "Anish.Desai: reload and wait until the List action is enabled",
    "Anish.Desai: confirm List and accept confirmation dialogs",
    "Anish.Desai: verify all five models in Certificate Preview",
    "Anish.Desai: complete the application and verify the PDF and redirect",
    "Anish.Desai: log out after completing the application",
    "R&T Plumbing Certification Admin: log in successfully",
    "Admin: reopen the application and open its associated File",
    "Admin: verify all five model numbers in File Models",
    "Admin: log out successfully",
]


def _capture_file_models_screenshot(
    page,
    request: pytest.FixtureRequest,
    application_id: str,
) -> Path:
    """Capture a screenshot of the File Models tab."""
    screenshot_dir = Path("reports/screenshots/model_copy_paste")
    screenshot_dir.mkdir(parents=True, exist_ok=True)

    screenshot_path = (
        screenshot_dir / f"{application_id}_file_models.png"
    ).resolve()

    page.screenshot(path=str(screenshot_path), full_page=True)
    request.node.user_properties.append(
        ("workflow_step_screenshot", f"18::{screenshot_path}")
    )
    return screenshot_path


@pytest.mark.regression
def test_create_application_models_copy_paste_and_complete(
    page,
    request: pytest.FixtureRequest,
) -> None:
    """Create an application, paste five models, complete, and verify File."""
    request.node.user_properties.append(
        ("workflow_scenario_name", SCENARIO_NAME)
    )
    request.node.user_properties.append(
        ("workflow_scenario_steps", SCENARIO_STEPS)
    )
    request.node.user_properties.append(
        ("model_number_summary", ", ".join(MODEL_NUMBERS))
    )

    launch_page = LaunchPage(page)
    login_page = LoginPage(page)
    clients_page = ClientsPage(page)
    logout_page = LogoutPage(page)

    # Phase 1: Vanessa logs in and creates the application.
    _start_workflow_step(request, 1)
    launch_page.open()
    login_page.validate_login_page()

    username, password = settings.credentials_for("vanessa")
    login_page.login(username=username, password=password)
    login_page.wait_for_login_navigation()
    login_page.validate_successful_login()
    _record_workflow_step(request, 1)

    _start_workflow_step(request, 2)
    clients_page.open_client_applications(settings.client_id("cupc"))
    application_id = clients_page.start_new_file_application()

    request.node.user_properties.append(
        ("application_number", f"P-{application_id}")
    )

    details_page = ApplicationDetailsPage(page)
    details_page.validate_application_details(application_id)
    details_page.complete_initial_application_setup()
    _record_workflow_step(request, 2)

    # Create the section, leaving its first model row ready for input.
    _start_workflow_step(request, 3)
    models_page = ModelsAddSectionPage(page)
    models_page.open_add_section()
    models_page.fill_and_save_section(
        brand_name="Copy Paste Model Brand",
        section_header="Models added by copy and paste",
        section_footer="Copy paste scenario footer",
    )
    _record_workflow_step(request, 3)

    # Paste and verify the five model rows, then save them.
    _start_workflow_step(request, 4)
    bulk_paste_page = ModelsBulkPastePage(page)
    bulk_paste_page.paste_model_rows(MODEL_ROWS)

    applications_page = ApplicationsPage(page)
    applications_page.click_save()
    applications_page.confirm_save()
    applications_page.validate_models_update_success()
    _record_workflow_step(request, 4)

    # Phase 2: Anish.Desai reviews and completes the application.
    _start_workflow_step(request, 5)
    logout_page.click_logout()
    page.locator(LoginPage.USERNAME).wait_for(
        state="visible",
        timeout=30000,
    )
    _record_workflow_step(request, 5)

    _start_workflow_step(request, 6)
    launch_page.open()
    login_page.validate_login_page()

    username, password = settings.credentials_for("engineer")
    login_page.login(username=username, password=password)
    login_page.wait_for_login_navigation()
    login_page.validate_successful_login()
    _record_workflow_step(request, 6)

    _start_workflow_step(request, 7)
    page.goto(
        settings.application_details_url(application_id),
        wait_until="domcontentloaded",
        timeout=60000,
    )

    details_page = ApplicationDetailsPage(page)
    details_page.validate_application_details(application_id)
    _record_workflow_step(request, 7)

    _start_workflow_step(request, 8)
    details_page.click_models_tab()
    details_page.list_all_unrecommended_models(MODEL_NUMBERS)
    _record_workflow_step(request, 8)

    _start_workflow_step(request, 9)
    details_page.click_action_items_tab()
    details_page.create_write_up_action_item()
    details_page.validate_write_up_action_item()
    _record_workflow_step(request, 9)

    _start_workflow_step(request, 10)
    details_page.change_application_status("List")
    _record_workflow_step(request, 10)

    _start_workflow_step(request, 11)
    details_page.reload_application_details()
    details_page.wait_until_list_action_enabled()
    _record_workflow_step(request, 11)

    _start_workflow_step(request, 12)
    details_page.list_application()
    _record_workflow_step(request, 12)

    _start_workflow_step(request, 13)
    details_page.open_certificate_preview(application_id)
    details_page.validate_models_in_certificate_preview(MODEL_NUMBERS)
    _record_workflow_step(request, 13)

    _start_workflow_step(request, 14)
    pdf_path = details_page.complete_application(
        download_directory=Path("reports/downloads"),
        application_id=application_id,
    )
    details_page.wait_for_application_completion()
    assert pdf_path.is_file(), f"Completion PDF was not saved: {pdf_path}"
    _record_workflow_step(request, 14)

    # Phase 3: Admin verifies all five model numbers in the associated File.
    _start_workflow_step(request, 15)
    logout_page.click_logout()
    page.locator(LoginPage.USERNAME).wait_for(
        state="visible",
        timeout=30000,
    )
    login_page.validate_login_page()
    _record_workflow_step(request, 15)

    _start_workflow_step(request, 16)
    launch_page.open()
    login_page.validate_login_page()

    username, password = settings.credentials_for("admin")
    login_page.login(username=username, password=password)
    login_page.wait_for_login_navigation()
    login_page.validate_successful_login()
    _record_workflow_step(request, 16)

    _start_workflow_step(request, 17)
    page.goto(
        settings.application_details_url(application_id),
        wait_until="domcontentloaded",
        timeout=60000,
    )

    details_page = ApplicationDetailsPage(page)
    details_page.validate_application_details(application_id)

    file_page = FileDetailsPage(page)
    file_page.open_from_application()
    _record_workflow_step(request, 17)

    _start_workflow_step(request, 18)
    file_page.click_models_tab()
    file_page.validate_model_numbers_visible(MODEL_NUMBERS)
    _capture_file_models_screenshot(page, request, application_id)
    _record_workflow_step(request, 18)

    _start_workflow_step(request, 19)
    logout_page.click_logout()
    page.locator(LoginPage.USERNAME).wait_for(
        state="visible",
        timeout=30000,
    )
    login_page.validate_login_page()
    _record_workflow_step(request, 19)