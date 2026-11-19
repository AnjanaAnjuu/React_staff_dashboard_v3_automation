"""Inputs for the Attended Exams tests. Override any value with an env var.

The tests check logic, not exact numbers, so they keep working when the
student takes more exams. On 19 Nov 2026 STUDENT_ID had 176 attempts and the
old dashboard and v3 agreed on every one of them.
"""

from __future__ import annotations

import os

STUDENT_ID = os.getenv("EXAMS_STUDENT_ID", "397925")
# A student with no attempts and one that doesn't exist.
NO_EXAMS_STUDENT_ID = os.getenv("EXAMS_EMPTY_STUDENT_ID", "772079")
MISSING_STUDENT_ID = "99999999"
# A page number far past the end.
PAST_THE_END_PAGE = 99
