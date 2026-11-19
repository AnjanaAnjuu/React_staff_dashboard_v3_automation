"""Tests for Mentors > Auto Assign, and auto-assignment of new enrolments.

Two kinds of tests:

* Read-only (default): the Auto Assign list, search, the Add / Sync / Remove
  dialogs (opened and cancelled), and a check of today's real enrolments on
  Joined Today against each batch's mentors.
* TestAutoAssignScenarios changes data: it removes and adds mentors on a test
  batch and enrols throwaway students. It runs only with RUN_MUTATING_TESTS=true
  and the AA_* variables in test_data/auto_assign_data.py.

Rules checked:
* Batch has mentors -> a new student in it gets one of them; the enrolment is
  on Joined Today with that mentor; the student's profile shows the same mentor.
* Batch has no mentors -> the new enrolment is on Joined Today with no mentor,
  and the profile shows no mentor.
* Several mentors -> new students are shared out equally (counts differ by at
  most 1).

Run:
    STAFF_USERNAME=... STAFF_PASSWORD=... pytest test_case/test_mentor_auto_assign.py -v
"""

from __future__ import annotations

from collections import Counter

import pytest

from page.add_enrolment_page import AddEnrolmentPage
from page.mentor_auto_assign_page import AutoAssignPage, mentor_name_only
from test_data import auto_assign_data as data

NO_MENTOR = {"—", "", "No mentors"}


# ---------------------------------------------------------------------------
# List and search
# ---------------------------------------------------------------------------
class TestList:
    def test_columns_and_total(self, auto_assign):
        assert auto_assign.column_headers() == AutoAssignPage.EXPECTED_COLUMNS
        assert auto_assign.total() >= data.TOTAL_BATCHES_MIN

    def test_registration_is_open_or_closed(self, auto_assign):
        bad = {b.registration for b in auto_assign.batches()} - {"Open", "Closed"}
        assert not bad, f"Unexpected registration values: {bad}"

    def test_batch_without_mentors_says_so(self, auto_assign):
        row = auto_assign.batch(data.BATCH_WITHOUT_MENTORS)
        assert row.mentors == [] and "No mentors" in row.mentors_text

    def test_inactive_mentors_are_marked(self, auto_assign):
        row = auto_assign.batch(data.BATCH_WITH_INACTIVE_MENTORS)
        assert data.INACTIVE_MENTOR in row.mentor_names
        assert data.INACTIVE_MENTOR not in row.active_mentors


class TestSearch:
    @pytest.mark.parametrize("term", ["Dev-Test", "dev-test"])
    def test_search_batch_title_any_case(self, auto_assign, term):
        titles = [b.title for b in auto_assign.search(batch=term).batches()]
        assert titles == [data.BATCH_WITH_INACTIVE_MENTORS]
        assert f"batch={term}" in auto_assign.page.url

    def test_search_mentor(self, auto_assign):
        rows = auto_assign.search(mentor=data.MENTOR_SEARCH).batches()
        assert rows
        assert all(any(data.MENTOR_SEARCH.lower() in n.lower() for n in r.mentor_names) for r in rows)

    def test_search_batch_by_id(self, auto_assign):
        """IDs are shown in the first column, so staff will search by them."""
        rows = auto_assign.search(batch="4817").batches()
        assert [r.id for r in rows] == ["4817"], "Searching a batch ID finds nothing"

    def test_search_mentor_by_ep_code(self, auto_assign):
        """Mentor names are shown with their EP code, e.g. 'Manju p (EP3647634)'."""
        rows = auto_assign.search(mentor="EP3647634").batches()
        assert rows, "Searching a mentor's EP code finds nothing"

    def test_no_match(self, auto_assign):
        auto_assign.search(mentor="zzqq-no-mentor")
        assert "No batches" in auto_assign.empty_text()


# ---------------------------------------------------------------------------
# Dialogs (opened and cancelled; nothing saved)
# ---------------------------------------------------------------------------
class TestDialogs:
    def test_add_mentors_dialog(self, auto_assign):
        auto_assign.search(batch=data.BATCH_WITHOUT_MENTORS).open_add_mentors(data.BATCH_WITHOUT_MENTORS)
        assert data.BATCH_WITHOUT_MENTORS in auto_assign.dialog_text()
        assert auto_assign.press_add_without_choosing() == ["Choose at least one mentor."]
        auto_assign.cancel_dialog()
        assert auto_assign.batch(data.BATCH_WITHOUT_MENTORS).mentors == []

    def test_mentor_picker_names_are_unique(self, auto_assign):
        auto_assign.search(batch=data.BATCH_WITHOUT_MENTORS).open_add_mentors(data.BATCH_WITHOUT_MENTORS)
        options = auto_assign.mentor_options()
        repeated = sorted({o for o, n in Counter(options).items() if n > 1})
        assert options, "The mentor picker is empty"
        assert not repeated, f"Mentors that can't be told apart in the picker: {repeated}"

    def test_sync_dialog_explains_and_cancels(self, auto_assign):
        auto_assign.search(batch=data.BATCH_WITHOUT_MENTORS).open_sync(data.BATCH_WITHOUT_MENTORS)
        text = auto_assign.dialog_text()
        assert data.BATCH_WITHOUT_MENTORS in text and "course pool" in text
        auto_assign.cancel_dialog()
        assert auto_assign.batch(data.BATCH_WITHOUT_MENTORS).mentors == []

    def test_remove_dialog_explains_and_defaults_to_cancel(self, auto_assign):
        auto_assign.search(batch=data.BATCH_WITH_INACTIVE_MENTORS).open_remove(data.INACTIVE_MENTOR)
        text = auto_assign.dialog_text()
        assert data.INACTIVE_MENTOR in text and data.BATCH_WITH_INACTIVE_MENTORS in text
        assert "already have stay" in text
        assert auto_assign.focused_text() == "Cancel"
        auto_assign.escape_dialog()
        assert data.INACTIVE_MENTOR in auto_assign.batch(data.BATCH_WITH_INACTIVE_MENTORS).mentor_names


# ---------------------------------------------------------------------------
# Today's real enrolments follow the rules (read-only)
# ---------------------------------------------------------------------------
class TestTodaysEnrolments:
    def test_joined_today_columns(self, joined_today):
        assert joined_today.column_headers() == joined_today.EXPECTED_COLUMNS

    def test_mentor_matches_batch_setup(self, joined_today, auto_assign):
        rows = joined_today.rows()
        if not rows:
            pytest.skip("No enrolments today")
        problems = []
        for r in rows:
            batch = auto_assign.batch(r["batch"])
            active = {mentor_name_only(m) for m in batch.active_mentors}
            got = mentor_name_only(r["mentor"])
            if active and got not in active:
                problems.append(f"{r['name']} in {r['batch']}: got {r['mentor']!r}, batch mentors {sorted(active)}")
            if not active and r["mentor"] not in NO_MENTOR:
                problems.append(f"{r['name']} in {r['batch']} (no mentors) got {r['mentor']!r}")
        assert not problems, "\n".join(problems)

    def test_batches_with_several_mentors_share_equally(self, joined_today, auto_assign):
        """Today's new students in a multi-mentor batch are spread evenly."""
        by_batch: dict[str, list[str]] = {}
        for r in joined_today.rows():
            by_batch.setdefault(r["batch"], []).append(mentor_name_only(r["mentor"]))
        checked = 0
        problems = []
        for batch_title, mentors in by_batch.items():
            if len(mentors) < 2:
                continue
            active = {mentor_name_only(m) for m in auto_assign.batch(batch_title).active_mentors}
            if len(active) < 2:
                continue
            checked += 1
            counts = Counter(mentors)
            spread = [counts.get(m, 0) for m in active]
            if len(mentors) >= len(active) and max(spread) - min(spread) > 1:
                problems.append(f"{batch_title}: {dict(counts)} across {sorted(active)}")
            elif len(mentors) < len(active) and max(counts.values()) > 1:
                problems.append(f"{batch_title}: {dict(counts)} - a mentor got 2 while others got none")
        if not checked:
            pytest.skip("No batch with several mentors got 2+ students today")
        assert not problems, "\n".join(problems)

    def test_profile_mentor_matches_joined_today(self, joined_today, open_student):
        rows = joined_today.rows()
        if not rows:
            pytest.skip("No enrolments today")
        problems = []
        for r in rows:
            page = open_student(r["student_id"])
            subs = [s for s in page.premium() if s.name == r["batch"]]
            mentor = subs[0].people.get("Mentor", "") if subs else "(batch not on profile)"
            if mentor_name_only(mentor) != mentor_name_only(r["mentor"]):
                problems.append(f"{r['name']}: Joined Today {r['mentor']!r}, profile {mentor!r}")
        assert not problems, "\n".join(problems)


# ---------------------------------------------------------------------------
# Scenarios that CHANGE DATA (opt-in)
# ---------------------------------------------------------------------------
scenario = pytest.mark.skipif(
    not (data.RUN_MUTATING_TESTS and data.TEST_BATCH and data.ENROL_COURSE and len(data.TEST_MENTORS) >= 2
         and len(data.TEST_STUDENTS) >= 4),
    reason="Changes mentors and creates enrolments: set RUN_MUTATING_TESTS=true, AA_TEST_BATCH, "
           "AA_ENROL_GRADE/COURSE/BATCH, AA_TEST_MENTORS (2+) and AA_TEST_STUDENTS (4+)",
)


def _enrol(driver, base_url, timeout, student_id):
    page = AddEnrolmentPage(driver, timeout, base_url).open(f"{base_url.rstrip('/')}/students/{student_id}")
    page.open_dialog()
    page.choose_course(data.ENROL_GRADE, data.ENROL_COURSE, data.ENROL_BATCH or data.TEST_BATCH)
    page.review()
    page.confirm()


def _mentor_for(joined_today, student_id):
    joined_today.open().wait_until_loaded()
    rows = [r for r in joined_today.rows_for(student_id) if r["batch"] == (data.ENROL_BATCH or data.TEST_BATCH)]
    assert rows, f"Student {student_id}'s new enrolment is not on Joined Today"
    return rows[0]["mentor"]


def _profile_mentor(open_student, student_id):
    subs = [s for s in open_student(student_id).premium() if s.name == (data.ENROL_BATCH or data.TEST_BATCH)]
    assert subs, f"Student {student_id} has no {data.TEST_BATCH} subscription on the profile"
    return subs[0].people.get("Mentor", "")


@scenario
class TestAutoAssignScenarios:
    def test_1_no_mentor_batch(self, auto_assign, joined_today, open_student, settings):
        """Remove every mentor, enrol a student: no mentor anywhere."""
        for name in auto_assign.batch(data.TEST_BATCH).mentor_names:
            auto_assign.remove_mentor(name)
            auto_assign.batch(data.TEST_BATCH)
        assert auto_assign.batch(data.TEST_BATCH).active_mentors == []
        student = data.TEST_STUDENTS[1]
        _enrol(auto_assign.page, settings.base_url, settings.timeout, student)
        assert _mentor_for(joined_today, student) in NO_MENTOR
        assert _profile_mentor(open_student, student) in NO_MENTOR

    def test_2_one_mentor_gets_the_student(self, auto_assign, joined_today, open_student, settings):
        mentor = data.TEST_MENTORS[0]
        auto_assign.search(batch=data.TEST_BATCH)
        auto_assign.add_mentors(data.TEST_BATCH, [mentor])
        assert mentor_name_only(mentor) in {mentor_name_only(m) for m in auto_assign.batch(data.TEST_BATCH).active_mentors}
        student = data.TEST_STUDENTS[0]
        _enrol(auto_assign.page, settings.base_url, settings.timeout, student)
        assert mentor_name_only(_mentor_for(joined_today, student)) == mentor_name_only(mentor)
        assert mentor_name_only(_profile_mentor(open_student, student)) == mentor_name_only(mentor)

    def test_3_several_mentors_share_equally(self, auto_assign, joined_today, settings):
        auto_assign.search(batch=data.TEST_BATCH)
        auto_assign.add_mentors(data.TEST_BATCH, data.TEST_MENTORS[1:])
        names = {mentor_name_only(m) for m in data.TEST_MENTORS}
        for student in data.TEST_STUDENTS[2:]:
            _enrol(auto_assign.page, settings.base_url, settings.timeout, student)
        got = Counter(mentor_name_only(_mentor_for(joined_today, s)) for s in data.TEST_STUDENTS[2:])
        assert set(got) <= names, f"Students went to mentors outside the batch: {got}"
        counts = [got.get(n, 0) for n in names]
        assert max(counts) - min(counts) <= 1, f"Not shared equally between {sorted(names)}: {dict(got)}"

    def test_4_removed_mentor_is_gone_from_batch(self, auto_assign):
        mentor = data.TEST_MENTORS[0]
        auto_assign.batch(data.TEST_BATCH)
        auto_assign.remove_mentor(mentor)
        row = auto_assign.batch(data.TEST_BATCH)
        assert mentor_name_only(mentor) not in {mentor_name_only(m) for m in row.active_mentors}
