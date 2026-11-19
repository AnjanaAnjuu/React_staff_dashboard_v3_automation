"""Tests for Add Exam Registration on a student's page.

Two kinds of tests:

* Read-only (default). They open the dialog, type into it and press Save only
  while no exam is chosen, so the form is always rejected and nothing is saved.
* TestSaveRegistration really adds registrations. It runs only with
  RUN_MUTATING_TESTS=true and EXAM_REG_SAVE_STUDENT_ID set to a throwaway student.

Tests that check a known bug are normal tests: they FAIL until it is fixed.

Run:
    STAFF_USERNAME=... STAFF_PASSWORD=... pytest test_case/test_add_exam_registration.py -v
"""

from __future__ import annotations

import time

import pytest

from page.add_exam_registration_page import AddExamRegistrationPage as Page
from test_data import exam_registration_data as data

BROWSER_DEFAULT_MESSAGES = {"Please select an item in the list.", "Please fill in this field."}


@pytest.fixture
def dialog(exam_registration) -> Page:
    return exam_registration(data.STUDENT_ID)


# ---------------------------------------------------------------------------
# Opening and closing
# ---------------------------------------------------------------------------
class TestOpenAndClose:
    def test_opens_empty(self, dialog):
        assert dialog.is_open()
        assert dialog.exam_label() == Page.PLACEHOLDER
        assert dialog.number_value() == ""
        assert dialog.errors() == []

    @pytest.mark.parametrize("how", ["cancel", "close_with_x", "close_with_escape"])
    def test_closes_without_saving(self, dialog, how):
        before = dialog.registrations_text()
        dialog.type_number("TEST-NOT-SAVED")
        getattr(dialog, how)()
        assert not dialog.is_open()
        assert dialog.registrations_text() == before, "Closing the dialog changed the registrations list"

    def test_reopening_starts_fresh(self, dialog):
        dialog.submit_without_exam()  # leaves errors on screen
        dialog.type_number("12345")
        dialog.cancel()
        dialog.open_dialog()
        assert dialog.exam_label() == Page.PLACEHOLDER
        assert dialog.number_value() == ""
        assert dialog.errors() == [], "Old errors are still shown after reopening"


# ---------------------------------------------------------------------------
# Fields
# ---------------------------------------------------------------------------
class TestFields:
    def test_both_fields_are_required(self, dialog):
        assert dialog.is_required(Page.EXAM)
        assert dialog.is_required(Page.NUMBER)

    def test_exam_list(self, dialog):
        assert set(dialog.exam_options()) == data.EXAMS

    def test_exam_list_has_no_duplicates(self, dialog):
        options = dialog.exam_options()
        assert len(options) == len(set(options))

    def test_exam_list_order_matches_old_dashboard(self, dialog):
        """Not a defect on its own: staff used to find NEET at the top."""
        assert dialog.exam_options() == data.OLD_DASHBOARD_ORDER

    @pytest.mark.parametrize("exam", ["NEET", "JEE MAINS", "Plus One Marks"])
    def test_choosing_an_exam(self, dialog, exam):
        dialog.choose_exam(exam)
        assert dialog.exam_label() == exam

    def test_number_keeps_what_was_typed(self, dialog):
        dialog.type_number("NEET2027-001")
        assert dialog.number_value() == "NEET2027-001"


# ---------------------------------------------------------------------------
# Validation (never saves: no exam is chosen)
# ---------------------------------------------------------------------------
class TestValidation:
    def test_empty_form_marks_both_fields(self, dialog):
        errors = dialog.submit_without_exam()
        assert len(errors) == 2, errors
        assert dialog.invalid_fields() == ["exam", "number"]
        assert dialog.is_open()

    def test_error_messages_are_written_for_staff(self, dialog):
        errors = set(dialog.submit_without_exam())
        assert not errors & BROWSER_DEFAULT_MESSAGES, (
            f"Errors are the browser's default text {sorted(errors)}. "
            "Other v3 forms say e.g. 'Choose an exam' / 'Enter the registration number'.")

    def test_number_error_goes_after_typing(self, dialog):
        dialog.submit_without_exam()
        dialog.type_number("12345")
        assert len(dialog.errors()) <= 1, f"Number error still shown after typing: {dialog.errors()}"

    def test_number_of_only_spaces_is_rejected(self, dialog):
        dialog.type_number("   ")
        errors = dialog.submit_without_exam()
        assert len(errors) == 2, (
            "A registration number of only spaces passed the 'required' check "
            f"(errors: {errors}). With an exam chosen it would be saved as blank.")

    @pytest.mark.parametrize("value", ["<b>x</b>", "😀😀", "1" * 80])
    def test_number_rejects_unlikely_values(self, dialog, value):
        """Proposed rule: letters, digits, '-' and '/' only, at most 30 characters."""
        dialog.type_number(value)
        errors = dialog.submit_without_exam()
        assert len(errors) == 2, f"Registration number {value[:20]!r} (length {len(value)}) was accepted"


# ---------------------------------------------------------------------------
# Saving. CHANGES DATA: opt-in only.
# ---------------------------------------------------------------------------
saves_data = pytest.mark.skipif(
    not (data.RUN_MUTATING_TESTS and data.SAVE_STUDENT_ID),
    reason="Adds exam registrations: set RUN_MUTATING_TESTS=true and EXAM_REG_SAVE_STUDENT_ID",
)

_saved: dict[str, str] = {}


@saves_data
class TestSaveRegistration:
    def test_save_registration(self, exam_registration):
        page = exam_registration(data.SAVE_STUDENT_ID)
        number = f"QA{time.strftime('%Y%m%d%H%M%S')}"
        result = page.save(data.SAVE_EXAM, number)
        assert result["closed"], f"Save did not go through. Errors: {result['errors']}"
        page.page.reload()
        text = page.registrations_text()
        assert data.SAVE_EXAM in text and number in text, f"New registration not listed: {text!r}"
        _saved["number"] = number

    def test_same_exam_twice_is_refused(self, exam_registration):
        if not _saved:
            pytest.skip("Nothing was saved")
        page = exam_registration(data.SAVE_STUDENT_ID)
        result = page.save(data.SAVE_EXAM, _saved["number"] + "B")
        assert not result["closed"], f"A second {data.SAVE_EXAM} registration was added for the same student"
        assert result["errors"], "Refused, but no reason was shown"

    def test_spaces_only_number_is_refused(self, exam_registration):
        page = exam_registration(data.SAVE_STUDENT_ID)
        result = page.save("KEAM", "   ")
        assert not result["closed"], "A registration with a blank (spaces-only) number was saved"
