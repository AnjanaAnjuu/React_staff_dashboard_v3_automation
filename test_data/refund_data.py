"""Inputs for the refund request tests. Override any value with an env var.

The defaults match records that existed on the dev data set in Nov 2026.
If the data changes, point the tests at other records instead of editing code.
"""

from __future__ import annotations

import os

# Status labels as the Status filter shows them (and the table renders them).
STATUSES = [
    "Pending",
    "Processed",
    "Cancelled",
    "Error",
    "Finance Pending",
    "Initiated",
    "Partially Processed",
    "To Process",
    "Follow Up",
]

MODES = ["Online", "Offline"]
ROWS_PER_PAGE_OPTIONS = [25, 50, 100]
DEFAULT_ROWS_PER_PAGE = 50

# An open request ("To Process") that has action buttons.
ACTIVE_REQUEST_ID = int(os.getenv("REFUND_ACTIVE_ID", "2838"))
# A finished request ("Processed") that must be read-only.
PROCESSED_REQUEST_ID = int(os.getenv("REFUND_PROCESSED_ID", "2836"))
# A request ID that does not exist.
MISSING_REQUEST_ID = os.getenv("REFUND_MISSING_ID", "99999999")

# A search term that matches exactly one request, and that request's EPS ID.
SEARCH_EPS_ID = os.getenv("REFUND_SEARCH_EPS", "EPS768178")
# Part of a student name that matches at least one request.
SEARCH_NAME = os.getenv("REFUND_SEARCH_NAME", "Aalim")
# Words from a refund reason that match at least one request.
SEARCH_REASON = os.getenv("REFUND_SEARCH_REASON", "Delay in resolving")
# A student phone number that has a refund request. No default, because phone
# numbers are personal data; the phone tests are skipped when this is unset.
SEARCH_PHONE = os.getenv("REFUND_SEARCH_PHONE")
# A Created date range (inclusive) that has requests, for the calendar test.
DATE_FROM = os.getenv("REFUND_DATE_FROM", "2026-10-17")
DATE_TO = os.getenv("REFUND_DATE_TO", "2026-10-22")

# A course that has at least one refund request.
COURSE_WITH_REQUESTS = os.getenv("REFUND_COURSE", "JEE Repeater 2027")
# Text that should never match anything.
NO_MATCH_TERM = "zzqqxx-no-such-refund-123"

# ---------------------------------------------------------------------------
# Refund request details page (test_refund_details.py)
# ---------------------------------------------------------------------------
# A Pending, Offline request: shows the Follow-up form, Bank details and
# Follow-Up / To Process / Fund Transferred / Cancel Refund buttons.
DETAILS_REQUEST_ID = int(os.getenv("REFUND_DETAILS_ID", "2844"))

# Tests that click Save remarks, Follow-Up, To Process, Fund Transferred or
# Cancel Refund change real data, so they only run with RUN_MUTATING_TESTS=true
# AND an ID for each flow. Use a different throwaway Pending request for each:
# once a request is cancelled or processed it cannot be used again.
RUN_MUTATING_TESTS = os.getenv("RUN_MUTATING_TESTS", "false").strip().lower() in {"1", "true", "yes", "on"}
REMARK_REQUEST_ID = os.getenv("REFUND_REMARK_ID")          # Pending
CONTACT_NO_REQUEST_ID = os.getenv("REFUND_CONTACT_NO_ID")  # Pending
FOLLOW_UP_REQUEST_ID = os.getenv("REFUND_FOLLOW_UP_ID")    # Pending
PROCESS_REQUEST_ID = os.getenv("REFUND_PROCESS_ID")        # Pending, goes To Process then Processed
CANCEL_REQUEST_ID = os.getenv("REFUND_CANCEL_ID")          # Pending, gets cancelled

# Status shown after each action.
STATUS_AFTER = {
    "Follow-Up": "Follow Up",
    "To Process": "To Process",
    "Fund Transferred": "Processed",
    "Process Refund": "Processed",
    "Cancel Refund": "Cancelled",
}
