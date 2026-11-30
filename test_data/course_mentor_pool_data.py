"""Test data for Mentors > Course Mentor Pool (/mentors/course-pool).

Courses and mentors are taken from the live list, so no names are stored.
"""

import os

# Both dashboards listed 297 courses on 30 Nov 2026.
TOTAL_MIN = int(os.getenv("COURSE_POOL_TOTAL_MIN", "100"))
# A word many course titles contain, for partial / case / space searches.
COURSE_WORD = os.getenv("COURSE_POOL_COURSE_WORD", "neet")
NO_MATCH = "zzqq-no-such-course"
# Characters that mean something to SQL or HTML; the page must just say "no match".
SPECIAL_SEARCHES = ["%", "_", "'", '"', "<b>", "\\"]
