"""End-to-end test for an Additional Company and its models."""

from pathlib import Path

import pytest
from playwright.sync_api import expect

from mtplc.config.settings import settings
from mtplc.pages.additional_company_page import AdditionalCompanyPage
from mtplc.pages.application_details_page import ApplicationDetailsPage
from mtplc.pages.clients_page import ClientsPage
from mtplc.pages.file_details_page import FileDetailsPage
from mtplc.pages.launch_page import LaunchPage
from mtplc.pages.login_page import LoginPage
from mtplc.pages.logout_page import LogoutPage
from mtplc.pages.models_add_section_page import ModelsAddSectionPage
from mtplc.support.random_data import seeded as secrets
from mtplc.support.workflow import record_workflow_step as _record_workflow_step
from mtplc.support.workflow import start_workflow_step as _start_workflow_step


pytestmark = [pytest.mark.e2e, pytest.mark.roles("vanessa", "engineer", "admin")]


SCENARIO_NAME = "Additional Company Model Completion and File Verification"
SCENARIO_STEPS = [
    "Vanessa: log in successfully",
    "Vanessa: create a new cUPC application and complete initial setup",
    "Vanessa: add the main model section and model",
    "Vanessa: verify the main model number",
    "Vanessa: add an Additional Company and its model",
    "Vanessa: log out successfully",
    "Anish.Desai: log in successfully",
    "Anish.Desai: reopen the same application and verify its details",
    "Anish.Desai: list the main model",
    "Anish.Desai: verify and list the Additional Company model",
    "Anish.Desai: create and verify the Write Up Action Item",
    "Anish.Desai: change the application status to List",
    "Anish.Desai: reload and wait until the List action is enabled",
    "Anish.Desai: confirm List and accept confirmation dialogs",
    "Anish.Desai: verify both models in Certificate Preview",
    "Anish.Desai: complete the application and verify the PDF",
    "Anish.Desai: log out after completing the application",
    "R&T Plumbing Certification Admin: log in successfully",
    "Admin: reopen the application and open its associated File",
    "Admin: verify the Additional Company model on the File",
    "R&T Plumbing Certification Admin: log out successfully",
]


def _capture_file_screenshot(
    page,
    request: pytest.FixtureRequest,
    application_id: str,
    file_number: str,
    step_number: int,
) -> Path:
    """Capture the admin File's Additional Company model as PDF evidence."""
    screenshot_dir = Path("reports/screenshots/additional_company_file_admin")
    screenshot_dir.mkdir(parents=True, exist_ok=True)
    screenshot_path = (
        screenshot_dir
        / f"{application_id}_{file_number}_additional_company_model.png"
    ).resolve()
    page.screenshot(path=str(screenshot_path), full_page=True)
    request.node.user_properties.append(
        (
            "workflow_step_screenshot",
            f"{step_number}::{screenshot_path}",
        )
    )
    return screenshot_path


@pytest.mark.smoke
@pytest.mark.regression
def test_create_application_additional_company_and_complete(
    page,
    request: pytest.FixtureRequest,
) -> None:
    """Create a main model and Additional Company model, then complete."""
    request.node.user_properties.append(
        ("workflow_scenario_name", SCENARIO_NAME)
    )
    request.node.user_properties.append(
        ("workflow_scenario_steps", SCENARIO_STEPS)
    )

    launch_page = LaunchPage(page)
    login_page = LoginPage(page)
    clients_page = ClientsPage(page)
    details_page = ApplicationDetailsPage(page)
    logout_page = LogoutPage(page)

    # Phase 1: Vanessa creates the application and main model.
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

    details_page.validate_application_details(application_id)
    details_page.complete_initial_application_setup()
    _record_workflow_step(request, 2)

    main_model_number = f"AddCompany_Main_{secrets.randbelow(9000) + 1000}"
    additional_company_model_number = (
        f"AddCompany_Model_{secrets.randbelow(9000) + 1000}"
    )
    additional_company_description = "Testing Additional Company"

    # Create the main model in Models → All Models.
    _start_workflow_step(request, 3)
    models_page = ModelsAddSectionPage(page)
    models_page.add_section_with_first_model(
        brand_name=f"Main Model Brand {secrets.randbelow(10000):04d}",
        section_header="Main model section header",
        section_footer="Main model section footer",
        model_number=main_model_number,
        description="Main model for Additional Company scenario",
    )
    _record_workflow_step(request, 3)

    # Verify the main model appears in the Models tab.
    _start_workflow_step(request, 4)
    details_page.click_models_tab()
    expect(
        page.get_by_text(main_model_number, exact=True)
    ).to_be_visible(timeout=30000)
    _record_workflow_step(request, 4)

    # Add the Additional Company. Its Main Model Number field receives the
    # same main_model_number created above.
    company_number = f"{secrets.randbelow(10000):04d}"
    brand_number = f"{secrets.randbelow(10000):04d}"

    company_name = f"Additional Company Testing {company_number}"
    brand_name = f"Additional Brand Testing {brand_number}"

    _start_workflow_step(request, 5)
    additional_company_page = AdditionalCompanyPage(page)
    additional_company_page.add_additional_company_with_model(
        company_name=company_name,
        brand_name=brand_name,
        section_header="Additional Section Header Testing",
        section_footer="Additional Section Footer Testing",
        main_model_number=main_model_number,
        additional_company_model_number=additional_company_model_number,
        additional_company_description=additional_company_description,
    )
    request.node.user_properties.append(
        (
            "model_number_summary",
            f"{main_model_number}, {additional_company_model_number}",
        )
    )
    _record_workflow_step(request, 5)

    # Log out Vanessa.
    _start_workflow_step(request, 6)
    logout_page.click_logout()
    page.locator(LoginPage.USERNAME).wait_for(
        state="visible",
        timeout=30000,
    )
    login_page.validate_login_page()
    _record_workflow_step(request, 6)

    # Phase 2: Anish.Desai lists the models and completes the application.
    _start_workflow_step(request, 7)
    launch_page.open()
    login_page.validate_login_page()

    username, password = settings.credentials_for("engineer")
    login_page.login(username=username, password=password)
    login_page.wait_for_login_navigation()
    login_page.validate_successful_login()
    _record_workflow_step(request, 7)

    _start_workflow_step(request, 8)
    page.goto(
        settings.application_details_url(application_id),
        wait_until="domcontentloaded",
    )

    details_page = ApplicationDetailsPage(page)
    details_page.validate_application_details(application_id)
    _record_workflow_step(request, 8)

    _start_workflow_step(request, 9)
    details_page.click_models_tab()
    details_page.list_all_unrecommended_models((main_model_number,))
    _record_workflow_step(request, 9)

    _start_workflow_step(request, 10)
    details_page.click_additional_companies_tab()
    details_page.validate_additional_companies(
        expected_model_number=additional_company_model_number,
    )
    details_page.list_additional_company_models(
        additional_company_model_number,
    )
    _record_workflow_step(request, 10)

    _start_workflow_step(request, 11)
    details_page.click_action_items_tab()
    details_page.create_write_up_action_item()
    details_page.validate_write_up_action_item()
    _record_workflow_step(request, 11)

    _start_workflow_step(request, 12)
    details_page.change_application_status("List")
    _record_workflow_step(request, 12)

    _start_workflow_step(request, 13)
    details_page.reload_application_details()
    details_page.wait_until_list_action_enabled()
    _record_workflow_step(request, 13)

    _start_workflow_step(request, 14)
    details_page.list_application()
    _record_workflow_step(request, 14)

    _start_workflow_step(request, 15)
    details_page.open_certificate_preview(application_id)
    details_page.validate_models_in_certificate_preview(
        (
            main_model_number,
            additional_company_model_number,
        )
    )
    _record_workflow_step(request, 15)

    _start_workflow_step(request, 16)
    pdf_path = details_page.complete_application(
        download_directory=Path("reports/downloads"),
        application_id=application_id,
    )
    details_page.wait_for_application_completion()
    assert pdf_path.is_file(), f"Completion PDF was not saved: {pdf_path}"
    _record_workflow_step(request, 16)

    # Log out Anish after completion.
    _start_workflow_step(request, 17)
    logout_page.click_logout()
    page.locator(LoginPage.USERNAME).wait_for(
        state="visible",
        timeout=30000,
    )
    login_page.validate_login_page()
    _record_workflow_step(request, 17)

    # Phase 3: R&TPlumbingCertificationAdmin signs in after completion.
    _start_workflow_step(request, 18)
    launch_page.open()
    login_page.validate_login_page()

    username, password = settings.credentials_for("admin")
    login_page.login(username=username, password=password)
    login_page.wait_for_login_navigation()
    login_page.validate_successful_login()
    _record_workflow_step(request, 18)

    _start_workflow_step(request, 19)
    page.goto(
        settings.application_details_url(application_id),
        wait_until="domcontentloaded",
        timeout=60000,
    )
    details_page = ApplicationDetailsPage(page)
    details_page.validate_application_details(application_id)
    file_page = FileDetailsPage(page)
    file_number = file_page.open_from_application()
    _record_workflow_step(request, 19)

    _start_workflow_step(request, 20)
    file_page.click_additional_companies_tab()
    file_page.validate_additional_company_model_visible(
        additional_company_model_number
    )
    _capture_file_screenshot(
        page,
        request,
        application_id,
        file_number,
        20,
    )
    _record_workflow_step(request, 20)

    _start_workflow_step(request, 21)
    logout_page.click_logout()
    page.locator(LoginPage.USERNAME).wait_for(
        state="visible",
        timeout=30000,
    )
    login_page.validate_login_page()
    _record_workflow_step(request, 21)