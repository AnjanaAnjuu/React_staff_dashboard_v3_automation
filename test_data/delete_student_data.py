"""Inputs for the Delete Student tests. Override any value with an env var."""

from __future__ import annotations

import os

# A student whose popup is opened and cancelled (never deleted).
CANCEL_STUDENT_ID = os.getenv("DELETE_CANCEL_STUDENT_ID", "772025")

# A student with Active, paid enrolments (popup opened and cancelled only).
ACTIVE_STUDENT_ID = os.getenv("DELETE_ACTIVE_STUDENT_ID", "772007")

# Deleting is permanent. TestDeleteStudent runs only with RUN_MUTATING_TESTS=true
# and DELETE_STUDENT_ID set to a throwaway student created for the test.
RUN_MUTATING_TESTS = os.getenv("RUN_MUTATING_TESTS", "false").strip().lower() in {"1", "true", "yes", "on"}
DELETE_STUDENT_ID = os.getenv("DELETE_STUDENT_ID")
