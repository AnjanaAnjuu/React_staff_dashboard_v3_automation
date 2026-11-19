"""Inputs for the Add student tests. Override any value with an env var."""

from __future__ import annotations

import os

# Creating a student (TestCreateStudent) changes real data, so it only runs
# with RUN_MUTATING_TESTS=true and two unused 10-digit test numbers. There are
# no defaults: a made-up number could belong to a real person.
RUN_MUTATING_TESTS = os.getenv("RUN_MUTATING_TESTS", "false").strip().lower() in {"1", "true", "yes", "on"}
NEW_STUDENT_PHONE = os.getenv("STUDENTS_NEW_PHONE")
NEW_STUDENT_PARENT_PHONE = os.getenv("STUDENTS_NEW_PARENT_PHONE")
NEW_STUDENT_NAME_PREFIX = os.getenv("STUDENTS_NEW_NAME_PREFIX", "QA Test Student")

# Numbers used only to check validation. Tests that use them never save.
SAMPLE_PHONE = "9876543210"
EXPECTED_EMPTY_FORM_ERRORS = [
    "Enter the student's name",
    "Enter the phone number",
    "Enter the parent's phone number",
]
