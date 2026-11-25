"""Inputs for the Joined Today tests. Override any value with an env var.

The read-only tests check logic on whatever the chosen day shows, so they keep
working as data changes. They use PAST_DAY (a day with several activations)
for the checks that need rows, and today for the default view.

TestEndToEnd adds a student, enrols them, records an offline payment and
checks the student appears on Joined Today. It CREATES DATA and runs only with
RUN_MUTATING_TESTS=true. It picks a new random phone number each run and
names the student "QA Test Student <ddmm>".
"""

from __future__ import annotations

import os
from datetime import date, timedelta

RUN_MUTATING_TESTS = os.getenv("RUN_MUTATING_TESTS", "false").strip().lower() in {"1", "true", "yes", "on"}

# A past day with several activations (8 on 24 Nov 2026 on the dev server).
PAST_DAY = date.fromisoformat(os.getenv("JOINED_PAST_DAY", "2026-11-24"))
FUTURE_DAY = date.today() + timedelta(days=6)
NO_MATCH = "zzqq-no-such-enrolment-123"

# End-to-end test (opt-in): course, batch and fee as on 25 Nov 2026.
E2E_COURSE = os.getenv("JOINED_E2E_COURSE", "Class 10 CBSE (Tuition) 2026-27")
E2E_BATCH = os.getenv("JOINED_E2E_BATCH", "Class 10 CBSE (Tuition) 2026-27_B17")
E2E_FEE = int(os.getenv("JOINED_E2E_FEE", "7999"))
E2E_NAME = f"QA Test Student {date.today():%d%m}"
