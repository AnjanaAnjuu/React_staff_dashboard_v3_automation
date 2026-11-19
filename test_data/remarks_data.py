"""Inputs for the Update Remarks tests. Override any value with an env var.

Read-only tests open the dialog on VIEW_STUDENT_ID and close it again.

Tests that save need RUN_MUTATING_TESTS=true and EDIT_STUDENT_ID. They put the
student's original remark back at the end. 772079 is the test student that was
agreed for remark saves on 18 Nov 2026.
"""

from __future__ import annotations

import os

RUN_MUTATING_TESTS = os.getenv("RUN_MUTATING_TESTS", "false").strip().lower() in {"1", "true", "yes", "on"}

VIEW_STUDENT_ID = os.getenv("REMARKS_VIEW_STUDENT_ID", "772079")
EDIT_STUDENT_ID = os.getenv("REMARKS_EDIT_STUDENT_ID", "")

REMARK = "QA automated remark"
MULTI_LINE = "QA line one\nQA line two"
HTML_REMARK = "<b>QA bold</b> & <i>x</i>"
