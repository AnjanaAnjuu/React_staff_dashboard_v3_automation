"""Tests for Add student: the dialog opened from /students.

Two kinds of tests:

* Form checks (default). They type into the form and only press "Add student"
  while the Name is empty, so the form is always rejected and nothing is saved.
* TestCreateStudent really adds a student. It runs only with
  RUN_MUTATING_TESTS=true, STUDENTS_NEW_PHONE and STUDENTS_NEW_PARENT_PHONE.

Tests that check a known bug are normal tests: they FAIL until it is fixed.

Run:
    STAFF_USERNAME=... STAFF_PASSWORD=... pytest test_case/test_add_student.py -v
"""

from __future__ import annotations

import time
from datetime import date

import pytest

from page.add_student_page import AddStudentPage
from test_data import add_student_data as data


# ---------------------------------------------------------------------------
# Opening and closing
# ---------------------------------------------------------------------------
class TestOpenAndClose:
    def test_button_opens_dialog_and_sets_url(self, add_student):
        assert add_student.is_open()
        assert add_student.query_params().get("add") == "true"

    def test_dialog_starts_empty(self, add_student):
        assert [add_student.value(f) for f in ("name", "phone", "parent_phone")] == ["", "", ""]
        assert add_student.errors() == []

    def test_cancel_closes_and_clears_url(self, add_student):
        add_student.cancel()
        assert not add_student.is_open()
        assert "add" not in add_student.query_params()

    def test_url_opens_dialog(self, students_list, staff_browser, settings):
        page = AddStudentPage(staff_browser, settings.base_url, settings.timeout).open_by_url()
        assert page.is_open()
        page.cancel()

    def test_cancel_clears_what_was_typed(self, add_student):
        add_student.type("name", "Someone")
        add_student.type("phone", data.SAMPLE_PHONE)
        add_student.cancel()
        again = add_student.click_add_button()
        assert [again.value(f) for f in ("name", "phone")] == ["", ""]
        assert again.errors() == []


# ---------------------------------------------------------------------------
# Validation (never saves: Name stays empty)
# ---------------------------------------------------------------------------
class TestValidation:
    def test_empty_form_shows_every_error(self, add_student):
        assert add_student.submit_with_empty_name() == data.EXPECTED_EMPTY_FORM_ERRORS
        assert add_student.invalid_fields() == ["name", "phone", "parent_phone"]

    def test_name_of_only_spaces_is_rejected(self, add_student):
        # Both phones stay empty too, so the form can't be accepted either way.
        add_student.type("name", "   ")
        assert "Enter the student's name" in add_student.submit_with_empty_name()

    @pytest.mark.parametrize("field", ["phone", "parent_phone"])
    def test_phone_keeps_digits_only(self, add_student, field):
        add_student.type(field, "abc")
        assert add_student.value(field) == ""

    @pytest.mark.parametrize("pasted", ["+91 98765 43210", "919876543210", "09876543210", "98765 43210"])
    def test_phone_strips_country_code_and_spaces(self, add_student, pasted):
        add_student.paste("phone", pasted)
        assert add_student.value("phone") == data.SAMPLE_PHONE

    def test_short_phone_is_rejected(self, add_student):
        add_student.type("phone", "12")
        assert "Enter a 10 digit phone number" in add_student.submit_with_empty_name()

    def test_too_long_phone_is_rejected_not_cut(self, add_student):
        add_student.paste("phone", "123456789012345")
        value = add_student.value("phone")
        errors = add_student.submit_with_empty_name()
        phone_errors = [e for e in errors if "phone" in e.lower() and "parent" not in e.lower()]
        assert value != "1234567890" or phone_errors, (
            "A 15-digit phone was silently cut to '1234567890' with no error. "
            "A mistyped number would be saved as the wrong number.")

    @pytest.mark.parametrize("phone", ["0000000000", "1234567890", "5555555555"])
    def test_impossible_mobile_number_is_rejected(self, add_student, phone):
        add_student.type("phone", phone)
        errors = add_student.submit_with_empty_name()
        phone_errors = [e for e in errors if "phone" in e.lower() and "parent" not in e.lower()]
        assert phone_errors, f"{phone} was accepted. Indian mobile numbers start with 6, 7, 8 or 9."

    def test_parent_number_must_differ(self, add_student):
        add_student.type("phone", data.SAMPLE_PHONE)
        add_student.type("parent_phone", data.SAMPLE_PHONE)
        assert "The parent's number must be different from the student's" in add_student.submit_with_empty_name()

    def test_parent_number_differs_even_with_country_code(self, add_student):
        add_student.type("phone", data.SAMPLE_PHONE)
        add_student.paste("parent_phone", "+91 " + data.SAMPLE_PHONE)
        assert "The parent's number must be different from the student's" in add_student.submit_with_empty_name()

    def test_errors_clear_after_fixing(self, add_student):
        add_student.submit_with_empty_name()
        add_student.type("phone", data.SAMPLE_PHONE)
        assert "Enter the phone number" not in add_student.errors(), "Error stays after entering a valid phone"


# ---------------------------------------------------------------------------
# Creating a student. CHANGES DATA: opt-in only.
# ---------------------------------------------------------------------------
creates_data = pytest.mark.skipif(
    not (data.RUN_MUTATING_TESTS and data.NEW_STUDENT_PHONE and data.NEW_STUDENT_PARENT_PHONE),
    reason="Creates a student: set RUN_MUTATING_TESTS=true, STUDENTS_NEW_PHONE and STUDENTS_NEW_PARENT_PHONE",
)

# Shared by the tests below, which run in order: the first creates the student.
_created: dict[str, str] = {}


def _spaced(phone: str) -> str:
    return f"+91 {phone[:5]} {phone[5:]}"


def _need_created():
    if not _created:
        pytest.skip("No student was created")


@creates_data
class TestCreateStudent:
    def test_create_student(self, students_list, add_student):
        name = f"{data.NEW_STUDENT_NAME_PREFIX} {time.strftime('%Y%m%d%H%M%S')}"
        add_student.cancel()
        existing = students_list.search(data.NEW_STUDENT_PHONE).rows()
        assert not existing, (
            f"STUDENTS_NEW_PHONE is already used by {[r.eps_id for r in existing]}. Use an unused test number.")

        result = add_student.click_add_button().create(name, data.NEW_STUDENT_PHONE, data.NEW_STUDENT_PARENT_PHONE)
        assert result["closed"], f"Add student did not go through. Errors: {result['errors']}"

        rows = students_list.open(q=data.NEW_STUDENT_PHONE).wait_until_loaded().rows()
        assert [r.name for r in rows] == [name], f"Searching the new phone found {[(r.eps_id, r.name) for r in rows]}"
        _created.update(name=name, eps_id=rows[0].eps_id)

    def test_new_student_row_values(self, students_list):
        _need_created()
        row = students_list.search(_created["eps_id"]).rows()[0]
        assert row.name == _created["name"]
        assert row.phone == _spaced(data.NEW_STUDENT_PHONE)
        assert row.joined_at.date() == date.today(), f"Joined shows {row.joined}"
        assert row.referred == "No"
        assert row.lead_score == "0"

    def test_new_student_is_listed_first(self, students_list):
        _need_created()
        newest = [r.eps_id for r in students_list.rows()[:5]]
        assert _created["eps_id"] in newest, f"Newest students are {newest}; the new student isn't near the top"

    def test_new_student_profile(self, students_list):
        _need_created()
        profile = students_list.search(_created["eps_id"]).open_details(0)
        text = profile.visible("main").inner_text()
        assert profile.eps_id() == _created["eps_id"]
        assert _created["name"] in text
        assert _spaced(data.NEW_STUDENT_PHONE) in text, "Registered phone is not on the profile"
        assert _spaced(data.NEW_STUDENT_PARENT_PHONE) in text, "Parent phone is not on the profile"

    def test_same_phone_cannot_be_added_twice(self, students_list, add_student):
        _need_created()
        result = add_student.create(f"{_created['name']} duplicate", data.NEW_STUDENT_PHONE, data.NEW_STUDENT_PARENT_PHONE)
        assert not result["closed"], (
            f"A second student was created with phone {data.NEW_STUDENT_PHONE}. "
            "The same login number must not be used twice.")
        assert result["errors"], "The duplicate was refused but no reason was shown"
        add_student.cancel()
        assert len(students_list.open(q=data.NEW_STUDENT_PHONE).wait_until_loaded().rows()) == 1
