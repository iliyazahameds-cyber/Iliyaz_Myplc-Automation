"""Run the five MTPLC end-to-end smoke scenarios in one pytest session."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest


PROJECT_ROOT = Path(__file__).resolve().parent
SMOKE_TESTS = (
    (
        "tests",
        "mtplc",
        "test_models_add_section.py",
        "test_create_application_add_sections_list_and_complete",
    ),
    (
        "tests",
        "mtplc",
        "test_models_add_edit_delete.py",
        "test_create_application_model_section_crud_and_complete",
    ),
    (
        "tests",
        "mtplc",
        "test_models_copy_paste.py",
        "test_create_application_models_copy_paste_and_complete",
    ),
    (
        "tests",
        "mtplc",
        "test_model_template_xlsx_upload.py",
        "test_create_application_upload_model_workbook_and_complete",
    ),
    (
        "tests",
        "mtplc",
        "test_additional_company.py",
        "test_create_application_additional_company_and_complete",
    ),
)


def main() -> int:
    """Run only the requested workflows and forward pytest options."""
    test_targets = [
        f"{PROJECT_ROOT.joinpath(*parts[:-1])}::{parts[-1]}"
        for parts in SMOKE_TESTS
    ]
    return int(pytest.main([*test_targets, *sys.argv[1:]]))


if __name__ == "__main__":
    raise SystemExit(main())
