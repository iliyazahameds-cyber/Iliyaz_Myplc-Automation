"""Multi-page business flows around an application."""
from __future__ import annotations

import logging

from playwright.sync_api import Page

from mtplc.config.settings import settings
from mtplc.pages.application_details_page import ApplicationDetailsPage
from mtplc.pages.clients_page import ClientsPage

LOGGER = logging.getLogger(__name__)


def create_cupc_application(page: Page, client_kind: str = "cupc") -> str:
    """Create a fresh cUPC application with its initial setup done.

    Steps: open the client's Applications tab → New File Application →
    cUPC → Start Application → assign product code, received date,
    engineer and testing lab. Returns the numeric application ID.

    Every end-to-end scenario starts from its *own* new application, so
    scenarios never depend on each other or on records left in QA.
    """
    clients_page = ClientsPage(page)
    clients_page.open_client_applications(settings.client_id(client_kind))
    application_id = clients_page.start_new_file_application()

    details_page = ApplicationDetailsPage(page)
    details_page.validate_application_details(application_id)
    details_page.complete_initial_application_setup()
    LOGGER.info("Application P-%s created and set up", application_id)
    return application_id


def open_application(page: Page, application_id: str) -> ApplicationDetailsPage:
    """Open an application's Details page directly by its numeric ID."""
    page.goto(settings.application_details_url(application_id), wait_until="domcontentloaded")
    details_page = ApplicationDetailsPage(page)
    details_page.validate_application_details(application_id)
    return details_page
