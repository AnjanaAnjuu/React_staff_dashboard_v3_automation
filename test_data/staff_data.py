"""Inputs for the Staff tests. Override any value with an env var.

Defaults match the dev data set on 18 Nov 2026 (old Staff Manager and v3
agreed on every count that day).

Creating staff needs RUN_MUTATING_TESTS=true and STAFF_CREATE_PASSWORD (the
password given to the test staff logins it creates). The value is never
stored in the project.
"""

from __future__ import annotations

import os
from datetime import date

from test_data.private import private

RUN_MUTATING_TESTS = os.getenv("RUN_MUTATING_TESTS", "false").strip().lower() in {"1", "true", "yes", "on"}
CREATE_PASSWORD = os.getenv("STAFF_CREATE_PASSWORD", "")
# A dummy value typed into the Password box by the validation tests (the form
# is never submitted with a name, so it can't become a real login).
FORM_DUMMY_PASSWORD = os.getenv("STAFF_FORM_DUMMY_PASSWORD", "")

# One staff member known to exist, found by each searchable field.
KNOWN_ID = os.getenv("STAFF_KNOWN_ID", "87430")
KNOWN_NAME = private("STAFF_KNOWN_NAME")  # real name: see test_data/private.py
KNOWN_EMP_ID = os.getenv("STAFF_KNOWN_EMP_ID", "EP028")
KNOWN_USERNAME = private("STAFF_KNOWN_USERNAME")
KNOWN_ROLE = os.getenv("STAFF_KNOWN_ROLE", "Sales Team")
# Part of a name shared by several staff (16 on 18 Nov 2026).
PART_NAME = os.getenv("STAFF_PART_NAME", "anjana")
# An existing username, for the duplicate check (case changed by the test).
EXISTING_USERNAME = os.getenv("STAFF_EXISTING_USERNAME", "Sales_bde")

NO_MATCH = "zzqq-no-such-staff-123"
TOTAL_STAFF_MIN = 1000
# Roles the filter lists and how many staff had each on 18 Nov 2026.
ROLE_COUNTS = {
    "No special access": 291, "Admin": 18, "Course Manager": 23, "Student Manager": 28, "Finance": 2,
    "Payment Team": 28, "Admission Manager": 2, "Sales Admin": 4, "Course Coordinator": 108,
    "Sales Team": 340, "Mentor": 432, "Mentor Admin": 4, "CRM Manager": 1, "Special User": 1, "Teacher": 160,
}

# Test staff created by TestCreate. Unique per day so reruns don't clash.
STAMP = os.getenv("STAFF_TEST_STAMP", date.today().strftime("%d%m%y"))
TEST_NAME = f"QA Test Staff {STAMP}"
TEST_USERNAME = f"qa.teststaff.{STAMP}"
TEST_EMP_ID = f"QA{STAMP}"
TEST_PHONE = os.getenv("STAFF_TEST_PHONE", "+91 90000 00001")
TEST_ROLE = "No special access"
