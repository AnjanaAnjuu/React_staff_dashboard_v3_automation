"""Tests for Mentors > Multi Mentor Students (/mentors/multi-mentor-students).

Checked on develop on 30 Nov 2026: 698 students, each with 2 to 4 live
enrolments, every one with a mentor. Details opens /students/<id>; there,
every Standard enrolment showed the same batch, Active and the same mentor
as the list.

Ignore and Restore are kept only in this browser (as on the old dashboard),
so the tests press them for real and the ``multi_mentor`` fixture clears the
list before and after each test. Anything that would change server data is
blocked.

Tests named ``test_bug_*`` check a known v3 bug and FAIL until it is fixed:

    BUG-MMS-1  Details can't confirm a Monthly enrolment's mentor: the list
               says e.g. "Plus Two Science Board (2026-27)-B10 · <mentor>",
               but the student page's Monthly tab has no Mentor at all.
    BUG-MMS-5  Expired enrolments are counted as live: 772008 is listed with
               "JEE Repeater 2027 (Online) - B8" twice, but both are Expired
               on the student page; only one enrolment is Active, so the
               student shouldn't be here.

Run:
    pytest test_case/test_multi_mentor_students.py -v
"""

from __future__ import annotations

import re

import pytest

from page.multi_mentor_students_page import MultiMentorStudentsPage as MMS, student_subscriptions
from test_data import multi_mentor_students_data as data

PHONE_SHOWN = re.compile(r"\+91 \d{5} \d{5}|\+\d{8,15}")


def _digits(text: str) -> str:
    return re.sub(r"\D", "", text)


def _indian(rows: list[dict]) -> dict:
    row = next((r for r in rows if _digits(r["phone"]).startswith("91") and len(_digits(r["phone"])) == 12), None)
    return row or pytest.skip("No Indian phone number on the first page")


# ---------------------------------------------------------------------------
# The list
# ---------------------------------------------------------------------------
class TestPage:
    def test_heading_description_and_title(self, multi_mentor):
        assert multi_mentor.heading() == "Multi Mentor Students"
        assert multi_mentor.description() == MMS.DESCRIPTION_TEXT
        assert multi_mentor.page.title().startswith("Multi Mentor Students")

    def test_in_the_side_menu(self, multi_mentor):
        page = multi_mentor.page
        link = page.locator("a[href='/mentors/multi-mentor-students']:visible").first
        if not link.count():  # narrow window: the menu is behind a button
            page.locator("[aria-label='Open menu']:visible, button:has-text('Open menu'):visible").first.click()
            link.wait_for(state="visible")
        assert " ".join(link.inner_text().split()) in ("Multi Mentor Student", "Multi Mentor Students")

    def test_tabs_and_columns(self, multi_mentor):
        assert multi_mentor.tab_labels() == ["Students", "Ignored 0"]
        assert multi_mentor.active_tab() == "Students"
        assert multi_mentor.column_headers() == MMS.EXPECTED_COLUMNS
        assert multi_mentor.sortable_columns() == []

    def test_first_page(self, multi_mentor):
        rows = multi_mentor.rows()
        assert multi_mentor.total() >= data.TOTAL_MIN
        assert len(rows) == MMS.PAGE_SIZE
        assert multi_mentor.showing()[:2] == (1, MMS.PAGE_SIZE)
        assert len(set(multi_mentor.ids())) == len(rows)

    def test_rows_are_complete(self, multi_mentor):
        for r in multi_mentor.rows():
            assert r["id"].isdigit() and r["name"], r
            if "_deleted_" not in r["phone"]:  # deleted students carry a "_deleted_" phone
                assert PHONE_SHOWN.fullmatch(r["phone"]), r["phone"]
            assert r["details_href"] == f"/students/{r['id']}" and r["details_label"] == f"Details of {r['name']}", r
            assert [b["text"] for b in r["buttons"]] == ["Ignore"] and r["buttons"][0]["label"] == f"Ignore {r['name']}"

    def test_every_student_has_two_or_more_enrolments_with_a_mentor(self, multi_mentor):
        """The page's own rule: more than one live premium enrolment that has a mentor."""
        bad = [(r["id"], r["enrolments"]) for r in multi_mentor.rows()
               if len(r["enrolments"]) < 2 or not all(e["batch"] and e["mentor"] for e in r["enrolments"])]
        assert not bad, bad

    def test_bug_only_live_enrolments_are_counted(self, multi_mentor):
        """A batch listed twice for one student is the sign: those were expired enrolments."""
        row = next((r for r in multi_mentor.all_rows()
                    if len({e["batch"] for e in r["enrolments"]}) != len(r["enrolments"])), None)
        if not row:
            pytest.skip("No student lists the same batch twice")
        multi_mentor.search(row["id"])
        subs = student_subscriptions(multi_mentor.open_details(row["id"]))
        not_live = sorted({e["batch"] for e in row["enrolments"]
                           if subs.get(e["batch"].strip(), {}).get("status") != "Active"})
        assert not not_live, (
            f"BUG-MMS-5: student {row['id']} is listed with {[e['batch'] for e in row['enrolments']]}, but on the "
            f"student page {not_live} is not Active (e.g. Expired); only live enrolments should count"
        )

    def test_page_sizes(self, multi_mentor):
        assert multi_mentor.page_size_options() == MMS.PAGE_SIZES
        multi_mentor.set_page_size(25)
        assert multi_mentor.query_params().get("pageSize") == "25" and len(multi_mentor.rows()) == 25

    def test_paging(self, multi_mentor):
        first = multi_mentor.ids()
        assert not multi_mentor.button_enabled(MMS.PREVIOUS_PAGE)
        multi_mentor.go(MMS.NEXT_PAGE)
        assert multi_mentor.query_params().get("page") == "2"
        assert multi_mentor.showing()[:2] == (MMS.PAGE_SIZE + 1, 2 * MMS.PAGE_SIZE)
        assert not set(first) & set(multi_mentor.ids())
        multi_mentor.go(MMS.LAST_PAGE)
        start, end, total = multi_mentor.showing()
        assert end == total and len(multi_mentor.rows()) == end - start + 1
        assert not multi_mentor.button_enabled(MMS.NEXT_PAGE)


# ---------------------------------------------------------------------------
# Details: is the mentor really there?
# ---------------------------------------------------------------------------
class TestDetails:
    def test_details_opens_the_student(self, multi_mentor):
        row = multi_mentor.rows()[0]
        details = multi_mentor.open_details(row["id"])
        assert details.current_url().rstrip("/").endswith(f"/students/{row['id']}")
        assert row["name"] in details.text_of("main")

    def test_standard_enrolments_have_the_listed_mentor(self, multi_mentor):
        rows = multi_mentor.rows()[:data.DETAILS_CHECK_ROWS]
        problems, checked = [], 0
        for r in rows:
            details = multi_mentor.open_details(r["id"])
            subs = student_subscriptions(details)
            for e in r["enrolments"]:
                sub = subs.get(e["batch"].strip())
                if sub is None:
                    problems.append(f"{r['id']}: {e['batch']!r} not on the student page")
                elif sub["status"] != "Active":
                    problems.append(f"{r['id']}: {e['batch']!r} is {sub['status']}, not live")
                elif sub["mentor"] is not None:
                    checked += 1
                    if sub["mentor"] != e["mentor"]:
                        problems.append(f"{r['id']}: {e['batch']!r} mentor {sub['mentor']!r}, list says {e['mentor']!r}")
            multi_mentor.page.go_back()
            multi_mentor.wait_until_loaded()
        assert not problems, problems
        if not checked:
            pytest.skip("None of the checked enrolments shows a Mentor on the student page")

    def test_student_page_shows_at_least_two_mentors(self, multi_mentor):
        """A multi-mentor student's page should show the mentors that make them one."""
        row = next((r for r in multi_mentor.rows() if len({e["mentor"] for e in r["enrolments"]}) > 1), None)
        if not row:
            pytest.skip("No student with two different mentors on the first page")
        subs = student_subscriptions(multi_mentor.open_details(row["id"]))
        listed = {e["batch"].strip() for e in row["enrolments"]}
        assert listed <= set(subs), listed - set(subs)

    def test_back_keeps_the_search(self, multi_mentor):
        row = multi_mentor.rows()[0]
        multi_mentor.search(row["id"])
        multi_mentor.open_details(row["id"])
        multi_mentor.page.go_back()
        multi_mentor.wait_until_loaded()
        assert multi_mentor.query_params().get("q") == row["id"] and multi_mentor.ids() == [row["id"]]

    def test_bug_monthly_enrolment_mentor_is_shown(self, multi_mentor):
        for r in multi_mentor.rows()[:data.DETAILS_CHECK_ROWS * 2]:
            details = multi_mentor.open_details(r["id"])
            subs = student_subscriptions(details)
            monthly = [(e, subs[e["batch"].strip()]) for e in r["enrolments"]
                       if subs.get(e["batch"].strip(), {}).get("tab") == "Monthly"]
            if monthly:
                e, sub = monthly[0]
                assert sub["mentor"] is not None, (
                    f"BUG-MMS-1: Multi Mentor Students lists {e['batch']!r} with mentor {e['mentor']!r} for student "
                    f"{r['id']}, but Details (the student page's Monthly tab) shows no Mentor, so it can't be checked"
                )
                return
            multi_mentor.page.go_back()
            multi_mentor.wait_until_loaded()
        pytest.skip("No Monthly enrolment among the checked students")


# ---------------------------------------------------------------------------
# Ignore and Restore (kept in this browser only)
# ---------------------------------------------------------------------------
class TestIgnore:
    def test_ignore_moves_the_student_to_ignored(self, multi_mentor):
        total = multi_mentor.total()
        row = multi_mentor.rows()[0]
        multi_mentor.ignore(row["id"])
        assert row["id"] not in multi_mentor.ids()
        assert multi_mentor.total() == total - 1
        assert multi_mentor.ignored_count() == 1
        assert multi_mentor.stored_ignored() == [int(row["id"])]
        assert not multi_mentor.sent_writes

    def test_ignored_tab_lists_them_with_restore(self, multi_mentor):
        row = multi_mentor.rows()[0]
        multi_mentor.ignore(row["id"])
        multi_mentor.show_tab("ignored")
        assert multi_mentor.query_params().get("view") == "ignored"
        rows = multi_mentor.rows()
        assert [r["id"] for r in rows] == [row["id"]]
        assert [b["text"] for b in rows[0]["buttons"]] == ["Restore"]
        assert rows[0]["buttons"][0]["label"] == f"Stop ignoring {row['name']}"
        assert multi_mentor.showing() == (1, 1, 1)

    def test_restore_brings_them_back(self, multi_mentor):
        total = multi_mentor.total()
        row = multi_mentor.rows()[0]
        multi_mentor.ignore(row["id"])
        multi_mentor.show_tab("ignored")
        multi_mentor.restore(row["id"])
        assert multi_mentor.ignored_count() == 0 and multi_mentor.is_empty()
        multi_mentor.show_tab("students")
        assert row["id"] in multi_mentor.ids() and multi_mentor.total() == total
        assert multi_mentor.stored_ignored() == []

    def test_ignore_several(self, multi_mentor):
        ids = multi_mentor.ids()[:3]
        for sid in ids:
            multi_mentor.ignore(sid)
        assert multi_mentor.ignored_count() == 3
        assert sorted(multi_mentor.stored_ignored()) == sorted(int(i) for i in ids)
        multi_mentor.show_tab("ignored")
        assert sorted(multi_mentor.ids()) == sorted(ids)

    def test_ignored_survives_reload_and_the_tab_is_in_the_url(self, multi_mentor):
        row = multi_mentor.rows()[0]
        multi_mentor.ignore(row["id"])
        multi_mentor.show_tab("ignored")
        multi_mentor.page.reload()
        multi_mentor.wait_until_loaded()
        assert multi_mentor.active_tab() == "Ignored 1" and multi_mentor.ids() == [row["id"]]

    def test_ignored_student_is_not_found_in_students_tab(self, multi_mentor):
        row = multi_mentor.rows()[0]
        multi_mentor.ignore(row["id"])
        multi_mentor.search(row["id"])
        assert multi_mentor.is_empty()
        multi_mentor.show_tab("ignored")
        assert multi_mentor.ids() == [row["id"]]

    def test_empty_ignored_tab(self, multi_mentor):
        multi_mentor.show_tab("ignored")
        assert multi_mentor.ignored_count() == 0 and multi_mentor.is_empty()
        assert multi_mentor.empty_message()

    def test_ignored_list_is_only_in_this_browser(self, multi_mentor, browser, settings):
        row = multi_mentor.rows()[0]
        multi_mentor.ignore(row["id"])
        other = browser.new_context(storage_state=settings.auth_state, viewport={"width": 1440, "height": 1000})
        try:
            page = MMS(other.new_page(), settings.base_url, settings.timeout).open()
            assert page.ignored_count() == 0 and row["id"] in page.ids()
        finally:
            other.close()


# ---------------------------------------------------------------------------
# Search
# ---------------------------------------------------------------------------
class TestSearch:
    @pytest.mark.parametrize("form", ["as listed", "lower", "upper", "part", "spaces around"])
    def test_by_name(self, multi_mentor, form):
        row = next(r for r in multi_mentor.rows() if len(r["name"]) >= 4 and r["name"] != "No name")
        name = row["name"]
        term = {"as listed": name, "lower": name.lower(), "upper": name.upper(), "part": name[:4],
                "spaces around": f"  {name}  "}[form]
        multi_mentor.search(term)
        assert row["id"] in multi_mentor.ids(), (form, term)
        assert all(term.strip().lower() in r["name"].lower() or term.strip() in r["phone"] or term.strip() in r["id"]
                   for r in multi_mentor.rows())

    @pytest.mark.parametrize("form", ["10 digits", "91 + 10 digits", "last 5 digits"])
    def test_by_phone_digits(self, multi_mentor, form):
        row = _indian(multi_mentor.rows())
        ten = _digits(row["phone"])[-10:]
        term = {"10 digits": ten, "91 + 10 digits": "91" + ten, "last 5 digits": ten[-5:]}[form]
        multi_mentor.search(term)
        assert row["id"] in multi_mentor.ids()
        assert all(term[-5:] in _digits(r["phone"]) or term in r["id"] for r in multi_mentor.rows())

    def test_by_id(self, multi_mentor):
        row = multi_mentor.rows()[0]
        multi_mentor.search(row["id"])
        assert multi_mentor.ids() == [row["id"]]

    @pytest.mark.parametrize("term", data.SPECIAL_SEARCHES)
    def test_special_characters_just_find_nothing(self, multi_mentor, term):
        multi_mentor.search(term)
        assert multi_mentor.is_empty(), multi_mentor.ids()[:5]
        assert multi_mentor.empty_message() == f"No students match “{term}”."

    def test_no_match(self, multi_mentor):
        multi_mentor.search(data.NO_MATCH)
        assert multi_mentor.is_empty()
        assert multi_mentor.empty_message() == f"No students match “{data.NO_MATCH}”."
        assert multi_mentor.live_text() == "No students"

    def test_in_the_url_survives_reload_and_clears(self, multi_mentor):
        total = multi_mentor.total()
        row = multi_mentor.rows()[0]
        multi_mentor.search(row["id"])
        assert multi_mentor.query_params().get("q") == row["id"]
        multi_mentor.page.reload()
        multi_mentor.wait_until_loaded()
        assert multi_mentor.ids() == [row["id"]]
        multi_mentor.search("")
        assert "q" not in multi_mentor.query_params() and multi_mentor.total() == total

    def test_search_also_filters_the_ignored_tab(self, multi_mentor):
        a, b = multi_mentor.rows()[:2]
        multi_mentor.ignore(a["id"])
        multi_mentor.ignore(b["id"])
        multi_mentor.show_tab("ignored")
        multi_mentor.search(a["id"])
        assert multi_mentor.ids() == [a["id"]]
