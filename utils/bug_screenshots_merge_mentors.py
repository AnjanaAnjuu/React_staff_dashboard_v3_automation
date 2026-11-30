"""Annotated screenshots of the Merge Mentors bugs (MM-1 and MM-2).

Saved in reports/bugs/merge_mentors/. Nothing is merged: data-changing
requests are blocked and "Merge mentors" is never pressed. The old-dashboard
screenshot for MM-2 needs STAFF_USERNAME / STAFF_PASSWORD for dev.eduport.co.in.

    BASE_URL=https://develop.staff-dashboard-v3.pages.dev AUTH_STATE=.auth/develop_state.json \
    STAFF_USERNAME=... STAFF_PASSWORD=... python3 utils/bug_screenshots_merge_mentors.py
"""

from __future__ import annotations

import os
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from playwright.sync_api import sync_playwright  # noqa: E402

from page.merge_mentors_page import MergeMentorsPage  # noqa: E402
from utils.bug_screenshots_temp_students import _ANNOTATE_JS  # noqa: E402

BASE = os.getenv("BASE_URL", "https://develop.staff-dashboard-v3.pages.dev").rstrip("/")
OLD = os.getenv("OLD_BASE_URL", "https://dev.eduport.co.in").rstrip("/")
STATE = os.getenv("AUTH_STATE", ".auth/develop_state.json")
OUT = Path("reports/bugs/merge_mentors")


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
        merge = MergeMentorsPage(page, BASE, 30)
        merge.open().block_writes()

        # MM-1: two mentors with the same name
        mentors = merge.all_mentors()
        name = next(n for n, c in Counter(m["name"] for m in mentors).items() if c > 1)
        a, b = [m for m in mentors if m["name"] == name][:2]
        merge.open(q=name)
        merge.open_dialog()
        merge.options("source", name, keep_open=True)
        shot(page, "MM-1a_picker_shows_ids", [
            "MM-1: Two mentors with the same name (1/2)",
            f"<b>Steps:</b> Merge Mentors → <b>Merge Mentors</b> button → Source → search <b>{name}</b>.",
            f"The picker shows two different mentors called <b>{name}</b>, told apart only by their IDs "
            f"(#{a['id']} and #{b['id']}).",
        ], ["[data-radix-popper-content-wrapper] [role=option]"])
        page.keyboard.press("Escape")
        page.wait_for_timeout(500)
        merge.choose("source", a["id"], a["id"])
        merge.choose("target", b["id"], b["id"])
        shot(page, "MM-1b_chosen_look_the_same", [
            "MM-1: Two mentors with the same name (2/2)",
            f"<b>Steps:</b> choose #{a['id']} as Source and #{b['id']} as Target, then <b>Continue</b>.",
            f"<b>Expected:</b> the fields and the question show which {name} is which (e.g. \"{name} #{a['id']}\").",
            f"<b>Actual:</b> both fields read just \"{name}\", and the next step asks "
            f"\"Move all … of {name} to {name}? This can't be undone.\" — staff can't check they picked the right one.",
        ], ["#merge-source", "#merge-target"])
        merge.press_continue()
        shot(page, "MM-1c_confirm_same_name", [
            "MM-1: The final question before an irreversible merge",
            f"<b>Actual:</b> \"Move all active and expired enrolments of <b>{name}</b> to <b>{name}</b>?\" "
            "— no ID, so you can't tell which way the students move.",
        ], ["[role=dialog] p"])

        merge.close_with_escape()

        # MM-2: no "students will be transferred, irreversible" warning
        merge.open_dialog()
        shot(page, "MM-2a_v3_no_transfer_warning", [
            "MM-2: No warning that the transfer is irreversible",
            "<b>Steps:</b> Mentors → Merge → <b>Merge Mentors</b> button.",
            "<b>Expected:</b> under Source: \"All students of this mentor will be transferred and it is "
            "irreversible.\" (as on the old dashboard, next screenshot).",
            "<b>Actual:</b> Source only says \"The mentor whose students move.\"; no warning.",
        ], ["#merge-source"])
        merge.close_with_escape()
        assert not merge.sent_writes, merge.sent_writes

        user, password = os.getenv("STAFF_USERNAME"), os.getenv("STAFF_PASSWORD")
        if user and password:
            old = browser.new_page(viewport={"width": 1440, "height": 900})
            old.goto(f"{OLD}/staff-dashboard/mentor_manager/", wait_until="domcontentloaded")
            if old.locator("input[type=password]").count():
                old.locator("input[name=username], input[type=text], input[type=email]").first.fill(user)
                old.locator("input[type=password]").first.fill(password)
                old.locator("button[type=submit], input[type=submit]").first.click()
                old.wait_for_load_state("domcontentloaded")
                old.goto(f"{OLD}/staff-dashboard/mentor_manager/", wait_until="domcontentloaded")
            old.locator("button", has_text="Merge Mentors").first.click()
            old.locator("#merge-mentors").wait_for(state="visible")
            old.wait_for_timeout(800)
            shot(old, "MM-2b_old_page_warns", [
                "MM-2: The old dashboard shows the warning",
                "Old dashboard → Mentors → <b>Merge Mentors</b>: under Source it says "
                "<b>\"All students of this mentor will be transferred and it is irreversible.\"</b>",
            ], ["text=All students of this mentor"])
        browser.close()


if __name__ == "__main__":
    main()
