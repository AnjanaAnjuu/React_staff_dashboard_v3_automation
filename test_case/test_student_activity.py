"""Tests for a student's Student Activities page (/students/<id>/activities).

Compared with the old dashboard's /staff-dashboard/user/activities/<id>/ on
19 Nov 2026 for EPS397925: the default 30 days had the same 84 activities in
the same order; tag and single-day filters gave the same counts. The tests
check logic, not fixed numbers.

Read-only. Tests named ``test_bug_*`` check a known v3 bug and FAIL until it
is fixed:

    BUG-ACT-1  The Tags menu has no "User logout" or "Course switched", although
               students produce those activities and the API filters them.
    BUG-ACT-2  A range longer than 31 days in the URL silently shows the last
               30 days instead, with no message; the URL keeps the asked range.
    BUG-ACT-3  A reversed range (from after to) shows a different month
               (e.g. ?from=19 Nov&to=20 Oct shows 20 Sep – 20 Oct).
    BUG-ACT-4  The 31-day limit isn't mentioned anywhere on the page.

Run:
    pytest test_case/test_student_activity.py -v
"""

from __future__ import annotations

from datetime import date, timedelta

import pytest

from page.student_activity_page import StudentActivityPage, default_range, readable
from test_data import student_activity_data as data


@pytest.fixture
def activity(student_activities) -> StudentActivityPage:
    return student_activities(data.STUDENT_ID)


def _iso(d: date) -> str:
    return d.isoformat()


# ---------------------------------------------------------------------------
# Page
# ---------------------------------------------------------------------------
class TestPage:
    def test_heading_and_description(self, activity):
        assert activity.heading() == "Student Activities"
        assert activity.description() == f"What EPS{data.STUDENT_ID} did in the app, newest first."

    def test_tab_title(self, activity):
        assert activity.page.title().startswith(f"Student Activities · EPS{data.STUDENT_ID}")

    def test_columns(self, activity):
        assert activity.column_headers() == StudentActivityPage.EXPECTED_COLUMNS

    def test_back_goes_to_the_student(self, activity):
        assert activity.back_href().rstrip("/").endswith(f"/students/{data.STUDENT_ID}")
        activity.back()

    def test_reached_from_the_student_page(self, open_student):
        sub = open_student(data.STUDENT_ID).open_tab("Student activities")
        assert sub.heading() == "Student Activities"


# ---------------------------------------------------------------------------
# Default view
# ---------------------------------------------------------------------------
class TestDefaultView:
    def test_default_is_last_30_days(self, activity):
        assert activity.shown_range() == default_range()
        assert activity.tags_label() == "All tags"

    def test_every_row_is_inside_the_range(self, activity):
        start, end = activity.shown_range()
        outside = [a.when for a in activity.all_rows() if not start <= a.at.date() <= end]
        assert not outside, f"Activities outside {start} – {end}: {outside[:5]}"

    def test_newest_first_across_pages(self, activity):
        times = [a.at for a in activity.all_rows()]
        assert times == sorted(times, reverse=True)

    def test_every_row_has_a_type_and_text(self, activity):
        bad = [a.when for a in activity.all_rows() if not a.kind or not a.text]
        assert not bad, f"Rows without a type or text: {bad[:5]}"

    def test_types_are_readable_not_raw_tags(self, activity):
        raw = [a.kind for a in activity.rows() if "_" in a.kind]
        assert not raw, f"Raw tag names shown: {raw[:5]}"

    def test_total_matches_rows_on_every_page(self, activity):
        assert len(activity.all_rows()) == activity.total()

    def test_paging(self, activity):
        if activity.total() <= StudentActivityPage.PAGE_SIZE:
            pytest.skip("Only one page of activity")
        page1 = activity.rows()
        activity.go_to(StudentActivityPage.NEXT_PAGE)
        assert activity.showing()[0] == StudentActivityPage.PAGE_SIZE + 1
        assert not set(page1) & set(activity.rows())
        activity.go_to(StudentActivityPage.FIRST_PAGE)
        assert activity.rows() == page1


# ---------------------------------------------------------------------------
# Tags
# ---------------------------------------------------------------------------
class TestTags:
    def test_menu_has_every_old_dashboard_tag(self, activity):
        options = activity.tag_options()
        missing = [readable(t) for t in data.OLD_TAGS if readable(t) not in options]
        assert not missing, f"Tags the old dashboard had but v3 doesn't: {missing}"

    def test_bug_menu_has_tags_students_produce(self, activity):
        options = activity.tag_options()
        missing = [readable(t) for t in data.MISSING_TAGS if readable(t) not in options]
        assert not missing, (
            f"BUG-ACT-1: the list shows {missing} activities but the Tags menu can't filter them"
        )

    @pytest.mark.parametrize("tag", data.FILTER_TAGS)
    def test_tag_shows_only_that_type(self, activity, tag):
        activity.choose_tag(readable(tag))
        assert activity.query_params().get("tag") == tag
        rows = activity.all_rows()
        assert rows, f"No {tag} activity in the last 30 days; pick another FILTER_TAGS value"
        assert {a.kind for a in rows} == {readable(tag)}

    def test_tag_counts_add_up(self, activity):
        everything = activity.total()
        kinds = {}
        for a in activity.all_rows():
            kinds[a.kind] = kinds.get(a.kind, 0) + 1
        assert sum(kinds.values()) == everything

    def test_tag_survives_reload(self, activity):
        activity.choose_tag(readable(data.FILTER_TAGS[0]))
        total = activity.total()
        activity.page.reload()
        activity.wait_until_loaded()
        assert activity.query_params().get("tag") == data.FILTER_TAGS[0]
        assert activity.total() == total

    def test_unknown_tag_in_url_is_ignored(self, student_activities):
        everything = student_activities(data.STUDENT_ID).total()
        page = student_activities(data.STUDENT_ID, tag="bogus_tag")
        assert page.total() == everything


# ---------------------------------------------------------------------------
# Dates
# ---------------------------------------------------------------------------
class TestDates:
    def test_single_day(self, student_activities):
        day = date.today() - timedelta(days=1)
        page = student_activities(data.STUDENT_ID, **{"from": _iso(day), "to": _iso(day)})
        assert page.shown_range() == (day, day)
        assert all(a.at.date() == day for a in page.all_rows())

    def test_range_from_url_is_used(self, student_activities):
        end = date.today() - timedelta(days=5)
        start = end - timedelta(days=10)
        page = student_activities(data.STUDENT_ID, **{"from": _iso(start), "to": _iso(end)})
        assert page.shown_range() == (start, end)
        assert all(start <= a.at.date() <= end for a in page.all_rows())

    def test_range_with_no_activity(self, student_activities):
        page = student_activities(data.STUDENT_ID, **data.EMPTY_RANGE)
        assert page.is_empty()
        assert page.empty_message() == data.EMPTY_TEXT

    def test_future_days_cannot_be_picked(self, activity):
        activity.open_calendar()
        assert activity.future_days_disabled()
        activity.press_escape()

    def test_invalid_dates_fall_back_to_default(self, student_activities):
        page = student_activities(data.STUDENT_ID, **{"from": "abc", "to": "xyz"})
        assert page.shown_range() == default_range()

    def test_bug_too_long_range_is_explained(self, student_activities):
        end = date.today()
        start = end - timedelta(days=StudentActivityPage.MAX_DAYS + 30)
        page = student_activities(data.STUDENT_ID, **{"from": _iso(start), "to": _iso(end)})
        shown = page.shown_range()
        text = page.visible("main").inner_text().lower()
        assert shown == (start, end) or "31 days" in text, (
            f"BUG-ACT-2: asked for {start} – {end} (> {StudentActivityPage.MAX_DAYS} days); the page quietly shows "
            f"{page.dates_label()!r} with no message, and the URL still says {page.query_params()}"
        )

    def test_bug_reversed_range_shows_what_was_asked(self, student_activities):
        later = date.today()
        earlier = later - timedelta(days=30)
        page = student_activities(data.STUDENT_ID, **{"from": _iso(later), "to": _iso(earlier)})
        assert page.shown_range() in ((earlier, later), default_range()), (
            f"BUG-ACT-3: from={later} to={earlier} shows {page.dates_label()!r}, a range nobody asked for"
        )

    def test_bug_limit_is_mentioned(self, activity):
        activity.open_calendar()
        text = activity.visible("main").inner_text() + activity.loc(StudentActivityPage.CALENDAR).first.inner_text()
        activity.press_escape()
        assert "31 days" in text.lower(), "BUG-ACT-4: the page never says the date range can be at most 31 days"
