"""Inputs for the Bulk Open tests. Override any value with an env var.

The tests only pick batches and read the form; they never submit a filled form
(a bulk open enrols every student of the source batches).
"""

from __future__ import annotations

import os

# A batch to pick in the pickers (never submitted).
SAMPLE_BATCH = os.getenv("BULK_OPEN_SAMPLE_BATCH", "Inkel JEE R5")
# Two different batches share this name on the dev server (ids 3937 and 3938).
DUPLICATE_NAME = os.getenv("BULK_OPEN_DUPLICATE_NAME", "Offline Integrated Batch")
# A history row taller than this means the FROM BATCHES column is too narrow.
MAX_ROW_HEIGHT = 300
