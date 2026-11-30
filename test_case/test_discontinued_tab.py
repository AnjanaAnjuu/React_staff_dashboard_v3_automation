"""Tests for Enrolments > Discontinued (/enrolments/discontinued).

Checked on develop on 26 Nov 2026 after discontinuing three enrolments of
EPS397925 (DISCONTINUE_CASES_PHONE): an Active one without refund, an Expired one without
refund and a paid Active one with refund. All three appeared (760 -> 763).

Read-only.

Run:
    pytest test_case/test_discontinued_tab.py -v
"""

from __future__ import annotations

import re
from datetime import datetime

import pytest

from page.discontinue_enrolment_page import DiscontinuedListPage
from test_data import discontinue_data as data


def _money(text: str) -> int | None:
    """'₹7,999' -> 7999, '-₹7,999' -> -7999, '—' -> None."""
    digits = re.sub(r"[^\d]", "", text or "")
    if not digits:
        return None
    return -int(digits) if (text or "").strip().startswith("-") else int(digits)


@pytest.fixture
def student_rows(discontinued_list) -> DiscontinuedListPage:
    if not data.CASES_PHONE:
        pytest.skip("Set DISCONTINUE_CASES_PHONE (see test_data/private.py)")
    discontinued_list.search(data.CASES_PHONE)
    if not discontinued_list.rows():
        pytest.skip(f"{data.CASES_PHONE} has no discontinued enrolments; set DISCONTINUE_CASES_PHONE")
    return discontinued_list


class TestPage:
    def test_heading_description_and_title(self, discontinued_list):
        assert discontinued_list.heading() == "Discontinued"
        assert discontinued_list.description() == DiscontinuedListPage.DESCRIPTION_TEXT
        assert discontinued_list.page.title().startswith("Discontinued")

    def test_in_the_side_menu(self, discontinued_list):
        page = discontinued_list.page
        link = page.locator("a[href='/enrolments/discontinued']:visible").first
        if not link.count():  # narrow window: the menu is behind a button
            page.locator("[aria-label='Open menu']:visible, button:has-text('Open menu'):visible").first.click()
            link.wait_for(state="visible")
        assert link.inner_text().strip() == "Discontinued"

    def test_columns_and_sorting(self, discontinued_list):
        assert discontinued_list.column_headers() == DiscontinuedListPage.EXPECTED_COLUMNS
        assert discontinued_list.sortable_columns() == DiscontinuedListPage.SORTABLE
        assert discontinued_list.sort_state() == {"JOINED": "descending"}

    def test_first_page_is_full_and_newest_first(self, discontinued_list):
        rows = discontinued_list.rows()
        assert len(rows) == DiscontinuedListPage.PAGE_SIZE
        times = [DiscontinuedListPage.joined_at(r) for r in rows]
        assert times == sorted(times, reverse=True)

    def test_rows_are_readable(self, discontinued_list):
        for r in discontinued_list.rows():
            assert r["NAME"] and r["BATCH"], r
            if "_deleted_" in r["PHONE"]:
                continue  # deleted students' phones are stored as '<number>_deleted_<id>'
            assert re.fullmatch(r"\+91 \d{5} \d{5}|\+\d{8,15}", r["PHONE"]), r["PHONE"]
            assert r["FEE"] == "—" or r["FEE"].startswith("₹"), r["FEE"]
            assert r["PAID"].lstrip("-").startswith("₹"), r["PAID"]  # can be negative, e.g. "-₹7,999"

class TestStudentAfterDiscontinue:
    def test_student_is_listed_with_each_discontinued_batch(self, student_rows):
        rows = student_rows.rows()
        assert all(r["__href"].rstrip("/").endswith(f"/{data.CASES_STUDENT_ID}") for r in rows)
        assert len({r["BATCH"] for r in rows}) == len(rows)

    def test_details_opens_the_student(self, student_rows, open_student):
        student = open_student(data.CASES_STUDENT_ID)
        statuses = {s.name.strip(): s.status for s in student.premium()}
        for r in student_rows.rows():
            assert statuses.get(r["BATCH"].strip()) == "Discontinued", (r["BATCH"], statuses.get(r["BATCH"].strip()))

class TestSearch:
    def test_by_name_any_case_and_spaces(self, discontinued_list):
        if not data.CASES_PHONE:
            pytest.skip("Set DISCONTINUE_CASES_PHONE (see test_data/private.py)")
        discontinued_list.search(data.CASES_PHONE)
        name = discontinued_list.rows()[0]["NAME"] if discontinued_list.rows() else pytest.skip("no rows")
        for term in (name.upper(), f"  {name}  "):
            discontinued_list.search(term)
            assert discontinued_list.rows() and all(name.lower() in r["NAME"].lower() for r in discontinued_list.rows())

    @pytest.mark.parametrize("term", [data.CASES_PHONE, "91" + data.CASES_PHONE, data.CASES_PHONE[:5]])
    def test_by_phone_digits(self, discontinued_list, term):
        if not data.CASES_PHONE:
            pytest.skip("Set DISCONTINUE_CASES_PHONE (see test_data/private.py)")
        discontinued_list.search(term)
        assert discontinued_list.rows()
        assert all(term[-5:] in re.sub(r"\D", "", r["PHONE"]) for r in discontinued_list.rows())

    def test_search_in_url_and_survives_reload(self, discontinued_list):
        if not data.CASES_PHONE:
            pytest.skip("Set DISCONTINUE_CASES_PHONE (see test_data/private.py)")
        discontinued_list.search(data.CASES_PHONE)
        assert discontinued_list.query_params().get("q") == data.CASES_PHONE
        count = discontinued_list.total()
        discontinued_list.page.reload()
        discontinued_list.wait_until_loaded()
        assert discontinued_list.total() == count

    def test_no_match_message(self, discontinued_list):
        discontinued_list.search("zzqq-no-such-student")
        assert discontinued_list.is_empty()
        assert discontinued_list.empty_message().startswith("No ")

class TestSortAndPaging:
    @pytest.mark.parametrize("column", ["FEE", "PAID", "LEAD SCORE"])
    def test_number_columns_sort_both_ways(self, discontinued_list, column):
        def values():
            return [_money(r[column]) or 0 for r in discontinued_list.rows()]

        def sorted_as_shown():
            # The old rows stay on screen while the new order loads; wait for it.
            state = discontinued_list.sort_state().get(column)
            return state and values() == sorted(values(), reverse=(state == "descending"))

        for _ in range(2):
            before = discontinued_list.sort_state().get(column)
            discontinued_list.sort_by(column)
            discontinued_list.try_wait(lambda: discontinued_list.sort_state().get(column) != before
                                       and sorted_as_shown(), DiscontinuedListPage.LOAD_TIMEOUT)
            v = values()
            state = discontinued_list.sort_state().get(column)
            assert state, f"{column} shows no sort direction after clicking it"
            assert v == sorted(v, reverse=(state == "descending")), (state, v[:10])

    def test_joined_oldest_first(self, discontinued_list):
        discontinued_list.sort_by("JOINED")
        times = [DiscontinuedListPage.joined_at(r) for r in discontinued_list.rows()]
        assert times == sorted(times)
        assert all(t <= datetime.now() for t in times)

    def test_next_page(self, discontinued_list):
        first = [r["__href"] + r["BATCH"] for r in discontinued_list.rows()]
        discontinued_list._after(lambda: discontinued_list.loc(DiscontinuedListPage.NEXT_PAGE).first.click())
        assert discontinued_list.query_params().get("page") == "2"
        assert not set(first) & {r["__href"] + r["BATCH"] for r in discontinued_list.rows()}
