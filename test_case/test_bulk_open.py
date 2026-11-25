"""Tests for Enrolments > Bulk Open (/enrolments/bulk-open).

Compared with the old /staff-dashboard/batch_bulk_open/ on 25 Nov 2026: both
offer the same 1,689 batches and the same history (168 bulk opens since
Feb 2025 in v3, the last 20 in the old page).

Read-only: the tests pick batches and tick boxes but never submit a filled
form, because a bulk open enrols every student of the source batches.

Tests named ``test_bug_*`` check a known v3 bug and FAIL until it is fixed:

    BUG-BO-1  The batch chosen as To batch can also be chosen in From batches;
              no error appears and Submit stays enabled (a batch opened into
              itself).
    BUG-BO-2  Two different batches named "Offline Integrated Batch" look the
              same in both pickers (also on the old page); nothing tells them
              apart.
    BUG-BO-3  History marks bulk opens "Success" with COUNT 0 (13 of 168).
    BUG-BO-4  FROM BATCHES is a narrow column, so a bulk open from many
              batches makes a very tall row (749 px for 13 batches).

Run:
    pytest test_case/test_bulk_open.py -v
"""

from __future__ import annotations

import pytest

from page.bulk_open_page import BulkOpenPage, parse_created
from test_data import bulk_open_data as data


# ---------------------------------------------------------------------------
# Form
# ---------------------------------------------------------------------------
class TestForm:
    def test_heading_and_description(self, bulk_open):
        assert bulk_open.heading() == "Bulk Open"
        assert bulk_open.description() == "Enrol everyone in some batches into another batch."
        assert bulk_open.page.title().startswith("Bulk Open")

    def test_starts_empty(self, bulk_open):
        assert bulk_open.from_label() == BulkOpenPage.FROM_PLACEHOLDER
        assert bulk_open.to_label() == BulkOpenPage.TO_PLACEHOLDER
        assert not bulk_open.mentor_required() and not bulk_open.make_call()

    def test_empty_submit_explains_both_fields(self, bulk_open):
        assert bulk_open.submit_empty() == BulkOpenPage.EMPTY_ERRORS
        assert bulk_open.invalid_fields() == ["from-batches", "to-batch"]

    def test_make_call_needs_mentor(self, bulk_open):
        assert not bulk_open.make_call_enabled()
        bulk_open.toggle("mentor")
        assert bulk_open.make_call_enabled()
        bulk_open.toggle("call")
        assert bulk_open.make_call()

    def test_unticking_mentor_clears_make_call(self, bulk_open):
        bulk_open.toggle("mentor")
        bulk_open.toggle("call")
        bulk_open.toggle("mentor")
        assert not bulk_open.make_call() and not bulk_open.make_call_enabled()

    @pytest.mark.parametrize("which", ["from", "to"])
    def test_picker_search_finds_a_batch(self, bulk_open, which):
        bulk_open.open_picker(which)
        assert data.SAMPLE_BATCH in bulk_open.search_picker(data.SAMPLE_BATCH)

    def test_picker_search_ignores_case(self, bulk_open):
        bulk_open.open_picker("to")
        assert data.SAMPLE_BATCH in bulk_open.search_picker(data.SAMPLE_BATCH.lower())

    def test_picking_to_batch_shows_its_name(self, bulk_open):
        bulk_open.pick("to", data.SAMPLE_BATCH)
        assert bulk_open.to_label() == data.SAMPLE_BATCH

    def test_bug_to_batch_cannot_also_be_a_from_batch(self, bulk_open):
        bulk_open.pick("to", data.SAMPLE_BATCH)
        bulk_open.open_picker("from")
        bulk_open.search_picker(data.SAMPLE_BATCH)
        offered = data.SAMPLE_BATCH in bulk_open.picker_options() and bulk_open.option_enabled(data.SAMPLE_BATCH)
        bulk_open.close_picker()
        assert not offered, (
            f"BUG-BO-1: {data.SAMPLE_BATCH!r} is the To batch but can still be picked in From batches "
            "(no error, Submit stays enabled), so a batch can be bulk-opened into itself"
        )

    def test_bug_duplicate_batch_names_can_be_told_apart(self, bulk_open):
        bulk_open.open_picker("to")
        matches = [o for o in bulk_open.search_picker(data.DUPLICATE_NAME) if o.startswith(data.DUPLICATE_NAME)]
        bulk_open.close_picker()
        if len(matches) < 2:
            pytest.skip(f"Only one batch named {data.DUPLICATE_NAME!r} now")
        assert len(set(matches)) == len(matches), (
            f"BUG-BO-2: {len(matches)} different batches all show as {data.DUPLICATE_NAME!r}; staff can't tell which one they pick"
        )

    def test_chosen_from_batches_are_listed(self, bulk_open):
        bulk_open.pick("from", data.SAMPLE_BATCH)
        assert bulk_open.from_label() == "1 batch selected"
        assert data.SAMPLE_BATCH in bulk_open.text_of("main form")


# ---------------------------------------------------------------------------
# History
# ---------------------------------------------------------------------------
class TestHistory:
    def test_columns(self, bulk_open):
        assert bulk_open.column_headers() == BulkOpenPage.EXPECTED_COLUMNS

    def test_newest_first_and_full_page(self, bulk_open):
        rows = bulk_open.history()
        assert len(rows) == BulkOpenPage.PAGE_SIZE or not bulk_open.exists(BulkOpenPage.NEXT_PAGE)
        times = [parse_created(r["created"]) for r in rows]
        assert times == sorted(times, reverse=True)

    def test_values_are_readable(self, bulk_open):
        for r in bulk_open.history():
            assert r["from_batches"] and r["to_batch"] and r["created_by"], r
            assert r["mentor_required"] in ("Yes", "No") and r["make_call"] in ("Yes", "No"), r
            assert r["first_call"] in ("Yes", "No"), r
            assert r["count"].isdigit(), r

    def test_make_call_only_with_mentor(self, bulk_open):
        bad = [r["created"] for r in bulk_open.history() if r["make_call"] == "Yes" and r["mentor_required"] == "No"]
        assert not bad, f"Make call without a mentor: {bad}"

    def test_next_page_continues_older(self, bulk_open):
        if not bulk_open.loc(BulkOpenPage.NEXT_PAGE).first.is_enabled():
            pytest.skip("Only one page of history")
        last_on_page_1 = parse_created(bulk_open.history()[-1]["created"])
        bulk_open.next_page()
        assert parse_created(bulk_open.history()[0]["created"]) <= last_on_page_1

    def test_bug_success_means_someone_was_opened(self, bulk_open):
        rows = bulk_open.history()
        while not any(r["count"] == "0" for r in rows) and bulk_open.loc(BulkOpenPage.NEXT_PAGE).first.is_enabled():
            bulk_open.next_page()
            rows = bulk_open.history()
        empty = [(r["created"], r["to_batch"]) for r in rows if r["status"] == "Success" and r["count"] == "0"]
        assert not empty, (
            f"BUG-BO-3: bulk opens marked 'Success' with COUNT 0 (nobody enrolled), e.g. {empty[:2]}; "
            "they should say so (e.g. 'Nothing to open')"
        )

    def test_bug_many_from_batches_keep_the_row_readable(self, bulk_open):
        rows = bulk_open.history()
        while not any(len(r["from_batches"]) > 10 for r in rows) and bulk_open.loc(BulkOpenPage.NEXT_PAGE).first.is_enabled():
            bulk_open.next_page()
            rows = bulk_open.history()
        tall = [(len(r["from_batches"]), r["height"]) for r in rows if r["height"] > data.MAX_ROW_HEIGHT]
        assert not tall, (
            f"BUG-BO-4: history rows are very tall (batches, px): {tall[:3]}; FROM BATCHES needs more width or a 'show all'"
        )
