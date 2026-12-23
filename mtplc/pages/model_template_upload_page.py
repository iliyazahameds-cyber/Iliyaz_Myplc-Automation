"""Page object for preparing and uploading an application-specific workbook."""

from __future__ import annotations

import logging
import re
import shutil
from pathlib import Path

from openpyxl import load_workbook

from mtplc.pages.application_details_page import ApplicationDetailsPage
from mtplc.pages.base_page import BasePage


LOGGER = logging.getLogger(__name__)


class ModelTemplateUploadPage(BasePage):
    """Copy, name, upload, and verify a populated model workbook."""

    def create_application_workbook(
        self,
        source_workbook: Path,
        application_number: str,
    ) -> tuple[Path, tuple[str, ...]]:
        """Copy the source workbook with the new application number in its name."""
        source_workbook = Path(source_workbook)

        if not source_workbook.is_file():
            raise FileNotFoundError(
                f"Model workbook was not found: {source_workbook}"
            )

        match = re.fullmatch(r"P-(\d+)", application_number, re.IGNORECASE)
        if match is None:
            raise ValueError(
                "Application number must use the format P-<digits>, "
                f"not {application_number!r}."
            )

        # Derive the client prefix from a source name such as:
        # ZHEJIANG LONGDA WATER TECHNOLOGIES CO., LTD.-P-255864.xlsx
        source_stem = re.sub(
            r"-P-\d+$",
            "",
            source_workbook.stem,
            flags=re.IGNORECASE,
        ).strip()
        if not source_stem:
            raise ValueError(
                f"Could not derive the client name from {source_workbook.name!r}."
            )

        output_directory = Path("reports/generated_model_templates")
        output_directory.mkdir(parents=True, exist_ok=True)

        output_workbook = (
            output_directory / f"{source_stem}-{application_number}.xlsx"
        ).resolve()
        shutil.copy2(source_workbook, output_workbook)

        model_numbers = self._read_model_numbers(output_workbook)

        LOGGER.info(
            "Prepared workbook %s with %d model numbers",
            output_workbook,
            len(model_numbers),
        )
        return output_workbook, model_numbers

    @staticmethod
    def _read_model_numbers(workbook_path: Path) -> tuple[str, ...]:
        """Read unique values below the Model Number header in the first sheet."""
        workbook = load_workbook(
            workbook_path,
            read_only=True,
            data_only=True,
        )
        try:
            worksheet = workbook.worksheets[0]
            model_column: int | None = None
            model_numbers: list[str] = []

            for row in worksheet.iter_rows():
                model_number_header = next(
                    (
                        cell
                        for cell in row
                        if str(cell.value or "").strip().casefold()
                        == "model number"
                    ),
                    None,
                )

                if model_number_header is not None:
                    model_column = model_number_header.column
                    continue

                first_value = str(row[0].value or "").strip().casefold()
                if first_value in {
                    "section heading",
                    "section footer",
                    "option",
                    "suffix",
                    "key",
                }:
                    model_column = None
                    continue

                if model_column is None:
                    continue

                value = worksheet.cell(
                    row=row[0].row,
                    column=model_column,
                ).value
                model_number = str(value or "").strip()

                if not model_number:
                    continue

                if model_number.casefold() in {
                    "model number",
                    "suffix",
                    "key",
                }:
                    continue

                model_numbers.append(model_number)

            unique_model_numbers = tuple(dict.fromkeys(model_numbers))
            if not unique_model_numbers:
                raise ValueError(
                    "No model numbers were found under a 'Model Number' "
                    f"column in {workbook_path}."
                )

            return unique_model_numbers
        finally:
            workbook.close()

    def upload_workbook_and_verify_models(
        self,
        application_details_page: ApplicationDetailsPage,
        workbook_path: Path,
        model_numbers: tuple[str, ...],
    ) -> None:
        """Upload through the existing Application Details page object."""
        if not workbook_path.is_file():
            raise FileNotFoundError(
                f"Generated model workbook was not found: {workbook_path}"
            )

        if not model_numbers:
            raise ValueError("No model numbers were supplied for verification.")

        application_details_page.upload_model_template_flow(
            file_path=str(workbook_path),
            expected_model_number=model_numbers[0],
        )

        missing_models = [
            model_number
            for model_number in model_numbers
            if not application_details_page.is_model_uploaded(model_number)
        ]
        if missing_models:
            raise AssertionError(
                "These model numbers were not visible after workbook upload: "
                + ", ".join(missing_models)
            )

        LOGGER.info(
            "Verified all %d uploaded model numbers",
            len(model_numbers),
        )