"""Verify two Additional Companies stay in sync through application completion."""

from __future__ import annotations

import secrets
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest

from mtplc.config.settings import settings
from mtplc.pages.new_additional_company_page import (
    AdditionalCompanyApplicationDetailsPage,
    AdditionalCompanySyncPage,
    Company,
)
from mtplc.pages.applications_page import ApplicationsPage
from mtplc.pages.clients_page import ClientsPage
from mtplc.pages.file_details_page import FileDetailsPage
from mtplc.pages.launch_page import LaunchPage
from mtplc.pages.login_page import LoginPage
from mtplc.pages.logout_page import LogoutPage
from mtplc.pages.models_suffix_reposition_page import Section, Suffix


SCENARIO_NAME = "Complete an application and verify two Additional Companies sync to File Details"
SCENARIO_STEPS = [
    "Vanessa creates a cUPC application with main models and a suffix",
    "Cancel a new Additional Company and verify the empty state",
    "Create two Additional Companies with separate sections, models and suffixes",
    "Cancel an edit and verify the original data after refresh",
    "Anish signs in and verifies both companies and Models",
    "Recommend all models and suffixes and move the application to List",
    "Verify both companies and Models in Certificate Preview",
    "Complete the application and verify the downloaded PDF",
    "Admin compares completed Application Details and File Details",
]


@contextmanager
def _step(request: pytest.FixtureRequest, number: int) -> Iterator[None]:
    request.node.user_properties.append(("workflow_step_started", number))
    yield
    request.node.user_properties.append(("workflow_step_completed", number))


def _login(login: LoginPage, role: str) -> None:
    login.validate_login_page()
    username, password = settings.credentials_for(role)
    login.login(username=username, password=password)
    login.wait_for_login_navigation()
    login.validate_successful_login()


def _scenario_data() -> tuple[Section, tuple[Company, ...]]:
    token = secrets.token_hex(3).upper()
    models = tuple(
        (f"REPOSITION_MODEL_{i:03d}_{token}", f"Main model description {i} {token}")
        for i in (1, 2)
    )
    main = Section(
        f"Reposition Brand One {token}",
        f"Main Header One {token}",
        models,
        (Suffix(
            f"Main suffix one {token}",
            tuple((f"MAIN_SUFFIX_{i}_{token}", f"Main suffix value {i} {token}") for i in (1, 2)),
            f"Main suffix description one {token}",
        ),),
    )
    companies = []
    for index, (name, label) in enumerate((("One", "one"), ("Two", "two"))):
        start = index * len(models)
        linked = tuple(
            (ref, f"ADDCO_MODEL_{i:03d}_{token}", f"Addco description {i} {token}")
            for i, (ref, _) in enumerate(models, start=start + 1)
        )
        suffix = Suffix(
            f"Addco suffix {label} {token}",
            tuple(
                (f"ADDCO_SUFFIX_{i}_{token}", f"Addco suffix value {i} {token}")
                for i in range(start + 1, start + len(models) + 1)
            ),
            f"Addco suffix description {label} {token}",
        )
        companies.append(Company(
            f"Automation Addco {name} {token}",
            (Section(f"Addco Brand {name} {token}", f"Addco Header {name} {token}", linked, (suffix,)),),
        ))
    return main, tuple(companies)


def _create_main(grid: AdditionalCompanySyncPage, section: Section) -> None:
    grid.add_first_section(
        section.brand, section.header, section.header.replace(" Header ", " Footer ", 1)
    )
    grid.save_first_model(*section.models[0], new_section=True)
    for previous, current in zip(section.models, section.models[1:]):
        grid.add_model_row_after(section.brand, previous[0], *current)
    for suffix in section.suffixes:
        grid.add_suffix(section.brand, suffix.name, suffix.description, *suffix.rows[0])
        for previous, current in zip(suffix.rows, suffix.rows[1:]):
            grid.add_suffix_row_after(section.brand, previous[0], *current)


@pytest.mark.regression
def test_additional_companies_sync_after_completion(page, request: pytest.FixtureRequest) -> None:
    request.node.user_properties.extend((
        ("workflow_scenario_name", SCENARIO_NAME),
        ("workflow_scenario_steps", SCENARIO_STEPS),
    ))
    launch = LaunchPage(page)
    login = LoginPage(page)
    logout = LogoutPage(page)
    clients = ClientsPage(page)
    details = AdditionalCompanyApplicationDetailsPage(page)
    applications = ApplicationsPage(page)
    grid = AdditionalCompanySyncPage(page)
    main, companies = _scenario_data()

    with _step(request, 1):
        launch.open()
        _login(login, "vanessa")
        clients.open_client_applications(settings.client_id("cupc"))
        application_id = clients.start_new_file_application()
        application_url = settings.application_details_url(application_id)
        request.node.user_properties.append(("application_number", f"P-{application_id}"))
        details.validate_application_details(application_id)
        details.complete_initial_application_setup()
        details.click_models_tab()
        applications.click_all_models()
        _create_main(grid, main)
        main_data = grid.snapshot((main,), "New application Models")

    with _step(request, 2):
        details.click_additional_companies_tab()
        grid.cancel_new_company(companies[0].name + " Cancelled")

    with _step(request, 3):
        for index, company in enumerate(companies):
            grid.add_company(company, first=index == 0)
        company_data = grid.capture_companies(companies, "Saved Additional Companies")

    with _step(request, 4):
        grid.cancel_company_edit(company_data[0], company_data[0].name + " Unsaved")
        assert grid.capture_companies(company_data, "After cancelling the edit") == company_data
        page.reload(wait_until="domcontentloaded")
        details.click_additional_companies_tab()
        assert grid.capture_companies(company_data, "After refresh") == company_data

    with _step(request, 5):
        logout.click_logout()
        _login(login, "engineer")
        page.goto(application_url, wait_until="domcontentloaded")
        details.validate_application_details(application_id)
        details.click_models_tab()
        applications.click_all_models()
        assert grid.snapshot(main_data, "Models after relogin") == main_data
        details.click_additional_companies_tab()
        assert grid.capture_companies(company_data, "Additional Companies after relogin") == company_data

    with _step(request, 6):
        details.click_models_tab()
        page.get_by_text("Under Review Models", exact=True).click()
        details.list_all_unrecommended_models(tuple(row[0] for row in main.models))
        grid.check_recommendations(main_data)
        details.click_additional_companies_tab()
        for company in company_data:
            grid.select_company(company)
            details.list_additional_company_models(company.sections[0].models[0][-2])
            grid.check_recommendations(company.sections)
        details.click_action_items_tab()
        details.create_write_up_action_item()
        details.validate_write_up_action_item()
        details.change_application_status("List")
        details.reload_application_details()

    with _step(request, 7):
        details.wait_until_list_action_enabled()
        details.list_application()
        details.open_certificate_preview(application_id)
        grid.verify_certificate(main_data, company_data)

    with _step(request, 8):
        pdf = details.complete_application(
            download_directory=Path("reports/downloads"), application_id=application_id,
        )
        details.wait_for_application_completion()
        assert pdf.is_file(), f"Missing completion PDF: {pdf}"

    with _step(request, 9):
        logout.click_logout()
        _login(login, "admin")
        page.goto(application_url, wait_until="domcontentloaded")
        details.validate_application_details(application_id)
        details.click_models_tab()
        completed_main = grid.snapshot(main_data, "Completed application Models")
        details.click_additional_companies_tab()
        completed_companies = grid.capture_companies(company_data, "Completed application Addco")

        file_page = FileDetailsPage(page)
        file_number = file_page.open_from_application()
        request.node.user_properties.append(("file_number", file_number))
        file_page.click_models_tab()
        assert grid.snapshot(completed_main, "File Details Models") == completed_main
        file_page.click_additional_companies_tab()
        assert grid.capture_companies(completed_companies, "File Details Addco") == completed_companies
