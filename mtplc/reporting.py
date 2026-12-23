"""
PyTest configuration and professional Playwright test reporting for MTPLC.
"""

from __future__ import annotations

import base64
import logging
import os
import platform
import subprocess
import tempfile
from datetime import datetime
from html import escape
from pathlib import Path

import pytest


# ============================================================
# Project Paths
# ============================================================

PROJECT_ROOT = Path(__file__).resolve().parent.parent

REPORTS_DIR = PROJECT_ROOT / "reports"
SCREENSHOTS_DIR = REPORTS_DIR / "screenshots"
FAILURE_SCREENSHOTS_DIR = SCREENSHOTS_DIR / "failures"

HTML_REPORT = REPORTS_DIR / "MTPLC_Automation_Report.html"
PDF_REPORT = REPORTS_DIR / "IAPMO_MYPLC_Automation_Report.pdf"

PDF_SOURCE_HTML = (
    REPORTS_DIR
    / "IAPMO_MYPLC_Automation_PDF_Source.html"
)


# ============================================================
# Create Required Directories
# ============================================================

REPORTS_DIR.mkdir(
    parents=True,
    exist_ok=True,
)

SCREENSHOTS_DIR.mkdir(
    parents=True,
    exist_ok=True,
)

FAILURE_SCREENSHOTS_DIR.mkdir(
    parents=True,
    exist_ok=True,
)


LOGGER = logging.getLogger(__name__)


# CLI options (--application-number, --phase2-only, ...) are registered once,
# in fixtures/browser_fixtures.py.


# ============================================================
# Execution Data
# ============================================================

TEST_RESULTS: list[dict] = []

EXECUTION_START: datetime | None = None
EXECUTION_END: datetime | None = None


# ============================================================
# Scenario Information
# ============================================================

SCENARIO_NAME = "Application Status Incomplete to List to Complete"
APPLICATION_NAME = "MYPLC"
APPLICATION_NUMBER = "Auto-detected from application workbook"
MODEL_NUMBER = "Workbook-derived model set"
SCENARIO_STEPS = [
    "R&T Engineer: log in successfully",
    "R&T Engineer: open the target application and verify Incomplete status",
    "R&T Engineer: verify model upload or upload the populated template",
    "R&T Engineer: list and verify every workbook model as Recommendable",
    "R&T Engineer: select the application-level Staff Recommendation List",
    "R&T Engineer: validate Additional Companies and their model rows",
    "R&T Engineer: log out successfully",
    "Vanessa: log in successfully",
    "Vanessa: open the application and verify its expected starting status",
    "Vanessa: create/verify the Write Up Action Item after reload",
    "Vanessa: change application status from Incomplete to List",
    "Vanessa: run the enabled hamburger List action and confirm List",
    "Vanessa: complete the application, save its PDF, and verify redirect",
    "Vanessa: log out successfully",
    "R&T Admin: log in successfully",
    "R&T Admin: open the application and verify final status Complete",
    "R&T Admin: log out successfully",
]


# Browser launch/context arguments live in tests/mtplc/conftest.py.


# ============================================================
# PyTest Configuration
# ============================================================

def pytest_configure(config: pytest.Config) -> None:
    """Configure professional report metadata."""

    global APPLICATION_NUMBER, EXECUTION_START

    EXECUTION_START = datetime.now()
    APPLICATION_NUMBER = (
        config.getoption("application_number")
        or os.getenv("MTPLC_APPLICATION_NUMBER")
        or "Auto-detected from application workbook"
    )

    config._mtplc_start_time = EXECUTION_START

    if hasattr(config, "_metadata"):

        config._metadata["MTPLC Project"] = (
            "MTPLC Automation"
        )

        config._metadata["MTPLC Application"] = (
            APPLICATION_NAME
        )

        config._metadata["MTPLC Framework"] = (
            "Playwright + PyTest"
        )

        browsers = config.getoption("browser", None) or ["chromium"]
        config._metadata["MTPLC Browser"] = (
            ", ".join(browsers) if isinstance(browsers, list) else str(browsers)
        )

        config._metadata["MTPLC Operating System"] = platform.platform()

        config._metadata["MTPLC Test Type"] = (
            "UI Automation"
        )

        config._metadata["MTPLC Execution Type"] = (
            "Smoke / Regression"
        )

        config._metadata["MTPLC Scenario"] = (
            SCENARIO_NAME
        )

        config._metadata["MTPLC Application Number"] = (
            APPLICATION_NUMBER
        )

        config._metadata["MTPLC Model Number"] = (
            MODEL_NUMBER
        )

        config._metadata["MTPLC Report Generated"] = (
            EXECUTION_START.strftime(
                "%Y-%m-%d %H:%M:%S"
            )
        )


# ============================================================
# Determine Actual Failed Step
# ============================================================

def _get_failed_step_index(
    results: list[dict] | None = None,
) -> int | None:
    """Return the workflow step that was active when the test failed."""
    results = TEST_RESULTS if results is None else results
    workflow_results = [
        result for result in results
        if result["status"] == "FAILED"
    ]
    if workflow_results:
        failed_result = workflow_results[-1]
        completed = set(failed_result.get("completed_steps", []))
        started = failed_result.get("started_steps", [])
        for step in reversed(started):
            if step not in completed:
                return step
    return None


def _step_failures(result: dict) -> dict[int, list[str]]:
    failures = {
        step: list(messages)
        for step, messages in result.get("step_failures", {}).items()
    }
    active_step = _get_failed_step_index([result])
    if active_step is not None:
        reason = result.get("failure_summary") or result.get("longrepr", "").split("\n", 1)[0]
        failures.setdefault(active_step, []).append(reason or "See Failure Details for this test.")
    return failures


# ============================================================
# Scenario Step Status
# ============================================================

def _get_scenario_step_statuses(
    results: list[dict] | None = None,
    steps: list[str] | None = None,
) -> list[str]:
    """
    Return an individual status for every scenario step.

    PASSED:
        Steps completed before the failure.

    FAILED:
        The step where the failure occurred.

    NOT EXECUTED:
        Steps after the failure.

    If the complete test passes:
        Every step is PASSED.
    """

    results = TEST_RESULTS if results is None else results
    steps = SCENARIO_STEPS if steps is None else steps
    total_steps = len(steps)

    # --------------------------------------------------------
    # No execution result
    # --------------------------------------------------------

    if not results:

        return [
            "NOT EXECUTED"
            for _ in range(total_steps)
        ]

    # --------------------------------------------------------
    completed = {
        step
        for result in results
        for step in result.get("completed_steps", [])
    }
    failed_steps = {
        step
        for result in results
        if result["status"] == "FAILED"
        for step in _step_failures(result)
    }

    statuses = []
    for index in range(1, total_steps + 1):
        if index in failed_steps:
            statuses.append("FAILED")
        elif index in completed:
            statuses.append("PASSED")
        else:
            statuses.append("NOT EXECUTED")
    return statuses


# ============================================================
# Scenario Overall Status
# ============================================================

def _get_scenario_step_status(
    results: list[dict] | None = None,
    statuses: list[str] | None = None,
) -> str:
    """Determine overall scenario status."""
    results = TEST_RESULTS if results is None else results
    statuses = (
        _get_scenario_step_statuses(results)
        if statuses is None
        else statuses
    )

    if not results:

        return "NOT EXECUTED"

    if any(
        result["status"] == "FAILED"
        for result in results
    ):

        return "FAILED"

    if any(
        result["status"] == "SKIPPED"
        for result in results
    ):

        return "SKIPPED"

    if all(
        result["status"] == "PASSED"
        for result in results
    ):
        return (
            "PASSED"
            if all(
                status == "PASSED"
                for status in statuses
            )
            else "PARTIAL"
        )

    return "UNKNOWN"


def _get_report_scenarios() -> list[dict]:
    """Group execution results by scenario for the PDF step summaries."""
    scenarios: dict[str, dict] = {}
    results = TEST_RESULTS or [
        {
            "status": "NOT EXECUTED",
            "completed_steps": [],
            "started_steps": [],
        }
    ]

    for result in results:
        name = result.get("scenario_name") or SCENARIO_NAME
        steps = result.get("scenario_steps") or SCENARIO_STEPS
        scenario = scenarios.setdefault(
            name,
            {
                "name": name,
                "steps": steps,
                "results": [],
                "application_numbers": [],
                "model_summaries": [],
                "step_screenshots": {},
                "step_durations": {},
                "step_failures": {},
            },
        )
        scenario["results"].append(result)
        if result["status"] == "FAILED":
            for step, messages in _step_failures(result).items():
                failures = scenario["step_failures"].setdefault(step, [])
                failures.extend(message for message in messages if message not in failures)
        for step, duration in result.get("step_durations", {}).items():
            step_number = int(step)
            scenario["step_durations"][step_number] = (
                scenario["step_durations"].get(step_number, 0.0)
                + duration
            )
        for screenshot in result.get("step_screenshots", []):
            scenario["step_screenshots"][int(screenshot["step"])] = (
                screenshot["path"]
            )
        application_number = result.get("application_number")
        if application_number and application_number not in scenario["application_numbers"]:
            scenario["application_numbers"].append(application_number)
        model_summary = result.get("model_number_summary")
        if model_summary and model_summary not in scenario["model_summaries"]:
            scenario["model_summaries"].append(model_summary)

    report_scenarios = []
    for scenario in scenarios.values():
        statuses = _get_scenario_step_statuses(
            scenario["results"],
            scenario["steps"],
        )
        report_scenarios.append(
            {
                **scenario,
                "statuses": statuses,
                "status": _get_scenario_step_status(
                    scenario["results"],
                    statuses,
                ),
            }
        )
    return report_scenarios


# ============================================================
# Failure Screenshot + Test Result
# ============================================================

@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(
    item: pytest.Item,
    call: pytest.CallInfo,
):
    """
    Capture test result and failure screenshot.

    Only the actual test execution phase is recorded.
    """

    outcome = yield

    global APPLICATION_NUMBER
    discovered_application = next(
        (
            value
            for key, value in item.user_properties
            if key == "application_number"
        ),
        None,
    )
    if discovered_application:
        APPLICATION_NUMBER = str(discovered_application)

    report = outcome.get_result()
    if not item.nodeid.startswith("tests/mtplc/"):
        return

    if report.when != "call":
        return

    page = item.funcargs.get("page")

    screenshot_path = None
    current_url = None

    # --------------------------------------------------------
    # Failure Screenshot
    # --------------------------------------------------------

    if report.failed and page is not None:
        current_url = page.url
        LOGGER.error("Test failed at URL: %s", current_url)
        report.sections.append(("Current URL", current_url))

        screenshot_name = (
            f"{item.name}.png"
            .replace("[", "_")
            .replace("]", "_")
            .replace("/", "_")
            .replace("\\", "_")
            .replace(":", "_")
            .replace("<", "_")
            .replace(">", "_")
        )

        screenshot_path = (
            FAILURE_SCREENSHOTS_DIR
            / screenshot_name
        )

        try:

            page.screenshot(
                path=str(screenshot_path),
                full_page=True,
            )

            LOGGER.error(
                "Failure screenshot saved: %s",
                screenshot_path,
            )

            report.mtplc_screenshot = (
                screenshot_path
            )

        except Exception as exc:

            LOGGER.exception(
                "Unable to capture failure screenshot: %s",
                exc,
            )

    # --------------------------------------------------------
    # Determine Status
    # --------------------------------------------------------

    if report.passed:

        status = "PASSED"

    elif report.failed:

        status = "FAILED"

    elif report.skipped:

        status = "SKIPPED"

    else:

        status = "UNKNOWN"

    failure_summary = ""
    if report.failed and call.excinfo is not None:
        lines = str(call.excinfo.value).strip().splitlines()
        failure_summary = lines[0] if lines else call.excinfo.typename

    step_failures: dict[int, list[str]] = {}
    step_start_times = {}
    step_durations = {}
    for key, value in item.user_properties:
        if key == "workflow_step_failure":
            step, _, message = str(value).partition("::")
            step_failures.setdefault(int(step), []).append(message)
        elif key == "workflow_step_timing_started":
            step, _, started_at = str(value).partition("::")
            step_start_times[int(step)] = float(started_at)
        elif key == "workflow_step_timing_completed":
            step, _, completed_at = str(value).partition("::")
            step_number = int(step)
            started_at = step_start_times.get(step_number)
            if started_at is not None:
                step_durations[step_number] = max(
                    0.0,
                    float(completed_at) - started_at,
                )

    # --------------------------------------------------------
    # Store Result
    # --------------------------------------------------------

    TEST_RESULTS.append(
        {
            "nodeid": item.nodeid,
            "name": item.name,
            "status": status,
            "failure_summary": failure_summary,
            "step_failures": step_failures,
            "duration": getattr(
                report,
                "duration",
                0.0,
            ),
            "longrepr": (
                str(report.longrepr)
                if report.failed
                else ""
            ),
            "screenshot": screenshot_path,
            "url": current_url,
            "scenario_name": next(
                (
                    value
                    for key, value in item.user_properties
                    if key == "workflow_scenario_name"
                ),
                None,
            ),
            "scenario_steps": next(
                (
                    value
                    for key, value in item.user_properties
                    if key == "workflow_scenario_steps"
                ),
                None,
            ),
            "application_number": next(
                (
                    value
                    for key, value in item.user_properties
                    if key == "application_number"
                ),
                None,
            ),
            "model_number_summary": next(
                (
                    value
                    for key, value in item.user_properties
                    if key == "model_number_summary"
                ),
                None,
            ),
            "completed_steps": [
                int(value)
                for key, value in item.user_properties
                if key == "workflow_step_completed"
            ],
            "started_steps": [
                int(value)
                for key, value in item.user_properties
                if key == "workflow_step_started"
            ],
            "step_durations": step_durations,
            "step_screenshots": [
                {
                    "step": int(value.partition("::")[0]),
                    "path": value.partition("::")[2],
                }
                for key, value in item.user_properties
                if key == "workflow_step_screenshot"
            ],
        }
    )


# ============================================================
# HTML Report Title
# ============================================================

def pytest_terminal_summary(terminalreporter) -> None:
    failures = [result for result in TEST_RESULTS if result["status"] == "FAILED"]
    if not failures:
        return
    terminalreporter.write_sep("=", "MyPLC failure reasons")
    for result in failures:
        title = result["name"]
        if application := result.get("application_number"):
            title += f" ({application})"
        terminalreporter.write_line(title, red=True)
        steps = result.get("scenario_steps") or SCENARIO_STEPS
        step_failures = _step_failures(result)
        for step, messages in sorted(step_failures.items()):
            description = f" - {steps[step - 1]}" if 1 <= step <= len(steps) else ""
            terminalreporter.write_line(f"  Step {step}{description}")
            for message in messages:
                terminalreporter.write_line(f"    - {message}")
        summary = result.get("failure_summary")
        if summary and all(summary not in messages for messages in step_failures.values()):
            terminalreporter.write_line(f"    - {summary}")


def pytest_html_report_title(report) -> None:
    """Set HTML report title."""

    report.title = (
        "IAPMO - MYPLC Automation Test Report"
    )


# ============================================================
# HTML Report Header
# ============================================================

def pytest_html_results_summary(
    prefix,
    summary,
    postfix,
) -> None:
    """Add professional information to HTML report."""

    prefix.extend(
        [
            f"""
            <div class="mtplc-header">

                <div class="mtplc-title">
                    IAPMO - MYPLC Automation Test Report
                </div>

                <div class="mtplc-subtitle">
                    UI Automation Execution Summary
                </div>

                <div class="mtplc-info">

                    <div>
                        <strong>Application</strong>
                        <span>{APPLICATION_NAME}</span>
                    </div>

                    <div>
                        <strong>Scenario</strong>
                        <span>{SCENARIO_NAME}</span>
                    </div>

                    <div>
                        <strong>Application Number</strong>
                        <span>{APPLICATION_NUMBER}</span>
                    </div>

                    <div>
                        <strong>Model</strong>
                        <span>{MODEL_NUMBER}</span>
                    </div>

                    <div>
                        <strong>Framework</strong>
                        <span>Playwright + PyTest</span>
                    </div>

                    <div>
                        <strong>Browser</strong>
                        <span>Chromium</span>
                    </div>

                    <div>
                        <strong>Test Type</strong>
                        <span>UI Automation</span>
                    </div>

                    <div>
                        <strong>Generated</strong>
                        <span>
                            {
                                datetime.now().strftime(
                                    "%Y-%m-%d %H:%M:%S"
                                )
                            }
                        </span>
                    </div>

                </div>

            </div>

            <div class="mtplc-section-title">
                Test Execution Results
            </div>
            <div class="mtplc-section-title">
                Workflow Steps
            </div>
            {_generate_scenario_table()}
            """
        ]
    )


# ============================================================
# HTML Table Header
# ============================================================

def pytest_html_results_table_header(cells) -> None:
    """Customize HTML result table headers."""

    cells.insert(
        1,
        "<th>Test Case</th>",
    )

    cells.insert(
        2,
        "<th>Status</th>",
    )

    cells.insert(
        3,
        "<th>Duration</th>",
    )

    cells.insert(
        4,
        "<th>Details</th>",
    )


# ============================================================
# HTML Table Row
# ============================================================

def pytest_html_results_table_row(
    report,
    cells,
) -> None:
    """Customize HTML result rows."""

    if getattr(
        report,
        "when",
        None,
    ) != "call":

        return

    cells.insert(
        1,
        f"<td>{escape(report.nodeid)}</td>",
    )

    if report.passed:

        status = (
            "<span class='status-pass'>"
            "PASS"
            "</span>"
        )

    elif report.failed:

        status = (
            "<span class='status-fail'>"
            "FAIL"
            "</span>"
        )

    elif report.skipped:

        status = (
            "<span class='status-skip'>"
            "SKIP"
            "</span>"
        )

    else:

        status = "UNKNOWN"

    cells.insert(
        2,
        f"<td>{status}</td>",
    )

    duration = getattr(
        report,
        "duration",
        0.0,
    )

    cells.insert(
        3,
        f"<td>{duration:.2f} sec</td>",
    )

    details = ""

    screenshot = getattr(
        report,
        "mtplc_screenshot",
        None,
    )

    if screenshot and screenshot.exists():

        relative_path = os.path.relpath(
            screenshot,
            REPORTS_DIR,
        ).replace(
            "\\",
            "/",
        )

        details = f"""
            <a href="../{relative_path}"
               target="_blank"
               class="screenshot-link">
               View Failure Screenshot
            </a>
        """

    cells.insert(
        4,
        f"<td>{details}</td>",
    )


# ============================================================
# Browser Detection
# ============================================================

def _find_browser() -> str | None:
    """Find Microsoft Edge or Google Chrome."""

    possible_browsers = [

        os.path.join(
            os.environ.get(
                "PROGRAMFILES(X86)",
                r"C:\Program Files (x86)",
            ),
            r"Microsoft\Edge\Application\msedge.exe",
        ),

        os.path.join(
            os.environ.get(
                "PROGRAMFILES",
                r"C:\Program Files",
            ),
            r"Microsoft\Edge\Application\msedge.exe",
        ),

        os.path.join(
            os.environ.get(
                "PROGRAMFILES",
                r"C:\Program Files",
            ),
            r"Google\Chrome\Application\chrome.exe",
        ),

        os.path.join(
            os.environ.get(
                "PROGRAMFILES(X86)",
                r"C:\Program Files (x86)",
            ),
            r"Google\Chrome\Application\chrome.exe",
        ),
    ]

    for browser in possible_browsers:

        if Path(browser).exists():

            return browser

    return None


# ============================================================
# Convert Screenshot to Base64
# ============================================================

def _image_to_base64(
    image_path: Path,
) -> str:
    """Convert screenshot into embedded Base64 image."""

    try:

        encoded = base64.b64encode(
            image_path.read_bytes()
        ).decode(
            "utf-8"
        )

        return (
            "data:image/png;base64,"
            f"{encoded}"
        )

    except Exception as exc:

        LOGGER.warning(
            "Unable to embed screenshot: %s",
            exc,
        )

        return ""


# ============================================================
# Generate Scenario Step Table
# ============================================================

def _generate_scenario_table(
    steps: list[str] | None = None,
    statuses: list[str] | None = None,
    step_screenshots: dict[int, str] | None = None,
    step_durations: dict[int, float] | None = None,
    step_failures: dict[int, list[str]] | None = None,
) -> str:
    """Generate the scenario step table with optional visual evidence."""
    steps = SCENARIO_STEPS if steps is None else steps
    statuses = (
        _get_scenario_step_statuses(steps=steps)
        if statuses is None
        else statuses
    )
    step_screenshots = (
        {} if step_screenshots is None else step_screenshots
    )
    step_durations = (
        {} if step_durations is None else step_durations
    )
    step_failures = step_failures or {}
    response_time_column = bool(step_durations)

    rows = ""

    for index, step in enumerate(
        steps,
        start=1,
    ):

        status = statuses[index - 1]

        if status == "PASSED":

            status_class = (
                "step-passed"
            )

        elif status == "FAILED":

            status_class = (
                "step-failed"
            )

        elif status == "NOT EXECUTED":

            status_class = (
                "step-not-executed"
            )

        elif status == "SKIPPED":

            status_class = (
                "step-skipped"
            )

        else:

            status_class = (
                "step-unknown"
            )

        screenshot_path = step_screenshots.get(index)
        evidence = ""
        if screenshot_path:
            path = Path(screenshot_path)
            if path.is_file():
                image = _image_to_base64(path)
                if image:
                    evidence = (
                        f'<img class="step-evidence-image" src="{image}" '
                        f'alt="Evidence for step {index}">'
                    )
            else:
                LOGGER.warning(
                    "Workflow screenshot for step %d was not found: %s",
                    index,
                    path,
                )

        if messages := step_failures.get(index):
            reasons = "".join(f"<li>{escape(message)}</li>" for message in messages)
            evidence += f'<div class="step-failure"><strong>Failure reason</strong><ul>{reasons}</ul></div>'
        evidence = evidence or "&mdash;"

        response_time = (
            f"{step_durations[index]:.2f} s"
            if index in step_durations
            else "&mdash;"
        )
        response_time_cell = (
            f'<td class="step-response-time">{response_time}</td>'
            if response_time_column
            else ""
        )

        rows += f"""
        <tr>

            <td class="step-number">
                {index}
            </td>

            <td class="step-description">
                {escape(step)}
            </td>

            <td class="step-status {status_class}">
                {status}
            </td>

            {response_time_cell}

            <td class="step-evidence">
                {evidence}
            </td>

        </tr>
        """

    return f"""
    <table class="scenario-table{' has-response-time' if response_time_column else ''}">

        <thead>

            <tr>

                <th class="step-number-header">
                    S. No.
                </th>

                <th>
                    Test Step
                </th>

                <th class="step-status-header">
                    Status
                </th>

                {
                    '<th class="step-response-time-header">'
                    'Response Time'
                    '</th>'
                    if response_time_column
                    else ''
                }

                <th class="step-evidence-header">
                    Evidence
                </th>

            </tr>

        </thead>

        <tbody>

            {rows}

        </tbody>

    </table>
    """


# ============================================================
# Generate Static PDF HTML
# ============================================================

def _generate_pdf_source_html() -> None:
    """Generate static HTML report for PDF conversion."""

    global EXECUTION_END

    EXECUTION_END = datetime.now()

    total = len(
        TEST_RESULTS
    )

    passed = sum(
        1
        for result in TEST_RESULTS
        if result["status"] == "PASSED"
    )

    total_duration = sum(
        result["duration"]
        for result in TEST_RESULTS
    )

    if total > 0:

        pass_percentage = (
            passed / total
        ) * 100

    else:

        pass_percentage = 0

    start_time = (
        EXECUTION_START.strftime(
            "%Y-%m-%d %H:%M:%S"
        )
        if EXECUTION_START
        else "-"
    )

    end_time = (
        EXECUTION_END.strftime(
            "%Y-%m-%d %H:%M:%S"
        )
        if EXECUTION_END
        else "-"
    )

    report_scenarios = _get_report_scenarios()
    scenario_names = ", ".join(
        escape(scenario["name"])
        for scenario in report_scenarios
    )
    application_numbers = list(
        dict.fromkeys(
            number
            for scenario in report_scenarios
            for number in scenario["application_numbers"]
        )
    )
    application_number_display = escape(
        ", ".join(application_numbers) or APPLICATION_NUMBER
    )
    model_summaries = list(
        dict.fromkeys(
            summary
            for scenario in report_scenarios
            for summary in scenario["model_summaries"]
        )
    )
    model_number_display = escape(
        ", ".join(model_summaries) or MODEL_NUMBER
    )
    scenario_step_statuses = [
        status
        for scenario in report_scenarios
        for status in scenario["statuses"]
    ]
    scenario_overall_statuses = [
        scenario["status"]
        for scenario in report_scenarios
    ]
    if "FAILED" in scenario_overall_statuses:
        overall_status = "FAILED"
    elif "SKIPPED" in scenario_overall_statuses:
        overall_status = "SKIPPED"
    elif scenario_overall_statuses and all(
        status == "PASSED"
        for status in scenario_overall_statuses
    ):
        overall_status = "PASSED"
    elif scenario_overall_statuses and all(
        status == "NOT EXECUTED"
        for status in scenario_overall_statuses
    ):
        overall_status = "NOT EXECUTED"
    else:
        overall_status = "PARTIAL"

    # ========================================================
    # Test Result Cards
    # ========================================================

    rows = ""

    for index, result in enumerate(
        TEST_RESULTS,
        start=1,
    ):

        status = result["status"]

        if status == "PASSED":

            status_class = "passed"
            status_text = "PASSED"

        elif status == "FAILED":

            status_class = "failed"
            status_text = "FAILED"

        else:

            status_class = "skipped"
            status_text = "SKIPPED"

        screenshot_html = ""

        screenshot = result.get(
            "screenshot"
        )

        if (
            screenshot
            and screenshot.exists()
        ):

            image_data = (
                _image_to_base64(
                    screenshot
                )
            )

            if image_data:

                screenshot_html = f"""
                    <div class="screenshot-box">

                        <div class="screenshot-title">
                            Failure Screenshot
                        </div>

                        <img
                            src="{image_data}"
                            class="failure-image"
                        />

                    </div>
                """

        summary = result.get("failure_summary")
        summary_html = (
            f'<div class="error-box"><strong>Failure reason</strong><p>{escape(summary)}</p></div>'
            if summary and not _step_failures(result)
            else ""
        )
        error_html = ""

        if result["longrepr"]:

            error_text = escape(
                result["longrepr"]
            )

            error_html = f"""
                <div class="error-box">

                    <strong>
                        Failure Details
                    </strong>

                    <pre>
{error_text}
                    </pre>

                </div>
            """

        rows += f"""
            <div class="test-card">

                <div class="test-header">

                    <div class="test-number">
                        #{index}
                    </div>

                    <div class="test-name">
                        {escape(result["nodeid"])}
                    </div>

                    <div class="status {status_class}">
                        {status_text}
                    </div>

                </div>

                <div class="test-info">

                    <div>

                        <span class="label">
                            Duration
                        </span>

                        <span class="value">
                            {result["duration"]:.2f} sec
                        </span>

                    </div>

                    <div>

                        <span class="label">
                            Test Name
                        </span>

                        <span class="value">
                            {escape(result["name"])}
                        </span>

                    </div>

                </div>

                {summary_html}

                {error_html}

                {screenshot_html}

            </div>
        """

    if not rows:

        rows = """
            <div class="no-results">
                No test execution results were recorded.
            </div>
        """

    # ========================================================
    # Scenario Table
    # ========================================================

    scenario_tables = []
    for scenario in report_scenarios:
        scenario_table = _generate_scenario_table(
            scenario["steps"],
            scenario["statuses"],
            scenario["step_screenshots"],
            scenario["step_durations"],
            scenario["step_failures"],
        )
        scenario_tables.append(
            f"""
        <div class="section-title">
            Scenario Steps - {escape(scenario["name"])}
        </div>
        """
            + scenario_table
        )
    scenario_tables = "".join(scenario_tables)
    scenario_total = len(scenario_step_statuses)

    scenario_passed = sum(
        1
        for status in scenario_step_statuses
        if status == "PASSED"
    )

    scenario_failed = sum(
        1
        for status in scenario_step_statuses
        if status == "FAILED"
    )

    scenario_not_executed = sum(
        1
        for status in scenario_step_statuses
        if status == "NOT EXECUTED"
    )

    # ========================================================
    # Complete PDF HTML
    # ========================================================

    html = f"""
<!DOCTYPE html>

<html>

<head>

<meta charset="UTF-8">

<title>
IAPMO - MYPLC Automation Test Report
</title>

<style>

@page {{
    size: A4;
    margin: 12mm;
}}

* {{
    box-sizing: border-box;
}}

body {{

    font-family:
        "Segoe UI",
        Arial,
        sans-serif;

    margin: 0;
    padding: 0;

    color: #243447;
    background: #ffffff;

    font-size: 11px;
}}


/* =========================================================
   Report Header
   ========================================================= */

.report-header {{

    background: #173f5f;
    color: white;

    padding: 22px 25px;

    border-radius: 7px;

    margin-bottom: 18px;
}}

.report-title {{

    font-size: 24px;
    font-weight: 700;

    margin-bottom: 5px;
}}

.report-subtitle {{

    font-size: 12px;

    opacity: 0.9;
}}

.report-date {{

    margin-top: 10px;

    font-size: 10px;

    opacity: 0.85;
}}


/* =========================================================
   Section Titles
   ========================================================= */

.section-title {{

    font-size: 16px;

    font-weight: 700;

    margin-top: 18px;
    margin-bottom: 10px;

    color: #173f5f;

    border-bottom: 2px solid #173f5f;

    padding-bottom: 5px;
}}


/* =========================================================
   Scenario Metadata
   ========================================================= */

.scenario-info-table {{

    width: 100%;

    border-collapse: collapse;

    margin-bottom: 15px;
}}

.scenario-info-table td {{

    border: 1px solid #d9e1e8;

    padding: 7px 9px;
}}

.scenario-info-table td:nth-child(odd) {{

    width: 18%;

    font-weight: 600;

    background: #f3f6f8;
}}


/* =========================================================
   Overall Status
   ========================================================= */

.overall-status-box {{

    width: 100%;

    border: 1px solid #d9e1e8;

    padding: 10px;

    margin-bottom: 15px;

    text-align: center;
}}

.overall-status-title {{

    font-size: 10px;

    color: #64748b;

    margin-bottom: 4px;
}}

.overall-status {{

    font-size: 18px;

    font-weight: 700;
}}

.overall-passed {{
    color: #198754;
}}

.overall-failed {{
    color: #dc3545;
}}

.overall-skipped {{
    color: #d97706;
}}


/* =========================================================
   Summary Grid
   ========================================================= */

.summary-grid {{

    display: table;

    width: 100%;

    table-layout: fixed;

    margin-bottom: 18px;
}}

.summary-card {{

    display: table-cell;

    text-align: center;

    border: 1px solid #d9e1e8;

    padding: 10px 6px;

    vertical-align: middle;
}}

.summary-number {{

    font-size: 20px;

    font-weight: 700;

    margin-bottom: 3px;
}}

.summary-label {{

    font-size: 9px;

    color: #64748b;
}}

.total-number {{
    color: #173f5f;
}}

.pass-number {{
    color: #198754;
}}

.fail-number {{
    color: #dc3545;
}}

.skip-number {{
    color: #d97706;
}}

.not-executed-number {{
    color: #64748b;
}}


/* =========================================================
   Scenario Steps Table
   ========================================================= */

.scenario-table {{

    width: 100%;

    border-collapse: collapse;

    margin-top: 5px;

    page-break-inside: auto;
}}

.scenario-table thead {{

    display: table-header-group;
}}

.scenario-table tr {{

    page-break-inside: avoid;

    page-break-after: auto;
}}

.scenario-table th {{

    background: #173f5f;

    color: white;

    border: 1px solid #173f5f;

    padding: 7px 8px;

    text-align: left;

    font-size: 10px;
}}

.scenario-table td {{

    border: 1px solid #d9e1e8;

    padding: 6px 8px;

    vertical-align: middle;

    font-size: 10px;
}}

.scenario-table tbody tr:nth-child(even) {{

    background: #f8fafc;
}}

.step-number-header {{

    width: 8%;

    text-align: center !important;
}}

.step-number {{

    width: 8%;

    text-align: center;

    font-weight: 600;
}}

.step-description {{

    width: 54%;

    text-align: left;
}}

.step-status-header {{

    width: 14%;

    text-align: center !important;
}}

.step-status {{

    width: 14%;

    text-align: center;

    font-weight: 700;
}}

.step-evidence-header {{

    width: 24%;

    text-align: center !important;
}}

.step-evidence {{

    width: 24%;

    text-align: center;
}}

.scenario-table.has-response-time .step-description {{

    width: 40%;
}}

.scenario-table.has-response-time .step-status-header,
.scenario-table.has-response-time .step-status {{

    width: 12%;
}}

.step-response-time-header,
.step-response-time {{

    width: 16%;

    text-align: center;
}}

.step-evidence-image {{

    max-width: 140px;

    max-height: 72px;

    object-fit: contain;
}}

.step-failure {{
    color: #78232a;
    line-height: 1.35;
    text-align: left;
    overflow-wrap: anywhere;
}}

.step-failure ul {{
    margin: 4px 0 0;
    padding-left: 15px;
}}

.step-failure li + li {{
    margin-top: 5px;
}}

.step-passed {{
    color: #198754;
}}

.step-failed {{
    color: #dc3545;
}}

.step-skipped {{
    color: #d97706;
}}

.step-not-executed {{
    color: #64748b;
}}

.step-unknown {{
    color: #64748b;
}}


/* =========================================================
   Environment Table
   ========================================================= */

.environment-table {{

    width: 100%;

    border-collapse: collapse;

    margin-bottom: 18px;
}}

.environment-table td {{

    border: 1px solid #d9e1e8;

    padding: 7px;
}}

.environment-table td:first-child {{

    width: 25%;

    font-weight: 600;

    background: #f3f6f8;
}}


/* =========================================================
   Existing Test Case Cards
   ========================================================= */

.test-card {{

    border: 1px solid #d8dee5;

    border-radius: 7px;

    margin-bottom: 12px;

    page-break-inside: avoid;

    overflow: hidden;
}}

.test-header {{

    display: table;

    width: 100%;

    background: #f5f7f9;

    border-bottom: 1px solid #d8dee5;
}}

.test-number {{

    display: table-cell;

    width: 45px;

    text-align: center;

    padding: 10px 5px;

    font-weight: 700;

    color: #173f5f;
}}

.test-name {{

    display: table-cell;

    padding: 10px 8px;

    font-weight: 600;

    word-break: break-word;
}}

.status {{

    display: table-cell;

    width: 80px;

    text-align: center;

    vertical-align: middle;

    font-weight: 700;

    font-size: 9px;
}}

.status.passed {{
    color: #198754;
}}

.status.failed {{
    color: #dc3545;
}}

.status.skipped {{
    color: #d97706;
}}

.test-info {{

    display: table;

    width: 100%;

    padding: 8px 12px;
}}

.test-info > div {{

    display: table-cell;

    width: 50%;
}}

.label {{

    display: block;

    font-size: 9px;

    color: #6b7280;

    margin-bottom: 2px;
}}

.value {{

    display: block;

    font-weight: 600;
}}


/* =========================================================
   Failure Details
   ========================================================= */

.error-box {{

    margin: 8px 12px;

    padding: 9px;

    background: #fff4f4;

    border-left: 4px solid #dc3545;

    page-break-inside: avoid;
}}

.error-box strong {{
    color: #dc3545;
}}

.error-box pre {{

    white-space: pre-wrap;

    font-size: 8px;

    margin-top: 6px;

    color: #5a1a1a;
}}


/* =========================================================
   Failure Screenshot
   ========================================================= */

.screenshot-box {{

    margin: 10px 12px 12px 12px;

    text-align: center;

    page-break-inside: avoid;
}}

.screenshot-title {{

    text-align: left;

    font-weight: 600;

    margin-bottom: 6px;

    color: #173f5f;
}}

.failure-image {{

    width: 100%;

    max-height: 330px;

    object-fit: contain;

    border: 1px solid #d8dee5;

    border-radius: 5px;
}}


/* =========================================================
   No Results
   ========================================================= */

.no-results {{

    text-align: center;

    padding: 25px;

    border: 1px solid #ddd;

    color: #777;
}}


/* =========================================================
   Footer
   ========================================================= */

.footer {{

    margin-top: 20px;

    padding-top: 8px;

    border-top: 1px solid #d9e1e8;

    text-align: center;

    color: #777;

    font-size: 8px;
}}

</style>

</head>


<body>


<!-- =======================================================
     REPORT HEADER
     ======================================================= -->

<div class="report-header">

    <div class="report-title">
        IAPMO - MYPLC Automation Test Report
    </div>

    <div class="report-subtitle">
        UI Automation Execution Report
    </div>

    <div class="report-date">
        Generated: {end_time}
    </div>

</div>


<!-- =======================================================
     SCENARIO INFORMATION
     ======================================================= -->

<div class="section-title">
    Scenario
</div>


<table class="scenario-info-table">

    <tr>

        <td>Scenario</td>
        <td>{scenario_names}</td>

        <td>Application</td>
        <td>{APPLICATION_NAME}</td>

    </tr>


    <tr>

        <td>Application Number</td>
        <td>{application_number_display}</td>

        <td>Model</td>
        <td>{model_number_display}</td>

    </tr>


    <tr>

        <td>Overall Status</td>

        <td colspan="3">

            <strong>
                {overall_status}
            </strong>

        </td>

    </tr>

</table>


<!-- =======================================================
     EXECUTION SUMMARY
     ======================================================= -->

<div class="section-title">
    Execution Summary
</div>


<div class="summary-grid">


    <div class="summary-card">

        <div class="summary-number total-number">
            {scenario_total}
        </div>

        <div class="summary-label">
            TOTAL STEPS
        </div>

    </div>


    <div class="summary-card">

        <div class="summary-number pass-number">
            {scenario_passed}
        </div>

        <div class="summary-label">
            PASSED
        </div>

    </div>


    <div class="summary-card">

        <div class="summary-number fail-number">
            {scenario_failed}
        </div>

        <div class="summary-label">
            FAILED
        </div>

    </div>


    <div class="summary-card">

        <div class="summary-number not-executed-number">
            {scenario_not_executed}
        </div>

        <div class="summary-label">
            NOT EXECUTED
        </div>

    </div>


    <div class="summary-card">

        <div class="summary-number total-number">
            {pass_percentage:.1f}%
        </div>

        <div class="summary-label">
            TEST PASS RATE
        </div>

    </div>


</div>


<!-- =======================================================
     SCENARIO STEPS
     ======================================================= -->

<div class="section-title">

    Scenario Steps
</div>


{scenario_tables}


<!-- =======================================================
     EXECUTION DETAILS
     ======================================================= -->

<div class="section-title">

    Execution Details

</div>


<table class="environment-table">

    <tr>

        <td>Project</td>

        <td>
            MTPLC Automation
        </td>

    </tr>


    <tr>

        <td>Application</td>

        <td>
            {APPLICATION_NAME}
        </td>

    </tr>


    <tr>

        <td>Scenario</td>

        <td>
            {scenario_names}
        </td>

    </tr>


    <tr>

        <td>Application Number</td>

        <td>
            {application_number_display}
        </td>

    </tr>


    <tr>

        <td>Model Number</td>

        <td>
            {model_number_display}
        </td>

    </tr>


    <tr>

        <td>Framework</td>

        <td>
            Playwright + PyTest
        </td>

    </tr>


    <tr>

        <td>Browser</td>

        <td>
            Chromium
        </td>

    </tr>


    <tr>

        <td>Operating System</td>

        <td>
            Windows
        </td>

    </tr>


    <tr>

        <td>Execution Type</td>

        <td>
            Smoke / Regression
        </td>

    </tr>


    <tr>

        <td>Execution Start</td>

        <td>
            {start_time}
        </td>

    </tr>


    <tr>

        <td>Execution End</td>

        <td>
            {end_time}
        </td>

    </tr>


    <tr>

        <td>Total Execution Time</td>

        <td>
            {total_duration:.2f} seconds
        </td>

    </tr>

</table>


<!-- =======================================================
     PYTEST TEST CASE DETAILS
     ======================================================= -->

<div class="section-title">

    Test Case Details

</div>


{rows}


<!-- =======================================================
     FOOTER
     ======================================================= -->

<div class="footer">

    MTPLC Automation | Playwright + PyTest

    <br>

    This report was automatically generated by the automation framework.

</div>


</body>

</html>
"""


    # ========================================================
    # Write Static HTML
    # ========================================================

    PDF_SOURCE_HTML.write_text(
        html,
        encoding="utf-8",
    )

    LOGGER.info(
        "Static PDF source generated: %s",
        PDF_SOURCE_HTML,
    )


# ============================================================
# Generate PDF
# ============================================================

def _generate_pdf_report() -> None:
    """
    Generate PDF from static HTML.

    Microsoft Edge or Google Chrome is used for PDF conversion.
    """

    if not PDF_SOURCE_HTML.exists():

        LOGGER.warning(
            "PDF source HTML not found: %s",
            PDF_SOURCE_HTML,
        )

        return

    browser = _find_browser()

    if not browser:

        LOGGER.warning(
            "Microsoft Edge or Google Chrome was not found. "
            "PDF report was not generated."
        )

        return

    LOGGER.info(
        "Generating PDF report using browser: %s",
        browser,
    )

    try:
        with tempfile.TemporaryDirectory(
            prefix="mtplc-pdf-",
            dir=REPORTS_DIR,
        ) as temporary_directory:
            temporary_directory_path = Path(temporary_directory)
            temporary_pdf = temporary_directory_path / "report.pdf"
            browser_profile = temporary_directory_path / "browser-profile"
            command = [
                browser,
                "--headless",
                "--disable-gpu",
                "--no-sandbox",
                "--no-first-run",
                "--no-default-browser-check",
                f"--user-data-dir={browser_profile}",
                "--allow-file-access-from-files",
                "--run-all-compositor-stages-before-draw",
                "--virtual-time-budget=3000",
                f"--print-to-pdf={temporary_pdf}",
                PDF_SOURCE_HTML.as_uri(),
            ]
            result = subprocess.run(
                command,
                capture_output=True,
                text=True,
                timeout=90,
                check=False,
            )

            if (
                result.returncode == 0
                and temporary_pdf.is_file()
                and temporary_pdf.stat().st_size > 0
            ):
                try:
                    temporary_pdf.replace(PDF_REPORT)
                    generated_report = PDF_REPORT
                except PermissionError:
                    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                    generated_report = PDF_REPORT.with_name(
                        f"{PDF_REPORT.stem}_{timestamp}{PDF_REPORT.suffix}"
                    )
                    temporary_pdf.replace(generated_report)
                    LOGGER.warning(
                        "The existing PDF is locked; saved the fresh report "
                        "to %s. Close the old PDF to resume replacing the "
                        "standard report path.",
                        generated_report,
                    )
                LOGGER.info(
                    "PDF report generated successfully: %s",
                    generated_report,
                )
            else:
                LOGGER.error(
                    "PDF generation failed: browser exit code %s; "
                    "fresh PDF output was not created.",
                    result.returncode,
                )
                if result.stderr:
                    LOGGER.error(
                        "Browser output: %s",
                        result.stderr,
                    )

    except subprocess.TimeoutExpired:

        LOGGER.error(
            "PDF report generation timed out."
        )

    except Exception as exc:

        LOGGER.exception(
            "Unexpected error while generating PDF: %s",
            exc,
        )


# ============================================================
# Session Finish
# ============================================================

def pytest_sessionfinish(
    session: pytest.Session,
    exitstatus: int,
) -> None:
    """
    Generate static PDF after all tests finish.
    """

    LOGGER.info(
        "PyTest execution completed."
    )

    _generate_pdf_source_html()

    _generate_pdf_report()
