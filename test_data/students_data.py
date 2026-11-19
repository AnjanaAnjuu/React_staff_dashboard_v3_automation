"""Inputs for the Students list tests. Override any value with an env var.

Defaults match the dev data set in Nov 2026. If the data changes, point the
tests at other records instead of editing code.
"""

from __future__ import annotations

import os

# A student that matches exactly one row when searched by EPS ID.
SEARCH_EPS_ID = os.getenv("STUDENTS_SEARCH_EPS", "EPS772016")
# Part of a name that matches many students.
SEARCH_NAME = os.getenv("STUDENTS_SEARCH_NAME", "anjana")
# A city and a pincode that match at least one student.
SEARCH_CITY = os.getenv("STUDENTS_SEARCH_CITY", "Alappuzha")
SEARCH_PINCODE = os.getenv("STUDENTS_SEARCH_PINCODE", "671315")
# The 10-digit phone of SEARCH_EPS_ID's student. No default: phone numbers are
# personal data, so the phone tests are skipped unless this is set.
SEARCH_PHONE = os.getenv("STUDENTS_SEARCH_PHONE")
# Text that never matches anything.
NO_MATCH_TERM = "zzqqxx-no-such-student-123"

ROWS_PER_PAGE_OPTIONS = ["25", "50", "100"]
DEFAULT_ROWS_PER_PAGE = 50
# Columns the old dashboard could sort by.
OLD_DASHBOARD_SORTABLE = ["JOINED", "UNIQUE ID", "NAME", "PHONE", "CITY", "PINCODE", "LEAD SCORE"]

# Laptop screen used for the layout test.
LAPTOP_SIZE = (1366, 768)
PHONE_SIZE = (375, 812)
