"""Tests for Mentors > Course Mentor Pool (/mentors/course-pool).

Compared with the old /staff-dashboard/course_mentor_pool/ on 30 Nov 2026:
both list the same 297 courses with the same mentors in each pool. The old
page's third column is "Registration" ("Registration Closed" for all); v3
shows STATUS (80 Live, 217 Hidden) instead.

Safe: the ``course_pool`` fixture makes the browser abort every
data-changing request, so Add and Remove are pressed only to check what the
page sends and how it handles a failed save. No pool is changed.

Run:
    pytest test_case/test_course_mentor_pool.py -v
"""

from __future__ import annotations

import re

import pytest

from page.course_mentor_pool_page import CourseMentorPoolPage as Pool
from test_data import course_mentor_pool_data as data


def _course_with_mentors(pool: Pool, active_only: bool = True) -> dict:
    for row in pool.rows():
        if row["mentors"] and (not active_only or "(inactive)" not in row["mentors_text"]):
            return row
    pytest.skip("No course with mentors on the first page")


def _plain(mentor: str) -> str:
    """'Ahansha AS (EP35473633)' -> 'Ahansha AS': the part the mentor search finds."""
    return re.sub(r"\s*\(EP\d+\)\s*$", "", mentor)


def _course_without_mentors(pool: Pool) -> dict:
    row = next((r for r in pool.rows() if not r["mentors"]), None)
    return row or pytest.skip("Every course on the first page has mentors")


# ---------------------------------------------------------------------------
# The list
# ---------------------------------------------------------------------------
class TestPage:
    def test_heading_description_and_title(self, course_pool):
        assert course_pool.heading() == "Course Mentor Pool"
        assert course_pool.description() == Pool.DESCRIPTION_TEXT
        assert course_pool.page.title().startswith("Course Mentor Pool")

    def test_in_the_side_menu(self, course_pool):
        page = course_pool.page
        link = page.locator("a[href='/mentors/course-pool']:visible").first
        if not link.count():  # narrow window: the menu is behind a button
            page.locator("[aria-label='Open menu']:visible, button:has-text('Open menu'):visible").first.click()
            link.wait_for(state="visible")
        assert link.inner_text().strip() == "Course Mentor Pool"

    def test_columns(self, course_pool):
        assert course_pool.column_headers() == Pool.EXPECTED_COLUMNS
        assert course_pool.sortable_columns() == []

    def test_first_page(self, course_pool):
        rows = course_pool.rows()
        assert course_pool.total() >= data.TOTAL_MIN
        assert len(rows) == min(Pool.PAGE_SIZE, course_pool.total())
        assert course_pool.showing()[:2] == (1, len(rows))
        ids = [int(r["id"]) for r in rows]
        assert ids == sorted(ids) and len(set(ids)) == len(ids)

    def test_rows_are_complete(self, course_pool):
        for r in course_pool.rows():
            assert r["course"], r
            assert r["status"] in Pool.STATUSES, r["status"]
            assert " ".join(r["add_label"].split()) == " ".join(f"Add mentors to {r['course']}".split()), r
            if r["mentors"]:
                assert len(set(r["mentors"])) == len(r["mentors"]), f"Mentor listed twice: {r}"
            else:
                assert r["mentors_text"] == Pool.NO_MENTORS, r

    def test_inactive_mentors_are_marked(self, course_pool):
        rows = course_pool.all_rows()
        marked = [r for r in rows if "(inactive)" in r["mentors_text"]]
        assert all(r["mentors"] for r in marked)
        # Every "(inactive)" mark belongs to a chip, never floats on its own.
        for r in marked:
            assert r["mentors_text"].count("(inactive)") <= len(r["mentors"]), r

    def test_page_sizes(self, course_pool):
        assert course_pool.page_size_options() == Pool.PAGE_SIZES
        course_pool.set_page_size(25)
        assert course_pool.query_params().get("pageSize") == "25"
        assert len(course_pool.rows()) == 25

    def test_paging(self, course_pool):
        first = [r["id"] for r in course_pool.rows()]
        assert not course_pool.button_enabled(Pool.PREVIOUS_PAGE)
        course_pool.go(Pool.NEXT_PAGE)
        assert course_pool.query_params().get("page") == "2"
        second = [r["id"] for r in course_pool.rows()]
        assert not set(first) & set(second) and int(second[0]) > int(first[-1])
        course_pool.go(Pool.LAST_PAGE)
        start, end, total = course_pool.showing()
        assert end == total and len(course_pool.rows()) == end - start + 1
        assert not course_pool.button_enabled(Pool.NEXT_PAGE)

    def test_opening_page_2_directly(self, course_pool):
        course_pool.open(page=2)
        assert course_pool.showing()[:2] == (Pool.PAGE_SIZE + 1, min(2 * Pool.PAGE_SIZE, course_pool.total()))


# ---------------------------------------------------------------------------
# Course search
# ---------------------------------------------------------------------------
class TestCourseSearch:
    @pytest.mark.parametrize("form", ["lower", "upper", "spaces around"])
    def test_any_case_and_outer_spaces(self, course_pool, form):
        term = {"lower": data.COURSE_WORD.lower(), "upper": data.COURSE_WORD.upper(),
                "spaces around": f"  {data.COURSE_WORD}  "}[form]
        course_pool.search_course(term)
        rows = course_pool.rows()
        assert rows and all(data.COURSE_WORD.lower() in r["course"].lower() for r in rows)

    def test_full_title(self, course_pool):
        row = course_pool.rows()[0]
        course_pool.search_course(row["course"])
        assert row["id"] in [r["id"] for r in course_pool.rows()]

    def test_title_with_brackets(self, course_pool):
        course_pool.search_course("(2025-26)")
        assert course_pool.rows() and all("(2025-26)" in r["course"] for r in course_pool.rows())

    @pytest.mark.parametrize("term", data.SPECIAL_SEARCHES)
    def test_special_characters_just_find_nothing(self, course_pool, term):
        course_pool.search_course(term)
        rows = course_pool.rows()
        assert all(term in r["course"] for r in rows), (term, rows[:3])
        if not rows:
            assert course_pool.empty_message() == Pool.NO_MATCH

    def test_no_match(self, course_pool):
        course_pool.search_course(data.NO_MATCH)
        assert course_pool.is_empty() and course_pool.empty_message() == Pool.NO_MATCH
        assert course_pool.live_text() == "No courses"

    def test_in_the_url_survives_reload_and_clears(self, course_pool):
        total = course_pool.total()
        course_pool.search_course(data.COURSE_WORD)
        count = course_pool.total()
        assert course_pool.query_params().get("course") == data.COURSE_WORD
        course_pool.page.reload()
        course_pool.wait_until_loaded()
        assert course_pool.total() == count
        course_pool.search_course("")
        assert "course" not in course_pool.query_params() and course_pool.total() == total

# ---------------------------------------------------------------------------
# Mentor search
# ---------------------------------------------------------------------------
class TestMentorSearch:
    def test_by_name_shows_only_their_courses(self, course_pool):
        mentor = _course_with_mentors(course_pool)["mentors"][0]
        course_pool.search_mentor(_plain(mentor))
        rows = course_pool.rows()
        assert rows and all(any(_plain(mentor).lower() in m.lower() for m in r["mentors"]) for r in rows)
        assert any(mentor in r["mentors"] for r in rows)
        assert course_pool.query_params().get("mentor") == _plain(mentor)

    def test_any_case_and_part_of_the_name(self, course_pool):
        mentor = _course_with_mentors(course_pool)["mentors"][0]
        first_word = mentor.split()[0]
        course_pool.search_mentor(_plain(mentor))
        expected = {r["id"] for r in course_pool.rows()}
        course_pool.search_mentor(first_word.upper())
        assert expected <= {r["id"] for r in course_pool.rows()}

    def test_finds_courses_whose_mentor_is_inactive(self, course_pool):
        row = next((r for r in course_pool.all_rows() if "(inactive)" in r["mentors_text"]), None)
        if not row:
            pytest.skip("No pool has an inactive mentor")
        course_pool.open()
        course_pool.search_mentor(_plain(row["mentors"][0]))
        assert row["id"] in [r["id"] for r in course_pool.rows()]

    def test_with_course_search(self, course_pool):
        row = _course_with_mentors(course_pool)
        word = row["course"].split()[0]
        name = _plain(row["mentors"][0])
        course_pool.search_mentor(name)
        course_pool.search_course(word)
        rows = course_pool.rows()
        assert row["id"] in [r["id"] for r in rows]
        assert all(word.lower() in r["course"].lower() and any(name.lower() in m.lower() for m in r["mentors"])
                   for r in rows)
        assert {"mentor", "course"} <= set(course_pool.query_params())

    def test_no_match(self, course_pool):
        course_pool.search_mentor("zzqq-no-such-mentor")
        assert course_pool.is_empty() and course_pool.empty_message() == Pool.NO_MATCH

# ---------------------------------------------------------------------------
# Add Mentors (saving is blocked)
# ---------------------------------------------------------------------------
class TestAddMentors:
    def test_dialog_names_the_course(self, course_pool):
        row = course_pool.rows()[0]
        course_pool.open_add(row["id"])
        text = course_pool.dialog_text()
        assert "Add Mentors" in text
        assert f"Auto Assign's Sync adds the pool's mentors to {' '.join(row['course'].split())}'s batches." in text
        assert course_pool.picker_label() == Pool.PICKER_PLACEHOLDER

    def test_add_with_nothing_chosen(self, course_pool):
        course_pool.open_add(course_pool.rows()[0]["id"])
        course_pool.press_submit()
        course_pool.wait_until(course_pool.errors, "No error shown")
        assert course_pool.errors() == [Pool.EMPTY_ADD_ERROR]
        assert course_pool.loc(Pool.PICKER).first.get_attribute("aria-invalid") == "true"
        assert course_pool.dialog_open() and not course_pool.sent_writes

    def test_mentors_already_in_the_pool_are_not_offered(self, course_pool):
        row = _course_with_mentors(course_pool)
        course_pool.open_add(row["id"])
        offered = course_pool.picker_options()
        assert offered
        assert not set(row["mentors"]) & set(offered), set(row["mentors"]) & set(offered)

    def test_inactive_mentors_are_not_offered(self, course_pool):
        course_pool.open_add(_course_without_mentors(course_pool)["id"])
        assert not [o for o in course_pool.picker_options() if "inactive" in o.lower()]

    def test_picker_search(self, course_pool):
        course_pool.open_add(course_pool.rows()[0]["id"])
        everyone = course_pool.picker_options()
        name = everyone[0]
        for term in (name, name.upper(), f"  {name}  "):
            found = course_pool.picker_options(term)
            assert name in found and all(name.lower() in o.lower() for o in found), (term, found)
        assert course_pool.picker_options("zzqq-no-such-mentor") == []
        assert Pool.PICKER_NO_MATCH in course_pool.picker_message()

    def test_choosing_two_lists_them(self, course_pool):
        course_pool.open_add(course_pool.rows()[0]["id"])
        options = course_pool.picker_options()
        course_pool.pick(0)
        course_pool.pick(1)
        course_pool.close_picker()
        assert course_pool.picker_label() == "2 mentors selected"
        assert course_pool.chosen() == options[:2]

    @pytest.mark.parametrize("how", ["cancel", "close_with_escape"])
    def test_closing_sends_nothing_and_starts_fresh(self, course_pool, how):
        row = course_pool.rows()[0]
        course_pool.open_add(row["id"])
        course_pool.picker_options()
        course_pool.pick(0)
        course_pool.close_picker()
        getattr(course_pool, how)()
        assert not course_pool.sent_writes
        assert course_pool.row(row["id"])["mentors"] == row["mentors"]
        course_pool.open_add(row["id"])
        assert course_pool.picker_label() == Pool.PICKER_PLACEHOLDER

    def test_failed_save_keeps_the_choice_and_says_so(self, course_pool):
        row = course_pool.rows()[0]
        course_pool.open_add(row["id"])
        course_pool.picker_options()
        course_pool.pick(0)
        course_pool.close_picker()
        course_pool.press_submit()
        course_pool.wait_until(course_pool.toasts, "No message after a failed save")
        assert Pool.SERVER_ERROR in course_pool.toasts()
        assert course_pool.dialog_open()
        assert course_pool.picker_label().startswith("1 mentor"), course_pool.picker_label()
        assert len(course_pool.sent_writes) == 1
        assert re.fullmatch(rf"POST /staff/api/v3/course-mentor-pools/{row['id']}/mentors "
                            r'\{"mentors":\[\d+\]\}', course_pool.sent_writes[0]), course_pool.sent_writes

# ---------------------------------------------------------------------------
# Remove Mentor (saving is blocked)
# ---------------------------------------------------------------------------
class TestRemoveMentor:
    def test_asks_first_and_explains(self, course_pool):
        row = _course_with_mentors(course_pool)
        mentor = row["mentors"][0]
        course_pool.open_remove(mentor, row["id"])
        text = course_pool.dialog_text()
        assert f"Remove {mentor} from the {' '.join(row['course'].split())} pool?" in text
        assert "Batches already synced keep them; remove them in Auto Assign too if needed." in text
        assert not course_pool.sent_writes

    @pytest.mark.parametrize("how", ["cancel", "close_with_escape"])
    def test_closing_keeps_the_mentor(self, course_pool, how):
        row = _course_with_mentors(course_pool)
        course_pool.open_remove(row["mentors"][0], row["id"])
        getattr(course_pool, how)()
        assert not course_pool.sent_writes
        assert course_pool.row(row["id"])["mentors"] == row["mentors"]

    def test_failed_remove_keeps_the_mentor_and_says_so(self, course_pool):
        row = _course_with_mentors(course_pool)
        course_pool.open_remove(row["mentors"][0], row["id"])
        course_pool.press_submit()
        course_pool.wait_until(course_pool.toasts, "No message after a failed remove")
        assert Pool.SERVER_ERROR in course_pool.toasts()
        assert course_pool.dialog_open()
        assert course_pool.row(row["id"])["mentors"] == row["mentors"]
        assert len(course_pool.sent_writes) == 1
        assert re.fullmatch(rf"DELETE /staff/api/v3/course-mentor-pools/{row['id']}/mentors/\d+",
                            course_pool.sent_writes[0]), course_pool.sent_writes
