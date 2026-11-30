"""Test data for Mentors > Merge (/mentors/merge).

Mentors are taken from the live list, so no names are stored here.
"""

import os

# Both dashboards listed 430 active mentors on 26 Nov 2026.
TOTAL_MIN = int(os.getenv("MERGE_MENTORS_TOTAL_MIN", "100"))
NO_MATCH = "zzqq-no-such-mentor"
NO_MATCH_MESSAGE = "No mentors match “zzqq-no-such-mentor”."
