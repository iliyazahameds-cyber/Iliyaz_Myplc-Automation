# MyPLC Test Automation (Playwright + pytest)

End-to-end and component test automation for **IAPMO MyPLC** (Product Listing &
Certification). Tests are written in Python with
[Playwright](https://playwright.dev/python/) and run with pytest.

| Suite | Location | What it covers |
|---|---|---|
| **MTPLC** (primary) | `tests/mtplc/`, `mtplc/` | Application workflows across the Vanessa / R&T Engineer / R&T Admin roles: create application, models & sections, additional companies, uploads, List, Complete, PDF |
| Legacy IAPMO | `tests/ui/`, `tests/api/`, `pages/`, `fixtures/` | Older login/client UI tests and API samples (see [Legacy suite](#legacy-suite)) |

---

## 1. Quick start

> **Python 3.10 or newer is required.** macOS ships Python 3.9 as `python3`;
> check with `python3 --version`. If it says 3.9, install a newer one
> (`brew install python@3.12`) and create the virtual environment with
> `python3.12 -m venv .venv` instead.

```bash
# macOS / Linux
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m playwright install chromium
cp .env.example .env          # then fill in the credentials (section 3)

# Sanity check – no network or credentials needed, ~30 s
python -m pytest tests/mtplc -m "unit or component"
```

```powershell
# Windows PowerShell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m playwright install chromium
Copy-Item .env.example .env
python -m pytest tests/mtplc -m "unit or component"
```

If the sanity check is green, your installation is correct. Continue with the
credentials and then run the end-to-end tests.

## 2. Prerequisites

* Python **3.10 – 3.12**
* Network access to the target environment (default `https://qa-myplc.iapmo.org`;
  VPN if your company requires it)
* QA accounts for the roles you want to run (section 3)
* ~1 GB free disk for the Chromium download and test artifacts

## 3. Configuration

All configuration lives in `.env` (git-ignored). `.env.example` documents every
variable. The minimum for end-to-end tests:

```dotenv
BASE_URL=https://qa-myplc.iapmo.org

VANESSA_USERNAME=...            # certification staff
VANESSA_PASSWORD=...
R_AND_T_ENGINEER_USERNAME=...   # R&T engineer
R_AND_T_ENGINEER_PASSWORD=...
R_AND_T_ADMIN_USERNAME=...      # R&T Plumbing Certification Admin
R_AND_T_ADMIN_PASSWORD=...
```

Role passwords fall back to `MTPLC_PASSWORD`; the engineer username falls back
to `MTPLC_USERNAME`.

### Test data

Static test data (client IDs, the existing application used by
`test_add_model.py`, preferred engineer, search terms) is in
`mtplc/config/test_data/default.json`. To change it for one environment add
`mtplc/config/test_data/<TEST_ENV>.json` with only the keys that differ, or
override a value for one run with the variables listed in `.env.example`
(e.g. `MTPLC_CLIENT_ID=6824`).

Workflows that upload a populated model workbook look for it in
`MTPLC_WORKBOOK_DIR` (default: `~/Downloads`). `tests/data/` contains workbooks
that can be used directly: `MTPLC_WORKBOOK_DIR=tests/data`.

### Timeouts

One policy for the whole suite (milliseconds, override in `.env`):

| Variable | Default | Used for |
|---|---|---|
| `MTPLC_ACTION_TIMEOUT_MS` | 15000 | click, fill, check |
| `MTPLC_EXPECT_TIMEOUT_MS` | 30000 | `expect(...)` assertions |
| `MTPLC_NAVIGATION_TIMEOUT_MS` | 60000 | `goto`, reload, login redirect |
| `MTPLC_LONG_TIMEOUT_MS` | 120000 | uploads, List, Complete, PDF generation |

## 4. Running tests

### By category

Every MTPLC test module is tagged with exactly one category:

| Marker | Needs | Duration | When to run |
|---|---|---|---|
| `unit` | nothing | seconds | always |
| `component` | browser only (mocked HTML) | seconds | always, on every change |
| `e2e` | network + credentials + test data; **creates QA data** | minutes per test | before a release, nightly |

```bash
python -m pytest tests/mtplc -m "unit or component"   # fast checks
python -m pytest tests/mtplc -m e2e                   # full end-to-end
python -m pytest tests/mtplc -m "e2e and smoke"       # e2e smoke subset
python run_mtplc_smoke.py                             # the five model/complete scenarios in one report
```

### One test, headed, slow-motion, debugging

```bash
python -m pytest tests/mtplc/test_models_add_section.py --headed
python -m pytest tests/mtplc/test_models_add_section.py --headed --slowmo 300
python -m pytest "tests/mtplc/test_phase_zero_client_application.py::test_start_new_file_application_selects_cupc_and_submits[cUPC]"
PWDEBUG=1 python -m pytest tests/mtplc/test_launch_login_logout.py   # Playwright Inspector
```

### Application validation workflow (existing application)

```bash
python -m pytest tests/mtplc/test_application_validation.py --application-number P-254481 --headed
python -m pytest tests/mtplc/test_application_validation.py --application-number P-254482 --model-workbook-application-number P-254471
python -m pytest tests/mtplc/test_application_validation.py --phase2-only
python -m pytest tests/mtplc/test_application_validation.py --phase2-resume-from-list
```

### Parallel runs

Unit and component tests can run in parallel: `-n 4` (pytest-xdist).
Run **e2e tests sequentially**: the scenarios log in with the same role
accounts and parallel sessions for one user can invalidate each other.

### Reproducing a failure exactly

Test data (model numbers, picked dropdown options, dates) is random but seeded.
The seed is printed at the top of every run and stored in the HTML report:

```
mtplc: random seed=184467 (replay with MTPLC_RANDOM_SEED=184467)
```

```bash
MTPLC_RANDOM_SEED=184467 python -m pytest tests/mtplc/test_models_add_section.py --headed
```

## 5. Reading the results

### ERROR vs FAILED – triage in one look

| Outcome | Meaning | Who acts |
|---|---|---|
| **ERROR** at setup, message starts with `PRECONDITION:` | The environment is down, credentials are missing, or required test data/workbook is absent. The browser was not even opened. | Whoever owns the environment / `.env` / test data |
| **FAILED** | The test ran and a step or assertion failed. Either a product defect or a test defect. | QA: open the trace, then raise a bug or fix the test |
| PASSED | — | — |

### Artifacts

| Artifact | Location |
|---|---|
| HTML report (per test, with metadata and seed) | `reports/html/report.html` |
| Workflow PDF (per-scenario step table: PASSED / FAILED / NOT EXECUTED) | `reports/IAPMO_MYPLC_Automation_Report.pdf` |
| Playwright trace, video, screenshot of each **failed** test | `reports/test-artifacts/<test>/` |
| JUnit XML (CI) | `reports/junit/results.xml` |
| Allure results | `reports/allure-results/` (`npx allure serve reports/allure-results`) |
| Completion PDFs downloaded by the tests | `reports/downloads/` |

Open a trace to see every action, DOM snapshot and network call of a failed
test:

```bash
python -m playwright show-trace reports/test-artifacts/<test-folder>/trace.zip
```

## 6. Project structure

```
mtplc/
  config/
    settings.py            # single source of runtime settings (env → yaml → test data)
    application_config.py  # finds the target application + populated workbook
    test_data/default.json # static test data; <TEST_ENV>.json overrides
  components/              # UI pieces shared by several pages
    navigation.py          #   side menu, top bar (Log out)
    dialogs.py             #   Yes / Confirm dialogs
    models.py              #   section form, draft-row grid, Save → Yes → success bar
  pages/                   # one page object per screen
  flows/                   # business flows spanning pages (login as role, create application)
  support/
    workflow.py            # step recorder for the workflow PDF/HTML report
    random_data.py         # seeded, reproducible test data
  reporting.py             # workflow PDF/HTML report hooks
tests/mtplc/
  conftest.py              # browser setup, timeouts, preconditions, fixtures (page, auth, workflow)
  test_components.py       # component tests of the shared building blocks
  test_*.py                # unit, component and e2e tests
tests/data/                # model workbooks used by upload scenarios
```

## 7. Writing tests – conventions

These rules are what keep the suite stable. Code review should reject changes
that break them.

### Locator strategy (in order of preference)

1. **Role + accessible name** – `page.get_by_role("button", name="Add Section", exact=True)`
2. **Label / placeholder** – `page.get_by_placeholder("Enter Brand Name", exact=True)`
3. **Visible text** – `page.locator("a").filter(has_text=exact_text("Log out"))`
4. **Test id** – `page.get_by_test_id(...)` (ask the MyPLC developers to add `data-testid` to controls that have no stable name; see `docs/FRAMEWORK_REVIEW.md`)
5. **Stable attribute CSS** – IDs, `ng-click`, `data-i18n`, `placeholder`, `title`
6. **Never:** XPath, positional selectors (`(//button)[2]`), exact `class="..."` strings, AngularJS debug classes (`ng-binding`, `ng-scope`)

Scope locators to their container (`dialog.get_by_role(...)`, `row.locator("td").nth(1)`) instead of searching the whole page.

### Waiting

* Never `wait_for_timeout`, `time.sleep`, or `wait_for_load_state("networkidle")`.
* Every action is followed by an `expect(...)` of its outcome (the dialog closed, the row appeared, the status changed).
* For outcomes that may or may not happen (optional confirmation dialogs), use `BasePage.wait_for_first(dialog_button, expected_result)` and branch on the result. Never `if locator.is_visible():` right after an action.
* After a save, `BasePage.wait_for_angular()` waits until AngularJS has no HTTP request in flight.
* No retry loops around clicks and no `force=True`; they hide the real problem and can save data twice.
* Timeouts come from settings; pass an explicit timeout only for genuinely long server work (`settings.long_timeout_ms`).

### Page objects

* Page objects expose **intent** (`add_section_with_first_model(...)`), tests read as the **business scenario**.
* Shared UI lives in `mtplc/components/`; do not copy a locator into a second page object.
* A page object verifies that its own action finished; the **test** asserts business outcomes.

### Test data and independence

* Each e2e scenario creates the application it works on (`flows.applications.create_cupc_application`). Never depend on another test's data or on execution order.
* Use `mtplc.support.random_data` (`unique_name`, `rng`) – never `random`/`secrets` directly.
* IDs and environment-specific values go in `mtplc/config/test_data/`, not in test files.
* Declare the roles an e2e test needs: `pytestmark = [pytest.mark.e2e, pytest.mark.roles("vanessa", "engineer")]`.

### Template for a new e2e scenario

```python
import pytest

from mtplc.flows.applications import create_cupc_application, open_application
from mtplc.support.random_data import unique_name

pytestmark = [pytest.mark.e2e, pytest.mark.roles("vanessa", "engineer")]

STEPS = [
    "Vanessa: log in",
    "Vanessa: create a cUPC application",
    "Engineer: open the application and change status to List",
]


def test_my_scenario(page, auth, workflow) -> None:
    workflow.begin("My scenario", STEPS)

    with workflow.step(1):
        auth.login_as("vanessa")
    with workflow.step(2):
        application_id = create_cupc_application(page)
        workflow.note("application_number", f"P-{application_id}")
    with workflow.step(3):
        auth.switch_to("engineer")
        details = open_application(page, application_id)
        details.change_application_status("List")
```

`tests/mtplc/test_models_add_section.py` is the reference implementation.

## 8. Flaky tests policy

* Automatic reruns are **off**. A rerun turns an intermittent product or test defect into a green build and, for e2e tests, creates duplicate QA data.
* When a test fails intermittently: open the trace, find the race, fix the wait in the page object, and add a component test that reproduces the late-rendering element (see `tests/mtplc/test_components.py` for examples).
* Use `--reruns 1` only deliberately and temporarily (e.g. while an environment incident is open), never in `pytest.ini`.

## 9. CI

`.github/workflows/playwright.yml`:

| Job | Trigger | Runs |
|---|---|---|
| `checks` | every push / PR | ruff (errors only) + `-m "unit or component"` |
| `e2e` | nightly (Mon–Fri) + manual | `-m e2e` against QA with role credentials from repository secrets |

Required repository secrets for `e2e`: `VANESSA_USERNAME`, `VANESSA_PASSWORD`,
`R_AND_T_ENGINEER_USERNAME`, `R_AND_T_ENGINEER_PASSWORD`,
`R_AND_T_ADMIN_USERNAME`, `R_AND_T_ADMIN_PASSWORD` (optionally
`MTPLC_USERNAME`/`MTPLC_PASSWORD`). If QA is only reachable through the VPN,
run the `e2e` job on a self-hosted runner.

## 10. Troubleshooting

| Symptom | Cause / fix |
|---|---|
| `ERROR ... PRECONDITION: environment not available` | `BASE_URL` unreachable: VPN, DNS, or QA down |
| `ERROR ... PRECONDITION: credentials missing for role(s) ...` | Fill the role variables in `.env` |
| `ERROR ... PRECONDITION: model workbook not available` | Put the populated workbook in `MTPLC_WORKBOOK_DIR` (or `~/Downloads`) |
| `Client 6824 did not load its Applications tab` | The client ID in test data does not exist in this environment |
| `Application P-... is not in this listing` | The existing application in test data was completed or deleted; update `existing_application` |
| `Executable doesn't exist` | Run `python -m playwright install chromium` |
| Works headed, fails headless | Should not happen any more (fixed 1920x1080 viewport in headless). Compare the trace screenshots. |

## Legacy suite

`tests/ui`, `tests/api`, `pages/`, `fixtures/` and `config/environments/*.yaml`
come from the earlier IAPMO template. They use their own `app_page` fixture
and `--app-browser` / `--app-headed` options:

```bash
python -m pytest tests/ui -m ui
python -m pytest tests/api -m api
```

`tests/api/test_api.py` targets the public jsonplaceholder sandbox and is a
sample, not MyPLC coverage. See `docs/FRAMEWORK_REVIEW.md` for the plan to
retire or merge this suite.
#   I l i y a z _ M y p l c - A u t o m a t i o n  
 