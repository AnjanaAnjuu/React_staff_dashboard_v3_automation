"""Inputs for the Add Enrolment tests. Override any value with an env var.

Defaults match the dev data set on 13 Nov 2026.
"""

from __future__ import annotations

import os

from test_data.private import private


def enrolment_selection() -> dict[str, str | None]:
    """Kept for older callers."""
    return {
        "grade": os.getenv("TEST_GRADE"),
        "course": os.getenv("TEST_COURSE"),
        "batch": os.getenv("TEST_BATCH"),
    }


# Students used for the read-only tests (several, so one odd record can't hide a bug).
STUDENT_IDS = [s.strip() for s in os.getenv("ENROL_STUDENT_IDS", "772079,772031,779533").split(",") if s.strip()]
MAIN_STUDENT = STUDENT_IDS[0]
MAIN_STUDENT_NAME = private("ENROL_MAIN_STUDENT_NAME")  # real name: see test_data/private.py

# A course and batch with a real fee (₹9,999), for payment and EMI tests.
PAID_COURSE = os.getenv("ENROL_PAID_COURSE", "Class 8 English Medium (2026-27)")
PAID_BATCH = os.getenv("ENROL_PAID_BATCH", "Fastrack_Class 8 English Medium (2026-27) Three Year - B10")
PAID_FEE = int(os.getenv("ENROL_PAID_FEE", "9999"))
PAID_BATCH_ENDS = os.getenv("ENROL_PAID_BATCH_ENDS", "31 May 2027")
# A batch of that course whose registration is closed (must not be offered).
CLOSED_BATCH = os.getenv("ENROL_CLOSED_BATCH", "Fastrack_Class 8 English Medium (2026-27) Three Year - B11")

# Monthly subscription.
MONTHLY_GRADE = os.getenv("ENROL_MONTHLY_GRADE", "Class 12 Science")
MONTHLY_COURSE = os.getenv("ENROL_MONTHLY_COURSE", "Plus Two Science Board (2026-27)")

PAYMENT_TYPES = ["Full payment", "Partial payment", "EMI"]
INSTALMENT_OPTIONS = ["1 instalment", "2 instalments", "3 instalments", "4 instalments", "5 instalments"]
GAP_OPTIONS = ["1 month", "2 months", "3 months"]
TAGS = ["Paid via Sales App", "Paid via Shop", "Paid via Other Methods"]

# Creating an enrolment (TestCreateEnrolment) changes data and only runs with
# RUN_MUTATING_TESTS=true and a throwaway student.
RUN_MUTATING_TESTS = os.getenv("RUN_MUTATING_TESTS", "false").strip().lower() in {"1", "true", "yes", "on"}
CREATE_STUDENT_ID = os.getenv("ENROL_CREATE_STUDENT_ID")
