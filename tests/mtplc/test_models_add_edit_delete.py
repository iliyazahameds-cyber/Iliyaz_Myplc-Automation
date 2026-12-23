"""Verify Main and AddCo row CRUD through certification and File Details."""

from dataclasses import replace
from pathlib import Path

import pytest
from playwright.sync_api import expect

from mtplc.config.settings import settings
from mtplc.pages.new_additional_company_page import AdditionalCompanyApplicationDetailsPage
from mtplc.pages.applications_page import ApplicationsPage
from mtplc.pages.clients_page import ClientsPage
from mtplc.pages.file_details_page import FileDetailsPage
from mtplc.pages.launch_page import LaunchPage
from mtplc.pages.login_page import LoginPage
from mtplc.pages.logout_page import LogoutPage
from mtplc.pages.models_add_section_page import ModelsAddSectionPage
from mtplc.pages.models_add_edit_delete_page import ModelsRowCrudPage, ModelsSectionCrudPage
from mtplc.pages.models_suffix_reposition_page import Section, Suffix
from mtplc.support.random_data import seeded as secrets
from mtplc.support.workflow import record_workflow_step as _record_workflow_step
from mtplc.support.workflow import start_workflow_step as _start_workflow_step


pytestmark = [pytest.mark.e2e, pytest.mark.roles("vanessa", "engineer", "admin")]


SCENARIO_NAME = "Main and Additional Company Models CRUD and Complete Application"
SCENARIO_STEPS = [
    "Vanessa: log in successfully",
    "Vanessa: create a new cUPC application and complete initial setup",
    "Vanessa: add the first model section and model",
    "Vanessa: add the second model section and model",
    "Vanessa: capture the initial section order",
    "Vanessa: move the first section down and verify the new order",
    "Vanessa: move the first section back up and verify the original order",
    "Vanessa: add a temporary section and model before the first section",
    "Vanessa: edit the temporary section brand name",
    "Vanessa: delete the temporary section and verify cleanup",
    "Vanessa: create three model rows and three suffix rows in the first Main and AddCo sections",
    "Vanessa: edit a Main model and suffix, and delete a Main model",
    "Vanessa: edit an AddCo model and suffix, delete an AddCo model, and verify the red row",
    "Vanessa: log out successfully",
    "Anish.Desai: log in successfully",
    "Anish.Desai: reopen the generated application and verify its details",
    "Anish.Desai: verify saved changes and List eligible Main and AddCo models and suffixes",
    "Anish.Desai: create and verify the Write Up Action Item",
    "Anish.Desai: change the application status to List",
    "Anish.Desai: reload and verify the List action is enabled",
    "Anish.Desai: confirm List and accept confirmation dialogs",
    "Anish.Desai: verify Main and AddCo data and exclusions in Certificate Preview",
    "Anish.Desai: complete the application and verify the saved PDF",
    "Admin: verify the synchronized Main and AddCo tabs in File Details",
]


def _capture_screenshot(
    page,
    request: pytest.FixtureRequest,
    application_id: str,
    step_number: int,
    screenshot_name: str,
) -> Path:
    """Capture and associate a screenshot with its report step."""
    screenshot_dir = Path("reports/screenshots/model_section_crud")
    screenshot_dir.mkdir(parents=True, exist_ok=True)

    screenshot_path = (
        screenshot_dir
        / f"{application_id}_{screenshot_name}.png"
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
def test_create_application_model_section_crud_and_complete(
    page,
    request: pytest.FixtureRequest,
) -> None:
    """Create a fresh application, exercise section CRUD, and complete it."""
    request.node.user_properties.append(
        ("workflow_scenario_name", SCENARIO_NAME)
    )
    request.node.user_properties.append(
        ("workflow_scenario_steps", SCENARIO_STEPS)
    )

    launch_page = LaunchPage(page)
    login_page = LoginPage(page)
    clients_page = ClientsPage(page)
    logout_page = LogoutPage(page)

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

    details_page = AdditionalCompanyApplicationDetailsPage(page)
    details_page.validate_application_details(application_id)
    details_page.complete_initial_application_setup()
    _record_workflow_step(request, 2)

    token = secrets.token_hex(3).upper()
    first_brand_name = f"CRUD Base Brand {token}"
    first_model_number = f"CRUD_BASE_{token}"
    main_models = (
        (first_model_number, "CRUD base model"),
        (f"REPOSITION_MODEL_002_{token}", f"Main model description 2 {token}"),
        (f"REPOSITION_MODEL_003_{token}", f"Main model description 3 {token}"),
    )
    main_suffix = Suffix(
        f"Main suffix one {token}",
        tuple((f"MAIN_SUFFIX_{i}_{token}", f"Main suffix value {i} {token}") for i in range(1, 4)),
        f"Main suffix description one {token}",
    )
    first_section = Section(first_brand_name, f"Main Header One {token}", main_models, (main_suffix,))

    _start_workflow_step(request, 3)
    models_page = ModelsAddSectionPage(page)
    crud_page = ModelsSectionCrudPage(page)
    models_page.add_section_with_first_model(
        brand_name=first_brand_name,
        section_header=first_section.header,
        section_footer=f"Main Footer One {token}",
        model_number=first_model_number,
        description=main_models[0][1],
    )
    first_section_id = crud_page.wait_for_saved_model(first_brand_name, first_model_number)
    _record_workflow_step(request, 3)

    second_brand_name = f"CRUD Second Brand {token}"
    second_model_number = f"CRUD_SECOND_{token}"
    second_section = Section(
        second_brand_name, f"Main Header Two {token}", ((second_model_number, "CRUD second model"),), ()
    )

    _start_workflow_step(request, 4)
    models_page.add_section_after_with_model(
        brand_name=second_brand_name,
        section_header=second_section.header,
        section_footer=f"Main Footer Two {token}",
        model_number=second_model_number,
        description=second_section.models[0][1],
    )
    second_section_id = crud_page.wait_for_saved_model(second_brand_name, second_model_number)
    _record_workflow_step(request, 4)

    _start_workflow_step(request, 5)
    original_order = [first_section_id, second_section_id]
    crud_page.reload_and_verify_section_order(original_order)
    crud_page.wait_for_saved_model(first_brand_name, first_model_number)
    crud_page.wait_for_saved_model(second_brand_name, second_model_number)
    _capture_screenshot(
        page,
        request,
        application_id,
        5,
        "05_models_before_crud",
    )
    _record_workflow_step(request, 5)

    _start_workflow_step(request, 6)
    crud_page.move_section_after(first_brand_name)
    _capture_screenshot(
        page,
        request,
        application_id,
        6,
        "06_first_section_moved_down",
    )
    _record_workflow_step(request, 6)

    _start_workflow_step(request, 7)
    crud_page.move_section_before(first_brand_name)
    _capture_screenshot(
        page,
        request,
        application_id,
        7,
        "07_first_section_moved_back_up",
    )
    _record_workflow_step(request, 7)

    temporary_token = secrets.token_hex(4)
    temporary_brand_name = f"CRUD Temporary Brand {temporary_token}"
    edited_brand_name = f"{temporary_brand_name} Edited"

    _start_workflow_step(request, 8)
    crud_page.add_section_before(
        anchor_brand_name=first_brand_name,
        new_brand_name=temporary_brand_name,
        section_header="Temporary CRUD section header",
        section_footer="Temporary CRUD section footer",
        model_number=f"CRUD_TEMP_{temporary_token.upper()}",
        description=f"Temporary CRUD model {temporary_token}",
    )
    _capture_screenshot(
        page,
        request,
        application_id,
        8,
        "08_temporary_section_created",
    )
    _record_workflow_step(request, 8)

    _start_workflow_step(request, 9)
    crud_page.edit_section_brand(
        old_brand_name=temporary_brand_name,
        edited_brand_name=edited_brand_name,
    )
    _capture_screenshot(
        page,
        request,
        application_id,
        9,
        "09_temporary_section_edited",
    )
    _record_workflow_step(request, 9)

    _start_workflow_step(request, 10)
    crud_page.delete_section(edited_brand_name)
    assert crud_page.section_order() == original_order
    _capture_screenshot(
        page,
        request,
        application_id,
        10,
        "10_temporary_section_deleted",
    )
    _record_workflow_step(request, 10)

    _start_workflow_step(request, 11)
    rows_page = ModelsRowCrudPage(page)
    for previous, current in zip(main_models, main_models[1:]):
        rows_page.add_model_row_after(first_brand_name, previous[0], *current)
    rows_page.add_suffix(first_brand_name, main_suffix.name, main_suffix.description, *main_suffix.rows[0])
    for previous, current in zip(main_suffix.rows, main_suffix.rows[1:]):
        rows_page.add_suffix_row_after(first_brand_name, previous[0], *current)
    first_section, second_section = rows_page.snapshot_rows(
        (first_section, second_section), "Initial Main Models"
    )

    details_page.click_additional_companies_tab()
    company = f"Automation Addco {token}"
    addco_brand = f"Addco Brand One {token}"
    addco_models = tuple(
        (model[0], f"ADDCO_MODEL_{i:03d}_{token}", f"Addco description {i} {token}")
        for i, model in enumerate(first_section.models, start=1)
    )
    addco_suffix = Suffix(
        f"Addco suffix one {token}",
        tuple((f"ADDCO_SUFFIX_{i}_{token}", f"Addco suffix value {i} {token}") for i in range(1, 4)),
        f"Addco suffix description one {token}",
    )
    addco_section = Section(addco_brand, f"Addco Header One {token}", addco_models, (addco_suffix,))
    rows_page.addco_first_company_section(
        company, addco_brand, addco_section.header, f"Addco Footer One {token}", list(addco_models)
    )
    rows_page.addco_suffix(addco_brand, addco_suffix.name, addco_suffix.description, list(addco_suffix.rows))
    (addco_section,) = rows_page.snapshot_rows((addco_section,), "Initial AddCo Models", company=company)
    _record_workflow_step(request, 11)

    _start_workflow_step(request, 12)
    details_page.click_models_tab()
    ApplicationsPage(page).click_all_models()
    kept_main, main_to_edit, main_to_delete = first_section.models
    edited_main = (f"{main_to_edit[0]} Edited", main_to_edit[1])
    rows_page.edit_row_key(first_brand_name, main_to_edit[0], edited_main[0])
    rows_page.delete_model(first_brand_name, main_to_delete[0])
    main_suffix = first_section.suffixes[0]
    main_key, main_value = main_suffix.rows[1]
    rows_page.edit_row_key(first_brand_name, main_key, f"{main_key} Edited", suffix=True)
    edited_main_suffix = replace(
        main_suffix, rows=(main_suffix.rows[0], (f"{main_key} Edited", main_value), main_suffix.rows[2])
    )
    expected_main = rows_page.snapshot_rows(
        (replace(first_section, models=(kept_main, edited_main), suffixes=(edited_main_suffix,)), second_section),
        "Main Models after edit and delete",
    )
    _record_workflow_step(request, 12)

    _start_workflow_step(request, 13)
    details_page.click_additional_companies_tab()
    rows_page.select_company(company)
    addco_to_edit, addco_to_delete, unlinked_addco = addco_section.models
    rows_page.assert_unlinked_model(addco_brand, unlinked_addco[0], unlinked_addco[1])
    edited_addco = (addco_to_edit[0], f"{addco_to_edit[1]} Edited", addco_to_edit[2])
    rows_page.edit_row_key(addco_brand, addco_to_edit[1], edited_addco[1], addco=True)
    rows_page.delete_model(addco_brand, addco_to_delete[1], addco=True)
    addco_suffix = addco_section.suffixes[0]
    addco_key, addco_value = addco_suffix.rows[0]
    rows_page.edit_row_key(addco_brand, addco_key, f"{addco_key} Edited", addco=True, suffix=True)
    edited_addco_suffix = replace(addco_suffix, rows=((f"{addco_key} Edited", addco_value), *addco_suffix.rows[1:]))
    displayed_addco = replace(addco_section, models=(edited_addco, unlinked_addco), suffixes=(edited_addco_suffix,))
    rows_page.snapshot_rows((displayed_addco,), "AddCo Models after edit and delete", company=company)
    rows_page.assert_unlinked_model(addco_brand, unlinked_addco[0], unlinked_addco[1])
    expected_addco = (replace(displayed_addco, models=(edited_addco,)),)
    main_numbers = tuple(row[0] for section in expected_main for row in section.models)
    request.node.user_properties.append(("model_number_summary", ", ".join((*main_numbers, edited_addco[1]))))
    _capture_screenshot(page, request, application_id, 13, "13_unlinked_addco_model")
    _record_workflow_step(request, 13)

    _start_workflow_step(request, 14)
    logout_page.click_logout()
    page.locator(LoginPage.USERNAME).wait_for(
        state="visible",
        timeout=30000,
    )
    _record_workflow_step(request, 14)

    _start_workflow_step(request, 15)
    launch_page.open()
    login_page.validate_login_page()

    username, password = settings.credentials_for("engineer")
    login_page.login(username=username, password=password)
    login_page.wait_for_login_navigation()
    login_page.validate_successful_login()
    _record_workflow_step(request, 15)

    _start_workflow_step(request, 16)
    page.goto(
        settings.application_details_url(application_id),
        wait_until="domcontentloaded",
        timeout=60000,
    )
    details_page.validate_application_details(application_id)
    _record_workflow_step(request, 16)

    _start_workflow_step(request, 17)
    details_page.click_models_tab()
    rows_page.snapshot_rows(expected_main, "Main Models after relogin")
    details_page.list_all_unrecommended_models(main_numbers)
    rows_page.check_recommendations(expected_main)
    details_page.click_additional_companies_tab()
    rows_page.select_company(company)
    # The red row is verified in the editing session. A fresh application
    # load returns only the eligible AddCo data for recommendation.
    rows_page.snapshot_rows(expected_addco, "AddCo Models after relogin", company=company)
    details_page.list_additional_company_models(edited_addco[1])
    rows_page.check_recommendations(expected_addco)
    rows_page.assert_excluded(page, (unlinked_addco[1],), "AddCo Models after recommendation")
    _record_workflow_step(request, 17)

    _start_workflow_step(request, 18)
    details_page.click_action_items_tab()
    details_page.create_write_up_action_item()
    details_page.validate_write_up_action_item()
    _record_workflow_step(request, 18)

    _start_workflow_step(request, 19)
    details_page.change_application_status("List")
    _record_workflow_step(request, 19)

    _start_workflow_step(request, 20)
    details_page.reload_application_details()
    details_page.wait_until_list_action_enabled()
    _record_workflow_step(request, 20)

    _start_workflow_step(request, 21)
    details_page.list_application()
    _record_workflow_step(request, 21)

    _start_workflow_step(request, 22)
    details_page.open_certificate_preview(application_id)
    preview = rows_page.preview_grid()
    excluded_main = (main_to_edit[0], main_to_delete[0], main_key)
    excluded_addco = (addco_to_edit[1], addco_to_delete[1], unlinked_addco[1], addco_key)
    expect(preview.get_by_text(company, exact=False).first).to_be_visible()
    rows_page.snapshot_rows(expected_main + expected_addco, "Certificate Preview", preview=preview)
    rows_page.assert_excluded(preview, excluded_main + excluded_addco, "Certificate Preview")
    _record_workflow_step(request, 22)

    _start_workflow_step(request, 23)
    pdf_path = details_page.complete_application(
        download_directory=Path("reports/downloads"),
        application_id=application_id,
    )
    details_page.wait_for_application_completion()
    assert pdf_path.is_file(), f"Completion PDF was not saved: {pdf_path}"
    _record_workflow_step(request, 23)

    _start_workflow_step(request, 24)
    logout_page.click_logout()
    login_page.validate_login_page()
    username, password = settings.credentials_for("admin")
    login_page.login(username=username, password=password)
    login_page.wait_for_login_navigation()
    login_page.validate_successful_login()
    page.goto(settings.application_details_url(application_id), wait_until="domcontentloaded", timeout=60000)
    details_page.validate_application_details(application_id)
    file_page = FileDetailsPage(page)
    file_number = file_page.open_from_application()
    request.node.user_properties.append(("file_number", file_number))
    file_page.click_models_tab()
    rows_page.snapshot_rows(expected_main, "File Details Main Models")
    rows_page.assert_excluded(page, excluded_main, "File Details Main Models")
    file_page.click_additional_companies_tab()
    rows_page.select_company(company)
    rows_page.snapshot_rows(expected_addco, "File Details AddCo Models", company=company)
    rows_page.assert_excluded(page, excluded_addco, "File Details AddCo Models")
    _record_workflow_step(request, 24)
