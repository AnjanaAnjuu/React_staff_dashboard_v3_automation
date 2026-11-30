"""Test data for Mentors > Non Mentor Students (/mentors/non-mentor-students).

Students are taken from the live list, so no names or phones are stored.
Defaults match develop on 30 Nov 2026.
"""

import os

# 880 students in 37 batches on develop on 30 Nov 2026 (the old dashboard shows 880 too).
TOTAL_MIN = int(os.getenv("NON_MENTOR_TOTAL_MIN", "50"))
# How many students (one per batch, newest first) to open with Details and check.
DETAILS_CHECK_ROWS = int(os.getenv("NON_MENTOR_DETAILS_ROWS", "6"))
NO_MATCH = "zzqq-no-such-student"
SPECIAL_SEARCHES = ["%", "'", '"', "<b>", "\\"]

# Test student 772079 (the Add Enrolment test student). On 30 Nov 2026 it has
# "next yr" (course "next course", batch 7743, no auto-assign mentors) Pending
# with ₹500 due and no mentor, and "Inkel JEE R5" Active with mentor Tech Team
# and ₹0 paid (fully discounted).
TEST_STUDENT_ID = os.getenv("NON_MENTOR_TEST_STUDENT", "772079")
PENDING_BATCH = os.getenv("NON_MENTOR_PENDING_BATCH", "next yr")
FREE_BATCH = os.getenv("NON_MENTOR_FREE_BATCH", "Inkel JEE R5")
FREE_BATCH_MENTOR = os.getenv("NON_MENTOR_FREE_BATCH_MENTOR", "Tech Team")

# Opt-in scenarios that change data (RUN_MUTATING_TESTS=true):
RUN_MUTATING_TESTS = os.getenv("RUN_MUTATING_TESTS", "false").strip().lower() in {"1", "true", "yes", "on"}
# A course and batch with no auto-assign mentors, as named in the Add Enrolment dialog.
NO_MENTOR_COURSE = os.getenv("NON_MENTOR_NO_MENTOR_COURSE", "next course")
NO_MENTOR_BATCH = os.getenv("NON_MENTOR_NO_MENTOR_BATCH", "next yr")
# A student with a PAID, Active enrolment that has a mentor (and no other
# no-mentor paid enrolment), and that batch: Remove Mentor must bring them
# into the list; the mentor is put back afterwards with Bulk Update.
PAID_STUDENT_ID = os.getenv("NON_MENTOR_PAID_STUDENT")
PAID_STUDENT_PHONE = os.getenv("NON_MENTOR_PAID_STUDENT_PHONE")  # 10 digits, for Bulk Update search
PAID_BATCH = os.getenv("NON_MENTOR_PAID_BATCH")
