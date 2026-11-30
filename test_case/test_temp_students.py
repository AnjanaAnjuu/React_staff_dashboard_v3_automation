"""Tests for Students > Temp Students (/students/temp and /students/temp/<id>).

Compared with the old /staff-dashboard/temp/student/manager/ on 26 Nov 2026:
both list the same 555,341 incomplete sign-ups, newest first, with the same
IDs, times and phones, and the details page shows the same OTPs.

Read-only. Tests named ``test_bug_*`` check a known v3 bug and FAIL until it
is fixed:

    BUG-TS-1  Searching an ID (e.g. 899600) doesn't find that sign-up; it
              only matches phones containing those digits. The old page finds
              it.
    BUG-TS-2  The list says "never created an account", but it includes
              phones that did: 9 of the 10 newest have a student account
              (e.g. EPS778773, created the same minute). The old page lists
              the same rows but doesn't make that claim.

Run:
    pytest test_case/test_temp_students.py -v
"""

from __future__ import annotations

import re
from datetime import datetime

import pytest

from page.students_page import StudentsPage
from page.temp_students_page import TempStudentsPage, digits, parse_created, shown_phone
from test_data import temp_students_data as data

PHONE_SHOWN = re.compile(r"\+91 \d{5} \d{5}|\+\d{6,15}")


# ---------------------------------------------------------------------------
# The list
# ---------------------------------------------------------------------------
class TestPage:
    def test_heading_description_and_title(self, temp_students):
        assert temp_students.heading() == "Temp Students"
        assert temp_students.description() == TempStudentsPage.DESCRIPTION_TEXT
        assert temp_students.page.title().startswith("Temp Students")

    def test_in_the_side_menu(self, temp_students):
        page = temp_students.page
        link = page.locator("a[href='/students/temp']:visible").first
        if not link.count():  # narrow window: the menu is behind a button
            page.locator("[aria-label='Open menu']:visible, button:has-text('Open menu'):visible").first.click()
            link.wait_for(state="visible")
        assert link.inner_text().strip() == "Temp Students"

    def test_columns_and_default_sort(self, temp_students):
        assert temp_students.column_headers() == TempStudentsPage.EXPECTED_COLUMNS
        assert temp_students.sortable_columns() == TempStudentsPage.SORTABLE
        assert temp_students.sort_state() == {"CREATED": "descending"}

    def test_first_page_is_full_newest_first(self, temp_students):
        rows = temp_students.rows()
        assert len(rows) == TempStudentsPage.PAGE_SIZE
        assert temp_students.showing() == (1, TempStudentsPage.PAGE_SIZE, temp_students.total())
        assert temp_students.total() >= data.TOTAL_MIN
        times = [parse_created(r["created"]) for r in rows]
        assert times == sorted(times, reverse=True)
        assert all(t <= datetime.now() for t in times)

    def test_rows_are_readable(self, temp_students):
        for r in temp_students.rows():
            assert r["id"].isdigit(), r
            parse_created(r["created"])
            assert PHONE_SHOWN.fullmatch(r["phone"]), r["phone"]
            assert r["href"] == f"/students/temp/{r['id']}", r

    def test_page_that_is_not_a_number_shows_page_one(self, temp_students):
        first_ids = temp_students.ids()
        temp_students.open(page="abc")
        assert temp_students.ids() == first_ids
        assert temp_students.showing()[0] == 1


# ---------------------------------------------------------------------------
# Search
# ---------------------------------------------------------------------------
class TestSearch:
    @pytest.fixture
    def newest(self, temp_students) -> dict:
        row = temp_students.rows()[0]
        if not digits(row["phone"]).startswith("91") or len(digits(row["phone"])) != 12:
            pytest.skip(f"Newest sign-up isn't an Indian number: {row['phone']}")
        return row

    @pytest.mark.parametrize("form", ["ten digits", "with 91", "as shown", "+91 no spaces", "with spaces around"])
    def test_full_phone_in_any_form(self, temp_students, newest, form):
        ten = digits(newest["phone"])[-10:]
        term = {"ten digits": ten, "with 91": "91" + ten, "as shown": shown_phone(ten),
                "+91 no spaces": "+91" + ten, "with spaces around": f"  {ten}  "}[form]
        temp_students.search(term)
        assert newest["id"] in [r["id"] for r in temp_students.rows()], (form, term, temp_students.live_text())
        assert all(digits(r["phone"]).endswith(ten) for r in temp_students.rows())

    def test_part_of_a_phone(self, temp_students, newest):
        part = digits(newest["phone"])[-5:]
        temp_students.search(part)
        rows = temp_students.rows()
        assert newest["id"] in [r["id"] for r in rows]
        assert all(part in digits(r["phone"]) for r in rows)
        assert f"matching “{part}”" in temp_students.live_text()

    def test_search_is_in_the_url_and_survives_reload(self, temp_students, newest):
        ten = digits(newest["phone"])[-10:]
        temp_students.search(ten)
        assert temp_students.query_params().get("q") == ten
        ids = temp_students.ids()
        temp_students.page.reload()
        temp_students.wait_until_loaded()
        assert temp_students.ids() == ids

    def test_clearing_the_search_shows_everything(self, temp_students, newest):
        total = temp_students.total()
        temp_students.search(digits(newest["phone"])[-10:])
        temp_students.search("")
        assert "q" not in temp_students.query_params()
        assert temp_students.total() == total

    def test_no_match_message(self, temp_students):
        temp_students.search(data.NO_MATCH)
        assert temp_students.is_empty()
        assert temp_students.empty_message() == data.NO_MATCH_MESSAGE

    def test_bug_search_by_id(self, temp_students, newest):
        temp_students.search(newest["id"])
        assert newest["id"] in [r["id"] for r in temp_students.rows()], (
            f"BUG-TS-1: searching ID {newest['id']} doesn't find that sign-up "
            f"({temp_students.live_text()!r}); the old page does"
        )


# ---------------------------------------------------------------------------
# Sorting and paging
# ---------------------------------------------------------------------------
class TestSortAndPaging:
    def test_created_oldest_first(self, temp_students):
        temp_students.sort_by("CREATED")
        assert temp_students.sort_state() == {"CREATED": "ascending"}
        assert temp_students.query_params().get("dir") == "asc"
        times = [parse_created(r["created"]) for r in temp_students.rows()]
        assert times == sorted(times)

    def test_id_both_ways(self, temp_students):
        temp_students.sort_by("ID")
        state = temp_students.sort_state()
        assert list(state) == ["ID"] and temp_students.query_params().get("sort") == "id"
        ids = temp_students.ids()
        assert ids == sorted(ids, reverse=state["ID"] == "descending")
        temp_students.sort_by("ID")
        state = temp_students.sort_state()
        ids = temp_students.ids()
        assert ids == sorted(ids, reverse=state["ID"] == "descending")

    def test_buttons_on_the_first_page(self, temp_students):
        assert not temp_students.button_enabled(TempStudentsPage.FIRST_PAGE)
        assert not temp_students.button_enabled(TempStudentsPage.PREVIOUS_PAGE)
        assert temp_students.button_enabled(TempStudentsPage.NEXT_PAGE)
        assert temp_students.button_enabled(TempStudentsPage.LAST_PAGE)

    def test_next_and_previous(self, temp_students):
        first = temp_students.ids()
        temp_students.go(TempStudentsPage.NEXT_PAGE)
        assert temp_students.query_params().get("page") == "2"
        assert temp_students.showing()[:2] == (TempStudentsPage.PAGE_SIZE + 1, 2 * TempStudentsPage.PAGE_SIZE)
        second = temp_students.ids()
        assert not set(first) & set(second)
        assert max(second) < min(first)
        temp_students.go(TempStudentsPage.PREVIOUS_PAGE)
        assert temp_students.ids() == first

    def test_last_page(self, temp_students):
        total = temp_students.total()
        temp_students.go(TempStudentsPage.LAST_PAGE)
        first, last, shown_total = temp_students.showing()
        assert last == shown_total == total
        assert len(temp_students.rows()) == last - first + 1
        assert not temp_students.button_enabled(TempStudentsPage.NEXT_PAGE)
        assert not temp_students.button_enabled(TempStudentsPage.LAST_PAGE)


# ---------------------------------------------------------------------------
# Details
# ---------------------------------------------------------------------------
class TestDetails:
    def test_details_link_shows_the_sign_up(self, temp_students):
        row = temp_students.rows()[0]
        details = temp_students.open_details(0)
        assert details.current_url().endswith(row["href"])
        assert details.page.title().startswith(details.TITLE)
        assert details.heading() == row["phone"]
        assert details.field("ID") == row["id"]
        assert details.field("Phone") == row["phone"]
        assert details.field("Created") == row["created"]
        assert f"Started signing up on {row['created']} but never created an account." in details.main_text()

    def test_clicking_the_row_opens_details(self, temp_students):
        row = temp_students.rows()[1]
        details = temp_students.open_row(1)
        assert details.current_url().endswith(row["href"])

    def test_otps_sent(self, temp_students):
        row = temp_students.rows()[0]
        details = temp_students.open_details(0)
        otps = details.otps()
        assert otps, "No OTPs listed for a sign-up"
        for otp in otps:
            assert otp["id"].isdigit() and re.fullmatch(r"\d{4,6}", otp["code"]), otp
            assert parse_created(otp["sent"]) >= parse_created(row["created"]), (otp, row["created"])

    def test_back_keeps_the_search(self, temp_students):
        part = digits(temp_students.rows()[0]["phone"])[-5:]
        temp_students.search(part)
        temp_students.open_details(0)
        temp_students.page.go_back()
        temp_students.wait_until_loaded()
        assert temp_students.query_params().get("q") == part

# ---------------------------------------------------------------------------
# Is a temp student really someone without an account?
# ---------------------------------------------------------------------------
class TestAccounts:
    def test_bug_lists_only_phones_without_an_account(self, temp_students):
        phones = [r["phone"] for r in temp_students.rows()[:data.ACCOUNT_CHECK_ROWS]]
        # Same shared page: the Students list replaces Temp Students from here on.
        students_list = StudentsPage(temp_students.page, temp_students.base_url, temp_students.timeout).open().wait_until_loaded()
        have_account = []
        for phone in dict.fromkeys(phones):
            ten = digits(phone)[-10:]
            students_list.search(ten)
            ids = [row.student_id for row in students_list.rows() if row.phone_digits.endswith(ten)]
            if ids:
                have_account.append(f"{phone} -> {ids[0]}")
        assert not have_account, (
            f"BUG-TS-2: Temp Students says these never created an account, but they have one: {have_account}"
        )
