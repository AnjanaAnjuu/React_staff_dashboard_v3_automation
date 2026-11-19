"""UI tests for Finance > Refund Requests (list and details pages).

All tests are read-only: they filter, page, search and open requests, but
never click Process Refund, Cancel Refund or Cancel To Process.

Tests marked ``xfail(strict=True)`` cover bugs found during manual testing
(Nov 2026). They are expected to fail today. When a bug is fixed the test
passes, strict mode turns that into a failure, and the marker should be removed.
"""

from __future__ import annotations

import re
from datetime import date
from urllib.parse import quote

import pytest

from page.refund_requests_page import RefundRequestsPage
from test_data import refund_data as data


def known_bug(reason: str):
    return pytest.mark.xfail(reason=reason, strict=True)


needs_phone = pytest.mark.skipif(
    not data.SEARCH_PHONE, reason="Set REFUND_SEARCH_PHONE to test phone search"
)

CREATED_FORMAT = re.compile(r"^\d{1,2} [A-Z][a-z]{2} \d{4}\n\d{1,2}:\d{2} [AP]M$")
RUPEES_FORMAT = re.compile(r"^₹\d{1,3}(,\d{2,3})*$")


# ---------------------------------------------------------------------------
# Page load and layout
# ---------------------------------------------------------------------------
class TestListLoads:
    def test_shows_heading_columns_and_first_page(self, refund_list):
        assert refund_list.column_headers() == RefundRequestsPage.EXPECTED_COLUMNS

        first, last, total = refund_list.showing_range()
        rows = refund_list.rows()
        assert total > 0
        assert first == 1
        assert last == min(total, data.DEFAULT_ROWS_PER_PAGE)
        assert len(rows) == last - first + 1

    def test_rows_are_newest_first(self, refund_list):
        rows = refund_list.rows()
        ids = [row.id for row in rows]
        assert ids == sorted(ids, reverse=True)
        dates = [row.created_date for row in rows]
        assert dates == sorted(dates, reverse=True)

    def test_every_row_has_required_values(self, refund_list):
        for row in refund_list.rows():
            assert row.id > 0
            assert row.student_name, f"Request {row.id} has no student name"
            assert row.eps_id.startswith("EPS"), f"Request {row.id} has EPS ID {row.eps_id!r}"
            assert row.course, f"Request {row.id} has no course"
            assert row.mode in data.MODES, f"Request {row.id} has mode {row.mode!r}"
            assert row.status in data.STATUSES, f"Request {row.id} has status {row.status!r}"
            assert row.paid.startswith("₹") and row.refund.startswith("₹")
            assert row.mentor.lower() not in {"null", "none", "undefined"}
            assert row.href.endswith(f"/finance/refund-requests/{row.id}")

    def test_id_column_is_unique_number(self, refund_list):
        ids = [row.id for row in refund_list.rows()]
        assert all(i > 0 for i in ids)
        assert len(ids) == len(set(ids)), "Duplicate request IDs on one page"

    def test_created_shows_date_and_time(self, refund_list):
        for row in refund_list.rows():
            assert CREATED_FORMAT.match(row.created), f"Request {row.id} created {row.created!r}"
            assert row.created_date <= date.today()

    def test_student_shows_name_and_eps_id(self, refund_list):
        for row in refund_list.rows():
            assert row.student_name, f"Request {row.id} has no student name"
            assert re.fullmatch(r"EPS\d+", row.eps_id), f"Request {row.id} has EPS ID {row.eps_id!r}"

    def test_course_and_mentor_are_shown(self, refund_list):
        for row in refund_list.rows():
            assert row.course, f"Request {row.id} has no course"
            assert row.mentor, f"Request {row.id} has an empty mentor cell (expected a name or '—')"
            assert row.mentor.lower() not in {"null", "none", "undefined"}

    def test_paid_and_refund_are_rupee_amounts(self, refund_list):
        for row in refund_list.rows():
            assert RUPEES_FORMAT.match(row.paid), f"Request {row.id} paid {row.paid!r}"
            assert RUPEES_FORMAT.match(row.refund), f"Request {row.id} refund {row.refund!r}"

    def test_mode_and_status_are_known_values(self, refund_list):
        for row in refund_list.rows():
            assert row.mode in data.MODES, f"Request {row.id} has mode {row.mode!r}"
            assert row.status in data.STATUSES, f"Request {row.id} has status {row.status!r}"

    def test_every_row_has_a_details_button(self, refund_list):
        rows = refund_list.rows()
        assert rows
        for row in rows:
            assert row.details_text == "Details", f"Request {row.id} button says {row.details_text!r}"
            assert row.details_label == f"Refund request {row.id}"
            assert row.details_rendered, f"Request {row.id} Details button is not rendered"
            assert row.href.endswith(f"/finance/refund-requests/{row.id}")

    def test_filters_start_at_defaults(self, refund_list):
        assert refund_list.filter_value("Course") == "All courses"
        assert refund_list.filter_value("Mode") == "All Mode"
        assert refund_list.filter_value("Status") == "All Status"
        assert refund_list.date_label() == "All dates"
        assert refund_list.search_value() == ""


# ---------------------------------------------------------------------------
# Filters
# ---------------------------------------------------------------------------
class TestFilters:
    def test_status_filter_lists_every_status(self, refund_list):
        assert refund_list.filter_options("Status") == ["All Status", *data.STATUSES]

    def test_mode_filter_lists_both_modes(self, refund_list):
        assert refund_list.filter_options("Mode") == ["All Mode", *data.MODES]

    @pytest.mark.parametrize("status", ["Pending", "Processed", "Cancelled", "To Process"])
    def test_status_filter_shows_only_that_status(self, refund_list, status):
        refund_list.select_filter("Status", status)

        assert "status" in refund_list.query_params()
        assert refund_list.filter_value("Status") == status
        rows = refund_list.rows()
        assert rows, f"No requests with status {status!r}; pick another status"
        assert {row.status for row in rows} == {status}

    @pytest.mark.parametrize("mode", data.MODES)
    def test_mode_filter_shows_only_that_mode(self, refund_list, mode):
        refund_list.select_filter("Mode", mode)

        assert refund_list.query_params().get("mode") == mode.lower()
        assert {row.mode for row in refund_list.rows()} == {mode}

    def test_status_counts_add_up_to_the_total(self, refund_list):
        overall = refund_list.total_results()
        counted = 0
        for status in data.STATUSES:
            refund_list.select_filter("Status", status)
            counted += refund_list.total_results()
        assert counted == overall

    def test_status_with_no_requests_shows_empty_state(self, refund_list):
        for status in data.STATUSES:
            refund_list.select_filter("Status", status)
            if refund_list.is_empty():
                assert refund_list.empty_message() == "No refund requests match these filters."
                assert refund_list.rows() == []
                return
        pytest.skip("Every status has requests, so the empty state cannot be checked this way")

    def test_course_filter_shows_only_that_course(self, refund_list):
        refund_list.select_filter("Course", data.COURSE_WITH_REQUESTS)

        assert "course" in refund_list.query_params()
        rows = refund_list.rows()
        assert rows
        assert {row.course for row in rows} == {data.COURSE_WITH_REQUESTS}

    def test_combined_filters_narrow_results(self, refund_list):
        refund_list.select_filter("Mode", "Online")
        online_total = refund_list.total_results()
        refund_list.select_filter("Status", "Processed")

        assert refund_list.total_results() <= online_total
        for row in refund_list.rows():
            assert (row.mode, row.status) == ("Online", "Processed")

    def test_date_range_from_url_limits_created_dates(self, refund_list):
        start, end = date(2026, 10, 1), date(2026, 10, 31)
        refund_list.open(f"from={start}&to={end}").wait_until_loaded()

        assert refund_list.date_label() != "All dates"
        for row in refund_list.rows():
            assert start <= row.created_date <= end, f"Request {row.id} created {row.created_date}"

    def test_date_range_picked_in_calendar(self, refund_list):
        start, end = date.fromisoformat(data.DATE_FROM), date.fromisoformat(data.DATE_TO)
        refund_list.pick_date_range(start, end)

        params = refund_list.query_params()
        assert (params.get("from"), params.get("to")) == (start.isoformat(), end.isoformat())
        assert refund_list.date_label() != "All dates"
        rows = refund_list.rows()
        assert rows, f"No requests created between {start} and {end}"
        for row in rows:
            assert start <= row.created_date <= end, f"Request {row.id} created {row.created_date}"

    def test_single_day_range_includes_requests_from_that_day(self, refund_list):
        newest = refund_list.rows()[0]
        day = newest.created_date
        refund_list.open(f"from={day}&to={day}").wait_until_loaded()

        rows = refund_list.rows()
        assert newest.id in {row.id for row in rows}
        assert {row.created_date for row in rows} == {day}

    def test_changing_a_filter_returns_to_page_one(self, refund_list):
        refund_list.go_to(RefundRequestsPage.NEXT_PAGE)
        assert refund_list.page_info()[0] == 2

        refund_list.select_filter("Mode", "Online")
        assert refund_list.page_info()[0] == 1
        assert "page" not in refund_list.query_params()

    def test_filters_survive_reload(self, refund_list):
        refund_list.select_filter("Status", "Processed")
        refund_list.select_filter("Mode", "Online")
        total = refund_list.total_results()

        refund_list.reload()
        assert refund_list.filter_value("Status") == "Processed"
        assert refund_list.filter_value("Mode") == "Online"
        assert refund_list.total_results() == total

    @pytest.mark.parametrize(
        "query",
        ["status=99", "mode=xyz", "course=abc", "page=999", "page=-1", "from=abc&to=xyz"],
    )
    def test_invalid_url_values_fall_back_to_full_list(self, refund_list, query):
        total = refund_list.total_results()
        refund_list.open(query).wait_until_loaded()
        assert refund_list.total_results() == total

    @known_bug("BUG-9: a 'to' date without a 'from' date is ignored")
    def test_to_date_alone_is_applied(self, refund_list):
        cutoff = date(2026, 1, 1)
        refund_list.open(f"to={cutoff}").wait_until_loaded()
        assert all(row.created_date <= cutoff for row in refund_list.rows())


# ---------------------------------------------------------------------------
# Pagination
# ---------------------------------------------------------------------------
class TestPagination:
    def test_first_page_disables_back_buttons(self, refund_list):
        assert refund_list.page_info()[0] == 1
        assert not refund_list.is_enabled(RefundRequestsPage.FIRST_PAGE)
        assert not refund_list.is_enabled(RefundRequestsPage.PREVIOUS_PAGE)
        assert refund_list.is_enabled(RefundRequestsPage.NEXT_PAGE)

    def test_next_and_previous_move_one_page(self, refund_list):
        first_page_ids = [row.id for row in refund_list.rows()]

        refund_list.go_to(RefundRequestsPage.NEXT_PAGE)
        second_page_ids = [row.id for row in refund_list.rows()]
        first, last, _ = refund_list.showing_range()
        assert refund_list.page_info()[0] == 2
        assert refund_list.query_params().get("page") == "2"
        assert (first, last) == (data.DEFAULT_ROWS_PER_PAGE + 1, data.DEFAULT_ROWS_PER_PAGE * 2)
        assert not set(first_page_ids) & set(second_page_ids)
        assert max(second_page_ids) < min(first_page_ids)

        refund_list.go_to(RefundRequestsPage.PREVIOUS_PAGE)
        assert [row.id for row in refund_list.rows()] == first_page_ids

    def test_last_page_shows_remaining_rows(self, refund_list):
        total = refund_list.total_results()
        _, pages = refund_list.page_info()

        refund_list.go_to(RefundRequestsPage.LAST_PAGE)
        current, _ = refund_list.page_info()
        first, last, _ = refund_list.showing_range()
        assert current == pages
        assert last == total
        assert len(refund_list.rows()) == total - first + 1
        assert not refund_list.is_enabled(RefundRequestsPage.NEXT_PAGE)
        assert not refund_list.is_enabled(RefundRequestsPage.LAST_PAGE)

        refund_list.go_to(RefundRequestsPage.FIRST_PAGE)
        assert refund_list.page_info()[0] == 1

    def test_rows_per_page_options(self, refund_list):
        assert refund_list.rows_per_page_options() == [str(s) for s in data.ROWS_PER_PAGE_OPTIONS]

    @pytest.mark.parametrize("size", [25, 100])
    def test_rows_per_page_changes_page_size(self, refund_list, size):
        total = refund_list.total_results()
        refund_list.set_rows_per_page(size)

        assert refund_list.query_params().get("pageSize") == str(size)
        assert len(refund_list.rows()) == min(size, total)
        assert refund_list.page_info()[1] == -(-total // size)  # ceiling division


# ---------------------------------------------------------------------------
# Search
# ---------------------------------------------------------------------------
class TestSearch:
    def test_search_from_url_finds_by_eps_id(self, refund_list):
        refund_list.open(f"q={data.SEARCH_EPS_ID}").wait_until_loaded()

        assert refund_list.search_value() == data.SEARCH_EPS_ID
        rows = refund_list.rows()
        assert [row.eps_id for row in rows] == [data.SEARCH_EPS_ID]

    def test_search_is_case_and_space_insensitive(self, refund_list):
        refund_list.open(f"q={data.SEARCH_EPS_ID}").wait_until_loaded()
        expected = [row.id for row in refund_list.rows()]

        refund_list.open(f"q=%20{data.SEARCH_EPS_ID.lower()}%20").wait_until_loaded()
        assert [row.id for row in refund_list.rows()] == expected

    def test_search_with_no_match_shows_message(self, refund_list):
        refund_list.open(f"q={data.NO_MATCH_TERM}").wait_until_loaded()

        assert refund_list.is_empty()
        assert data.NO_MATCH_TERM in refund_list.empty_message()

    def test_search_shows_special_characters_as_text(self, refund_list):
        refund_list.open("q=%25%27%22%3Cb%3Ex%3C%2Fb%3E").wait_until_loaded()

        assert refund_list.is_empty()
        assert "<b>x</b>" in refund_list.empty_message()
        assert not refund_list.exists("main p b, main div > b")

    def test_search_from_url_finds_by_name(self, refund_list):
        refund_list.open(f"q={quote(data.SEARCH_NAME)}").wait_until_loaded()

        rows = refund_list.rows()
        assert rows, f"No request matches name {data.SEARCH_NAME!r}"
        for row in rows:
            assert data.SEARCH_NAME.lower() in row.student_name.lower()

    def test_search_from_url_finds_by_reason(self, refund_list):
        refund_list.open(f"q={quote(data.SEARCH_REASON)}").wait_until_loaded()

        rows = refund_list.rows()
        assert rows, f"No request matches reason {data.SEARCH_REASON!r}"
        details = refund_list.open_details(rows[0].id)
        assert data.SEARCH_REASON.lower() in details.page_text().lower()

    @needs_phone
    def test_search_from_url_finds_by_phone(self, refund_list):
        refund_list.open(f"q={quote(data.SEARCH_PHONE)}").wait_until_loaded()
        assert refund_list.rows(), f"No request matches phone {data.SEARCH_PHONE!r}"

    @staticmethod
    def _type_and_get_rows(refund_list, term):
        """Type ``term`` in the search box, press Enter, and return the rows."""
        total = refund_list.total_results()
        refund_list.type_search(term)
        assert refund_list.wait_for_total_below(total), (
            f"Search did not work: typed {term!r} and pressed Enter, "
            f"but the list still shows all {total} requests"
        )
        rows = refund_list.rows()
        assert rows, f"Search for {term!r} returned no requests"
        return rows

    def test_search_by_student_name(self, refund_list):
        """Type a student name in Search -> only that student's requests are listed."""
        rows = self._type_and_get_rows(refund_list, data.SEARCH_NAME)
        for row in rows:
            assert data.SEARCH_NAME.lower() in row.student_name.lower(), (
                f"Request {row.id} ({row.student_name}) does not match {data.SEARCH_NAME!r}"
            )

    def test_search_by_eps_id(self, refund_list):
        """Type an EPS ID in Search -> only that student's request is listed."""
        rows = self._type_and_get_rows(refund_list, data.SEARCH_EPS_ID)
        assert [row.eps_id for row in rows] == [data.SEARCH_EPS_ID]

    def test_search_by_reason(self, refund_list):
        """Type words from a refund reason in Search -> matching requests are listed."""
        rows = self._type_and_get_rows(refund_list, data.SEARCH_REASON)
        details = refund_list.open_details(rows[0].id)
        assert data.SEARCH_REASON.lower() in details.page_text().lower(), (
            f"Request {rows[0].id} does not mention {data.SEARCH_REASON!r}"
        )

    @known_bug("BUG-2: results do not follow the search box after a URL search")
    def test_search_box_and_results_stay_in_sync(self, refund_list):
        refund_list.open(f"q={data.SEARCH_EPS_ID}").wait_until_loaded()
        refund_list.type_search(data.NO_MATCH_TERM)

        refund_list.wait_until(refund_list.is_empty)


# ---------------------------------------------------------------------------
# Details page
# ---------------------------------------------------------------------------
class TestDetails:
    def test_row_link_opens_matching_details(self, refund_list):
        row = refund_list.rows()[0]
        details = refund_list.open_details(row.id)

        assert details.page.url.endswith(f"/finance/refund-requests/{row.id}")
        assert details.request_id() == row.id
        assert row.student_name in details.subtitle()
        assert row.course in details.subtitle()

    def test_open_request_offers_actions(self, refund_details):
        details = refund_details(data.ACTIVE_REQUEST_ID)

        assert details.has_loaded_request()
        assert details.visible_actions() == list(details.ACTION_BUTTONS)
        assert details.refund_amount_input().is_enabled()

    def test_processed_request_is_read_only(self, refund_details):
        details = refund_details(data.PROCESSED_REQUEST_ID)

        assert "Processed" in details.page_text()
        assert details.visible_actions() == []
        assert not details.refund_amount_input().is_enabled()

    def test_browser_back_keeps_filters(self, refund_list):
        refund_list.select_filter("Status", "Processed")
        refund_list.set_rows_per_page(25)
        query = refund_list.query_params()

        refund_list.open_details()
        refund_list.page.go_back()
        refund_list.wait_until_loaded()
        assert refund_list.query_params() == query
        assert refund_list.filter_value("Status") == "Processed"

    @known_bug("BUG-5: the '< Refund Requests' link drops filters and page")
    def test_back_link_keeps_filters(self, refund_list):
        refund_list.select_filter("Status", "Processed")
        query = refund_list.query_params()

        list_page = refund_list.open_details().go_back_to_list()
        assert list_page.query_params() == query

    @known_bug("BUG-6: 'Added by' shows a raw ISO timestamp")
    def test_added_by_date_is_human_readable(self, refund_details):
        text = refund_details(data.ACTIVE_REQUEST_ID).added_by_text()
        assert "T" not in text.split(" on ")[-1] and not text.endswith("Z")

    @known_bug("BUG-3: refund amount accepts negative values without an error")
    def test_negative_refund_amount_is_rejected(self, refund_details):
        details = refund_details(data.ACTIVE_REQUEST_ID)
        details.enter_refund_amount("-50000")  # typed only, never submitted
        assert details.refund_amount_is_flagged_invalid()

    @known_bug("BUG-7: a missing request shows a generic error, not 'not found'")
    def test_missing_request_shows_not_found(self, refund_details):
        details = refund_details(data.MISSING_REQUEST_ID)

        assert not details.has_loaded_request()
        assert details.shows_not_found()


# ---------------------------------------------------------------------------
# Layout
# ---------------------------------------------------------------------------
class TestLayout:
    @known_bug("BUG-4: Status and Details columns are cut off at 1366px")
    def test_status_and_details_visible_on_laptop(self, refund_list):
        refund_list.page.set_viewport_size({"width": 1366, "height": 768})
        overflow = refund_list.js(
            "() => { const w = document.querySelector('main table').parentElement;"
            " return w.scrollWidth - w.clientWidth; }"
        )
        assert overflow <= 0

    def test_mobile_has_no_horizontal_page_scroll(self, refund_list):
        refund_list.page.set_viewport_size({"width": 375, "height": 812})
        refund_list.wait_until_loaded()
        page_overflow = refund_list.js(
            "() => document.documentElement.scrollWidth - window.innerWidth"
        )
        assert page_overflow <= 0
