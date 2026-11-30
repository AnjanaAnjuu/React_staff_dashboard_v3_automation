"""Annotated screenshots of the Temp Students bugs (TS-1 and TS-2).

Each screenshot gets a banner (bug, steps, expected, actual) and a red box
around the part that is wrong. Saved in reports/bugs/temp_students/.

    BASE_URL=https://develop.staff-dashboard-v3.pages.dev AUTH_STATE=.auth/develop_state.json \
    python3 utils/bug_screenshots_temp_students.py
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from playwright.sync_api import sync_playwright  # noqa: E402

from page.students_page import StudentsPage  # noqa: E402
from page.temp_students_page import TempStudentsPage  # noqa: E402

BASE = os.getenv("BASE_URL", "https://develop.staff-dashboard-v3.pages.dev").rstrip("/")
STATE = os.getenv("AUTH_STATE", ".auth/develop_state.json")
OUT = Path("reports/bugs/temp_students")

_ANNOTATE_JS = """
([lines, selectors]) => {
  document.querySelectorAll('.qa-note, .qa-box').forEach(e => e.remove());
  const note = document.createElement('div');
  note.className = 'qa-note';
  note.style.cssText = 'position:fixed;right:16px;bottom:16px;z-index:99999;max-width:560px;background:#fff8e1;' +
    'border:3px solid #d32f2f;border-radius:10px;padding:14px 16px;font:15px/1.45 system-ui,sans-serif;color:#111;' +
    'box-shadow:0 6px 24px rgba(0,0,0,.25)';
  note.innerHTML = lines.map((l, i) => i === 0 ? `<div style="font-weight:700;font-size:17px;color:#b71c1c;margin-bottom:6px">${l}</div>` : `<div>${l}</div>`).join('');
  document.body.appendChild(note);
  for (const sel of selectors) {
    const els = sel.startsWith('text=') ? [...document.querySelectorAll('body *')].filter(e => e.children.length === 0 && e.textContent.includes(sel.slice(5))) : [...document.querySelectorAll(sel)];
    for (const el of els.slice(0, 12)) {
      const r = el.getBoundingClientRect();
      const box = document.createElement('div');
      box.className = 'qa-box';
      box.style.cssText = `position:fixed;z-index:99998;left:${r.left - 6}px;top:${r.top - 5}px;width:${r.width + 12}px;` +
        `height:${r.height + 10}px;border:3px solid #d32f2f;border-radius:6px;pointer-events:none`;
      document.body.appendChild(box);
    }
  }
}
"""


def shot(page, name, lines, selectors):
    page.evaluate(_ANNOTATE_JS, [lines, selectors])
    page.wait_for_timeout(300)
    path = OUT / f"{name}.png"
    page.screenshot(path=str(path))
    print(path)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        ctx = browser.new_context(storage_state=STATE, viewport={"width": 1440, "height": 900})
        page = ctx.new_page()
        temp = TempStudentsPage(page, BASE, 30)
        newest = temp.open().rows()[0]

        # TS-1: search by ID
        temp.search(newest["id"])
        shot(page, "TS-1_search_by_id", [
            "TS-1: Searching an ID doesn't find that sign-up",
            f"<b>Steps:</b> Temp Students → type the ID <b>{newest['id']}</b> (the newest row) in the search box.",
            f"<b>Expected:</b> sign-up {newest['id']} is listed (the old dashboard finds it).",
            "<b>Actual:</b> only other sign-ups whose <i>phone</i> contains those digits; "
            f"ID {newest['id']} is missing (see the ID column).",
        ], ["#temp-student-search", "main table tbody td:first-child"])

        # TS-2: rows that do have an account. Look each of the newest 10 up in Students first.
        rows = temp.open().rows()[:10]
        students = StudentsPage(page, BASE, 30)
        with_account = []  # (row number, phone, student id)
        for i, row in enumerate(rows, start=1):
            ten = "".join(c for c in row["phone"] if c.isdigit())[-10:]
            found = [r for r in students.open(q=ten).wait_until_loaded().rows() if r.phone_digits.endswith(ten)]
            if found:
                with_account.append((i, ten, found[0]))
        temp.open()
        boxes = [f"main table tbody tr:nth-child({i}) td:nth-child(3)" for i, _, _ in with_account]
        shot(page, "TS-2a_temp_list", [
            "TS-2: \"Never created an account\" — but they did",
            "<b>Steps:</b> open Temp Students. The description (boxed at the top) says these phones "
            "<i>never created an account</i>. Search any boxed phone in <b>Students</b> (next screenshot).",
            "<b>Expected:</b> none of them has a student account.",
            f"<b>Actual:</b> {len(with_account)} of the 10 newest have one — every boxed phone "
            "is a registered student.",
        ], ["main h1 + p"] + boxes)
        i, ten, student = with_account[0]
        students.open(q=ten).wait_until_loaded()
        shot(page, "TS-2b_has_an_account", [
            "TS-2: The same phone in Students",
            f"<b>Steps:</b> Students → search <b>{ten}</b> (row {i} of Temp Students, "
            f"created {rows[i - 1]['created']}).",
            f"<b>Actual:</b> student <b>EPS{student.student_id}</b> ({student.name}) exists with this phone, created {student.joined}, "
            "so it shouldn't be listed as \"never created an account\".",
        ], ["main table tbody tr:first-child"])

        browser.close()


if __name__ == "__main__":
    main()
