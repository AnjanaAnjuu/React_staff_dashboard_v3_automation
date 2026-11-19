"""Values that name real people (students, staff) on the dev server.

They are kept out of the repository. Each value comes from, in order:
1. an environment variable with the same name, or
2. ``test_data/private_values.json`` (git-ignored; create it locally), e.g.

    {"HOME_SEARCH_FULL_NAME": "...", "STAFF_KNOWN_NAME": "..."}

When a value is missing the tests that need it are skipped.
"""

from __future__ import annotations

import json
import os
import pathlib

_FILE = pathlib.Path(__file__).with_name("private_values.json")
try:
    _VALUES: dict[str, str] = json.loads(_FILE.read_text()) if _FILE.exists() else {}
except ValueError:
    _VALUES = {}


def private(name: str, default: str = "") -> str:
    return os.getenv(name) or _VALUES.get(name, default)
