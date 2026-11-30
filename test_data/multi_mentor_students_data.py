"""Test data for Mentors > Multi Mentor Students (/mentors/multi-mentor-students).

Students are taken from the live list, so no names or phones are stored.
"""

import os

# 698 students on develop on 30 Nov 2026.
TOTAL_MIN = int(os.getenv("MULTI_MENTOR_TOTAL_MIN", "50"))
# How many students to open with Details and check mentor by mentor.
DETAILS_CHECK_ROWS = int(os.getenv("MULTI_MENTOR_DETAILS_ROWS", "5"))
NO_MATCH = "zzqq-no-such-student"
SPECIAL_SEARCHES = ["%", "'", '"', "<b>", "\\"]
