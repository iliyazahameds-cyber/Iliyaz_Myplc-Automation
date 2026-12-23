"""Phase Zero: create and set up a Mexico application."""

from __future__ import annotations

import re

import pytest

from mtplc.config.settings import settings
from mtplc.pages.application_details_page import ApplicationDetailsPage
from mtplc.pages.launch_page import LaunchPage
from mtplc.pages.login_page import LoginPage
from mtplc.pages.mx_clients_page import MXClientsPage


pytestmark = [pytest.mark.e2e, pytest.mark.roles("vanessa")]




@pytest.mark.smoke
def test_phase_zero_create_mx_file_application(page, request):
    """Create a Mexico application, complete setup, and open Add Section."""
    launch_page = LaunchPage(page)
    login_page = LoginPage(page)
    mx_clients_page = MXClientsPage(page)

    # Log in as Vanessa.
    launch_page.open()
    login_page.validate_login_page()

    username, password = settings.credentials_for("vanessa")
    login_page.login(username=username, password=password)
    login_page.wait_for_login_navigation()
    login_page.validate_successful_login()

    # Resume a specified application, or create a new Mexico application.
    application_number = request.config.getoption("application_number")

    if application_number:
        match = re.fullmatch(
            r"P-(\d+)",
            application_number.strip(),
            re.IGNORECASE,
        )
        if match is None:
            pytest.fail(
                "--application-number must use the format P-<digits> "
                "when resuming Phase Zero."
            )

        application_id = match.group(1)
        page.goto(
            settings.application_details_url(application_id),
            wait_until="commit",
        )
    else:
        mx_clients_page.open_client_applications(settings.client_id("mexico"))
        application_id = (
            mx_clients_page.start_new_mx_file_application()
        )

    request.node.user_properties.append(
        ("application_number", f"P-{application_id}")
    )
    request.node.user_properties.append(
        ("application_type", "MX / Mexico")
    )

    # Reuse the normal setup flow.
    details_page = ApplicationDetailsPage(page)
    details_page.validate_application_details(application_id)
    details_page.complete_initial_application_setup()

    # Continue into the existing Models flow.
