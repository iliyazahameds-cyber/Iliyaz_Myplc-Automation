"""Verify models in the admin File Certificate tab and public PLD certificate."""

from __future__ import annotations

import logging
import re
from pathlib import Path

from playwright.sync_api import Page, expect

from mtplc.pages.base_page import BasePage


LOGGER = logging.getLogger(__name__)


class FileCertificateVerificationPage(BasePage):
    """Find a generated file number and verify its certificate models."""

    CERTIFICATE_TAB = (
        "xpath=//a[@ng-click=\"dc.selectTab('certificate')\"]"
    )
    MODEL_HEADING = (
        "xpath=//h4[@class='black-pearl san-serif fw-600']"
    )

    def __init__(self, page: Page) -> None:
        super().__init__(page)

    def get_file_number(self) -> str:
        """Extract the generated file number from the File Details URL."""
        match = re.search(r"#/details/(\d+)(?:/|$)", self.page.url)
        if match:
            return match.group(1)

        # Fallback for cases where the application navigated without the
        # expected File Details hash route.
        body_text = self.page.locator("body").inner_text()
        match = re.search(r"\bUPC\s+(\d+)\b", body_text)
        if match:
            return match.group(1)

        raise AssertionError(
            "Could not read the generated file number from the File Details "
            f"URL or page. Current URL: {self.page.url}"
        )

    def _scroll_to_models(self, model_numbers: tuple[str, ...]) -> None:
        """Scroll the certificate slowly until every requested model appears."""
        heading = self.page.locator(self.MODEL_HEADING).first
        heading.wait_for(state="attached", timeout=60000)
        viewport_height = self.page.evaluate("() => window.innerHeight")

        for _ in range(30):
            all_models_in_view = True

            for model_number in model_numbers:
                model = self.page.get_by_text(model_number, exact=True).first
                if not model.count():
                    all_models_in_view = False
                    break
                bounds = model.bounding_box()
                if (
                    bounds is None
                    or bounds["y"] < 0
                    or bounds["y"] + bounds["height"] > viewport_height
                ):
                    all_models_in_view = False
                    break

            if all_models_in_view:
                return

            self.page.mouse.wheel(0, 350)
            self.page.wait_for_timeout(250)

        # Bring any remaining model text into view and let the assertion below
        # report which expected number is missing.
        for model_number in model_numbers:
            model = self.page.get_by_text(model_number, exact=True).first
            if model.count():
                model.scroll_into_view_if_needed(timeout=15000)

    def _verify_models(self, model_numbers: tuple[str, ...]) -> None:
        if not model_numbers:
            raise ValueError("Provide at least one model number to verify.")

        for model_number in model_numbers:
            model = self.page.get_by_text(model_number, exact=True).first
            expect(model).to_be_visible(timeout=30000)

    def verify_admin_certificate_models(
        self,
        model_numbers: tuple[str, ...],
    ) -> None:
        """Open the File Certificate tab and verify the listed models."""
        certificate_tab = self.page.locator(self.CERTIFICATE_TAB)
        expect(certificate_tab).to_be_visible(timeout=30000)
        certificate_tab.click(timeout=15000)

        expect(self.page.locator(self.MODEL_HEADING).first).to_be_attached(
            timeout=60000
        )
        self._scroll_to_models(model_numbers)
        self._verify_models(model_numbers)

        LOGGER.info(
            "Verified %d models in the admin File Certificate tab",
            len(model_numbers),
        )

    def open_public_pld_certificate(
        self,
        base_url: str,
        file_number: str,
    ) -> None:
        """Open the public QA certificate using the generated file number."""
        certificate_url = (
            f"{base_url.rstrip('/')}/certificate#/{file_number}"
        )
        self.page.goto(
            certificate_url,
            wait_until="domcontentloaded",
            timeout=60000,
        )
        LOGGER.info("Opened public PLD certificate: %s", certificate_url)

    def verify_public_pld_models(
        self,
        model_numbers: tuple[str, ...],
    ) -> None:
        """Scroll the public certificate and verify each model number."""
        expect(self.page.locator(self.MODEL_HEADING).first).to_be_attached(
            timeout=60000
        )
        self._scroll_to_models(model_numbers)
        self._verify_models(model_numbers)

        LOGGER.info(
            "Verified %d models in the public PLD certificate",
            len(model_numbers),
        )

    def capture_screenshot(
        self,
        output_path: Path,
    ) -> Path:
        """Save a full-page certificate screenshot."""
        output_path.parent.mkdir(parents=True, exist_ok=True)
        self.page.screenshot(
            path=str(output_path),
            full_page=True,
        )
        return output_path