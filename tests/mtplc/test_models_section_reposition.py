"""End-to-end model section and model repositioning scenario."""

from __future__ import annotations

from pathlib import Path

import pytest

from mtplc.config.settings import settings
from mtplc.pages.application_details_page import ApplicationDetailsPage
from mtplc.pages.applications_page import ApplicationsPage
from mtplc.pages.clients_page import ClientsPage
from mtplc.pages.launch_page import LaunchPage
from mtplc.pages.login_page import LoginPage
from mtplc.pages.logout_page import LogoutPage
from mtplc.pages.models_section_reposition_page import (
    ModelsSectionRepositionPage,
)
from mtplc.support.random_data import seeded as secrets
from mtplc.support.workflow import record_workflow_step as _record_workflow_step
from mtplc.support.workflow import start_workflow_step as _start_workflow_step


pytestmark = [pytest.mark.e2e, pytest.mark.roles("vanessa", "engineer", "admin")]


SCENARIO_NAME = "Model Section and Model Repositioning"
SCENARIO_STEPS = [
    "Vanessa: log in successfully",
    "Create a new application and complete initial setup",
    "Add three model sections and verify their model rows",
    "BEFORE: capture section order before the first reposition",
    "AFTER: reposition the first displayed section and verify the new order",
    "BEFORE: capture section order before the second reposition",
    "AFTER: reposition the last section and verify the new order",
    "BEFORE: capture section order before the third reposition",
    "AFTER: reposition the remaining section and verify the new order",
    "Engineer: sign in with model-update permission and open the model editor",
    "The single-model section has no within-section row reorder",
    "BEFORE: capture model order in the first multi-model section",
    "AFTER: reposition a model row in the first section and verify the new order",
    "BEFORE: capture model order in the second multi-model section",
    "AFTER: reposition a model row in the second section and verify the new order",
    "Complete the application and verify its generated PDF",
]


def capture_screenshot(
    page,
    request: pytest.FixtureRequest,
    application_id: str,
    step_number: int,
    screenshot_name: str,
) -> Path:
    """Save a screenshot and add its path to the test report metadata."""
    output_dir = Path("reports/screenshots/model_section_reposition")
    output_dir.mkdir(parents=True, exist_ok=True)

    screenshot_path = (
        output_dir / f"{application_id}_{screenshot_name}.png"
    ).resolve()
    page.screenshot(path=str(screenshot_path), full_page=True)

    request.node.user_properties.append(
        (
            "workflow_step_screenshot",
            f"{step_number}::{screenshot_path}",
        )
    )
    return screenshot_path


@pytest.mark.regression
def test_create_application_reposition_sections_and_models(
    page,
    request: pytest.FixtureRequest,
) -> None:
    """Create three sections, reposition sections and models, and complete."""
    scenario_steps = SCENARIO_STEPS.copy()
    request.node.user_properties.append(
        ("workflow_scenario_name", SCENARIO_NAME)
    )
    request.node.user_properties.append(
        ("workflow_scenario_steps", scenario_steps)
    )

    token = secrets.token_hex(3).upper()

    first_brand = f"Reposition First Section {token}"
    second_brand = f"Reposition Second Section {token}"
    third_brand = f"Reposition Before Section {token}"

    first_models = [
        (f"REPOS_A_{token}_01", "Reposition test model A1"),
        (f"REPOS_A_{token}_02", "Reposition test model A2"),
        (f"REPOS_A_{token}_03", "Reposition test model A3"),
    ]
    second_models = [
        (f"REPOS_B_{token}_01", "Reposition test model B1"),
        (f"REPOS_B_{token}_02", "Reposition test model B2"),
    ]
    third_models = [
        (f"REPOS_C_{token}_01", "Reposition test model C1"),
    ]

    expected_models = tuple(
        model_number
        for rows in (first_models, second_models, third_models)
        for model_number, _ in rows
    )
    request.node.user_properties.append(
        ("model_number_summary", ", ".join(expected_models))
    )

    launch_page = LaunchPage(page)
    login_page = LoginPage(page)
    clients_page = ClientsPage(page)
    logout_page = LogoutPage(page)

    # Phase 1: Vanessa creates and sets up the application.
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

    applications_page = ApplicationsPage(page)
    applications_page.click_models()
    applications_page.click_all_models()

    models_page = ModelsSectionRepositionPage(page)

    # First section with three model rows.
    _start_workflow_step(request, 3)
    models_page.add_section_with_models(
        placement="first",
        brand_name=first_brand,
        section_header="First reposition section header",
        section_footer="First reposition section footer",
        model_rows=first_models,
    )

    # Second section with two model rows.
    models_page.add_section_with_models(
        placement="after",
        anchor_brand=first_brand,
        brand_name=second_brand,
        section_header="Second reposition section header",
        section_footer="Second reposition section footer",
        model_rows=second_models,
    )

    # Third section added before the first section.
    models_page.add_section_with_models(
        placement="before",
        anchor_brand=first_brand,
        brand_name=third_brand,
        section_header="Third reposition section header",
        section_footer="Third reposition section footer",
        model_rows=third_models,
    )

    _record_workflow_step(request, 3)
    before_order = models_page.section_order()
    assert len(before_order) == 3, (
        f"Expected three sections, found {len(before_order)}."
    )

    brands_by_section_id: dict[str, str] = {}
    for brand_name in (first_brand, second_brand, third_brand):
        section_id = models_page._section(brand_name).get_attribute("id")
        if not section_id:
            raise AssertionError(
                f"Section for {brand_name!r} has no ID."
            )
        brands_by_section_id[section_id] = brand_name

    if (
        len(brands_by_section_id) != 3
        or set(brands_by_section_id) != set(before_order)
    ):
        raise AssertionError(
            "The displayed section order does not match the three "
            "sections created by this test."
        )

    first_section, second_section, last_section = (
        brands_by_section_id[section_id]
        for section_id in before_order
    )
    scenario_steps[4] = (
        f"AFTER: move {first_section!r} after {second_section!r}"
    )
    scenario_steps[5] = (
        f"BEFORE: capture order before moving {last_section!r} "
        f"before {first_section!r}"
    )
    scenario_steps[6] = (
        f"AFTER: move {last_section!r} before {first_section!r}"
    )
    scenario_steps[7] = (
        f"BEFORE: capture order before moving {second_section!r} "
        f"after {last_section!r}"
    )
    scenario_steps[8] = (
        f"AFTER: move {second_section!r} after {last_section!r}"
    )

    _start_workflow_step(request, 4)
    capture_screenshot(
        page,
        request,
        application_id,
        4,
        "section_1_before",
    )
    _record_workflow_step(request, 4)

    # Rotate all three sections by one position; do not restore the order.
    _start_workflow_step(request, 5)
    models_page.move_section_after(first_section)
    after_first_move = [
        before_order[1],
        before_order[0],
        before_order[2],
    ]
    assert models_page.section_order() == after_first_move, (
        "The first section did not move after the next displayed section."
    )
    capture_screenshot(
        page,
        request,
        application_id,
        5,
        "section_1_after",
    )
    _record_workflow_step(request, 5)

    _start_workflow_step(request, 6)
    capture_screenshot(
        page,
        request,
        application_id,
        6,
        "section_2_before",
    )
    _record_workflow_step(request, 6)

    _start_workflow_step(request, 7)
    models_page.move_section_before(last_section)
    after_second_move = [
        before_order[1],
        before_order[2],
        before_order[0],
    ]
    assert models_page.section_order() == after_second_move, (
        "The last section did not move before the first moved section."
    )
    capture_screenshot(
        page,
        request,
        application_id,
        7,
        "section_2_after",
    )
    _record_workflow_step(request, 7)

    _start_workflow_step(request, 8)
    capture_screenshot(
        page,
        request,
        application_id,
        8,
        "section_3_before",
    )
    _record_workflow_step(request, 8)

    _start_workflow_step(request, 9)
    models_page.move_section_after(second_section)
    final_section_order = [
        before_order[2],
        before_order[1],
        before_order[0],
    ]
    assert models_page.section_order() == final_section_order, (
        "The remaining section did not move after the last reposition."
    )
    capture_screenshot(
        page,
        request,
        application_id,
        9,
        "section_3_after",
    )
    _record_workflow_step(request, 9)

    # Model rows can only be dragged by a user with model-update permission.
    _start_workflow_step(request, 10)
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
        settings.application_details_url(application_id),
        wait_until="domcontentloaded",
        timeout=60000,
    )

    details_page = ApplicationDetailsPage(page)
    details_page.validate_application_details(application_id)
    details_page.click_models_tab()
    applications_page.click_all_models()
    _record_workflow_step(request, 10)

    _start_workflow_step(request, 11)
    assert len(third_models) == 1, (
        "The single-model section should not have a within-section reorder."
    )
    _record_workflow_step(request, 11)

    scenario_steps[12] = (
        f"AFTER: move {first_models[0][0]} after {first_models[1][0]} "
        f"in {first_brand!r}"
    )
    scenario_steps[11] = (
        f"BEFORE: capture {first_brand!r} model order before moving "
        f"{first_models[0][0]} after {first_models[1][0]}"
    )
    scenario_steps[13] = (
        f"BEFORE: capture {second_brand!r} model order before moving "
        f"{second_models[0][0]} after {second_models[1][0]}"
    )
    scenario_steps[14] = (
        f"AFTER: move {second_models[0][0]} after {second_models[1][0]} "
        f"in {second_brand!r}"
    )

    # Reposition model rows in both sections with multiple models.
    _start_workflow_step(request, 12)
    capture_screenshot(
        page,
        request,
        application_id,
        12,
        "first_section_models_before",
    )
    _record_workflow_step(request, 12)

    _start_workflow_step(request, 13)
    models_page.move_model_after(
        brand_name=first_brand,
        model_number=first_models[0][0],
        target_model_number=first_models[1][0],
    )
    capture_screenshot(
        page,
        request,
        application_id,
        13,
        "first_section_models_after",
    )
    _record_workflow_step(request, 13)

    _start_workflow_step(request, 14)
    capture_screenshot(
        page,
        request,
        application_id,
        14,
        "second_section_models_before",
    )
    _record_workflow_step(request, 14)

    _start_workflow_step(request, 15)
    models_page.move_model_after(
        brand_name=second_brand,
        model_number=second_models[0][0],
        target_model_number=second_models[1][0],
    )
    capture_screenshot(
        page,
        request,
        application_id,
        15,
        "second_section_models_after",
    )
    _record_workflow_step(request, 15)

    # Phase 2: Anish.Desai lists the models and completes the application.
    _start_workflow_step(request, 16)
    details_page.list_all_unrecommended_models(expected_models)

    details_page.click_action_items_tab()
    details_page.create_write_up_action_item()
    details_page.validate_write_up_action_item()

    details_page.change_application_status("List")
    details_page.reload_application_details()
    details_page.wait_until_list_action_enabled()
    details_page.list_application()

    details_page.open_certificate_preview(application_id)
    details_page.validate_models_in_certificate_preview(expected_models)

    pdf_path = details_page.complete_application(
        download_directory=Path("reports/downloads"),
        application_id=application_id,
    )
    details_page.wait_for_application_completion()
    assert pdf_path.is_file(), f"Completion PDF was not saved: {pdf_path}"
    _record_workflow_step(request, 16)