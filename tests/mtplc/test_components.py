"""Component tests for shared page-object building blocks.

They run against small HTML pages that mimic MyPLC markup, need no network or
credentials, and finish in seconds. Several of them reproduce the timing
problems that made the end-to-end suite flaky (elements that render late,
optional confirmation dialogs) and prove the page objects now wait correctly.
"""
from __future__ import annotations

import pytest
from playwright.sync_api import Page, expect

from mtplc.components.models import DraftModelRows, ModelSectionForm, ModelsActionBar
from mtplc.config.settings import settings
from mtplc.pages.application_details_page import ApplicationDetailsPage
from mtplc.pages.applications_page import ApplicationsPage
from mtplc.pages.base_page import BasePage
from mtplc.pages.clients_page import ClientsPage
from mtplc.pages.login_page import LoginPage
from mtplc.pages.logout_page import LogoutPage
from mtplc.pages.mx_clients_page import MXClientsPage

pytestmark = pytest.mark.component


# --------------------------------------------------------------------------- #
# BasePage.wait_for_first                                                     #
# --------------------------------------------------------------------------- #
def test_wait_for_first_returns_the_outcome_that_appears_later(page: Page) -> None:
    page.set_content(
        """
        <div id="a" hidden>A</div><div id="b" hidden>B</div>
        <script>setTimeout(() => document.querySelector('#b').hidden = false, 400)</script>
        """
    )
    assert BasePage(page).wait_for_first(page.locator("#a"), page.locator("#b")) == 1


def test_wait_for_first_ignores_hidden_duplicates(page: Page) -> None:
    page.set_content('<p class="x" hidden>hidden</p><p class="x">shown</p><p id="y" hidden>y</p>')
    assert BasePage(page).wait_for_first(page.locator("p.x"), page.locator("#y")) == 0


def test_wait_for_first_times_out_with_a_readable_error(page: Page) -> None:
    page.set_content("<div id='a' hidden></div>")
    with pytest.raises(AssertionError, match="None of the expected elements"):
        BasePage(page).wait_for_first(page.locator("#a"), timeout=300)


# --------------------------------------------------------------------------- #
# Clients: certification checkbox that renders late (was a real flake)       #
# --------------------------------------------------------------------------- #
NEW_APPLICATION_FORM = """
<a class="btn btn-edit btn-primary" id="new">New File Application</a>
<div id="form"></div>
<script>
  document.querySelector('#new').addEventListener('click', () => {
    // The overlay renders the Start button first and the options later,
    // exactly the window in which the old code called count() == 0.
    document.querySelector('#form').innerHTML =
      '<button class="btn btn-primary btn-block" id="start">Start Application</button>';
    setTimeout(() => {
      document.querySelector('#form').insertAdjacentHTML('afterbegin',
        '<label><input type="checkbox"> UPC</label>' +
        '<label><input type="checkbox"> cUPC</label>');
    }, 500);
  });
</script>
"""


def test_select_cupc_waits_for_late_rendered_options(page: Page) -> None:
    page.set_content(NEW_APPLICATION_FORM)
    clients = ClientsPage(page)
    clients.click_new_file_application()
    clients.select_cupc()
    expect(clients.certification_checkbox("cUPC")).to_be_checked()
    expect(clients.certification_checkbox("UPC")).not_to_be_checked()


def test_select_mexico_expands_international_when_collapsed(page: Page) -> None:
    page.set_content(
        """
        <h3 onclick="document.querySelector('#intl').hidden = false">International</h3>
        <div id="intl" hidden><label><input type="checkbox"> Mexico</label></div>
        """
    )
    mx = MXClientsPage(page)
    mx.select_mexico()
    expect(mx.mexico_checkbox).to_be_checked()


# --------------------------------------------------------------------------- #
# Models grid                                                                 #
# --------------------------------------------------------------------------- #
MODELS_GRID = """
<style>[contenteditable] { display: block; min-width: 80px; min-height: 20px; }</style>
<table><tbody>
  <tr class="draft-product-row">
    <td><input type="checkbox"></td>
    <td><div contenteditable="true" class="draft-rich-input"></div></td>
    <td><div contenteditable="true" class="draft-rich-input"></div></td>
    <td><div contenteditable="true"></div></td>
    <td><div contenteditable="true"></div></td>
    <td><div contenteditable="true"></div></td>
  </tr>
</tbody></table>
<button class="btn btn-success btn-sm ng-hide" style="display:none">Save</button>
<button class="btn btn-success btn-sm ng-scope" id="save">Save</button>
<div id="confirm" role="dialog" hidden>
  <p>Are you sure you want to save row changes?</p>
  <button id="yes">Yes</button>
</div>
<div id="toast" hidden>Models data updated successfully</div>
<script>
  const blurred = [];
  document.querySelectorAll('[contenteditable]').forEach(cell =>
    cell.addEventListener('blur', () => blurred.push(cell.textContent)));
  window.blurred = blurred;
  document.querySelector('#save').onclick = () =>
    setTimeout(() => document.querySelector('#confirm').hidden = false, 300);
  document.querySelector('#yes').onclick = () => {
    document.querySelector('#confirm').hidden = true;
    setTimeout(() => document.querySelector('#toast').hidden = false, 300);
  };
</script>
"""


def test_draft_row_fill_commits_each_cell_with_blur(page: Page) -> None:
    page.set_content(MODELS_GRID)
    DraftModelRows(page).fill_row(
        model_number="M-1", description="Desc", iapmo_westand="W", cal_green="C", leed="L"
    )
    cells = page.locator("tr.draft-product-row td div[contenteditable]")
    expect(cells).to_have_text(["M-1", "Desc", "W", "C", "L"])
    # ng-blur is what copies the text into the AngularJS model.
    assert page.evaluate("window.blurred") == ["M-1", "Desc", "W", "C", "L"]


def test_models_action_bar_saves_confirms_and_waits_for_success(page: Page) -> None:
    page.set_content(MODELS_GRID)
    bar = ModelsActionBar(page)
    bar.save_and_confirm()
    expect(page.locator("#confirm")).to_be_hidden()
    expect(bar.success_message).to_be_visible()


def test_section_form_fills_iframes_and_waits_until_closed(page: Page) -> None:
    page.set_content(
        """
        <div id="form">
          <input placeholder="Enter Brand Name">
          <iframe srcdoc="<body contenteditable='true'></body>"></iframe>
          <iframe srcdoc="<body contenteditable='true'></body>"></iframe>
          <button onclick="setTimeout(() => document.querySelector('#form').remove(), 200)">
            <i class="fa fa-save"></i> Save
          </button>
        </div>
        """
    )
    form = ModelSectionForm(page)
    form.fill("Brand", "Header text", "Footer text")
    expect(page.frame_locator("iframe").nth(1).locator("body")).to_have_text("Footer text")
    form.save()
    expect(page.locator("#form")).to_have_count(0)


def test_add_row_after_waits_for_the_new_draft_row(page: Page) -> None:
    page.set_content(
        """
        <style>[contenteditable] { display: block; min-width: 80px; min-height: 20px; }</style>
        <button class="btn" onclick="document.querySelector('#menu').style.display='block'">
          Add Row
        </button>
        <ul id="menu" class="dropdown-menu" style="display:none">
          <li><a>Before</a></li>
          <li><a id="after">After</a></li>
        </ul>
        <table><tbody id="rows"></tbody></table>
        <script>
          document.querySelector('#after').onclick = () => setTimeout(() =>
            document.querySelector('#rows').insertAdjacentHTML('beforeend',
              '<tr class="draft-product-row"><td></td><td><div contenteditable="true"></div></td></tr>'),
            400);
        </script>
        """
    )
    applications = ApplicationsPage(page)
    applications.click_add_row()
    applications.click_after()
    applications.enter_draft_model_number("NEW-1")
    expect(page.locator("tr.draft-product-row div[contenteditable]")).to_have_text("NEW-1")


# --------------------------------------------------------------------------- #
# Application status / List: optional confirmations (were real flakes)       #
# --------------------------------------------------------------------------- #
STATUS_EDITOR = """
<h4>Application Status: <span ng-click="afc.editApplicationStatusClick()" id="value">Incomplete</span></h4>
<application-statuses-drop-down hidden>
  <button id="dd">Select</button>
  <div id="opts" hidden><a class="dropdown-item ng-binding">List</a></div>
</application-statuses-drop-down>
<button ng-click="afc.updateStatus(afc.selectedApplicationStatus)" hidden>Save</button>
<div role="dialog" id="yes-dialog" hidden><button id="yes">Yes</button></div>
<script>
  const ask = %s;
  const dd = document.querySelector('application-statuses-drop-down');
  const save = document.querySelector('button[ng-click^="afc.updateStatus"]');
  document.querySelector('#value').onclick = () => { dd.hidden = false; save.hidden = false; };
  document.querySelector('#dd').onclick = () => document.querySelector('#opts').hidden = false;
  document.querySelector('.dropdown-item').onclick = () => {
    document.querySelector('#dd').textContent = 'List';
    document.querySelector('#opts').hidden = true;
  };
  const apply = () => setTimeout(() => {
    document.querySelector('#value').textContent = 'List'; dd.hidden = true; save.hidden = true;
  }, 300);
  save.onclick = () => ask
    ? setTimeout(() => document.querySelector('#yes-dialog').hidden = false, 3500)
    : apply();
  document.querySelector('#yes').onclick = () => {
    document.querySelector('#yes-dialog').remove(); apply();
  };
</script>
"""


@pytest.mark.parametrize("asks_for_confirmation", [False, True], ids=["no-dialog", "slow-yes-dialog"])
def test_change_application_status_handles_optional_slow_yes_dialog(
    page: Page, asks_for_confirmation: bool
) -> None:
    # The Yes dialog appears after 3.5 s: the old fixed 3 s wait missed it.
    page.set_content(STATUS_EDITOR % ("true" if asks_for_confirmation else "false"))
    details = ApplicationDetailsPage(page)
    details.change_application_status("List")
    expect(details.application_status_value()).to_have_text("List")


LIST_ACTION = """
<h4>Application Status: <span ng-click="afc.editApplicationStatusClick()" id="value">Incomplete</span></h4>
<button type="button" id="menu"><i class="fa fa-bars"></i></button>
<a class="btn" id="list" hidden>List</a>
<div role="dialog" id="confirm" hidden><button id="ok">Confirm</button></div>
<script>
  const mode = '%s';
  const setListed = () => setTimeout(() => document.querySelector('#value').textContent = 'List', 300);
  document.querySelector('#menu').onclick = () => document.querySelector('#list').hidden = false;
  document.querySelector('#list').onclick = () => {
    if (mode === 'dialog') {
      setTimeout(() => document.querySelector('#confirm').hidden = false, 600);
    } else if (mode === 'native') {
      if (window.confirm('List this application?')) setListed();
    } else {
      setListed();
    }
  };
  document.querySelector('#ok').onclick = () => {
    document.querySelector('#confirm').remove(); setListed();
  };
</script>
"""


@pytest.mark.parametrize("mode", ["dialog", "native", "direct"])
def test_list_application_handles_every_confirmation_style(page: Page, mode: str) -> None:
    page.set_content(LIST_ACTION % mode)
    details = ApplicationDetailsPage(page)
    details.list_application()
    expect(details.application_status_value()).to_have_text("List")


def test_additional_companies_tab_accepts_empty_state(page: Page) -> None:
    page.set_content(
        """
        <a ng-click="aadc.selectTab('additional-companies')"
           onclick="setTimeout(() => document.querySelector('#empty').hidden = false, 300)">
          Additional Companies</a>
        <p id="empty" hidden>No additional companies for review.</p>
        """
    )
    details = ApplicationDetailsPage(page)
    details.click_additional_companies_tab()
    details.validate_additional_companies()


# --------------------------------------------------------------------------- #
# Login / logout against a mocked login page                                  #
# --------------------------------------------------------------------------- #
def test_login_and_logout_round_trip(page: Page) -> None:
    login_html = """
        <form onsubmit="event.preventDefault(); location.hash = 'home';">
          <input id="userUserName"><input id="userLogInPassword" type="password">
          <button type="submit">Sign in</button>
        </form>
    """
    home_html = """
        <span data-i18n="nav.clients">Clients</span><a href="#" id="logout">Log out</a>
    """
    page.route(
        f"{settings.base_url}/**",
        lambda route: route.fulfill(content_type="text/html", body=login_html),
    )
    page.route(
        settings.url("admin/home"),
        lambda route: route.fulfill(
            content_type="text/html",
            body=home_html.replace(
                'href="#"', f'href="{settings.base_url}/"'
            ),
        ),
    )
    login = LoginPage(page)
    login.open()
    login.username.fill("someone")
    login.password.fill("secret")
    # Simulate the server redirect that follows a successful login.
    page.goto(settings.url("admin/home"))
    login.wait_for_login_navigation()

    logout = LogoutPage(page)
    logout.logout()
    logout.validate_successful_logout()
