"""Test data for the Student Pay Page (/pay/<token>).

The records live on the DEVELOP server (dev.eduport.co.in) and were made for
these tests on 1 Dec 2026:

* QA Offline (EPS779533, phone 9111111111): EMI enrolment 2639526 in
  Class 10 CBSE (Tuition) 2026-27_B17, converted to Ordinary Payment, so the
  instalment that is due has a "Pay" button.
* QA Online (EPS779534, phone 9222222222): EMI enrolment 2639527 in the same
  batch, left on Razorpay autopay ("Set Up EMI Autopay").

Both are ₹7,999 with no discount: first payment ₹3,001, then 3 x ₹1,666.
If someone pays or changes them, override with the PAY_* environment variables.
"""

from __future__ import annotations

import base64
import os

from page.pay_page import token


def _b64(text: str) -> str:
    return base64.b64encode(text.encode()).decode()


API_BASE = os.getenv("PAY_API_BASE", "https://dev.eduport.co.in/staff/api/v3")
OLD_PAY_URL = os.getenv("PAY_OLD_URL", "https://dev.eduport.co.in/payment/v2/razorpay/")

# Offline (ordinary payment, pay each instalment by link)
OFFLINE_ENROLMENT = os.getenv("PAY_OFFLINE_ENROLMENT", "2639526")
OFFLINE_STUDENT = os.getenv("PAY_OFFLINE_STUDENT", "779533")
OFFLINE_NAME = "QA Offline"
OFFLINE_PHONE = "919111111111"
OFFLINE = token(OFFLINE_ENROLMENT, OFFLINE_STUDENT)

# Online (Razorpay EMI autopay)
ONLINE_ENROLMENT = os.getenv("PAY_ONLINE_ENROLMENT", "2639527")
ONLINE_STUDENT = os.getenv("PAY_ONLINE_STUDENT", "779534")
ONLINE_NAME = "QA Online"
ONLINE_PHONE = "919222222222"
ONLINE = token(ONLINE_ENROLMENT, ONLINE_STUDENT)

COURSE = "Class 10 CBSE (Tuition) 2026-27"
FEE = 7999
SCHEDULE = [("First Payment", 3001), ("EMI 1", 1666), ("EMI 2", 1666), ("EMI 3", 1666)]
FIRST_DUE_DATE = "1 Dec 2026"

# Other enrolment states (IDs only; names are not checked)
DISCONTINUED = token(os.getenv("PAY_DISCONTINUED_ENROLMENT", "2639513"), os.getenv("PAY_DISCONTINUED_STUDENT", "779525"))
FREE_ACTIVE = token(os.getenv("PAY_FREE_ENROLMENT", "2636807"), os.getenv("PAY_FREE_STUDENT", "772079"))
EXPIRED_WITH_DUE = token(os.getenv("PAY_EXPIRED_ENROLMENT", "2468595"), os.getenv("PAY_EXPIRED_STUDENT", "726909"))
CLOSED_TEXT = "This enrolment has been discontinued and the fee has been refunded, so no further payments can be made."

# Links that must be rejected
INVALID_LINKS = {
    "offline enrolment, online student": token(OFFLINE_ENROLMENT, ONLINE_STUDENT),
    "online enrolment, offline student": token(ONLINE_ENROLMENT, OFFLINE_STUDENT),
    "student id off by one": token(OFFLINE_ENROLMENT, int(OFFLINE_STUDENT) - 1),
    "enrolment id only": _b64(OFFLINE_ENROLMENT),
    "lowercase u": _b64(f"{OFFLINE_ENROLMENT}u{OFFLINE_STUDENT}"),
    "space in front": _b64(f" {OFFLINE_ENROLMENT}U{OFFLINE_STUDENT}"),
    "extra part": token(OFFLINE_ENROLMENT, f"{OFFLINE_STUDENT}U1"),
    "negative id": token(f"-{OFFLINE_ENROLMENT}", OFFLINE_STUDENT),
    "padding removed": OFFLINE.rstrip("="),
    "not base64": "abc",
}

MOBILE = {"width": 375, "height": 812}
