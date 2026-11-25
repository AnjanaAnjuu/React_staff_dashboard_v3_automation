"""Inputs for the Referrals tests. Override any value with an env var.

On 25 Nov 2026 no student on the dev server could be found with referrals, so
the row checks need REFERRALS_STUDENT_ID set to a student who has referred
someone; without it they are skipped. EMPTY_STUDENT_ID has no referrals.
"""

from __future__ import annotations

import os

STUDENT_ID = os.getenv("REFERRALS_STUDENT_ID", "")  # a student with referrals
EMPTY_STUDENT_ID = os.getenv("REFERRALS_EMPTY_STUDENT_ID", "397925")
MISSING_STUDENT_ID = "99999999"
PAST_THE_END_PAGE = 99
