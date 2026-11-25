"""Tests for a student's Staff Activities page (/students/<id>/staff-activities).

Compared with the old dashboard's /staff-dashboard/staff/activities/<id>/ on
25 Nov 2026 for EPS397925: v3 lists 138 activities; the newest 100 matched
the old first page (same staff, activity type, text and remarks). The tests
check logic, not fixed numbers.

Read-only. Tests named ``test_bug_*`` check a known v3 bug and FAIL until it
is fixed:

    BUG-SA-1  Activities nobody on staff did (system events such as "Mentor
              not assigned", "Booster bulk open request") show "Deleted
              account" in STAFF. 29 of 138 for EPS397925.
    BUG-SA-2  The Tags menu offers only the old dashboard's 6 tags; 14 of the
              17 activity types this student has (Call added, Enrolment
              added, Subscription expiry changed, ...) can't be filtered,
              though the API filters them; ?tag=<one of them> is ignored too.
    BUG-SA-3  ?page=99 says "Showing 4,901–4,900 of 4,900" and "No staff
              activity on this account."
    BUG-SA-4  A student that doesn't exist gets "This page couldn't load".

Run:
    pytest test_case/test_staff_activity.py -v
"""

from __future__ import annotations

from datetime import date

import pytest

from page.staff_activity_page import StaffActivityPage
from page.student_activity_page import readable
from test_data import staff_activity_data as data


@pytest.fixture
def activity(staff_activities) -> StaffActivityPage:
    return staff_activities(data.STUDENT_ID)


@pytest.fixture
def every_row(activity):
    rows = activity.all_rows()
    assert rows, f"EPS{data.STUDENT_ID} has no staff activity; set STAFF_ACTIVITY_STUDENT_ID"
    return rows


class TestPage:
    def test_heading_description_and_title(self, activity):
        assert activity.heading() == "Staff Activities"
        assert activity.description() == f"What staff did on EPS{data.STUDENT_ID}'s account, newest first."
        assert activity.page.title().startswith(f"Staff Activities · EPS{data.STUDENT_ID}")

    def test_columns(self, activity):
        assert activity.column_headers() == StaffActivityPage.EXPECTED_COLUMNS

    def test_defaults_to_all_dates_and_tags(self, activity):
        assert activity.dates_label() == "All dates"
        assert activity.tags_label() == "All tags"

    def test_back_goes_to_the_student(self, activity):
        assert activity.back_href().rstrip("/").endswith(f"/students/{data.STUDENT_ID}")
        activity.back()

    def test_reached_from_the_student_page(self, open_student):
        sub = open_student(data.STUDENT_ID).open_tab("Staff activities")
        assert sub.heading() == "Staff Activities"


class TestRows:
    def test_newest_first(self, every_row):
        times = [r.at for r in every_row]
        assert times == sorted(times, reverse=True)

    def test_total_matches_rows(self, activity, every_row):
        assert len(every_row) == activity.total()

    def test_every_row_has_type_and_time(self, every_row):
        bad = [r.when for r in every_row if not r.kind]
        assert not bad, f"Rows without an activity type: {bad[:5]}"

    def test_types_are_readable(self, every_row):
        raw = sorted({r.kind for r in every_row if "_" in r.kind})
        assert not raw, f"Raw tag names shown: {raw}"

    def test_bug_system_events_are_not_from_a_deleted_account(self, every_row):
        deleted = [r.kind for r in every_row if r.staff == StaffActivityPage.NO_STAFF_LABEL]
        assert not deleted, (
            f"BUG-SA-1: {len(deleted)} activities show STAFF 'Deleted account' although no staff member did "
            f"them (system events, e.g. {sorted(set(deleted))[:3]}); they should say 'System' or '—'"
        )


class TestFilters:
    def test_menu_has_the_old_dashboard_tags(self, activity):
        options = activity.tag_options()
        assert [readable(t) for t in data.OLD_TAGS if readable(t) not in options] == []

    def test_bug_menu_has_every_type_the_student_has(self, activity, every_row):
        options = set(activity.tag_options())
        missing = sorted({r.kind for r in every_row} - options)
        assert not missing, (
            f"BUG-SA-2: {len(missing)} activity types on this page can't be picked in the Tags menu: {missing[:6]}"
        )

    def test_listed_tag_shows_only_that_type(self, activity):
        options = activity.tag_options()
        tag = next(t for t in options if t in {readable(x) for x in data.OLD_TAGS})
        activity.choose_tag(tag)
        rows = activity.all_rows()
        assert all(r.kind == tag for r in rows), {r.kind for r in rows}

    def test_bug_unlisted_tag_from_url_filters(self, staff_activities):
        page = staff_activities(data.STUDENT_ID, tag=data.UNLISTED_TAG)
        kinds = {r.kind for r in page.all_rows()}
        assert kinds == {readable(data.UNLISTED_TAG)}, (
            f"BUG-SA-2: ?tag={data.UNLISTED_TAG} is ignored (shows {page.tags_label()!r}, {page.total()} rows of "
            f"{len(kinds)} types) although the API filters it; types missing from the menu can't be filtered at all"
        )

    def test_date_range_from_url(self, staff_activities):
        page = staff_activities(data.STUDENT_ID, **data.RANGE)
        start, end = date.fromisoformat(data.RANGE["from"]), date.fromisoformat(data.RANGE["to"])
        assert all(start <= r.at.date() <= end for r in page.all_rows())
        assert page.shown_range() == (start, end)

    def test_future_days_disabled(self, activity):
        activity.open_calendar()
        assert activity.future_days_disabled()
        activity.press_escape()


class TestUrlAndErrors:
    def test_bug_page_past_the_end(self, staff_activities):
        total = staff_activities(data.STUDENT_ID).total()
        page = staff_activities(data.STUDENT_ID, page=data.PAST_THE_END_PAGE)
        assert page.total() == total and not page.is_empty(), (
            f"BUG-SA-3: ?page={data.PAST_THE_END_PAGE} shows {page.live_text()!r} and "
            f"{page.empty_message()!r} for a student with {total} activities"
        )

    def test_bug_missing_student_says_not_found(self, staff_activities):
        page = staff_activities(data.MISSING_STUDENT_ID)
        text = page.visible("main").inner_text().lower()
        assert "not found" in text or "doesn't exist" in text or "no student" in text, (
            f"BUG-SA-4: EPS{data.MISSING_STUDENT_ID} doesn't exist, but the page says {text[:100]!r}"
        )
