"""Inputs for the Mentor Auto Assign tests. Override any value with an env var.

Defaults match the dev data set on 13 Nov 2026.
"""

from __future__ import annotations

import os

# Read-only checks.
BATCH_WITH_INACTIVE_MENTORS = os.getenv("AA_INACTIVE_BATCH", "Dev-Test-Batch")
INACTIVE_MENTOR = os.getenv("AA_INACTIVE_MENTOR", "AATMAJ.K")
BATCH_WITHOUT_MENTORS = os.getenv("AA_EMPTY_BATCH", "monthly test batch")
MENTOR_SEARCH = os.getenv("AA_MENTOR_SEARCH", "AATMAJ")
TOTAL_BATCHES_MIN = int(os.getenv("AA_TOTAL_MIN", "1000"))

# Scenario tests change data and only run with RUN_MUTATING_TESTS=true.
RUN_MUTATING_TESTS = os.getenv("RUN_MUTATING_TESTS", "false").strip().lower() in {"1", "true", "yes", "on"}


def _list(name: str) -> list[str]:
    return [x.strip() for x in os.getenv(name, "").split(",") if x.strip()]


# Test batch: title as on Auto Assign, plus grade/course/batch as in the
# student's Add Enrolment dialog.
TEST_BATCH = os.getenv("AA_TEST_BATCH")
ENROL_GRADE = os.getenv("AA_ENROL_GRADE")
ENROL_COURSE = os.getenv("AA_ENROL_COURSE")
ENROL_BATCH = os.getenv("AA_ENROL_BATCH")  # usually the same text as TEST_BATCH
# Mentors to add to the test batch (names exactly as in the picker).
TEST_MENTORS = _list("AA_TEST_MENTORS")
# Throwaway students to enrol. First one: single-mentor case; next one:
# no-mentor case; the rest: equal split between TEST_MENTORS.
TEST_STUDENTS = _list("AA_TEST_STUDENTS")
