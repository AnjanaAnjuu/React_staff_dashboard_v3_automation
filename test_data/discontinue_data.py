"""Inputs for the Discontinue enrolment tests. Override any value with an env var.

Defaults match the dev data set in Nov 2026.
"""

from __future__ import annotations

import os

from test_data.private import private

# A student with one Active enrolment and nothing paid .
# (772007 was deleted on dev; 397925 is the internal test student "Eduport tech".)
ACTIVE_ONLY_STUDENT_ID = os.getenv("DISCONTINUE_ACTIVE_STUDENT_ID", "397925")
# A student with one Active and one Discontinued enrolment (REHAN MOHAMED).
MIXED_STUDENT_ID = os.getenv("DISCONTINUE_MIXED_STUDENT_ID", "749588")
MIXED_ACTIVE_BATCH = os.getenv("DISCONTINUE_MIXED_ACTIVE_BATCH", "Mission 49 - Class 10 CBSE Crash(2026-27) - B1")
MIXED_ACTIVE_COURSE = os.getenv("DISCONTINUE_MIXED_ACTIVE_COURSE", "Mission 49 - Class 10 CBSE Crash (2026-27)")
MIXED_DISCONTINUED_BATCH = os.getenv("DISCONTINUE_MIXED_DISCONTINUED_BATCH", "Class 10 CBSE (Tuition) 2026-27_B17")
MIXED_ACTIVE_PAID = os.getenv("DISCONTINUE_MIXED_ACTIVE_PAID", "3499.00")
MIXED_STUDENT_NAME = os.getenv("DISCONTINUE_MIXED_STUDENT_NAME", "REHAN MOHAMED")

REASONS = [
    "Financial Difficulty",
    "Technical Issues",
    "Health Issues",
    "Course pace too fast / too difficult",
    "Switched to offline/other tuition",
    "Not satisfied with teaching quality",
    "Not satisfied with platform or mentor support",
    "Lack of time due to academic workload",
    "Student not engaging with classes",
    "Student not interested in attending class",
    "Parent is unreachable",
    "Others",
]
COMPLIMENTARY_NOTE = "Discontinuation of the primary course will automatically discontinue the related complimentary course."

# Really discontinuing (TestDiscontinueSubmit) changes data and can't easily be
# undone. It runs only with RUN_MUTATING_TESTS=true and a throwaway student
# that has TWO Active enrolments; the first one in DISCONTINUE_SUBMIT_BATCH is
# discontinued and the other must stay Active.
RUN_MUTATING_TESTS = os.getenv("RUN_MUTATING_TESTS", "false").strip().lower() in {"1", "true", "yes", "on"}
SUBMIT_STUDENT_ID = os.getenv("DISCONTINUE_SUBMIT_STUDENT_ID")
SUBMIT_BATCH = os.getenv("DISCONTINUE_SUBMIT_BATCH")
SUBMIT_KEEP_BATCH = os.getenv("DISCONTINUE_SUBMIT_KEEP_BATCH")
SUBMIT_REASON = os.getenv("DISCONTINUE_SUBMIT_REASON", "Others")

# --- Discontinue cases checked on develop on 26 Nov 2026 (EPS397925) ---
CASES_STUDENT_ID = os.getenv("DISCONTINUE_CASES_STUDENT_ID", "397925")
CASES_PHONE = private("DISCONTINUE_CASES_PHONE")  # that student's 10-digit phone: see test_data/private.py
# For TestDiscontinueCases (opt-in): an Active batch, an Expired batch and a
# paid Active batch on CASES_STUDENT_ID, each discontinued once.
CASE_ACTIVE_BATCH = os.getenv("DISCONTINUE_CASE_ACTIVE_BATCH", "")
CASE_EXPIRED_BATCH = os.getenv("DISCONTINUE_CASE_EXPIRED_BATCH", "")
CASE_PAID_BATCH = os.getenv("DISCONTINUE_CASE_PAID_BATCH", "")
