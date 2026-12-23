# MyPLC Automation – Framework Review and Remediation

*Review date: 6 December 2026 · Scope: whole repository, with focus on the MTPLC suite (`mtplc/`, `tests/mtplc/`).*

## 1. Executive summary

The suite automates valuable, long multi-role business workflows, and many
assertions are thoughtful. Its unreliability was **not random**: it came from a
small number of repeated engineering patterns that make results depend on how
fast the QA server and browser happen to be on a given run.

| Root cause of intermittent failures | Where | Status |
|---|---|---|
| Deciding on `count()` / `is_visible()` **immediately** after an action, before the UI rendered (wrong branch taken → timeout later) | cUPC/UPC checkbox, List confirmation, product-code/engineer/lab assignment, Additional Companies tab | **Fixed** – deterministic `wait_for_first(...)` / bounded waits |
| Fixed "optional dialog" window (3 s) – dialog arriving at 3.1 s broke the run | status change, action items | **Fixed** – wait for *dialog or outcome* |
| 32 fixed sleeps (`wait_for_timeout`) instead of waiting for a condition | applications, clients, details pages | **Fixed** (3 remain inside the certificate-preview scroll helper, see §5) |
| 7 retry loops with 9 `force=True` clicks (up to 8 attempts) – hid races, slowed failures, could **save the same row twice** | applications page | **Removed** – single action + web-first assertion |
| Headless runs used `no_viewport` → 800×600 window: sidebar collapsed, dialogs overflowed | `tests/mtplc/conftest.py` | **Fixed** – fixed 1920×1080 viewport headless, maximised headed |
| Random choice of engineer / lab / product code with an **unseeded** RNG → each run exercised different data; failures not reproducible | details page, tests (`secrets`) | **Fixed** – seeded RNG, seed printed and stored in report |
| Fixed model number `100101` re-added to the same application each run | `test_add_model.py` | **Fixed** – unique per run |
| Exact `@class='…'` XPath and Angular debug classes (`ng-scope`, `ng-binding`) – break when Angular toggles classes during animation or in prod builds | many pages | **Fixed** |
| `Control+V` paste – does nothing on macOS | bulk paste, section reposition | **Fixed** – `ControlOrMeta+V` |
| `networkidle` waits – never settle while the app polls | logout | **Fixed** |
| No precondition handling: missing credentials/env/workbook surfaced as random timeouts | all e2e tests | **Fixed** – `PRECONDITION:` ERROR at setup |

**Result:** the framework now distinguishes *environment/data problems*
(ERROR) from *product or test defects* (FAILED), every wait is
condition-based in the code paths used by the smoke workflows, and failures
are reproducible with a seed and a trace. A fast, network-free test layer
(44 unit + component tests, ~15 s) now guards the page objects on every commit.

> **Honest status.** All changes were verified with unit and component tests
> (mocked MyPLC markup, real Chromium). The **live e2e workflows could not be
> executed during this review** (no QA network access or credentials from the
> review environment). Section 6 lists the validation steps to run in QA before
> declaring the suite production-ready.

## 2. Scorecard

| Area | Before | After | Notes |
|---|---|---|---|
| Stability / synchronisation | ✗ | ✓ | §1; one complex helper still to simplify after QA validation |
| Locator strategy | ✗ 106 XPath | ✓ 0 XPath | role / placeholder / text first; stable attribute CSS where the app offers nothing better |
| Page Object Model | ◐ | ✓ | shared components, flows layer, page objects 1873→221 and 549→146 lines |
| Test independence & data | ✗ | ◐ | e2e scenarios create their own application; existing-application test still depends on QA data |
| Configuration & secrets | ◐ | ✓ | one settings module, test data JSON, `.env.example` without real usernames |
| Preconditions / triage | ✗ | ✓ | ERROR vs FAILED |
| Reporting | ◐ | ◐ | works; `reporting.py` is 2,500 lines and should be split |
| CI/CD | ✗ always green | ✓ | `continue-on-error` removed; checks vs nightly e2e |
| Documentation | ✗ | ✓ | README rewritten: setup, running, triage, conventions, template |
| Fast feedback layer | ◐ 27 tests | ✓ 44 tests | new `test_components.py` reproduces the old races |

## 3. Findings and changes by area

### 3.1 Reliability

| # | Finding | Evidence (before) | Change |
|---|---|---|---|
| R1 | Branch on instant `count()` | `ClientsPage.select_cupc`: `if cupc.count() == 0: use UPC` evaluated before the overlay rendered | `wait_for_first(cUPC, UPC)` then decide; component test renders options 500 ms late |
| R2 | Instant `is_visible()` after List | `list_application`: `if confirmation.is_visible()` right after click → fell through to waiting for a toast | waits for *confirm dialog / toast / status = List*; handles native `confirm()`; 3 component tests |
| R3 | 3-second optional Yes dialog | `accept_optional_yes_confirmation` | waits for dialog **or** saved status; test with a 3.5 s dialog |
| R4 | Fixed sleeps | 32 × `wait_for_timeout` | replaced by `expect` on the outcome; `wait_for_angular()` (AngularJS `$http.pendingRequests`) after saves |
| R5 | Retry + `force=True` loops | `click_all_models`, `select_model`, `click_add_row`, `click_after`, `_fill_draft_field` (8 attempts), `click_save` | removed; draft cells are filled once and blurred so `ng-blur` commits the value |
| R6 | Additional Companies tab waited only for company tabs | empty state timed out after 30 s | waits for tabs **or** empty-state message |
| R7 | Headless viewport | `no_viewport: True` in all modes | fixed 1920×1080 headless |
| R8 | Global timeouts never applied | `settings.default_timeout`, `timeout_ms` defined but unused; 640+ hard-coded `timeout=` values | `page.set_default_timeout`, navigation timeout and `expect.set_options` from one config (rewritten page objects no longer pass per-call timeouts; ~430 remain in untouched code and can be removed gradually) |
| R9 | `LaunchPage.open()` registered new console listeners on every call (3× per multi-role test) and wrote diagnostics every time | — | listeners attached once in the `page` fixture; trace/screenshot on failure only |
| R10 | Regex for confirmation text failed on line breaks | pre-existing failing component test | whitespace-tolerant regex |

### 3.2 Locators

* All 106 XPath locators replaced. Conversion rules applied:
  text XPath → `get_by_role` / `filter(has_text=exact_text(...))`;
  `ng-click` / `href` / `placeholder` XPath → equivalent CSS attribute selectors;
  positional XPath `(//button[@class='btn btn-primary'])[2]` → `get_by_role("button", name="Add Section")`;
  `ancestor::tr[1]` → `get_by_role("row").filter(has=cell).last`;
  `following-sibling::tr[1]` → `tr:has-text(...) + tr`.
* **Recommendation (needs the MyPLC dev team):** the application exposes few
  accessible names for icon buttons and grid cells. Adding `data-testid` to
  the key controls (Save/Yes, Add Row/After, section menu, hamburger List,
  Complete Application, tabs, draft cells) would remove the remaining
  attribute-based selectors (`ng-click=...`) that break whenever a developer
  renames a controller method. Configure `playwright.selectors.set_test_id_attribute`
  if they choose another attribute name.

### 3.3 Page Object Model

* New layers: `mtplc/components/` (navigation, dialogs, models grid/section
  form/action bar), `mtplc/flows/` (login as role, create cUPC application,
  open application), `mtplc/support/` (workflow step recorder, seeded data).
* Five page objects each had their own copy of the section form, rich-text
  editor and Save/Yes/success sequence; they now share one implementation.
* `BasePage` documents the rules and provides `goto`, `wait_for_first`,
  `wait_for_angular`, `wait_for_loading_to_finish`.
* Screenshots were written inside the Python package (`mtplc/screenshots`);
  now under `reports/screenshots`.
* Two files had no `.py` extension and were **never collected or importable**:
  `test_models_suffix_reposition` and `models_suffix_reposition_page` – renamed.

### 3.4 Test design and data

* Categories: every test is `unit`, `component` or `e2e`; e2e tests declare
  `roles(...)`. Run fast checks with `-m "unit or component"`.
* Client IDs were inconsistent (`6824` on the page object, `6265` in three
  tests, one test declaring `6265` but using `6824`). Centralised in
  `mtplc/config/test_data/default.json` with per-environment and per-run overrides.
* Workbook folder no longer hard-wired to `~/Downloads` (`MTPLC_WORKBOOK_DIR`).
* `test_models_add_section.py` rewritten as the reference style (`auth`,
  `workflow.step`, flows). The other e2e tests now share the step recorder
  and login helpers instead of 9 copies, but still use the older inline style.

### 3.5 Configuration, secrets, CI

* `.env.example` contained real staff usernames and duplicated keys
  (`BASE_URL`, `BROWSER`, `HEADLESS` twice). Replaced with a documented template.
* CI ran every test step with `continue-on-error: true` (always green),
  reran failures automatically, ran a 3-browser matrix for an app that is only
  tested in Chromium, and never ran the MTPLC suite. Now: `checks` job on
  every push (lint + unit + component), `e2e` job nightly/manual, no reruns.
* `pytest-timeout` added (30 min hard cap) so a hung browser cannot block CI.
* `dev.yaml` used `slow_mo: 500` – slowing every action hides races; set to 0.

## 4. Verification performed

| Check | Result |
|---|---|
| `python -m compileall` on the whole repository | pass |
| `ruff --select F,E9` on `mtplc/`, `tests/mtplc/`, `conftest.py` | pass |
| Unit + component tests (real Chromium, mocked pages) | **44 passed** (was 26 passed / 1 failed) |
| E2E tests without network/credentials | all 14 report `ERROR … PRECONDITION:` within seconds (previously long timeouts) |
| Live e2e against QA | **not run** – no access from the review environment |

## 5. Known limitations / remaining work

1. **`ApplicationDetailsPage._scroll_certificate_completion_into_view`** (~220
   lines of manual scrolling, viewport resizing and coordinate clicks) was kept
   unchanged because it encodes behaviour of the Certificate Preview modal that
   can only be verified live. With the fixed headless viewport it is very
   likely replaceable by `complete_button.click()`. Validate in QA, then delete.
2. `ApplicationDetailsPage` is still 2,200 lines. Split into
   `ApplicationDetailsPage` (header/status), `ModelsTab`, `ActionItemsTab`,
   `AdditionalCompaniesTab`, `CertificatePreviewDialog`.
3. `mtplc/reporting.py` (2,500 lines, module-level global state, HTML built by
   string concatenation) should become a small plugin package with a Jinja
   template. Global state also breaks the PDF under `pytest -n`.
4. Convert the remaining e2e tests to the `auth` + `workflow.step` style of
   `test_models_add_section.py` (mechanical, and noticeably shorter).
5. `test_add_model.py` and `test_application_validation.py` depend on existing
   QA records. Prefer creating the application in the test, or reset data via
   API before the run.
6. Logging in through the UI up to 3× per scenario adds avoidable time and exposure to login-page issues. Once
   the session behaviour of MyPLC is confirmed, cache one `storageState` per
   role per worker.
7. Parallel e2e needs one set of role accounts per worker.
8. Data created by e2e runs is never cleaned up. Prefix created names with a
   run tag and add a nightly cleanup (API or SQL) in QA.
9. Retire or separate the legacy IAPMO suite (`tests/ui`, `tests/api`,
   `pages/`, `fixtures/browser_fixtures.py`, BrowserStack/LambdaTest/Grid
   options, jsonplaceholder API samples, unused Google visual baseline).
   It duplicates browser/config plumbing and confuses new contributors.

## 6. Recommended QA validation before sign-off

1. Fill `.env`, run `python -m pytest tests/mtplc -m e2e --headed` once and
   watch for selector differences (the converted selectors were checked against
   the markup documented in the code and component tests, not the live app).
2. Run `python -m pytest tests/mtplc -m e2e` **three times headless**. Any
   failure: open the trace (`reports/test-artifacts`), fix in the page object,
   add a component test reproducing it.
3. Once three consecutive runs are green, enable the nightly `e2e` CI job and
   track pass rate weekly. Target: ≥ 98 % with every failure triaged as ERROR
   (environment) or FAILED (bug/test).

## 7. Files proposed for deletion

Not deleted automatically. A backup of the original project is in
`_backup_before_refactor_2026-12-06.tgz`.

| File | Reason |
|---|---|
| `tests/mtplc/test_upload_model_template.py` | permanently skipped, superseded by `test_application_validation.py`, hard-codes `C:\Users\hp\Downloads\...` |
| `mtplc/config/test_data/applications.json` | not referenced anywhere |
| `mtplc/pages/models_suffix_reposition_page`, `tests/mtplc/test_models_suffix_reposition` | replaced by the `.py` files |
| `MERGE_ASSESSMENT.md` | one-off merge notes from October; superseded by this document |
| `__snapshots__/test_visual_regression/` | baseline of google.com for a visual test that no longer exists |
