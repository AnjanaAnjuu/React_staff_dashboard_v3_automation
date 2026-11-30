"""Mentors > Non Mentor Students (/mentors/non-mentor-students).

"Students who have paid for a live premium enrolment but have no mentor on any."
Covers the list, Details (is the batch really live, paid and without a mentor,
and is there no mentor on any other enrolment?), Ignore / Restore, Ignored
Batches, search and paging. Ignored students and batches are kept only in this
browser, so the tests press them for real; the ``non_mentor`` fixture clears
both lists before and after each test and blocks anything that would change
server data.

TestScenarios changes data and runs only with RUN_MUTATING_TESTS=true:
* a new enrolment in a batch with no auto-assign mentors gets no mentor and
  stays Pending (not listed) until it is paid;
* Remove Mentor on a paid, Active enrolment brings the student into the list;
  the mentor is put back with Bulk Update afterwards.

Tests named ``test_bug_*`` check a known v3 bug and FAIL until it is fixed:

    BUG-NMS-1  With a batch ignored, its students are in the Ignored tab
               ("Showing 1–50 of 56") but the tab's count still says
               "Ignored 0".
    BUG-NMS-2  Expired enrolments are listed as live: e.g. 726909 is listed
               only for "Class 9 Malayalam Medium (2026-27) Single Year-B17",
               which is Expired on the student page. The old dashboard lists
               them too (same server data).

Run:
    pytest test_case/test_non_mentor_students.py -v
"""

from __future__ import annotations

import re

import pytest

from page.mentor_bulk_update_page import MentorBulkUpdatePage
from page.non_mentor_students_page import NonMentorStudentsPage as NM, every_subscription, has_no_mentor
from page.student_details_page import StudentDetailsPage
from test_data import non_mentor_students_data as data

PHONE_SHOWN = re.compile(r"\+91 \d{5} \d{5}|\+\d{8,15}")


def _digits(text: str) -> str:
    return re.sub(r"\D", "", text)


def _indian(rows: list[dict]) -> dict:
    row = next((r for r in rows if _digits(r["phone"]).startswith("91") and len(_digits(r["phone"])) == 12), None)
    return row or pytest.skip("No Indian phone number on the first page")


def _open_student(page, student_id: str) -> StudentDetailsPage:
    details = StudentDetailsPage(page.page, page.base_url, page.timeout)
    page.open_url(f"{page.base_url}/students/{student_id}")
    page.wait_until(lambda: page.exists(StudentDetailsPage.READY) or "has been deleted" in page.text_of("main"),
                    "Student page did not open", timeout=page.LOAD_TIMEOUT)
    return details


# One student per batch, checked once on their student page and shared by the
# Details tests (opening ~40 student pages takes a few minutes).
_PER_BATCH: dict[str, tuple[dict, list[dict] | None]] = {}


def _one_student_per_batch(page) -> dict[str, tuple[dict, list[dict] | None]]:
    if not _PER_BATCH:
        picks: dict[str, dict] = {}
        for r in page.all_rows():
            for e in r["enrolments"]:
                picks.setdefault(e["batch"], r)
        seen: dict[str, list[dict] | None] = {}
        for batch, row in picks.items():
            if row["id"] not in seen:
                details = _open_student(page, row["id"])
                seen[row["id"]] = None if "has been deleted" in page.text_of("main") else every_subscription(details)
            _PER_BATCH[batch] = (row, seen[row["id"]])
    return _PER_BATCH


# ---------------------------------------------------------------------------
# The list
# ---------------------------------------------------------------------------
class TestPage:
    def test_heading_description_and_title(self, non_mentor):
        assert non_mentor.heading() == "Non Mentor Students"
        assert non_mentor.description() == NM.DESCRIPTION_TEXT
        assert non_mentor.page.title().startswith("Non Mentor Students")

    def test_in_the_side_menu(self, non_mentor):
        page = non_mentor.page
        link = page.locator("a[href='/mentors/non-mentor-students']:visible").first
        if not link.count():  # narrow window: the menu is behind a button
            page.locator("[aria-label='Open menu']:visible, button:has-text('Open menu'):visible").first.click()
            link.wait_for(state="visible")
        assert " ".join(link.inner_text().split()) in ("Non Mentor Student", "Non Mentor Students")

    def test_tabs_columns_and_batches_button(self, non_mentor):
        assert non_mentor.tab_labels() == ["Students", "Ignored 0"]
        assert non_mentor.active_tab() == "Students"
        assert non_mentor.column_headers() == NM.EXPECTED_COLUMNS
        assert non_mentor.sortable_columns() == []
        assert non_mentor.batches_button_text() == "Ignored Batches"

    def test_first_page(self, non_mentor):
        rows = non_mentor.rows()
        assert non_mentor.total() >= data.TOTAL_MIN
        assert len(rows) == NM.PAGE_SIZE
        assert non_mentor.showing()[:2] == (1, NM.PAGE_SIZE)
        assert len(set(non_mentor.ids())) == len(rows)

    def test_newest_student_first(self, non_mentor):
        ids = [int(i) for i in non_mentor.ids()]
        assert ids == sorted(ids, reverse=True)

    def test_rows_are_complete(self, non_mentor):
        for r in non_mentor.rows():
            assert r["id"].isdigit() and r["name"], r
            if "_deleted_" not in r["phone"]:  # deleted students carry a "_deleted_" phone
                assert PHONE_SHOWN.fullmatch(r["phone"]), r["phone"]
            assert r["details_href"] == f"/students/{r['id']}" and r["details_label"] == f"Details of {r['name']}", r
            assert [b["text"] for b in r["buttons"]] == ["Ignore"] and r["buttons"][0]["label"] == f"Ignore {r['name']}"

    def test_every_student_has_a_batch_and_no_mentor_shown(self, non_mentor):
        bad = [(r["id"], r["enrolments"]) for r in non_mentor.rows()
               if not r["enrolments"] or any(not e["batch"] or e["mentor"] or e["ignored"] for e in r["enrolments"])]
        assert not bad, bad

    def test_page_sizes(self, non_mentor):
        assert non_mentor.page_size_options() == NM.PAGE_SIZES
        non_mentor.set_page_size(25)
        assert non_mentor.query_params().get("pageSize") == "25" and len(non_mentor.rows()) == 25

    def test_paging(self, non_mentor):
        first = non_mentor.ids()
        assert not non_mentor.button_enabled(NM.PREVIOUS_PAGE)
        non_mentor.go(NM.NEXT_PAGE)
        assert non_mentor.query_params().get("page") == "2"
        assert non_mentor.showing()[:2] == (NM.PAGE_SIZE + 1, 2 * NM.PAGE_SIZE)
        assert not set(first) & set(non_mentor.ids())
        non_mentor.go(NM.LAST_PAGE)
        start, end, total = non_mentor.showing()
        assert end == total and len(non_mentor.rows()) == end - start + 1
        assert not non_mentor.button_enabled(NM.NEXT_PAGE)

    def test_batch_counts_match_the_list(self, non_mentor):
        """Ignored Batches' "ID … · n students" agrees with the list's batches."""
        listed: dict[str, int] = {}
        rows = non_mentor.all_rows()
        for r in rows:
            for e in r["enrolments"]:
                listed[e["batch"]] = listed.get(e["batch"], 0) + 1
        non_mentor.open_batches()
        counted = {b["title"]: b["students"] for b in non_mentor.batches()}
        # The popup counts paid no-mentor enrolments; the list can also show a student's
        # unpaid one (e.g. a free NMMS batch), so a list count may be higher.
        wrong = {t: (n, listed.get(t)) for t, n in counted.items() if not listed.get(t) or n > listed[t]}
        assert not wrong, wrong
        assert sum(counted.values()) >= len(rows)


# ---------------------------------------------------------------------------
# Details: is the batch really live and paid, with no mentor anywhere?
# ---------------------------------------------------------------------------
class TestDetails:
    def test_details_opens_the_student(self, non_mentor):
        row = non_mentor.rows()[0]
        details = non_mentor.open_details(row["id"])
        assert details.current_url().rstrip("/").endswith(f"/students/{row['id']}")
        assert row["name"] in details.text_of("main")

    def test_back_keeps_the_search(self, non_mentor):
        row = non_mentor.rows()[0]
        non_mentor.search(row["id"])
        non_mentor.open_details(row["id"])
        non_mentor.page.go_back()
        non_mentor.wait_until_loaded()
        assert non_mentor.query_params().get("q") == row["id"] and non_mentor.ids() == [row["id"]]

    def test_newest_students_have_no_mentor_and_paid(self, non_mentor):
        """The first students: every listed batch is on the student page, paid and without a mentor."""
        problems = []
        for r in non_mentor.rows()[:data.DETAILS_CHECK_ROWS]:
            subs = every_subscription(non_mentor.open_details(r["id"]))
            for e in r["enrolments"]:
                match = [s for s in subs if s["batch"] == e["batch"]]
                if not match:
                    problems.append(f"{r['id']}: {e['batch']!r} is not on the student page")
                elif not any(has_no_mentor(s) and s["paid"] > 0 for s in match):
                    problems.append(f"{r['id']}: {e['batch']!r} is {match}")
            non_mentor.page.go_back()
            non_mentor.wait_until_loaded()
        assert not problems, problems

    def test_no_listed_student_has_a_mentor_on_any_enrolment(self, non_mentor):
        """One student per batch: no live enrolment of theirs has a mentor."""
        problems = {r["id"]: [s for s in subs if s["status"] == "Active" and not has_no_mentor(s)]
                    for r, subs in _one_student_per_batch(non_mentor).values() if subs}
        problems = {k: v for k, v in problems.items() if v}
        assert not problems, problems

    def test_every_batch_is_on_the_student_page_without_mentor_and_paid(self, non_mentor):
        problems = []
        for batch, (row, subs) in _one_student_per_batch(non_mentor).items():
            if subs is None:
                continue  # deleted student
            match = [s for s in subs if s["batch"] == batch]
            if not match:
                problems.append(f"{row['id']}: {batch!r} is not on the student page")
            elif not any(has_no_mentor(s) and s["paid"] > 0 for s in match):
                problems.append(f"{row['id']}: {batch!r} has a mentor or nothing paid: {match}")
        assert not problems, problems

    def test_bug_only_live_enrolments_are_listed(self, non_mentor):
        expired = sorted(f"{row['id']}: {batch!r} is {[s['status'] for s in subs if s['batch'] == batch]}"
                         for batch, (row, subs) in _one_student_per_batch(non_mentor).items()
                         if subs and not any(s["batch"] == batch and s["status"] == "Active" for s in subs))
        assert not expired, (
            "BUG-NMS-2: students are listed for enrolments that are not live on the student page "
            f"(page says 'paid for a live premium enrolment'): {expired}"
        )

    def test_pending_enrolment_without_mentor_is_not_listed(self, non_mentor):
        """772079's "next yr" enrolment has no mentor but is Pending (₹500 due): not paid, so not listed."""
        details = _open_student(non_mentor, data.TEST_STUDENT_ID)
        subs = [s for s in every_subscription(details) if s["batch"] == data.PENDING_BATCH]
        if not subs:
            pytest.skip(f"{data.TEST_STUDENT_ID} has no {data.PENDING_BATCH!r} enrolment")
        assert subs[0]["status"] == "Pending" and has_no_mentor(subs[0]) and subs[0]["paid"] == 0, subs
        non_mentor.open(q=data.TEST_STUDENT_ID)
        assert non_mentor.is_empty(), non_mentor.rows()


# ---------------------------------------------------------------------------
# Ignore and Restore a student (kept in this browser only)
# ---------------------------------------------------------------------------
class TestIgnore:
    def test_ignore_moves_the_student_to_ignored(self, non_mentor):
        total = non_mentor.total()
        row = non_mentor.rows()[0]
        non_mentor.ignore(row["id"])
        assert row["id"] not in non_mentor.ids()
        assert non_mentor.total() == total - 1
        assert non_mentor.ignored_count() == 1
        assert non_mentor.stored_ignored() == [int(row["id"])]

    def test_ignored_tab_lists_them_with_restore(self, non_mentor):
        row = non_mentor.rows()[0]
        non_mentor.ignore(row["id"])
        non_mentor.show_tab("ignored")
        assert non_mentor.query_params().get("view") == "ignored"
        rows = non_mentor.rows()
        assert [r["id"] for r in rows] == [row["id"]]
        assert [b["text"] for b in rows[0]["buttons"]] == ["Restore"]
        assert rows[0]["buttons"][0]["label"] == f"Stop ignoring {row['name']}"
        assert non_mentor.showing() == (1, 1, 1)

    def test_restore_brings_them_back(self, non_mentor):
        total = non_mentor.total()
        row = non_mentor.rows()[0]
        non_mentor.ignore(row["id"])
        non_mentor.show_tab("ignored")
        non_mentor.restore(row["id"])
        assert non_mentor.ignored_count() == 0 and non_mentor.is_empty()
        assert non_mentor.empty_message() == NM.EMPTY_IGNORED
        non_mentor.show_tab("students")
        assert row["id"] in non_mentor.ids() and non_mentor.total() == total
        assert non_mentor.stored_ignored() == []

    def test_ignore_several(self, non_mentor):
        ids = non_mentor.ids()[:3]
        for sid in ids:
            non_mentor.ignore(sid)
        assert non_mentor.ignored_count() == 3
        assert sorted(non_mentor.stored_ignored()) == sorted(int(i) for i in ids)
        non_mentor.show_tab("ignored")
        assert sorted(non_mentor.ids()) == sorted(ids)

    def test_ignored_survives_reload_and_the_tab_is_in_the_url(self, non_mentor):
        row = non_mentor.rows()[0]
        non_mentor.ignore(row["id"])
        non_mentor.show_tab("ignored")
        non_mentor.page.reload()
        non_mentor.wait_until_loaded()
        assert non_mentor.active_tab() == "Ignored 1" and non_mentor.ids() == [row["id"]]

    def test_ignored_student_is_not_found_in_students_tab(self, non_mentor):
        row = non_mentor.rows()[0]
        non_mentor.ignore(row["id"])
        non_mentor.search(row["id"])
        assert non_mentor.is_empty()
        non_mentor.show_tab("ignored")
        assert non_mentor.ids() == [row["id"]]

    def test_empty_ignored_tab(self, non_mentor):
        non_mentor.show_tab("ignored")
        assert non_mentor.ignored_count() == 0 and non_mentor.is_empty()
        assert non_mentor.empty_message() == NM.EMPTY_IGNORED

    def test_ignored_list_is_only_in_this_browser(self, non_mentor, browser, settings):
        row = non_mentor.rows()[0]
        non_mentor.ignore(row["id"])
        other = browser.new_context(storage_state=settings.auth_state, viewport={"width": 1440, "height": 1000})
        try:
            page = NM(other.new_page(), settings.base_url, settings.timeout).open()
            assert page.ignored_count() == 0 and row["id"] in page.ids()
        finally:
            other.close()


# ---------------------------------------------------------------------------
# Ignored Batches
# ---------------------------------------------------------------------------
def _small_batch(page, low: int = 2, high: int = 20) -> dict:
    page.open_batches()
    batch = next((b for b in page.batches() if low <= b["students"] <= high), None)
    return batch or pytest.skip(f"No batch with {low}-{high} students")


class TestIgnoredBatches:
    def test_dialog(self, non_mentor):
        non_mentor.open_batches()
        text = non_mentor.dialog_text()
        assert NM.DIALOG_INTRO in text
        assert "Ignored (0)" in text and "No batches ignored." in text
        batches = non_mentor.batches()
        assert batches and non_mentor.ignored_batches() == []
        assert all(b["id"].isdigit() and b["title"] and b["students"] >= 1 for b in batches)
        assert sum(b["students"] for b in batches) >= non_mentor.total()

    @pytest.mark.parametrize("by", ["title", "part of title", "lower case", "id"])
    def test_search_batches(self, non_mentor, by):
        non_mentor.open_batches()
        batch = non_mentor.batches()[0]
        term = {"title": batch["title"], "part of title": batch["title"][:8], "lower case": batch["title"].lower(),
                "id": batch["id"]}[by]
        found = non_mentor.search_batches(term)
        assert batch in found
        if by == "id":
            assert found == [batch]

    def test_search_batches_no_match(self, non_mentor):
        non_mentor.open_batches()
        assert non_mentor.search_batches("zzqq-no-such-batch") == []
        assert "No batches match this search." in non_mentor.dialog_text()

    @pytest.mark.parametrize("how", ["done", "close", "escape"])
    def test_dialog_closes(self, non_mentor, how):
        non_mentor.open_batches()
        non_mentor.close_batches(how)
        assert not non_mentor.any_visible(NM.DIALOG)

    def test_ignore_batch_moves_its_students(self, non_mentor):
        total = non_mentor.total()
        batch = _small_batch(non_mentor)
        non_mentor.ignore_batch(batch["title"])
        assert non_mentor.ignored_batches() == [batch]
        assert batch not in non_mentor.batches()
        non_mentor.close_batches()
        assert non_mentor.stored_ignored_batches() == [int(batch["id"])]
        assert non_mentor.batches_button_text() == "Ignored Batches 1"
        moved = total - non_mentor.total()
        assert 1 <= moved <= batch["students"]
        non_mentor.show_tab("ignored")
        rows = non_mentor.rows()
        assert len(rows) == moved == non_mentor.total()
        for r in rows:
            assert any(e["batch"] == batch["title"] and e["ignored"] for e in r["enrolments"]), r
            assert r["actions"] == "Details Batch ignored" and r["buttons"] == [], r

    def test_bug_ignored_tab_count_includes_ignored_batches(self, non_mentor):
        batch = _small_batch(non_mentor)
        non_mentor.ignore_batch(batch["title"])
        non_mentor.close_batches()
        non_mentor.show_tab("ignored")
        shown = non_mentor.total()
        assert non_mentor.ignored_count() == shown, (
            f"BUG-NMS-1: with batch {batch['title']!r} ignored, the Ignored tab shows {shown} students "
            f"but its count says {non_mentor.tab_labels()[1]!r}"
        )

    def test_student_with_another_batch_stays(self, non_mentor):
        """Only students whose no-mentor batches are ALL ignored move to the Ignored tab."""
        row = next((r for r in non_mentor.all_rows() if len(r["enrolments"]) > 1), None)
        if not row:
            pytest.skip("No student is listed with two batches")
        non_mentor.set_page_size(50)
        non_mentor.open_batches()
        non_mentor.ignore_batch(row["enrolments"][0]["batch"])
        non_mentor.close_batches()
        non_mentor.search(row["id"])
        assert non_mentor.ids() == [row["id"]]
        listed = non_mentor.rows()[0]["enrolments"]
        assert [e["batch"] for e in listed] == [e["batch"] for e in row["enrolments"]]
        assert listed[0]["ignored"] and not listed[1]["ignored"]

    def test_restore_batch_brings_them_back(self, non_mentor):
        total = non_mentor.total()
        batch = _small_batch(non_mentor)
        non_mentor.ignore_batch(batch["title"])
        non_mentor.restore_batch(batch["title"])
        assert non_mentor.ignored_batches() == [] and batch in non_mentor.batches()
        non_mentor.close_batches()
        assert non_mentor.total() == total and non_mentor.stored_ignored_batches() == []
        non_mentor.show_tab("ignored")
        assert non_mentor.is_empty()

    def test_ignored_batch_survives_reload(self, non_mentor):
        batch = _small_batch(non_mentor)
        non_mentor.ignore_batch(batch["title"])
        non_mentor.close_batches()
        total = non_mentor.total()
        non_mentor.page.reload()
        non_mentor.wait_until_loaded()
        assert non_mentor.total() == total and non_mentor.batches_button_text() == "Ignored Batches 1"
        non_mentor.open_batches()
        assert non_mentor.ignored_batches() == [batch]


# ---------------------------------------------------------------------------
# Search
# ---------------------------------------------------------------------------
class TestSearch:
    @pytest.mark.parametrize("form", ["as listed", "lower", "upper", "part", "spaces around"])
    def test_by_name(self, non_mentor, form):
        row = next(r for r in non_mentor.rows() if len(r["name"]) >= 4 and r["name"] != "No name")
        name = row["name"]
        term = {"as listed": name, "lower": name.lower(), "upper": name.upper(), "part": name[:4],
                "spaces around": f"  {name}  "}[form]
        non_mentor.search(term)
        assert row["id"] in non_mentor.ids(), (form, term)
        assert all(term.strip().lower() in r["name"].lower() or term.strip() in r["phone"] or term.strip() in r["id"]
                   for r in non_mentor.rows())

    @pytest.mark.parametrize("form", ["10 digits", "91 + 10 digits", "last 5 digits"])
    def test_by_phone_digits(self, non_mentor, form):
        row = _indian(non_mentor.rows())
        ten = _digits(row["phone"])[-10:]
        term = {"10 digits": ten, "91 + 10 digits": "91" + ten, "last 5 digits": ten[-5:]}[form]
        non_mentor.search(term)
        assert row["id"] in non_mentor.ids()
        assert all(term[-5:] in _digits(r["phone"]) or term in r["id"] for r in non_mentor.rows())

    def test_by_id(self, non_mentor):
        row = non_mentor.rows()[0]
        non_mentor.search(row["id"])
        assert non_mentor.ids() == [row["id"]]

    @pytest.mark.parametrize("term", data.SPECIAL_SEARCHES)
    def test_special_characters_just_find_nothing(self, non_mentor, term):
        non_mentor.search(term)
        assert non_mentor.is_empty(), non_mentor.ids()[:5]
        assert non_mentor.empty_message() == f"No students match “{term}”."

    def test_no_match(self, non_mentor):
        non_mentor.search(data.NO_MATCH)
        assert non_mentor.is_empty()
        assert non_mentor.empty_message() == f"No students match “{data.NO_MATCH}”."

    def test_in_the_url_survives_reload_and_clears(self, non_mentor):
        row = non_mentor.rows()[0]
        non_mentor.search(row["id"])
        assert non_mentor.query_params().get("q") == row["id"]
        non_mentor.page.reload()
        non_mentor.wait_until_loaded()
        assert non_mentor.ids() == [row["id"]]
        non_mentor.search("")
        assert "q" not in non_mentor.query_params() and len(non_mentor.rows()) == NM.PAGE_SIZE

    def test_search_also_filters_the_ignored_tab(self, non_mentor):
        a, b = non_mentor.rows()[:2]
        non_mentor.ignore(a["id"])
        non_mentor.ignore(b["id"])
        non_mentor.show_tab("ignored")
        non_mentor.search(a["id"])
        assert non_mentor.ids() == [a["id"]]


# ---------------------------------------------------------------------------
# Scenarios that change data (opt-in)
# ---------------------------------------------------------------------------
def _listed(page, student_id: str) -> list[dict]:
    page.open(q=student_id)
    return [r for r in page.rows() if r["id"] == student_id]


@pytest.mark.skipif(not data.RUN_MUTATING_TESTS, reason="Changes data: set RUN_MUTATING_TESTS=true")
class TestScenarios:
    def test_enrolment_in_batch_without_auto_assign_gets_no_mentor(self, non_mentor_writable):
        """Add Enrolment in a batch with no auto-assign mentors: no mentor is given, and the
        enrolment waits for payment (Pending), so the student is not listed yet."""
        from page.add_enrolment_page import AddEnrolmentPage
        import os
        student = os.getenv("NON_MENTOR_ENROL_STUDENT")
        if not student:
            pytest.skip("Set NON_MENTOR_ENROL_STUDENT to a throwaway student without that batch")
        page = non_mentor_writable
        _open_student(page, student)
        enrol = AddEnrolmentPage(page.page, page.timeout, page.base_url)
        page.page.get_by_role("button", name="Add Enrolment").first.click()
        enrol.choose_course(course=data.NO_MENTOR_COURSE, batch=data.NO_MENTOR_BATCH)
        dialog = page.page.locator("[role=dialog]").last
        dialog.get_by_role("button", name="Review").click()
        dialog.get_by_role("button", name="Confirm enrolment").click()
        page.wait_until(lambda: "Enrolment added" in " ".join(page.texts("[data-sonner-toast]")),
                        "Enrolment was not added")
        details = _open_student(page, student)
        sub = next(s for s in every_subscription(details) if s["batch"] == data.NO_MENTOR_BATCH)
        assert has_no_mentor(sub), sub
        assert sub["status"] == "Pending" and sub["paid"] == 0, sub
        assert not _listed(page, student)

    def test_remove_mentor_from_paid_enrolment_lists_the_student(self, non_mentor_writable):
        if not (data.PAID_STUDENT_ID and data.PAID_BATCH and data.PAID_STUDENT_PHONE):
            pytest.skip("Set NON_MENTOR_PAID_STUDENT, NON_MENTOR_PAID_STUDENT_PHONE and NON_MENTOR_PAID_BATCH")
        page = non_mentor_writable
        sid, batch = data.PAID_STUDENT_ID, data.PAID_BATCH
        assert not _listed(page, sid), "the student is already listed"
        details = _open_student(page, sid)
        sub = next(s for s in every_subscription(details) if s["batch"] == batch)
        mentor = sub["mentor"]
        assert sub["status"] == "Active" and sub["paid"] > 0 and not has_no_mentor(sub), sub
        try:
            page.page.click(f"main button[aria-label='Actions for {batch}']")
            page.page.get_by_role("menuitem", name="Remove Mentor").click()
            page.page.locator("[role=dialog], [role=alertdialog]").last.get_by_role("button", name="Yes").click()
            page.wait_until(lambda: "Mentor removed." in " ".join(page.texts("[data-sonner-toast]")),
                            "Remove Mentor showed no confirmation")
            rows = _listed(page, sid)
            assert rows and batch in [e["batch"] for e in rows[0]["enrolments"]], rows
        finally:
            bulk = MentorBulkUpdatePage(page.page, page.base_url, page.timeout)
            bulk.LOAD_TIMEOUT = NM.LOAD_TIMEOUT
            bulk.open(q=data.PAID_STUDENT_PHONE)
            index = next(i for i, r in enumerate(bulk.rows()) if r["batch"] == batch)
            if bulk.rows()[index]["mentor"] in ("—", ""):
                bulk.tick(index)
                bulk.open_update_dialog()
                bulk._open_picker(bulk.NEW_MENTOR)
                bulk.picker_search(mentor)
                bulk.loc(bulk.OPTION).filter(has_text=re.compile(rf"^\s*{re.escape(mentor)}")).first.click()
                bulk.loc(f"{bulk.DIALOG} >> xpath=.//button[normalize-space()='Update']").first.click()
                bulk.wait_until(lambda: not bulk.any_visible(bulk.DIALOG), "Update Mentor did not close")
        assert not _listed(page, sid), "still listed after the mentor was put back"
