"""Create model and Additional Company data in one application."""

from __future__ import annotations

import secrets
from dataclasses import replace
from pathlib import Path

import pytest
from playwright.sync_api import Locator, expect

from mtplc.config.settings import settings
from mtplc.pages.application_details_page import ApplicationDetailsPage
from mtplc.pages.applications_page import ApplicationsPage
from mtplc.pages.clients_page import ClientsPage
from mtplc.pages.file_details_page import FileDetailsPage
from mtplc.pages.launch_page import LaunchPage
from mtplc.pages.login_page import LoginPage
from mtplc.pages.models_suffix_reposition_page import (
    ModelsSuffixRepositionPage,
    Section,
    Suffix,
)


SCENARIO_NAME = "Reposition suffix blocks and verify certificate, file and application"
SCENARIO_STEPS = [
    "Vanessa: log in successfully",
    "Vanessa: create a new cUPC application and complete initial setup",
    "Vanessa: navigate to Models and All Models",
    "Vanessa: add three main model sections with their model and suffix data",
    "Vanessa: insert the extra suffix after Main Two and verify Models",
    "Vanessa: open the Additional Companies tab",
    "Vanessa: create an Additional Company and its first section",
    "Vanessa: add three Addco model rows linked to the main model numbers",
    "Vanessa: add a suffix with three suffix data rows to the first section",
    "Vanessa: add a second Addco section after the first section",
    "Vanessa: add two Addco model rows linked to the main model numbers",
    "Vanessa: add a suffix with two suffix data rows to the second section",
    "Vanessa: insert the extra suffix before Addco One and verify Addco",
    "Vanessa: copy the application URL and log out",
    "Anish: log in again and reopen the created application",
    "Anish: move the third suffix row to the second position in two Models sections",
    "Anish: move the bottom Models section to the top",
    "Anish: move the third Addco suffix row to the second position",
    "Anish: move the second Addco section to the top",
    "Anish: swap both suffix blocks in Main Two",
    "Anish: swap both suffix blocks in Addco One",
    "Anish: create and verify the Write Up action item",
    "Anish: recommend all main and Addco models and suffixes for List",
    "Anish: change status to Second-Review",
    "Anish: change status to List",
    "Vanessa: sign in again and verify the application status",
    "Vanessa: select List and verify both sequences on Preview Certificate",
    "Vanessa: complete without sending email and verify the downloaded PDF",
    "Vanessa: verify main and Addco sequences in File Details",
    "Vanessa: compare the completed application with File Details",
]


class RepositionApplicationDetailsPage(ApplicationDetailsPage):
    def accept_optional_yes_confirmation(self, expected_outcome: Locator | None = None) -> bool:
        if expected_outcome is None:
            return super().accept_optional_yes_confirmation()

        # The QA trace shows a Bootstrap modal and this Angular click binding.
        invoice_warning = self.page.locator('.modal[role="dialog"]:visible').filter(
            has=self.page.locator(".modal-title").filter(has_text="NO Open/Paid Invoice")
        )
        confirm = invoice_warning.locator('button[ng-click="uib.onConfirm()"]')
        yes = self.page.get_by_role("dialog").get_by_role("button", name="Yes", exact=True)
        timeout = settings.expect_timeout_ms

        outcome = self.wait_for_first(confirm, yes, expected_outcome, timeout=timeout)
        accepted = outcome == 0
        if accepted:
            confirm.click(timeout=timeout)
            expect(invoice_warning, "The no-invoice warning remained open after Confirm").to_be_hidden(
                timeout=timeout
            )
            outcome = self.wait_for_first(yes, expected_outcome, timeout=timeout)
            if outcome == 0:
                yes.click(timeout=timeout)
                accepted = True
        elif outcome == 1:
            yes.click(timeout=timeout)
            accepted = True

        expect(expected_outcome, "The application status was not saved").to_be_visible(
            timeout=timeout
        )
        return accepted


def _start_step(request: pytest.FixtureRequest, number: int) -> None:
    request.node.user_properties.append(("workflow_step_started", number))


def _complete_step(request: pytest.FixtureRequest, number: int) -> None:
    request.node.user_properties.append(("workflow_step_completed", number))


def _add_main_models(
    models_page: ModelsSuffixRepositionPage,
    brand: str,
    numbers: list[str],
    descriptions: list[str],
) -> None:
    models_page.save_first_model(
        model_number=numbers[0],
        description=descriptions[0],
        new_section=True,
    )
    for index in range(1, len(numbers)):
        models_page.add_model_row_after(
            section_brand_name=brand,
            after_model_number=numbers[index - 1],
            model_number=numbers[index],
            description=descriptions[index],
        )


def _add_main_suffix(
    models_page: ModelsSuffixRepositionPage,
    brand: str,
    suffix_name: str,
    suffix_description: str,
    keys: list[str],
    values: list[str],
) -> None:
    models_page.add_suffix(
        section_brand_name=brand,
        suffix_name=suffix_name,
        suffix_description=suffix_description,
        suffix_key=keys[0],
        suffix_value=values[0],
    )
    for index in range(1, len(keys)):
        models_page.add_suffix_row_after(
            section_brand_name=brand,
            after_suffix_key=keys[index - 1],
            suffix_key=keys[index],
            suffix_value=values[index],
        )


@pytest.mark.regression
def test_create_models_and_addco_sections_with_suffix_data(
    page,
    request: pytest.FixtureRequest,
) -> None:
    """Verify persisted block and row order through listing and completion."""
    request.node.user_properties.append(
        ("workflow_scenario_name", SCENARIO_NAME)
    )
    request.node.user_properties.append(
        ("workflow_scenario_steps", SCENARIO_STEPS)
    )

    launch_page = LaunchPage(page)
    login_page = LoginPage(page)
    clients_page = ClientsPage(page)

    # Login and create the application.
    _start_step(request, 1)
    launch_page.open()
    login_page.validate_login_page()
    username, password = settings.credentials_for("vanessa")
    login_page.login(username=username, password=password)
    login_page.wait_for_login_navigation()
    login_page.validate_successful_login()
    _complete_step(request, 1)

    _start_step(request, 2)
    clients_page.open_client_applications(ClientsPage.CLIENT_ID)
    application_id = clients_page.start_new_file_application()
    request.node.user_properties.append(
        ("application_number", f"P-{application_id}")
    )
    details_page = RepositionApplicationDetailsPage(page)
    details_page.validate_application_details(application_id)
    details_page.complete_initial_application_setup()
    _complete_step(request, 2)
    _start_step(request, 3)
    details_page.click_models_tab()
    ApplicationsPage(page).click_all_models()
    _complete_step(request, 3)

    models_page = ModelsSuffixRepositionPage(page)
    token = secrets.token_hex(3).upper()

    # Main Models: first section, three models, three suffix values.
    brand_one = f"Reposition Brand One {token}"
    model_numbers = [
        f"REPOSITION_MODEL_{index:03d}_{token}"
        for index in range(1, 9)
    ]
    descriptions = [f"Main model description {index} {token}" for index in range(1, 9)]
    first_models = model_numbers[0:3]
    first_suffix_keys = [f"MAIN_SUFFIX_{index}_{token}" for index in range(1, 4)]
    first_suffix_values = [f"Main suffix value {index} {token}" for index in range(1, 4)]

    _start_step(request, 4)
    models_page.add_first_section(
        brand_name=brand_one,
        header=f"Main Header One {token}",
        footer=f"Main Footer One {token}",
    )
    _add_main_models(
        models_page, brand_one, first_models, descriptions[0:3]
    )
    _add_main_suffix(
        models_page,
        brand_one,
        f"Main suffix one {token}",
        f"Main suffix description one {token}",
        first_suffix_keys,
        first_suffix_values,
    )

    # Main Models: second section, three models, three suffix values.
    brand_two = f"Reposition Brand Two {token}"
    second_models = model_numbers[3:6]
    second_suffix_keys = [f"MAIN_SUFFIX_{index}_{token}" for index in range(4, 7)]
    second_suffix_values = [f"Main suffix value {index} {token}" for index in range(4, 7)]
    models_page.add_section_after(
        anchor_brand_name=brand_one,
        brand_name=brand_two,
        header=f"Main Header Two {token}",
        footer=f"Main Footer Two {token}",
    )
    _add_main_models(
        models_page, brand_two, second_models, descriptions[3:6]
    )
    _add_main_suffix(
        models_page,
        brand_two,
        f"Main suffix two {token}",
        f"Main suffix description two {token}",
        second_suffix_keys,
        second_suffix_values,
    )

    # Main Models: third section, two models and two suffix values.
    brand_three = f"Reposition Brand Three {token}"
    third_models = model_numbers[6:8]
    third_suffix_keys = [f"MAIN_SUFFIX_{index}_{token}" for index in range(7, 9)]
    third_suffix_values = [f"Main suffix value {index} {token}" for index in range(7, 9)]
    models_page.add_section_after(
        anchor_brand_name=brand_two,
        brand_name=brand_three,
        header=f"Main Header Three {token}",
        footer=f"Main Footer Three {token}",
    )
    _add_main_models(
        models_page, brand_three, third_models, descriptions[6:8]
    )
    _add_main_suffix(
        models_page,
        brand_three,
        f"Main suffix three {token}",
        f"Main suffix description three {token}",
        third_suffix_keys,
        third_suffix_values,
    )
    _complete_step(request, 4)

    _start_step(request, 5)
    main_extra = Suffix(
        f"Main suffix ext {token}",
        tuple((f"MAIN_SUFFIX_{i}_{token}", f"Main suffix value {i} {token}")
              for i in (9, 10)),
        f"Main suffix description ext {token}",
    )
    models_page.add_neighbor(brand_two, main_extra)
    main_sections = []
    for brand, title, start, end, keys, values in (
        (brand_one, "One", 0, 3, first_suffix_keys, first_suffix_values),
        (brand_two, "Two", 3, 6, second_suffix_keys, second_suffix_values),
        (brand_three, "Three", 6, 8, third_suffix_keys, third_suffix_values),
    ):
        original = Suffix(
            f"Main suffix {title.lower()} {token}", tuple(zip(keys, values)),
            f"Main suffix description {title.lower()} {token}",
        )
        main_sections.append(Section(
            brand, f"Main Header {title} {token}",
            tuple(zip(model_numbers[start:end], descriptions[start:end])),
            (original, main_extra) if brand == brand_two else (original,),
        ))
    initial_main = models_page.snapshot(tuple(main_sections), "Vanessa Models")
    _complete_step(request, 5)

    # Additional Companies: create an Addco and its first section.
    _start_step(request, 6)
    additional_companies = page.get_by_text("Additional Companies", exact=True)
    additional_companies.click(timeout=30000)
    _complete_step(request, 6)

    addco_name = f"Automation Addco {token}"
    addco_brand_one = f"Addco Brand One {token}"
    addco_model_numbers = [f"ADDCO_MODEL_{i:03d}_{token}" for i in range(1, 6)]

    addco_first_rows = [
        (model_numbers[i], addco_model_numbers[i], f"Addco description {i + 1} {token}")
        for i in range(3)
    ]
    addco_suffix_rows_one = [
        (f"ADDCO_SUFFIX_{i}_{token}", f"Addco suffix value {i} {token}")
        for i in range(1, 4)
    ]

    _start_step(request, 7)
    models_page.addco_first_company_section(
        company_name=addco_name,
        brand_name=addco_brand_one,
        header=f"Addco Header One {token}",
        footer=f"Addco Footer One {token}",
        rows=addco_first_rows,
    )
    _complete_step(request, 7)
    _start_step(request, 8)
    _complete_step(request, 8)

    _start_step(request, 9)
    models_page.addco_suffix(
        brand_name=addco_brand_one,
        suffix_name=f"Addco suffix one {token}",
        suffix_description=f"Addco suffix description one {token}",
        rows=addco_suffix_rows_one,
    )
    _complete_step(request, 9)

    # Add the second Addco section, with two rows linked to main models.
    addco_brand_two = f"Addco Brand Two {token}"
    addco_second_rows = [
        (model_numbers[i + 3], addco_model_numbers[i + 3], f"Addco description {i + 4} {token}")
        for i in range(2)
    ]
    addco_suffix_rows_two = [
        (f"ADDCO_SUFFIX_{i}_{token}", f"Addco suffix value {i} {token}")
        for i in range(4, 6)
    ]

    _start_step(request, 10)
    models_page.addco_section_after(
        anchor_brand=addco_brand_one,
        company_name=addco_name,
        brand_name=addco_brand_two,
        header=f"Addco Header Two {token}",
        footer=f"Addco Footer Two {token}",
        rows=addco_second_rows,
    )
    _complete_step(request, 10)
    _start_step(request, 11)
    _complete_step(request, 11)

    _start_step(request, 12)
    models_page.addco_suffix(
        brand_name=addco_brand_two,
        suffix_name=f"Addco suffix two {token}",
        suffix_description=f"Addco suffix description two {token}",
        rows=addco_suffix_rows_two,
    )
    _complete_step(request, 12)

    _start_step(request, 13)
    addco_extra = Suffix(
        f"Addco suffix ext {token}",
        tuple((f"ADDCO_SUFFIX_{i}_{token}", f"Addco suffix value {i} {token}")
              for i in ("001", "01")),
        f"Addco suffix description ext {token}",
    )
    models_page.add_neighbor(addco_brand_one, addco_extra, addco=True)
    addco_one = Suffix(
        f"Addco suffix one {token}", tuple(addco_suffix_rows_one),
        f"Addco suffix description one {token}",
    )
    addco_two = Suffix(
        f"Addco suffix two {token}", tuple(addco_suffix_rows_two),
        f"Addco suffix description two {token}",
    )
    initial_addco = models_page.snapshot((
        Section(addco_brand_one, f"Addco Header One {token}",
                tuple(addco_first_rows), (addco_extra, addco_one)),
        Section(addco_brand_two, f"Addco Header Two {token}",
                tuple(addco_second_rows), (addco_two,)),
    ), "Vanessa Addco", company=addco_name)
    _complete_step(request, 13)

    request.node.user_properties.append(
        ("main_model_numbers", ", ".join(model_numbers))
    )
    request.node.user_properties.append(
        ("addco_name", addco_name)
    )
    request.node.user_properties.append(
        ("addco_model_numbers", ", ".join(addco_model_numbers))
    )

    # Repositioning is deliberately performed after a fresh login so the
    # scenario validates persisted data and the second user's edit access.
    _start_step(request, 14)
    application_url = page.url
    request.node.user_properties.append(("application_url", application_url))
    page.get_by_text("Log out", exact=True).click(timeout=15000)
    expect(page.locator(LoginPage.USERNAME)).to_be_visible(timeout=30000)
    _complete_step(request, 14)

    _start_step(request, 15)
    login_page.validate_login_page()
    username, password = settings.credentials_for("engineer")
    login_page.login(username=username, password=password)
    login_page.wait_for_login_navigation()
    login_page.validate_successful_login()

    page.goto(application_url, wait_until="domcontentloaded", timeout=60000)
    details_page = RepositionApplicationDetailsPage(page)
    details_page.validate_application_details(application_id)
    details_page.click_models_tab()
    ApplicationsPage(page).click_all_models()
    _complete_step(request, 15)

    # Models: move row 3 before row 2 in two sections that each have 3 rows.
    _start_step(request, 16)
    models_page.reposition_suffix_third_row_to_second(
        brand_one,
        second_row_key=first_suffix_keys[1],
        third_row_key=first_suffix_keys[2],
    )
    models_page.reposition_suffix_third_row_to_second(
        brand_two,
        second_row_key=second_suffix_keys[1],
        third_row_key=second_suffix_keys[2],
    )
    _complete_step(request, 16)

    # Move the bottom Models section to the first position.
    _start_step(request, 17)
    models_page.reposition_section_to_top(brand_three)
    _complete_step(request, 17)

    # Additional Companies: only the first Addco section has 3 suffix rows.
    _start_step(request, 18)
    additional_companies.click(timeout=30000)
    models_page.reposition_suffix_third_row_to_second(
        addco_brand_one,
        second_row_key=addco_suffix_rows_one[1][0],
        third_row_key=addco_suffix_rows_one[2][0],
        addco=True,
    )
    _complete_step(request, 18)

    # Move the second Addco section to the top of the Addco section list.
    _start_step(request, 19)
    models_page.reposition_section_to_top(
        addco_brand_two,
        addco=True,
    )
    _complete_step(request, 19)

    _start_step(request, 20)
    details_page.click_models_tab()
    ApplicationsPage(page).click_all_models()
    one, two, three = initial_main
    main_before = (
        three,
        replace(one, suffixes=(one.suffixes[0].reorder(),)),
        replace(two, suffixes=(two.suffixes[0].reorder(), main_extra)),
    )
    models_page.snapshot(main_before, "Anish before Models swap")
    models_page.swap_last(main_before[-1])
    main = models_page.snapshot(
        (*main_before[:-1], main_before[-1].swap()), "Anish after Models swap"
    )
    _complete_step(request, 20)

    _start_step(request, 21)
    details_page.click_additional_companies_tab()
    first, second = initial_addco
    addco_before = (
        second,
        replace(first, suffixes=(addco_extra, first.suffixes[1].reorder())),
    )
    models_page.snapshot(addco_before, "Anish before Addco swap", company=addco_name)
    models_page.swap_last(addco_before[-1], addco=True)
    addco = models_page.snapshot(
        (second, addco_before[-1].swap()), "Anish after Addco swap", company=addco_name
    )
    _complete_step(request, 21)

    _start_step(request, 22)
    details_page.click_action_items_tab()
    details_page.create_write_up_action_item()
    details_page.validate_write_up_action_item()
    _complete_step(request, 22)

    _start_step(request, 23)
    details_page.click_models_tab()
    page.get_by_text("Under Review Models", exact=True).click(timeout=30_000)
    models_page.snapshot(main, "Models before recommendation")
    details_page.list_all_unrecommended_models(tuple(model_numbers))
    models_page.check_recommendations(main)
    details_page.click_additional_companies_tab()
    models_page.snapshot(addco, "Addco before recommendation", company=addco_name)
    details_page.list_additional_company_models(addco_model_numbers[0])
    models_page.check_recommendations(addco)
    _complete_step(request, 23)

    _start_step(request, 24)
    details_page.change_application_status("Second-Review")
    _complete_step(request, 24)
    _start_step(request, 25)
    details_page.change_application_status("List")
    _complete_step(request, 25)

    _start_step(request, 26)
    page.get_by_text("Log out", exact=True).click(timeout=15_000)
    expect(page.locator(LoginPage.USERNAME)).to_be_visible(timeout=30_000)
    login_page.validate_login_page()
    username, password = settings.credentials_for("vanessa")
    login_page.login(username=username, password=password)
    login_page.wait_for_login_navigation()
    login_page.validate_successful_login()
    details_url = settings.application_details_url(application_id)
    page.goto(details_url, wait_until="domcontentloaded", timeout=60_000)
    details_page.validate_application_details(application_id)
    expect(details_page.application_status_value()).to_have_text("List", timeout=30_000)
    _complete_step(request, 26)

    _start_step(request, 27)
    details_page.wait_until_list_action_enabled()
    details_page.list_application()
    details_page.open_certificate_preview(application_id)
    preview = models_page.preview_grid()
    models_page.snapshot(main + addco, "Preview Certificate", preview=preview)
    _complete_step(request, 27)

    _start_step(request, 28)
    pdf_path = details_page.complete_application(
        download_directory=Path("reports/downloads"), application_id=application_id
    )
    details_page.wait_for_application_completion()
    assert pdf_path.is_file() and pdf_path.stat().st_size, f"Missing or empty PDF {pdf_path}"
    _complete_step(request, 28)

    _start_step(request, 29)
    page.goto(details_url, wait_until="domcontentloaded", timeout=60_000)
    details_page.validate_application_details(application_id)
    file_page = FileDetailsPage(page)
    file_number = file_page.open_from_application()
    request.node.user_properties.append(("file_number", file_number))
    file_page.click_models_tab()
    file_main = models_page.snapshot(main, "File Details Models")
    file_page.click_additional_companies_tab()
    file_addco = models_page.snapshot(addco, "File Details Addco", company=addco_name)
    _complete_step(request, 29)

    _start_step(request, 30)
    page.goto(details_url, wait_until="domcontentloaded", timeout=60_000)
    details_page.validate_application_details(application_id)
    details_page.click_models_tab()
    models_page.snapshot(file_main, "Completed application Models")
    details_page.click_additional_companies_tab()
    models_page.snapshot(file_addco, "Completed application Addco", company=addco_name)
    _complete_step(request, 30)
