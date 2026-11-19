"""Inputs for the student search tests. Override any value with an env var.

Defaults match the dev data set on 18 Nov 2026 (checked against the old
Student Manager and v3 the same day). If the data changes, point the tests at
other records instead of editing code.

No phone numbers are stored here: the phone tests read the phone shown in the
search result for SEARCH_EPS_ID.
"""

from __future__ import annotations

import os

from test_data.private import private

# A student whose full name is unique in the data set.
SEARCH_EPS_ID = os.getenv("HOME_SEARCH_EPS", "EPS776650")
SEARCH_FULL_NAME = private("HOME_SEARCH_FULL_NAME")  # real name: see test_data/private.py
# Part of that name that matches a handful of students (7 in Nov 2026).
SEARCH_PART_NAME = private("HOME_SEARCH_PART_NAME")
# A city and a pincode that match many students.
SEARCH_CITY = os.getenv("HOME_SEARCH_CITY", "Kottayam")
SEARCH_PINCODE = os.getenv("HOME_SEARCH_PINCODE", "686020")

NO_MATCH_TERM = "zzqqxx-no-such-student-123"
# Characters that mean "anything" in SQL LIKE; search must treat them as text.
LIKE_WILDCARDS = ["%", "_"]
HTML_TERM = "<b>x</b>"
