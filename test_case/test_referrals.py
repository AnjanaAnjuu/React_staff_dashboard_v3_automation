"""Tests for a student's Referrals page (/students/<id>/referrals).

Compared with the old dashboard's /staff-dashboard/user/referrals/<id>/ on
25 Nov 2026: for EPS397925 both show no referrals. No student with referrals
could be found on the dev server, so the row checks run only when
REFERRALS_STUDENT_ID names one.

Read-only. Tests named ``test_bug_*`` check a known v3 bug and FAIL until it
is fixed:

    BUG-REF-1  ?page=99 says "Showing 4,901–4,900 of 4,900".
    BUG-REF-2  A student that doesn't exist gets "This page couldn't load"
               instead of saying the student wasn't found.

Run:
    pytest test_case/test_referrals.py -v
    REFERRALS_STUDENT_ID=<id> pytest test_case/test_referrals.py -v
"""

from __future__ import annotations

import re

import pytest

from page.referrals_page import ReferralsPage
from test_data import referrals_data as data

needs_referrer = pytest.mark.skipif(
    not data.STUDENT_ID, reason="Set REFERRALS_STUDENT_ID to a student who has referred someone"
)


@pytest.fixture
def empty(referrals) -> ReferralsPage:
    return referrals(data.EMPTY_STUDENT_ID)


@pytest.fixture
def with_rows(referrals) -> ReferralsPage:
    page = referrals(data.STUDENT_ID)
    assert page.rows(), f"EPS{data.STUDENT_ID} has no referrals; set REFERRALS_STUDENT_ID to one that has"
    return page


class TestPage:
    def test_heading_description_and_title(self, empty):
        assert empty.heading() == "Referrals"
        assert empty.description() == f"Students who joined with EPS{data.EMPTY_STUDENT_ID}'s referral."
        assert empty.page.title().startswith(f"Referrals · EPS{data.EMPTY_STUDENT_ID}")

    def test_columns(self, empty):
        assert empty.column_headers() == ReferralsPage.EXPECTED_COLUMNS

    def test_back_goes_to_the_student(self, empty):
        assert empty.back_href().rstrip("/").endswith(f"/students/{data.EMPTY_STUDENT_ID}")
        empty.back()

    def test_reached_from_the_student_page(self, open_student):
        sub = open_student(data.EMPTY_STUDENT_ID).open_tab("Referrals")
        assert sub.heading() == "Referrals"

    def test_no_referrals_message(self, empty):
        assert empty.is_empty()
        assert empty.empty_message() == ReferralsPage.EMPTY_TEXT


@needs_referrer
class TestRows:
    def test_newest_first(self, with_rows):
        times = [r.joined_at for r in with_rows.rows()]
        assert times == sorted(times, reverse=True)

    def test_every_row_has_id_name_phone(self, with_rows):
        for r in with_rows.rows():
            assert re.fullmatch(r"EPS\d+", r.eps_id), r
            assert r.name, r
            assert re.fullmatch(r"\+91 \d{5} \d{5}", r.phone), r.phone

    def test_details_link_points_to_that_student(self, with_rows):
        for r in with_rows.rows():
            assert r.eps_id == f"EPS{r.student_id}"
            assert r.details_label == f"Details of {r.name}"

    def test_no_one_refers_themselves(self, with_rows):
        assert f"EPS{data.STUDENT_ID}" not in [r.eps_id for r in with_rows.rows()]

    def test_referred_student_opens(self, with_rows, open_student):
        r = with_rows.rows()[0]
        assert open_student(r.student_id).eps_id() == r.eps_id


class TestUrlAndErrors:
    @pytest.mark.parametrize("params", [{"page": 0}, {"page": "abc"}, {"pageSize": 7}])
    def test_bad_url_values_fall_back(self, referrals, params):
        page = referrals(data.EMPTY_STUDENT_ID, **params)
        assert page.is_empty() and page.empty_message() == ReferralsPage.EMPTY_TEXT

    def test_bug_page_past_the_end(self, referrals):
        page = referrals(data.EMPTY_STUDENT_ID, page=data.PAST_THE_END_PAGE)
        assert "4,900" not in page.live_text(), (
            f"BUG-REF-1: ?page={data.PAST_THE_END_PAGE} shows {page.live_text()!r} for a student with no referrals"
        )

    def test_bug_missing_student_says_not_found(self, referrals):
        page = referrals(data.MISSING_STUDENT_ID)
        text = page.main_text().lower()
        assert "not found" in text or "doesn't exist" in text or "no student" in text, (
            f"BUG-REF-2: EPS{data.MISSING_STUDENT_ID} doesn't exist, but the page says {page.main_text()[:100]!r}"
        )
