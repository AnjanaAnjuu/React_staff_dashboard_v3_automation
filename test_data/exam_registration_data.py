"""Inputs for the Add Exam Registration tests. Override any value with an env var."""

from __future__ import annotations

import os

# A student whose page is used for the read-only tests (nothing is saved).
STUDENT_ID = os.getenv("EXAM_REG_STUDENT_ID", "772007")

# The exams the dialog offers (same list as the old dashboard, Nov 2026).
EXAMS = {
    "SSLC", "Kerala Plus Two", "Kerala Plus One", "NEET", "CBSE 10", "CBSE 11", "CBSE 12",
    "KEAM", "JEE MAINS", "JEE ADV", "CUET", "IISER", "Plus One Marks",
}
# Order on the old dashboard: NEET first.
OLD_DASHBOARD_ORDER = [
    "NEET", "Kerala Plus One", "Kerala Plus Two", "SSLC", "CBSE 10", "CBSE 11", "CBSE 12",
    "KEAM", "JEE MAINS", "JEE ADV", "CUET", "IISER", "Plus One Marks",
]

# Saving (TestSaveRegistration) adds real registrations. It runs only with
# RUN_MUTATING_TESTS=true and a throwaway student ID.
RUN_MUTATING_TESTS = os.getenv("RUN_MUTATING_TESTS", "false").strip().lower() in {"1", "true", "yes", "on"}
SAVE_STUDENT_ID = os.getenv("EXAM_REG_SAVE_STUDENT_ID")
SAVE_EXAM = os.getenv("EXAM_REG_SAVE_EXAM", "NEET")
