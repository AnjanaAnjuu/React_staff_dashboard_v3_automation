"""Tests for Mentors > Bulk Update (/mentors/bulk-update).

Compared with the old /staff-dashboard/mentor_bulk_update/ on 25 Nov 2026:
both list 97,241 enrolments, the same 430 mentors, and the same counts and
batches per mentor (e.g. 171 / 14 batches, 56 / 5, and Tech Team 7 / 18).

Read-only: rows are ticked and the Update Mentor dialog is opened and
cancelled, but Update is never pressed.

Tests named ``test_bug_*`` check a known v3 bug and FAIL until it is fixed:

    BUG-MBU-1  The "Selected students" panel lists "<name> · <phone>" only, so
               two enrolments of one student look identical; you can't see
               which batches you're about to change.
    BUG-MBU-2  Row checkboxes are labelled "Select <name>" only; a student
               with three enrolments has three identical labels.
    BUG-MBU-3  Two mentors named "anjana" look the same in the mentor filter
               and the New mentor picker (also on the old page).
    BUG-MBU-4  "Recently assigned only" gives 652 in v3 but 50,590 on the old
               dashboard for the same data.

Run:
    pytest test_case/test_mentor_bulk_update.py -v
"""

from __future__ import annotations

import re

import pytest

from page.mentor_bulk_update_page import MentorBulkUpdatePage
from test_data import mentor_bulk_update_data as data


@pytest.fixture
def mbu(mentor_bulk_update) -> MentorBulkUpdatePage:
    return mentor_bulk_update()


def _student_with_two_enrolments(page: MentorBulkUpdatePage) -> list[int]:
    """Row indexes of the first student who appears twice on the page."""
    seen = {}
    for i, r in enumerate(page.rows()):
        key = (r["name"], r["phone"])
        if key in seen:
            return [seen[key], i]
        seen[key] = i
    pytest.skip("No student with two enrolments on the first page")


# ---------------------------------------------------------------------------
# Page and list
# ---------------------------------------------------------------------------
class TestPage:
    def test_heading_and_description(self, mbu):
        assert mbu.heading() == "Mentor Bulk Update"
        assert mbu.description() == "Pick students' premium enrolments and give them all a new mentor."
        assert mbu.page.title().startswith("Mentor Bulk Update")

    def test_columns(self, mbu):
        assert mbu.column_headers() == MentorBulkUpdatePage.EXPECTED_COLUMNS

    def test_starts_unfiltered_with_nothing_selected(self, mbu):
        assert mbu.filter_label("mentor") == "All mentors"
        assert mbu.filter_label("batch") == "All batches"
        assert MentorBulkUpdatePage.EMPTY_SELECTION in mbu.selection_panel()
        assert not mbu.update_enabled()

    def test_lists_many_enrolments_a_page_at_a_time(self, mbu):
        assert mbu.total() >= data.TOTAL_MIN
        assert len(mbu.rows()) == MentorBulkUpdatePage.PAGE_SIZE

    def test_rows_have_name_phone_batch_status(self, mbu):
        for r in mbu.rows():
            assert r["name"] and r["batch"], r
            # Indian numbers are grouped (+91 98765 43210); others are shown as +<digits>.
            assert re.fullmatch(r"\+91 \d{5} \d{5}|\+\d{8,15}", r["phone"]), r["phone"]
            assert r["status"] in data.STATUSES, r["status"]


# ---------------------------------------------------------------------------
# Filters and search
# ---------------------------------------------------------------------------
class TestFilters:
    def test_mentor_filter_shows_only_that_mentor(self, mbu):
        if not data.MENTOR:
            pytest.skip("Set MBU_MENTOR (see test_data/private.py)")
        mbu.filter_mentor(data.MENTOR)
        assert mbu.filter_label("mentor") == data.MENTOR
        assert {r["mentor"] for r in mbu.rows()} == {data.MENTOR}

    def test_batch_choices_follow_the_mentor(self, mbu):
        if not data.MENTOR:
            pytest.skip("Set MBU_MENTOR (see test_data/private.py)")
        everything = len(mbu.filter_options("batch"))
        mbu.filter_mentor(data.MENTOR)
        theirs = mbu.filter_options("batch")
        assert 0 < len(theirs) < everything
        batches_shown = {r["batch"] for r in mbu.rows()}
        assert batches_shown <= set(theirs), batches_shown - set(theirs)

    def test_search_by_name(self, mbu):
        name = mbu.rows()[0]["name"]
        mbu.search(name)
        assert mbu.rows() and all(name.lower() in r["name"].lower() for r in mbu.rows())
        assert mbu.query_params().get("q") == name

    def test_search_by_phone_digits(self, mbu):
        row = mbu.rows()[0]
        digits = re.sub(r"\D", "", row["phone"])[-10:]
        mbu.search(digits)
        assert all(re.sub(r"\D", "", r["phone"]).endswith(digits) for r in mbu.rows())

    def test_no_match_message(self, mbu):
        mbu.search(data.NO_MATCH)
        assert mbu.empty_message() == "No enrolments match these filters."
        assert mbu.live_text().startswith("No enrolments")

    def test_recently_assigned_narrows_the_list(self, mbu):
        everything = mbu.total()
        mbu.toggle_recent()
        assert 0 < mbu.total() < everything

    def test_bug_recently_assigned_matches_old_dashboard(self, mbu):
        mbu.toggle_recent()
        assert mbu.total() == data.OLD_RECENT_COUNT, (
            f"BUG-MBU-4: 'Recently assigned only' lists {mbu.total()} in v3 but {data.OLD_RECENT_COUNT} on the old "
            "dashboard; the two disagree on what 'recently assigned' means"
        )

    def test_bug_duplicate_mentor_names_can_be_told_apart(self, mbu):
        options = mbu.filter_options("mentor", data.DUPLICATE_MENTOR)
        same = [o for o in options if o == data.DUPLICATE_MENTOR]
        if len(same) < 2:
            pytest.skip(f"Only one mentor named {data.DUPLICATE_MENTOR!r} now")
        assert len(same) < 2, f"BUG-MBU-3: {len(same)} different mentors all show as {data.DUPLICATE_MENTOR!r}"


# ---------------------------------------------------------------------------
# Selecting students and the Update Mentor dialog (never saved)
# ---------------------------------------------------------------------------
class TestSelection:
    def test_ticking_adds_to_the_panel_and_enables_update(self, mbu):
        row = mbu.rows()[0]
        mbu.tick(0)
        assert mbu.selected_count() == 1
        assert f"{row['name']} · {row['phone']}" in mbu.selected_entries()
        assert mbu.update_enabled()

    def test_clear_empties_the_selection(self, mbu):
        mbu.tick(0)
        mbu.tick(1)
        mbu.clear_selection()
        assert mbu.selected_count() == 0 and mbu.checked_count() == 0
        assert not mbu.update_enabled()

    def test_select_all_ticks_the_page(self, mbu):
        mbu.tick_all_on_page()
        assert mbu.selected_count() == len(mbu.rows())

    def test_selection_survives_a_new_search(self, mbu):
        mbu.tick(0)
        mbu.search(data.NO_MATCH)
        assert mbu.selected_count() == 1

    def test_dialog_counts_the_selection_and_cancel_changes_nothing(self, mbu):
        before = [r["mentor"] for r in mbu.rows()[:2]]
        mbu.tick(0)
        mbu.tick(1)
        mbu.open_update_dialog()
        assert "Choose the mentor for the 2 enrolments selected." in mbu.dialog_text()
        mbu.cancel_dialog()
        assert mbu.selected_count() == 2
        assert [r["mentor"] for r in mbu.rows()[:2]] == before

    def test_new_mentor_picker_searches(self, mbu):
        if not data.MENTOR:
            pytest.skip("Set MBU_MENTOR (see test_data/private.py)")
        mbu.tick(0)
        mbu.open_update_dialog()
        options = mbu.new_mentor_options(data.MENTOR.split(" (")[0])
        assert data.MENTOR in options
        mbu.cancel_dialog()

    def test_bug_panel_shows_which_enrolment(self, mbu):
        first, second = _student_with_two_enrolments(mbu)
        mbu.tick(first)
        mbu.tick(second)
        entries = mbu.selected_entries()
        assert len(set(entries)) == len(entries), (
            f"BUG-MBU-1: two different enrolments are listed identically in 'Selected students': {entries}; "
            "show the batch so staff can see what they will change"
        )

    def test_bug_row_checkboxes_have_distinct_labels(self, mbu):
        first, second = _student_with_two_enrolments(mbu)
        labels = [mbu.rows()[i]["checkbox_label"] for i in (first, second)]
        assert labels[0] != labels[1], (
            f"BUG-MBU-2: two rows' checkboxes are both labelled {labels[0]!r}; screen-reader users can't tell them apart"
        )
