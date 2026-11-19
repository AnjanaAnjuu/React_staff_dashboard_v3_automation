"""Tests for Delete Student (Danger zone on /students/<id>).

Two kinds of tests:

* Read-only (default). They open the confirmation popup and close it with
  Cancel, X or Escape, then check the student is untouched.
* TestDeleteStudent really deletes a student. Deleting is permanent, so it runs
  only with RUN_MUTATING_TESTS=true and DELETE_STUDENT_ID set to a throwaway
  student created for the test.

Rules checked:
* Clicking Delete Student opens a popup; nothing is deleted yet.
* Cancel closes the popup and the student stays (profile and Students list).
* Confirming removes the student from the Students list.

Run:
    STAFF_USERNAME=... STAFF_PASSWORD=... pytest test_case/test_delete_student.py -v
"""

from __future__ import annotations

import pytest

from page.delete_student_page import DeleteStudentPage
from test_data import delete_student_data as data

EPS = f"EPS{data.CANCEL_STUDENT_ID}"


@pytest.fixture
def popup(delete_popup) -> DeleteStudentPage:
    return delete_popup(data.CANCEL_STUDENT_ID)


# ---------------------------------------------------------------------------
# Danger zone and popup (never confirmed)
# ---------------------------------------------------------------------------
class TestPopup:
    def test_danger_zone_warns(self, open_student):
        page = open_student(data.CANCEL_STUDENT_ID)
        assert DeleteStudentPage.DANGER_ZONE_TEXT in page.page_text()
        assert DeleteStudentPage(page.page, page.base_url, page.timeout).has_delete_button()

    def test_click_opens_popup_and_deletes_nothing(self, popup, open_student):
        assert popup.is_open()
        popup.close_with_escape()
        assert open_student(data.CANCEL_STUDENT_ID).eps_id() == EPS

    def test_popup_is_an_alert_dialog(self, popup):
        assert popup.role() == "alertdialog", (
            f"The delete confirmation has role={popup.role()!r}. Screen readers announce "
            "role='alertdialog' as an urgent confirmation.")

    def test_popup_names_the_student(self, popup):
        text = popup.text()
        assert EPS in text or "No name" in text, (
            f"The popup doesn't say which student will be deleted: {text!r}")

    def test_popup_says_it_cannot_be_undone(self, popup):
        text = popup.text().lower()
        assert "undone" in text or "permanent" in text, f"No warning in the popup: {popup.text()!r}"

    def test_popup_has_cancel_and_delete(self, popup):
        assert popup.has_cancel(), f"No Cancel button. Buttons: {popup.buttons()}"
        assert popup.confirm_button() is not None, f"No Delete button. Buttons: {popup.buttons()}"

    def test_title_reads_well_for_a_student_without_a_name(self, popup):
        assert popup.title() != "Delete No name?", (
            "The title says 'Delete No name?'. Use the EPS ID when the student has no name.")

    def test_warns_about_active_enrolments(self, delete_popup):
        """Deleting a student with Active, paid enrolments needs a stronger warning."""
        page = delete_popup(data.ACTIVE_STUDENT_ID)
        text = page.text().lower()
        assert "enrol" in text or "subscription" in text or "payment" in text, (
            f"EPS{data.ACTIVE_STUDENT_ID} has Active, paid enrolments but the popup only says: {page.text()!r}")

    def test_delete_needs_more_than_one_click_for_active_student(self, delete_popup):
        """Proposed rule: type the EPS ID (or similar) before deleting a student with Active enrolments."""
        page = delete_popup(data.ACTIVE_STUDENT_ID)
        assert page.needs_typed_confirmation() or not page.confirm_enabled(), (
            "One click on 'Delete Student' permanently deletes a student with Active, paid enrolments.")

    def test_focus_is_not_on_delete(self, popup):
        """Pressing Enter by habit must not delete the student."""
        focused = popup.focused_button_text()
        assert "delete" not in focused.lower(), f"Focus starts on {focused!r}"


# ---------------------------------------------------------------------------
# Cancelling keeps the student
# ---------------------------------------------------------------------------
class TestCancel:
    @pytest.mark.parametrize("how", ["cancel", "close_with_x", "close_with_escape"])
    def test_closing_keeps_the_student(self, popup, open_student, how):
        if how == "cancel" and not popup.has_cancel():
            pytest.fail("The popup has no Cancel button")
        getattr(popup, how)()
        assert not popup.is_open()
        assert open_student(data.CANCEL_STUDENT_ID).eps_id() == EPS, "Student page no longer loads"

    def test_student_still_in_students_list_after_cancel(self, popup, students_list):
        popup.cancel()
        rows = students_list.search(EPS).rows()
        assert [r.eps_id for r in rows] == [EPS], "Student disappeared from the Students list after Cancel"

    def test_reopening_after_cancel(self, popup):
        popup.cancel()
        popup.open_popup()
        assert popup.is_open()


# ---------------------------------------------------------------------------
# Really deleting. PERMANENT: opt-in only.
# ---------------------------------------------------------------------------
deletes = pytest.mark.skipif(
    not (data.RUN_MUTATING_TESTS and data.DELETE_STUDENT_ID),
    reason="Permanently deletes a student: set RUN_MUTATING_TESTS=true and DELETE_STUDENT_ID",
)

_deleted: dict[str, str] = {}


@deletes
class TestDeleteStudent:
    def test_delete(self, delete_popup):
        popup = delete_popup(data.DELETE_STUDENT_ID)
        if popup.needs_typed_confirmation():
            popup.type_confirmation(f"EPS{data.DELETE_STUDENT_ID}")
        result = popup.confirm_delete()
        assert not result["popup_open"], "Popup still open after Delete"
        assert result["url"].rstrip("/").endswith("/students"), f"After deleting, the page is {result['url']}"
        _deleted["id"] = data.DELETE_STUDENT_ID

    def test_removed_from_students_list(self, students_list):
        if not _deleted:
            pytest.skip("Nothing was deleted")
        students_list.search(f"EPS{_deleted['id']}")
        assert students_list.is_empty(), f"EPS{_deleted['id']} is still in the Students list"

    def test_profile_says_not_found(self, open_student):
        if not _deleted:
            pytest.skip("Nothing was deleted")
        page = open_student(_deleted["id"])
        assert not page.has_loaded_student(), "The deleted student's page still loads"
        assert page.shows_not_found(), "Deleted student's page shows a generic error instead of 'not found'"
