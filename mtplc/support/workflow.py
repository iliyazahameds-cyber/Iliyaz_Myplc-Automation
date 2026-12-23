"""Workflow step recording for the MTPLC PDF/HTML report.

Every multi-step scenario declares its steps once and then marks each step as
it starts and completes. The reporter (``mtplc/reporting.py``) turns this into
the per-step PASSED / FAILED / NOT EXECUTED table, so a failure is attributed
to the exact business step that was running.

Preferred usage (via the ``workflow`` fixture)::

    def test_something(page, workflow):
        workflow.begin("Add Section to Complete Application", STEPS)

        with workflow.step(1):
            ...
        with workflow.step(2):
            ...

Legacy usage (still supported for existing tests)::

    start_workflow_step(request, 1)
    ...
    record_workflow_step(request, 1)

Both write the same ``user_properties`` keys the reporter already reads, so
the report format is unchanged.
"""
from __future__ import annotations

import time
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator, Sequence

import pytest


# --------------------------------------------------------------------------- #
# Function API (kept for the existing tests)                                  #
# --------------------------------------------------------------------------- #
def start_workflow_step(request: pytest.FixtureRequest, step_number: int) -> None:
    request.node.user_properties.append(("workflow_step_started", step_number))
    request.node.user_properties.append(
        ("workflow_step_timing_started", f"{step_number}::{time.perf_counter()}")
    )


def record_workflow_step(request: pytest.FixtureRequest, step_number: int) -> None:
    request.node.user_properties.append(("workflow_step_completed", step_number))
    request.node.user_properties.append(
        ("workflow_step_timing_completed", f"{step_number}::{time.perf_counter()}")
    )


def attach_step_screenshot(
    request: pytest.FixtureRequest, step_number: int, path: Path
) -> None:
    request.node.user_properties.append(
        ("workflow_step_screenshot", f"{step_number}::{Path(path).resolve()}")
    )


# --------------------------------------------------------------------------- #
# Object API                                                                  #
# --------------------------------------------------------------------------- #
class Workflow:
    """Records scenario metadata and step progress for one test."""

    def __init__(self, request: pytest.FixtureRequest) -> None:
        self._request = request
        self._steps: list[str] = []
        self._active_step: int | None = None

    @property
    def steps(self) -> list[str]:
        return list(self._steps)

    def begin(self, scenario_name: str, steps: Sequence[str]) -> "Workflow":
        self._steps = list(steps)
        props = self._request.node.user_properties
        props.append(("workflow_scenario_name", scenario_name))
        props.append(("workflow_scenario_steps", list(steps)))
        return self

    def note(self, key: str, value: str) -> None:
        """Attach report metadata such as ``application_number``."""
        self._request.node.user_properties.append((key, value))

    def start(self, step_number: int) -> None:
        self._check(step_number)
        start_workflow_step(self._request, step_number)

    def complete(self, step_number: int) -> None:
        self._check(step_number)
        record_workflow_step(self._request, step_number)

    def screenshot(self, step_number: int, path: Path) -> None:
        attach_step_screenshot(self._request, step_number, path)

    def note_failure(self, message: str) -> None:
        """Record a soft assertion against the step where it was checked."""
        if self._active_step is None:
            raise RuntimeError("A workflow step must be active to record a failure.")
        self.note("workflow_step_failure", f"{self._active_step}::{message}")

    @contextmanager
    def step(self, step_number: int) -> Iterator[None]:
        """Mark ``step_number`` started; mark it completed only if the block succeeds."""
        self.start(step_number)
        previous_step = self._active_step
        self._active_step = step_number
        try:
            yield
        except BaseException:
            self.note("workflow_step_timing_completed", f"{step_number}::{time.perf_counter()}")
            raise
        else:
            self.complete(step_number)
        finally:
            self._active_step = previous_step

    def _check(self, step_number: int) -> None:
        if self._steps and not 1 <= step_number <= len(self._steps):
            raise ValueError(
                f"Step {step_number} is outside the declared 1..{len(self._steps)} steps."
            )
