"""Inputs for the Mentor Bulk Update tests. Override any value with an env var.

The tests tick rows and open/cancel the Update Mentor dialog; they never press
Update. Counts are not fixed; on 25 Nov 2026 the dev server listed 97,241
enrolments in both dashboards, and the mentor below had 171.
"""

from __future__ import annotations

import os

from test_data.private import private

MENTOR = private("MBU_MENTOR")  # a mentor's name as listed, e.g. "Name (EP1234)": see test_data/private.py
# Two different mentors share this name on the dev server.
DUPLICATE_MENTOR = os.getenv("MBU_DUPLICATE_MENTOR", "anjana")
NO_MATCH = "zzqq-no-such-enrolment-123"
TOTAL_MIN = 1000
STATUSES = {"Active", "Expired", "Pending", "Paused", "Discontinued", "Cancelled"}
# "Recently assigned only" on the old dashboard listed this many on 25 Nov 2026
# (v3: 652). Set MBU_OLD_RECENT_COUNT to today's old-dashboard number to check.
OLD_RECENT_COUNT = int(os.getenv("MBU_OLD_RECENT_COUNT", "50590"))
