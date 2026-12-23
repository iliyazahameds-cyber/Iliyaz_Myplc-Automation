"""Additional Companies creation, cancellation, and synchronization checks."""

from __future__ import annotations

from dataclasses import dataclass, replace
import re

from playwright.sync_api import Locator, expect

from mtplc.config.settings import settings
from mtplc.pages.application_details_page import ApplicationDetailsPage
from mtplc.pages.models_suffix_reposition_page import (
    ModelsSuffixRepositionPage,
    Section,
)


@dataclass(frozen=True)
class Company:
    name: str
    sections: tuple[Section, ...]


class AdditionalCompanySyncPage(ModelsSuffixRepositionPage):
    """Reuse the existing grid workflows and verify one company at a time."""

    @property
    def company_tabs(self) -> Locator:
        # Each name also appears in Company Details. Restrict the match to tabs.
        return self.page.locator(
            'a[ng-click*="getselectedAddCoTab"]:visible, ul.nav-tabs a:visible, [role="tab"]:visible'
        ).filter(has_text=re.compile(r"^\s*Automation Addco "))

    @property
    def company_name_field(self) -> Locator:
        by_label = self.page.get_by_label("Additional Company Name", exact=True)
        by_placeholder = self.page.get_by_placeholder("Enter Additional Company Name", exact=True)
        return by_label.or_(by_placeholder).and_(self.page.locator("input:visible"))

    def expect_companies(self, names: tuple[str, ...]) -> None:
        expect(self.company_tabs, "Additional Company tabs and their order").to_have_text(list(names))

    def _open_add_company(self, *, first: bool) -> None:
        label = "Add Additional Company" if first else "Add Company"
        self.page.get_by_text(
            re.compile(rf"^\s*\+?\s*{re.escape(label)}\s*$")
        ).and_(self.page.locator(":visible")).click()
        expect(self.company_name_field).to_be_editable()

    def _cancel_add_company_form(self) -> None:
        # The form footer can be outside its content wrapper.
        # The grid can also display a Cancel recommendation button. Use the
        # closest container to the company field that has its own Cancel.
        container = self.company_name_field.locator(
            "xpath=ancestor::*[.//*[self::button or self::a][normalize-space(.)='Cancel']][1]"
        )
        container.locator("button:visible, a:visible").filter(
            has_text=re.compile(r"^\s*Cancel\s*$")
        ).click()
        expect(self.company_name_field).to_be_hidden()

    def cancel_new_company(self, name: str) -> None:
        self._open_add_company(first=True)
        self.company_name_field.fill(name)
        expect(self.company_name_field).to_have_value(name)
        self._cancel_add_company_form()
        expect(self.company_tabs).to_have_count(0)
        expect(self.page.get_by_text("No additional companies for review.", exact=True)).to_be_visible()

    def add_company(self, company: Company, *, first: bool = False) -> None:
        self._open_add_company(first=first)
        section = company.sections[0]
        self._create_addco_section(
            company.name, section.brand, section.header, self._footer(section), list(section.models)
        )
        self.select_company(company)
        self._add_company_suffixes(section)
        for previous, section in zip(company.sections, company.sections[1:]):
            self.addco_section_after(
                previous.brand, company.name, section.brand, section.header,
                self._footer(section), list(section.models),
            )
            self._add_company_suffixes(section)

    def _add_company_suffixes(self, section: Section) -> None:
        for suffix in section.suffixes:
            self.addco_suffix(section.brand, suffix.name, suffix.description, list(suffix.rows))

    @staticmethod
    def _footer(section: Section) -> str:
        return section.header.replace(" Header ", " Footer ", 1)

    def select_company(self, company: Company) -> None:
        tab = self.company_tabs.filter(
            has_text=re.compile(rf"^\s*{re.escape(company.name)}\s*$")
        )
        expect(tab, f"Company tab {company.name}").to_have_count(1)
        tab.click()
        section = company.sections[0]
        expect(self._section(section.brand, addco=True).get_by_text(section.models[0][-2], exact=True)).to_be_visible()

    def cancel_company_edit(self, company: Company, unsaved_name: str) -> None:
        self.select_company(company)
        details = self.page.locator(".addco-panel:visible").filter(
            # The heading gains an Unsaved changes badge when the value changes.
            has=self.page.get_by_role("heading", name=re.compile(r"^Company Details\b"))
        )
        expect(details).to_be_visible()
        details.get_by_role("button", name="Edit", exact=True).click()
        # The inline editor's label is separate from the input in MyPLC.
        edit_name = details.get_by_label("Additional Company Name", exact=True).or_(
            details.locator('input[ng-model="aadc.editAddCoInfo.companyName"]')
        )
        expect(edit_name).to_have_value(company.name)
        edit_name.fill(unsaved_name)
        expect(details.get_by_text("Unsaved changes", exact=True)).to_be_visible()
        expect(edit_name).to_have_value(unsaved_name)
        details.get_by_role("button", name="Cancel", exact=True).click()
        expect(edit_name).to_be_hidden()
        expect(details.get_by_text(company.name, exact=True)).to_be_visible()
        expect(self.company_tabs.filter(has_text=unsaved_name)).to_have_count(0)

    def capture_companies(
        self, companies: tuple[Company, ...], stage: str,
    ) -> tuple[Company, ...]:
        self.expect_companies(tuple(company.name for company in companies))
        captured = []
        for company in companies:
            self.select_company(company)
            for other in companies:
                if other != company:
                    for section in other.sections:
                        for row in section.models:
                            expect(
                                self.page.get_by_text(row[-2], exact=True).and_(
                                    self.page.locator(":visible")
                                ),
                                f"{stage}: {other.name} model visible under {company.name}",
                            ).to_have_count(0)
            # The selected File Details tab is already verified above. Its
            # hidden Certificate tab can contain an earlier company-name match.
            application_company = company.name if "/admin/applications" in self.page.url.casefold() else ""
            sections = self.snapshot(company.sections, f"{stage}: {company.name}", company=application_company)
            captured.append(replace(company, sections=sections))
        return tuple(captured)

    def verify_certificate(self, main: tuple[Section, ...], companies: tuple[Company, ...]) -> None:
        preview = self.preview_grid()
        for company in companies:
            expect(
                preview.get_by_text(company.name, exact=False).first,
                f"Certificate preview is missing {company.name}",
            ).to_be_visible()
        addco = tuple(section for company in companies for section in company.sections)
        self.snapshot(main + addco, "Certificate preview", preview=preview)


class AdditionalCompanyApplicationDetailsPage(ApplicationDetailsPage):
    """Handle the no-invoice confirmation in this QA scenario."""

    def accept_optional_yes_confirmation(self, expected_outcome: Locator | None = None) -> bool:
        if expected_outcome is None:
            return super().accept_optional_yes_confirmation()

        invoice = self.page.locator('.modal[role="dialog"]:visible').filter(
            has=self.page.locator(".modal-title").filter(has_text="NO Open/Paid Invoice")
        )
        confirm = invoice.locator('button[ng-click="uib.onConfirm()"]')
        yes = self.page.get_by_role("dialog").get_by_role("button", name="Yes", exact=True)
        timeout = settings.expect_timeout_ms
        outcome = self.wait_for_first(confirm, yes, expected_outcome, timeout=timeout)
        if outcome == 2:
            return False
        if outcome == 0:
            confirm.click()
            expect(invoice).to_be_hidden(timeout=timeout)
            if self.wait_for_first(yes, expected_outcome, timeout=timeout) == 0:
                yes.click()
        else:
            yes.click()
        expect(expected_outcome).to_be_visible(timeout=timeout)
        return True
