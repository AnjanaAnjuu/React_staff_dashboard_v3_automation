"""Inputs for the Staff Activities tests. Override any value with an env var.

On 25 Nov 2026 STUDENT_ID had 138 staff activities of 17 types; the newest
100 matched the old dashboard's first page (same staff, tag and text).
The tests check logic, not fixed numbers.
"""

from __future__ import annotations

import os

STUDENT_ID = os.getenv("STAFF_ACTIVITY_STUDENT_ID", "397925")
MISSING_STUDENT_ID = "99999999"
PAST_THE_END_PAGE = 99
# Tags in the old dashboard's "Select Tag" list (v3 shows the same six).
OLD_TAGS = ["subscription_added", "subscription_expiry_added", "class_teacher_added",
            "class_teacher_updated", "parent_phone_added", "parent_phone_updated"]
# A tag the student has and the API filters, but the menu doesn't offer.
UNLISTED_TAG = os.getenv("STAFF_ACTIVITY_UNLISTED_TAG", "call_added")
# A range with a few activities (7 on the dev server between these dates).
RANGE = {"from": os.getenv("STAFF_ACTIVITY_FROM", "2026-11-01"), "to": os.getenv("STAFF_ACTIVITY_TO", "2026-11-25")}
