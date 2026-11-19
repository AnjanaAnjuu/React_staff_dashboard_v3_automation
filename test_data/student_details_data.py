"""Inputs for the Student details tests. Override any value with an env var.

Defaults match the dev data set in Nov 2026.
"""

from __future__ import annotations

import os

# A student with a premium subscription and a trial .
STUDENT_ID = os.getenv("STUDENT_DETAILS_ID", "772007")
# A brand-new student with no subscriptions, exams or referrals.
NEW_STUDENT_ID = os.getenv("STUDENT_DETAILS_NEW_ID", "772025")
# A student whose Active subscription has an expiry in the past (after a
# course change with a past EMI date).
PAST_EXPIRY_STUDENT_ID = os.getenv("STUDENT_DETAILS_PAST_EXPIRY_ID", "772008")
# A student who paid more than the new course fee after a course change:
# paid ₹4,799, new fee ₹2,299, so the refund should be ₹2,500.
REFUND_STUDENT_ID = os.getenv("STUDENT_DETAILS_REFUND_ID", "770843")
EXPECTED_REFUND = int(os.getenv("STUDENT_DETAILS_EXPECTED_REFUND", "2500"))
# IDs that don't exist.
MISSING_IDS = ["99999999", "abc"]

STATUSES = {"Pending", "Active", "Expired", "Cancelled", "Discontinued", "Paused"}
PREMIUM_COLUMNS = ["SUBSCRIPTION", "STATUS", "DATES", "PEOPLE", "PAYMENT", "REFUND AMOUNT", "ACTIONS"]
TRIAL_COLUMNS = ["SUBSCRIPTION", "STATUS", "CREATED", "ACTIONS"]
SUB_PAGES = {
    "Referrals": "Referrals",
    "Attended exams": "Attended Exams",
    "Student activities": "Student Activities",
    "Staff activities": "Staff Activities",
}

LAPTOP_SIZE = (1366, 768)
PHONE_SIZE = (375, 812)
