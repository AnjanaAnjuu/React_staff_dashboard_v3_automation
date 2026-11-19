"""Tests for a student's Attended Exams page (/students/<id>/exams).

Compared with the old dashboard's Attended Exams (/staff-dashboard/user/exams/<id>/)
on 19 Nov 2026 for EPS397925: all 176 attempts matched (right, wrong,
unanswered, mark and rank). The tests check working logic, not fixed numbers.

Read-only. Tests named ``test_bug_*`` check a known v3 bug and FAIL until it
is fixed:

    BUG-EXAM-1  QUESTIONS shows 0 for older attempts (38 for EPS397925, all
                before 16 Jan 2026) although right + wrong + unanswered is more.
    BUG-EXAM-2  RANK shows 0 for unranked attempts instead of "—".
    BUG-EXAM-3  A page past the end (?page=99) says "Showing 4,901–4,900 of
                4,900" and "This student hasn't attended any exams yet."
    BUG-EXAM-4  Attempts with nothing in them (0 questions, nothing answered)
                are listed, often next to the real attempt of the same exam.
    BUG-EXAM-5  Some attempts have a rank although nothing was answered.
    BUG-EXAM-6  A student that doesn't exist gets "This page couldn't load"
                instead of saying the student wasn't found.

Run:
    pytest test_case/test_attended_exam.py -v
"""

from __future__ import annotations

import pytest

from page.attended_exam_page import AttendedExamPage
from test_data import attended_exam_data as data


@pytest.fixture
def exams(attended_exams) -> AttendedExamPage:
    return attended_exams(data.STUDENT_ID)


@pytest.fixture
def every_attempt(exams):
    rows = exams.all_rows()
    assert rows, f"EPS{data.STUDENT_ID} has no attempts; set EXAMS_STUDENT_ID to a student with exams"
    return rows


# ---------------------------------------------------------------------------
# Page
# ---------------------------------------------------------------------------
class TestPage:
    def test_heading_and_description(self, exams):
        assert exams.heading() == "Attended Exams"
        assert exams.description() == f"Exams EPS{data.STUDENT_ID} has taken, newest first."

    def test_tab_title_names_the_student(self, exams):
        assert exams.page.title().startswith(f"Attended Exams · EPS{data.STUDENT_ID}")

    def test_columns(self, exams):
        assert exams.column_headers() == AttendedExamPage.EXPECTED_COLUMNS

    def test_back_goes_to_the_student(self, exams):
        assert exams.back_href().rstrip("/").endswith(f"/students/{data.STUDENT_ID}")
        exams.back()

    def test_reached_from_the_student_page(self, open_student):
        student = open_student(data.STUDENT_ID)
        sub = student.open_tab("Attended exams")
        assert sub.heading() == "Attended Exams"


# ---------------------------------------------------------------------------
# Each attempt
# ---------------------------------------------------------------------------
class TestAttempts:
    def test_newest_first(self, every_attempt):
        times = [a.attended_at for a in every_attempt]
        assert times == sorted(times, reverse=True)

    def test_every_attempt_names_exam_and_batch(self, every_attempt):
        missing = [a.attended for a in every_attempt if not a.exam or not a.batch]
        assert not missing, f"Attempts without exam or batch: {missing[:5]}"

    def test_exam_names_have_no_stray_spaces(self, every_attempt):
        assert all(a.exam == a.exam.strip() for a in every_attempt)

    def test_counts_are_whole_numbers(self, every_attempt):
        for field in ("right", "wrong", "unanswered", "mark"):
            bad = [a.exam for a in every_attempt if a.number(field) is None]
            assert not bad, f"{field} is not a number for: {bad[:5]}"
        assert all(a.number(f) >= 0 for a in every_attempt for f in ("right", "wrong", "unanswered"))

    def test_mark_never_exceeds_four_per_right_answer(self, every_attempt):
        bad = [(a.exam, a.right, a.mark) for a in every_attempt if a.number("mark") > 4 * a.number("right")]
        assert not bad, f"Mark higher than 4 × right answers: {bad[:5]}"

    def test_bug_questions_equal_right_wrong_unanswered(self, every_attempt):
        bad = [(a.attended, a.exam, a.questions, a.counted) for a in every_attempt
               if a.counted and a.number("questions") != a.counted]
        assert not bad, (
            f"BUG-EXAM-1: {len(bad)} attempts show a QUESTIONS count that isn't right + wrong + unanswered, "
            f"e.g. {bad[:3]}"
        )

    def test_bug_unranked_shows_dash_not_zero(self, every_attempt):
        zeros = [a.exam for a in every_attempt if a.rank == "0"]
        assert not zeros, f"BUG-EXAM-2: {len(zeros)} attempts show RANK 0; an unranked attempt should show —"

    def test_bug_empty_attempts_are_not_listed(self, every_attempt):
        empty = [(a.attended, a.exam) for a in every_attempt if a.counted == 0]
        assert not empty, (
            f"BUG-EXAM-4: {len(empty)} attempts have no questions and no answers, e.g. {empty[:3]}"
        )

    def test_bug_rank_only_when_something_was_answered(self, every_attempt):
        bad = [(a.exam, a.rank) for a in every_attempt if a.answered == 0 and (a.number("rank") or 0) > 0]
        assert not bad, f"BUG-EXAM-5: ranked although nothing was answered: {bad}"


# ---------------------------------------------------------------------------
# Paging
# ---------------------------------------------------------------------------
class TestPaging:
    def test_first_page(self, exams):
        first, last, total = exams.showing()
        assert first == 1 and last == min(total, AttendedExamPage.DEFAULT_PAGE_SIZE)
        assert len(exams.rows()) == last
        assert not exams.is_enabled(AttendedExamPage.FIRST_PAGE)
        assert not exams.is_enabled(AttendedExamPage.PREVIOUS_PAGE)

    def test_next_and_previous(self, exams):
        if exams.total() <= AttendedExamPage.DEFAULT_PAGE_SIZE:
            pytest.skip("Only one page of attempts")
        page1 = [a.attended + a.exam for a in exams.rows()]
        exams.go_to(AttendedExamPage.NEXT_PAGE)
        assert exams.query_params().get("page") == "2"
        assert exams.showing()[0] == AttendedExamPage.DEFAULT_PAGE_SIZE + 1
        assert not set(page1) & {a.attended + a.exam for a in exams.rows()}
        exams.go_to(AttendedExamPage.PREVIOUS_PAGE)
        assert [a.attended + a.exam for a in exams.rows()] == page1

    def test_last_page_has_the_rest(self, exams):
        total = exams.total()
        exams.go_to(AttendedExamPage.LAST_PAGE)
        first, last, shown_total = exams.showing()
        assert shown_total == total and last == total
        assert len(exams.rows()) == total - first + 1
        assert not exams.is_enabled(AttendedExamPage.NEXT_PAGE)

    def test_total_matches_every_row(self, exams):
        total = exams.total()
        assert len(exams.all_rows()) == total

    def test_page_survives_reload(self, exams):
        if exams.total() <= AttendedExamPage.DEFAULT_PAGE_SIZE:
            pytest.skip("Only one page of attempts")
        exams.go_to(AttendedExamPage.NEXT_PAGE)
        rows = exams.rows()
        exams.page.reload()
        exams.wait_until_loaded()
        assert exams.rows() == rows

    @pytest.mark.parametrize("params", [{"page": 0}, {"page": "abc"}, {"pageSize": 7}])
    def test_bad_url_values_fall_back(self, attended_exams, params):
        page = attended_exams(data.STUDENT_ID, **params)
        assert page.showing()[0] == 1
        assert len(page.rows()) == min(page.total(), AttendedExamPage.DEFAULT_PAGE_SIZE)

    def test_bug_page_past_the_end(self, attended_exams):
        total = attended_exams(data.STUDENT_ID).total()
        page = attended_exams(data.STUDENT_ID, page=data.PAST_THE_END_PAGE)
        assert page.total() == total and not page.is_empty(), (
            f"BUG-EXAM-3: ?page={data.PAST_THE_END_PAGE} shows {page.live_text()!r} and "
            f"{page.empty_message()!r} for a student with {total} attempts"
        )


# ---------------------------------------------------------------------------
# Students without attempts
# ---------------------------------------------------------------------------
class TestEmptyAndMissing:
    def test_student_without_exams(self, attended_exams):
        page = attended_exams(data.NO_EXAMS_STUDENT_ID)
        assert page.is_empty()
        assert page.empty_message() == AttendedExamPage.EMPTY_TEXT
        assert page.column_headers() == AttendedExamPage.EXPECTED_COLUMNS

    def test_bug_missing_student_says_not_found(self, attended_exams):
        page = attended_exams(data.MISSING_STUDENT_ID)
        text = page.main_text().lower()
        assert "not found" in text or "doesn't exist" in text or "no student" in text, (
            f"BUG-EXAM-6: EPS{data.MISSING_STUDENT_ID} doesn't exist, but the page says: "
            f"{page.main_text()[:120]!r}"
        )
