"""Test data for Students > Temp Students (/students/temp).

Rows are taken from the live list, so no phone numbers are stored here.
"""

import os

# Both dashboards listed 555,341 incomplete sign-ups on 26 Nov 2026.
TOTAL_MIN = int(os.getenv("TEMP_STUDENTS_TOTAL_MIN", "500000"))
NO_MATCH = "zzqq-no-such-signup"
NO_MATCH_MESSAGE = "No sign-ups match “zzqq-no-such-signup”."
# How many of the newest rows to look up in Students for BUG-TS-2.
ACCOUNT_CHECK_ROWS = int(os.getenv("TEMP_STUDENTS_ACCOUNT_CHECK_ROWS", "10"))
