"""Tests for the Students list: /students.

All tests are read-only. Add student has its own tests in test_add_student.py.

Tests that check a known bug are normal tests: they FAIL until the bug is
fixed, and the failure message says what went wrong. They are listed in
README.md under "Students tests".

Run:
    STAFF_USERNAME=... STAFF_PASSWORD=... pytest test_case/test_students.py -v
"""

from __future__ import annotations

import re
import time

import pytest

from page.students_page import StudentsPage
from test_data import students_data as data

EPS_FORMAT = re.compile(r"^EPS\d+$")
PHONE_FORMAT = re.compile(r"^\+91 \d{5} \d{5}$")

needs_phone = pytest.mark.skipif(
    not data.SEARCH_PHONE, reason="Set STUDENTS_SEARCH_PHONE to the 10-digit phone of STUDENTS_SEARCH_EPS"
)


# ---------------------------------------------------------------------------
# The list itself
# ---------------------------------------------------------------------------
class TestListLoads:
    def test_columns(self, students_list):
        assert students_list.column_headers() == StudentsPage.EXPECTED_COLUMNS

    def test_first_page_shows_default_rows_per_page(self, students_list):
        assert len(students_list.rows()) == data.DEFAULT_ROWS_PER_PAGE
        assert students_list.showing()[:2] == (1, data.DEFAULT_ROWS_PER_PAGE)
        assert students_list.page_info()[0] == 1

    def test_total_matches_page_count(self, students_list):
        total = students_list.total()
        pages = students_list.page_info()[1]
        assert total > 0
        assert pages == -(-total // data.DEFAULT_ROWS_PER_PAGE), f"{total} students but {pages} pages"

    def test_newest_first_by_default(self, students_list):
        joined = [r.joined_at for r in students_list.rows()]
        assert joined == sorted(joined, reverse=True), "Students are not newest first"
        assert students_list.sort_state() == {"JOINED": "descending"}

    def test_unique_ids_look_right(self, students_list):
        bad = [r.eps_id for r in students_list.rows() if not EPS_FORMAT.match(r.eps_id)]
        assert not bad, f"Unique IDs not like EPS123: {bad}"

    def test_unique_ids_are_not_repeated(self, students_list):
        ids = [r.eps_id for r in students_list.rows()]
        assert len(ids) == len(set(ids)), "The same student appears twice on one page"

    def test_phone_numbers_are_formatted(self, students_list):
        bad = [(r.eps_id, r.phone) for r in students_list.rows() if r.phone != "—" and not PHONE_FORMAT.match(r.phone)]
        assert not bad, f"Phone numbers not like '+91 98765 43210': {bad}"

    def test_empty_values_show_a_dash(self, students_list):
        bad = [
            (r.eps_id, field)
            for r in students_list.rows()
            for field in ("city", "pincode", "primary_course")
            if getattr(r, field).strip() == ""
        ]
        assert not bad, f"Blank cells instead of '—': {bad[:5]}"

    def test_referred_is_yes_or_no(self, students_list):
        bad = {r.referred for r in students_list.rows()} - {"Yes", "No"}
        assert not bad, f"Unexpected Referred values: {bad}"

    def test_lead_score_is_a_number(self, students_list):
        bad = [(r.eps_id, r.lead_score) for r in students_list.rows() if not re.fullmatch(r"-?\d+", r.lead_score)]
        assert not bad, f"Lead scores that aren't numbers: {bad}"

    def test_details_link_points_to_that_student(self, students_list):
        bad = [(r.eps_id, r.href) for r in students_list.rows() if r.eps_id != f"EPS{r.student_id}"]
        assert not bad, f"Details links to the wrong student: {bad}"

    def test_details_links_have_distinct_labels(self, students_list):
        students_list.search(data.SEARCH_NAME)
        labels = [r.details_label for r in students_list.rows()]
        repeated = sorted({label for label in labels if labels.count(label) > 1})
        assert not repeated, (
            f"Screen readers can't tell these Details buttons apart: {repeated[:3]}. "
            "Include the EPS ID in the label.")


# ---------------------------------------------------------------------------
# Search
# ---------------------------------------------------------------------------
class TestSearch:
    @pytest.mark.parametrize("term", [data.SEARCH_EPS_ID, data.SEARCH_EPS_ID.lower(), "EPS " + data.SEARCH_EPS_ID[3:]])
    def test_search_by_eps_id(self, students_list, term):
        rows = students_list.search(term).rows()
        assert [r.eps_id for r in rows] == [data.SEARCH_EPS_ID], f"Search {term!r} returned {[r.eps_id for r in rows]}"

    def test_search_by_name(self, students_list):
        rows = students_list.search(data.SEARCH_NAME).rows()
        assert rows, f"No students found for {data.SEARCH_NAME!r}"
        bad = [r.name for r in rows if data.SEARCH_NAME.lower() not in r.name.lower()]
        assert not bad, f"Names that don't contain {data.SEARCH_NAME!r}: {bad[:5]}"

    def test_search_by_city(self, students_list):
        rows = students_list.search(data.SEARCH_CITY).rows()
        assert rows
        assert all(r.city.lower() == data.SEARCH_CITY.lower() for r in rows[:10]), [r.city for r in rows[:10]]

    def test_search_by_pincode(self, students_list):
        rows = students_list.search(data.SEARCH_PINCODE).rows()
        assert any(r.pincode == data.SEARCH_PINCODE for r in rows), "No row has that pincode"

    def test_search_ignores_extra_spaces(self, students_list):
        total = students_list.search(data.SEARCH_NAME).total()
        assert students_list.search(f"  {data.SEARCH_NAME}  ").total() == total

    def test_search_keeps_term_in_url_and_after_reload(self, students_list):
        students_list.search(data.SEARCH_EPS_ID)
        assert students_list.query_params().get("q") == data.SEARCH_EPS_ID
        students_list.page.reload()
        students_list.wait_until_loaded()
        assert students_list.search_value() == data.SEARCH_EPS_ID
        assert [r.eps_id for r in students_list.rows()] == [data.SEARCH_EPS_ID]

    def test_search_url_opens_filtered(self, students_list):
        students_list.open(q=data.SEARCH_EPS_ID).wait_until_loaded()
        assert students_list.search_value() == data.SEARCH_EPS_ID
        assert [r.eps_id for r in students_list.rows()] == [data.SEARCH_EPS_ID]

    def test_enter_keeps_the_search(self, students_list):
        students_list.search(data.SEARCH_NAME)
        total = students_list.total()
        students_list.press_enter_in_search()
        assert students_list.query_params().get("q") == data.SEARCH_NAME
        assert students_list.total() == total

    def test_no_match_shows_empty_state(self, students_list):
        students_list.search(data.NO_MATCH_TERM)
        assert students_list.is_empty()
        assert data.NO_MATCH_TERM in students_list.empty_message()

    def test_clearing_search_shows_everyone_again(self, students_list):
        everyone = students_list.total()
        students_list.search(data.SEARCH_EPS_ID)
        students_list.search("")
        assert "q" not in students_list.query_params()
        assert students_list.total() == everyone

    @pytest.mark.parametrize("term", ["%", "_", "'", "<b>x</b>", "😀"])
    def test_special_characters_do_not_break_search(self, students_list, term):
        students_list.search(term)
        assert students_list.is_empty() or students_list.rows(), f"Search {term!r} left the page broken"

    # -- phone ---------------------------------------------------------------
    @needs_phone
    @pytest.mark.parametrize("fmt", ["{p}", "91{p}"])
    def test_search_by_phone(self, students_list, fmt):
        term = fmt.format(p=data.SEARCH_PHONE)
        rows = students_list.search(term).rows()
        assert data.SEARCH_EPS_ID in [r.eps_id for r in rows], f"Search {term!r} did not find {data.SEARCH_EPS_ID}"

    @needs_phone
    @pytest.mark.parametrize("fmt", ["+91 {a} {b}", "{a} {b}", "+91{p}"])
    def test_search_by_phone_as_displayed(self, students_list, fmt):
        """Copying a phone number from the list must find that student."""
        p = data.SEARCH_PHONE
        term = fmt.format(p=p, a=p[:5], b=p[5:])
        rows = students_list.search(term).rows()
        assert data.SEARCH_EPS_ID in [r.eps_id for r in rows], (
            f"Searching the phone as {term!r} found nothing, but {p!r} works. "
            "Spaces and +91 should be ignored.")

    # -- loading -------------------------------------------------------------
    def test_no_false_empty_state_while_loading(self, students_list):
        """While results load, the page must not say that nothing matched."""
        students_list.type_without_waiting("a")
        seen_empty_while_busy = False
        end = time.time() + 15
        while time.time() < end:
            if students_list.is_busy() and "No students" in students_list.live_text():
                seen_empty_while_busy = True
            if not students_list.is_busy() and students_list.query_params().get("q") == "a":
                break
            time.sleep(0.1)
        students_list.wait_until_loaded()
        assert students_list.total() > 0, "Searching 'a' should match students"
        assert not seen_empty_while_busy, (
            "While loading, the page said 'No students matching \"a\"', then showed "
            f"{students_list.total():,} results.")


# ---------------------------------------------------------------------------
# Sorting
# ---------------------------------------------------------------------------
class TestSorting:
    def test_sortable_columns(self, students_list):
        assert students_list.sortable_columns() == ["JOINED", "NAME", "LEAD SCORE"]

    def test_old_dashboard_sort_columns_are_kept(self, students_list):
        missing = [c for c in data.OLD_DASHBOARD_SORTABLE if c not in students_list.sortable_columns()]
        assert not missing, f"These columns could be sorted on the old dashboard but not in v3: {missing}"

    def test_joined_oldest_first(self, students_list):
        students_list.sort_by("JOINED")
        joined = [r.joined_at for r in students_list.rows()]
        assert joined == sorted(joined), "JOINED ascending is not oldest first"
        assert students_list.query_params().get("dir") == "asc"

    def test_name_a_to_z(self, students_list):
        students_list.sort_by("NAME")
        assert students_list.query_params().get("sort") == "name"
        assert students_list.sort_state() == {"NAME": "ascending"}
        names = [r.name.lower() for r in students_list.rows() if r.name != "No name"]
        assert names == sorted(names), f"Names not A–Z: {names[:10]}"

    def test_name_a_to_z_does_not_start_with_no_name(self, students_list):
        students_list.sort_by("NAME")
        names = [r.name for r in students_list.rows()]
        assert names.count("No name") < len(names), (
            "Sorting names A–Z fills the first page with 'No name'. "
            "Students without a name should go last.")

    def test_name_z_to_a(self, students_list):
        students_list.sort_by("NAME").sort_by("NAME")
        names = [r.name.lower() for r in students_list.rows() if r.name != "No name"]
        assert names == sorted(names, reverse=True), f"Names not Z–A: {names[:10]}"

    @pytest.mark.parametrize("clicks, reverse", [(1, True), (2, False)])
    def test_lead_score_order(self, students_list, clicks, reverse):
        for _ in range(clicks):
            students_list.sort_by("LEAD SCORE")
        scores = [int(r.lead_score) for r in students_list.rows()]
        assert scores == sorted(scores, reverse=reverse), f"Lead scores out of order: {scores[:10]}"

    def test_sort_survives_reload(self, students_list):
        students_list.sort_by("LEAD SCORE")
        before = [r.eps_id for r in students_list.rows()]
        students_list.page.reload()
        students_list.wait_until_loaded()
        assert [r.eps_id for r in students_list.rows()] == before

    def test_sort_works_with_search(self, students_list):
        students_list.search(data.SEARCH_NAME).sort_by("LEAD SCORE")
        assert students_list.query_params().get("q") == data.SEARCH_NAME
        rows = students_list.rows()
        assert all(data.SEARCH_NAME.lower() in r.name.lower() for r in rows)
        scores = [int(r.lead_score) for r in rows]
        assert scores == sorted(scores, reverse=True)


# ---------------------------------------------------------------------------
# Pages and rows per page
# ---------------------------------------------------------------------------
class TestPagination:
    def test_first_page_buttons(self, students_list):
        sp = StudentsPage
        assert not students_list.is_enabled(sp.FIRST_PAGE)
        assert not students_list.is_enabled(sp.PREVIOUS_PAGE)
        assert students_list.is_enabled(sp.NEXT_PAGE)
        assert students_list.is_enabled(sp.LAST_PAGE)

    def test_next_and_previous(self, students_list):
        first_page = [r.eps_id for r in students_list.rows()]
        students_list.go_to(StudentsPage.NEXT_PAGE)
        assert students_list.query_params().get("page") == "2"
        assert students_list.showing()[:2] == (51, 100)
        second_page = [r.eps_id for r in students_list.rows()]
        assert not set(first_page) & set(second_page), "Page 2 repeats students from page 1"
        students_list.go_to(StudentsPage.PREVIOUS_PAGE)
        assert [r.eps_id for r in students_list.rows()] == first_page

    def test_last_page(self, students_list):
        total = students_list.total()
        students_list.go_to(StudentsPage.LAST_PAGE)
        first, last, shown_total = students_list.showing()
        assert last == shown_total == total
        assert len(students_list.rows()) == last - first + 1
        assert not students_list.is_enabled(StudentsPage.NEXT_PAGE)
        assert not students_list.is_enabled(StudentsPage.LAST_PAGE)

    def test_rows_per_page_options(self, students_list):
        assert students_list.rows_per_page_options() == data.ROWS_PER_PAGE_OPTIONS

    @pytest.mark.parametrize("size", [25, 100])
    def test_rows_per_page(self, students_list, size):
        students_list.set_rows_per_page(size)
        assert len(students_list.rows()) == size
        assert students_list.showing()[:2] == (1, size)

    def test_new_search_goes_back_to_page_one(self, students_list):
        students_list.go_to(StudentsPage.NEXT_PAGE)
        students_list.search(data.SEARCH_NAME)
        assert "page" not in students_list.query_params()
        assert students_list.page_info()[0] == 1

    def test_new_sort_goes_back_to_page_one(self, students_list):
        students_list.go_to(StudentsPage.NEXT_PAGE)
        students_list.sort_by("NAME")
        assert "page" not in students_list.query_params()

    @pytest.mark.parametrize("query", ["page=abc", "pageSize=7", "pageSize=1000", "sort=bogus", "dir=up"])
    def test_bad_url_values_fall_back_to_defaults(self, students_list, query):
        students_list.open_raw(query).wait_until_loaded()
        assert students_list.showing()[:2] == (1, data.DEFAULT_ROWS_PER_PAGE)

    def test_page_zero_in_url(self, students_list):
        students_list.open_raw("page=0").wait_until_loaded()
        assert students_list.showing()[0] >= 1, f"Page 0 shows {students_list.live_text()!r}"
        assert students_list.page_info()[0] >= 1, f"Page 0 shows {students_list.live_text()!r}"

    def test_page_past_the_end_in_url(self, students_list):
        total = students_list.total()
        students_list.open_raw("page=99999").wait_until_loaded()
        shown = students_list.showing()
        assert shown and shown[2] == total, (
            f"Page 99999 says {students_list.live_text()!r}; the real total is {total:,}")
        current, pages = students_list.page_info()
        assert current <= pages, f"Says page {current} of {pages}"


# ---------------------------------------------------------------------------
# Details and going back
# ---------------------------------------------------------------------------
class TestDetails:
    def test_details_opens_that_student(self, students_list):
        row = students_list.rows()[0]
        profile = students_list.open_details(0)
        assert profile.eps_id() == row.eps_id

    def test_browser_back_keeps_search_page_and_sort(self, students_list):
        students_list.search(data.SEARCH_NAME).sort_by("NAME").go_to(StudentsPage.NEXT_PAGE)
        state = students_list.query_params()
        first = students_list.rows()[0].eps_id
        students_list.open_details(0)
        students_list.page.go_back()
        students_list.wait_until_loaded()
        assert students_list.query_params() == state
        assert students_list.search_value() == data.SEARCH_NAME
        assert students_list.rows()[0].eps_id == first

    def test_students_link_on_profile_keeps_search_page_and_sort(self, students_list):
        students_list.search(data.SEARCH_NAME).sort_by("NAME").go_to(StudentsPage.NEXT_PAGE)
        state = students_list.query_params()
        page = students_list.open_details(0).back_to_students()
        assert page.query_params() == state, (
            f"The 'Students' link on the profile went to {page.page.url}, "
            f"losing the search, sort and page {state}. Browser Back keeps them.")


# ---------------------------------------------------------------------------
# Layout
# ---------------------------------------------------------------------------
class TestLayout:
    def test_all_columns_fit_on_a_laptop(self, students_list):
        students_list.page.set_viewport_size(dict(zip(("width", "height"), data.LAPTOP_SIZE)))
        students_list.wait_until_loaded()
        hidden = students_list.horizontal_overflow()["hidden"]
        assert not hidden, f"At {data.LAPTOP_SIZE[0]}px wide these columns are cut off: {hidden}"

    def test_phone_has_no_page_level_side_scroll(self, students_list):
        students_list.page.set_viewport_size(dict(zip(("width", "height"), data.PHONE_SIZE)))
        students_list.wait_until_loaded()
        assert not students_list.horizontal_overflow()["pageScrolls"]
