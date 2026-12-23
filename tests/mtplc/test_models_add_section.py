"""Add sections through the Models tab, then list and complete the application."""

from __future__ import annotations

from pathlib import Path

import pytest

from mtplc.config.settings import settings
from mtplc.flows.applications import (
    create_cupc_application,
    open_application,
)
from mtplc.pages.file_details_page import FileDetailsPage
from mtplc.pages.models_add_section_page import ModelsAddSectionPage
from mtplc.support.random_data import unique_name


pytestmark = [
    pytest.mark.e2e,
    pytest.mark.roles("vanessa", "engineer", "admin"),
]

SCENARIO_NAME = "Add Section via Models Tab to Complete Application"

SCENARIO_STEPS = [
    "Vanessa: log in successfully",
    "Vanessa: create a cUPC application and complete initial setup",
    "Vanessa: add the first model section and verify the model",
    "Vanessa: add the second model section and verify the model",
    "Vanessa: log out successfully",
    "Anish.Desai: log in successfully",
    "Anish.Desai: reopen the same application and verify its details",
    "Anish.Desai: list both models and verify their recommendation state",
    "Anish.Desai: create and verify the Write Up Action Item",
    "Anish.Desai: change application status to List and save",
    "Anish.Desai: reload and wait until the List action is enabled",
    "Anish.Desai: confirm List and accept confirmation dialogs",
    "Anish.Desai: verify both models in Certificate Preview",
    "Anish.Desai: complete the application and verify the PDF and redirect",
    "Anish.Desai: log out after completing the application",
    "R&T Plumbing Certification Admin: log in successfully",
    "Admin: reopen the same application and open its associated File",
    "Admin: open the File Models tab and verify both model numbers",
    "R&T Plumbing Certification Admin: log out successfully",
]


@pytest.mark.smoke
@pytest.mark.regression
def test_create_application_add_sections_list_and_complete(
    page,
    auth,
    workflow,
) -> None:
    """Create an application, add models, list it, verify Preview, and complete it."""
    workflow.begin(SCENARIO_NAME, SCENARIO_STEPS)

    first_model = unique_name("ModelTest")
    second_model = unique_name("Automate_Model_Number")
    both_models = (first_model, second_model)

    # Vanessa: log in, create the application, and add two model sections.
    with workflow.step(1):
        auth.login_as("vanessa")

    with workflow.step(2):
        application_id = create_cupc_application(page)
        workflow.note(
            "application_number",
            f"P-{application_id}",
        )

    models_page = ModelsAddSectionPage(page)

    with workflow.step(3):
        models_page.add_section_with_first_model(
            brand_name="Automated Brand Name",
            section_header="Automated section header",
            section_footer="Automated section footer",
            model_number=first_model,
            description="Testing",
        )

    with workflow.step(4):
        models_page.add_section_after_with_model(
            brand_name="Automation Add Section After Brand Name",
            section_header="Automation Add Section After Section Header",
            section_footer="Automation Add Section After Section Footer",
            model_number=second_model,
            description="Testing After add",
        )
        workflow.note(
            "model_number_summary",
            ", ".join(both_models),
        )

    with workflow.step(5):
        auth.logout()

    # Anish.Desai: list the models and complete the application.
    with workflow.step(6):
        auth.login_as("engineer")

    with workflow.step(7):
        details_page = open_application(page, application_id)

    with workflow.step(8):
        details_page.click_models_tab()
        details_page.list_all_unrecommended_models(both_models)

    with workflow.step(9):
        details_page.click_action_items_tab()
        details_page.create_write_up_action_item()
        details_page.validate_write_up_action_item()

    with workflow.step(10):
        details_page.change_application_status("List")

    with workflow.step(11):
        details_page.reload_application_details()
        details_page.wait_until_list_action_enabled()

    with workflow.step(12):
        details_page.list_application()

    with workflow.step(13):
        details_page.open_certificate_preview(application_id)
        details_page.validate_models_in_certificate_preview(both_models)

    with workflow.step(14):
        pdf_path = details_page.complete_application(
            download_directory=settings.download_dir,
            application_id=application_id,
        )
        details_page.wait_for_application_completion()
        assert pdf_path.is_file(), (
            f"Completion PDF was not saved: {pdf_path}"
        )

    with workflow.step(15):
        auth.logout()

    # Admin: open the File created from the completed application and verify it.
    with workflow.step(16):
        auth.login_as("admin")

    file_page = FileDetailsPage(page)

    with workflow.step(17):
        open_application(page, application_id)
        file_page.open_from_application()

    with workflow.step(18):
        file_page.click_models_tab()
        file_page.validate_model_numbers_visible(both_models)

        evidence = (
            Path("reports/screenshots/model_file_admin")
            / f"{application_id}_admin_file_models.png"
        )
        evidence.parent.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=str(evidence), full_page=True)
        workflow.screenshot(18, evidence)

    with workflow.step(19):
        auth.logout()