"""Add a model row after an existing model on an existing application.

Precondition (test data): the application and model configured under
``existing_application`` in ``mtplc/config/test_data/<env>.json`` exist, the
application is still Incomplete, and the engineer role can edit it. Override
with ``MTPLC_EXISTING_APPLICATION`` / ``MTPLC_EXISTING_MODEL``.
"""
from __future__ import annotations

import os

import pytest

from mtplc.config.settings import settings
from mtplc.pages.applications_page import ApplicationsPage
from mtplc.support.random_data import unique_name

pytestmark = [pytest.mark.e2e, pytest.mark.roles("engineer")]

EXISTING = settings.data("existing_application", {})
APPLICATION_NUMBER = os.getenv("MTPLC_EXISTING_APPLICATION") or EXISTING.get("application_number")
ANCHOR_MODEL = os.getenv("MTPLC_EXISTING_MODEL") or EXISTING.get("model_number")


@pytest.mark.smoke
def test_add_model_after(page, auth) -> None:
    """Applications → Incomplete → open application → Models → All Models →
    select model → Add Row → After → fill → Save → Yes → success."""
    if not (APPLICATION_NUMBER and ANCHOR_MODEL):
        pytest.fail(
            "PRECONDITION: existing_application test data is not configured.",
            pytrace=False,
        )

    auth.login_as("engineer")

    applications_page = ApplicationsPage(page)
    applications_page.click_applications()
    applications_page.click_incomplete()
    applications_page.open_application(APPLICATION_NUMBER)

    applications_page.click_models()
    applications_page.click_all_models()
    applications_page.select_model(ANCHOR_MODEL)

    # A unique model number keeps the test re-runnable: re-using a fixed
    # number ("100101") created duplicates on the same application.
    applications_page.add_model_after(model_number=unique_name("AUTO_ROW"))
