"""Tests for Staff (/staff): the list, search, role filter, sorting and the
Add staff dialog. Compared with the old Staff Manager
(/staff-dashboard/staff/manager/) on 18 Nov 2026.

Read-only by default. The Add staff checks always leave Name empty, so the
form is rejected and nothing is created. Checks that type into the Password
box run only when STAFF_FORM_DUMMY_PASSWORD is set (any dummy value).
TestCreate really creates staff logins and runs only with
RUN_MUTATING_TESTS=true and STAFF_CREATE_PASSWORD.

Tests named ``test_bug_*`` check a known v3 bug and FAIL until it is fixed:

    BUG-STAFF-1  After a rejected submit the cursor goes to the last field
                 (Password), not the first one with an error (Name).
    BUG-STAFF-2  A username with spaces (or a single letter) is accepted.
    BUG-STAFF-3  The phone number 0000000000 is accepted.
    BUG-STAFF-4  A password of only spaces is accepted.
    BUG-STAFF-5  Sorting "Joined on" oldest first lists staff without a join
                 date (—) first.

Run:
    pytest test_case/test_staff.py -v
"""

from __future__ import annotations

import re
from datetime import datetime

import pytest

from page.staff_page import FORM_ROLES, AddStaffDialog, StaffPage
from test_data import staff_data as data

needs_known_staff = pytest.mark.skipif(
    not (data.KNOWN_NAME and data.KNOWN_USERNAME),
    reason="Set STAFF_KNOWN_NAME and STAFF_KNOWN_USERNAME (see test_data/private.py)",
)

needs_dummy_password = pytest.mark.skipif(
    not data.FORM_DUMMY_PASSWORD, reason="Types into the Password box: set STAFF_FORM_DUMMY_PASSWORD"
)


def _natural(text: str) -> list:
    """Sort key that compares numbers inside text as numbers (EP001 < EP0009 < EP053)."""
    return [int(part) if part.isdigit() else part for part in re.split(r"(\d+)", text.lower())]


def _is_sorted(values: list[str], reverse: bool = False) -> bool:
    """Sorted A-Z ignoring case, either as plain text or with numbers compared as numbers."""
    return any(values == sorted(values, key=key, reverse=reverse) for key in (str.lower, _natural))


def _created(text: str) -> datetime:
    return datetime.strptime(text, "%d %b %Y, %I:%M %p")


# ---------------------------------------------------------------------------
# The list
# ---------------------------------------------------------------------------
class TestList:
    def test_columns(self, staff_list):
        assert staff_list.column_headers() == StaffPage.EXPECTED_COLUMNS

    def test_sortable_columns(self, staff_list):
        assert staff_list.sortable_columns() == StaffPage.SORTABLE

    def test_newest_first_by_default(self, staff_list):
        assert staff_list.sort_state() == {"CREATED": "descending"}
        created = [_created(c) for c in staff_list.column("CREATED")]
        assert created == sorted(created, reverse=True)

    def test_total_and_first_page(self, staff_list):
        assert staff_list.total() >= data.TOTAL_STAFF_MIN
        assert len(staff_list.rows()) == 50

    def test_every_row_has_actions(self, staff_list):
        for row in staff_list.rows()[:10]:
            name = row["NAME"]
            assert row["__actions"] == [f"Edit {name}", f"Telegram for {name}", f"Log in as {name}"], row

    def test_emp_id_format_or_dash(self, staff_list):
        bad = [r["EMP ID"] for r in staff_list.rows() if r["EMP ID"] != "—" and not re.fullmatch(r"[A-Za-z]+\d+", r["EMP ID"])]
        assert not bad, f"EMP IDs not like EP053: {bad}"


# ---------------------------------------------------------------------------
# Search
# ---------------------------------------------------------------------------
class TestSearch:
    @needs_known_staff
    @pytest.mark.parametrize("field", ["KNOWN_ID", "KNOWN_NAME", "KNOWN_EMP_ID", "KNOWN_USERNAME"])
    def test_finds_by_each_field(self, staff_list, field):
        staff_list.search(getattr(data, field))
        assert data.KNOWN_ID in staff_list.column("ID")

    @needs_known_staff
    @pytest.mark.parametrize("term", [data.KNOWN_EMP_ID.lower(), data.KNOWN_NAME.upper()])
    def test_ignores_case(self, staff_list, term):
        staff_list.search(term)
        assert data.KNOWN_ID in staff_list.column("ID")

    def test_ignores_spaces_around(self, staff_list):
        staff_list.search(data.PART_NAME)
        expected = staff_list.total()
        staff_list.search(f"  {data.PART_NAME}  ")
        assert staff_list.total() == expected

    def test_every_result_matches(self, staff_list):
        staff_list.search(data.PART_NAME)
        needle = data.PART_NAME.lower()
        wrong = [r["NAME"] for r in staff_list.rows()
                 if not any(needle in r[c].lower() for c in ("ID", "NAME", "EMP ID", "USERNAME"))]
        assert not wrong, wrong

    def test_no_match_message(self, staff_list):
        staff_list.search(data.NO_MATCH)
        assert staff_list.is_empty()
        assert staff_list.empty_message() == "No staff match these filters."
        assert staff_list.live_text().startswith("No staff matching")

    def test_search_in_url_and_survives_reload(self, staff_list):
        staff_list.search(data.KNOWN_EMP_ID)
        assert staff_list.query_params().get("q") == data.KNOWN_EMP_ID
        staff_list.page.reload()
        staff_list.wait_until_loaded()
        assert staff_list.search_value() == data.KNOWN_EMP_ID
        assert staff_list.column("ID") == [data.KNOWN_ID]

    def test_clearing_shows_everyone(self, staff_list):
        everyone = staff_list.total()
        staff_list.search(data.PART_NAME)
        staff_list.search("")
        assert staff_list.total() == everyone

    def test_html_is_text(self, staff_list):
        staff_list.search("<b>x</b>")
        assert not staff_list.exists("main table b, main [aria-live] b")


# ---------------------------------------------------------------------------
# Role filter
# ---------------------------------------------------------------------------
class TestRoleFilter:
    def test_starts_on_all_roles(self, staff_list):
        assert staff_list.role_filter_label() == "All roles"

    def test_lists_every_role_that_has_staff(self, staff_list):
        assert sorted(staff_list.role_options()) == sorted(data.ROLE_COUNTS)

    @pytest.mark.parametrize("role", ["Mentor", "Sales Team", "Teacher", "Admin"])
    def test_shows_only_that_role(self, staff_list, role):
        staff_list.toggle_roles(role)
        assert staff_list.query_params().get("roles")
        assert set(staff_list.column("ROLE")) == {role}
        assert staff_list.total() == data.ROLE_COUNTS[role]

    def test_two_roles_show_both(self, staff_list):
        staff_list.toggle_roles("Finance", "Admission Manager")
        assert set(staff_list.column("ROLE")) == {"Finance", "Admission Manager"}
        assert staff_list.total() == data.ROLE_COUNTS["Finance"] + data.ROLE_COUNTS["Admission Manager"]

    def test_role_counts_add_up_to_total(self, staff_list):
        assert sum(data.ROLE_COUNTS.values()) == staff_list.total()

    @needs_known_staff
    def test_filter_and_search_combine(self, staff_list):
        staff_list.toggle_roles(data.KNOWN_ROLE)
        staff_list.search(data.KNOWN_NAME)
        assert data.KNOWN_ID in staff_list.column("ID")
        assert set(staff_list.column("ROLE")) == {data.KNOWN_ROLE}

    def test_filter_survives_reload(self, staff_list):
        staff_list.toggle_roles("Mentor")
        roles = staff_list.query_params().get("roles")
        staff_list.page.reload()
        staff_list.wait_until_loaded()
        assert staff_list.query_params().get("roles") == roles
        assert set(staff_list.column("ROLE")) == {"Mentor"}


# ---------------------------------------------------------------------------
# Sorting
# ---------------------------------------------------------------------------
class TestSort:
    @pytest.mark.parametrize("column", ["NAME", "EMP ID", "USERNAME", "ROLE"])
    def test_text_columns_sort_both_ways(self, staff_list, column):
        staff_list.sort_by(column)
        assert staff_list.sort_state() == {column: "ascending"}
        assert staff_list.query_params().get("sort") == StaffPage.SORT_PARAM[column]
        values = [v for v in staff_list.column(column) if v != "—"]
        assert _is_sorted(values), values[:10]
        staff_list.sort_by(column)
        assert staff_list.sort_state() == {column: "descending"}
        values = [v for v in staff_list.column(column) if v != "—"]
        assert _is_sorted(values, reverse=True), values[:10]

    def test_created_oldest_first(self, staff_list):
        staff_list.sort_by("CREATED")
        created = [_created(c) for c in staff_list.column("CREATED")]
        assert created == sorted(created)

    def test_bug_joined_oldest_first_puts_real_dates_first(self, staff_list):
        staff_list.sort_by("JOINED ON")
        if staff_list.sort_state().get("JOINED ON") != "ascending":
            staff_list.sort_by("JOINED ON")
        first = staff_list.column("JOINED ON")[:5]
        assert "—" not in first, (
            f"BUG-STAFF-5: oldest-first by Joined on starts with staff who have no join date: {first}"
        )


# ---------------------------------------------------------------------------
# Add staff dialog (never submitted with a name)
# ---------------------------------------------------------------------------
@pytest.fixture
def add_form(staff_list) -> AddStaffDialog:
    return staff_list.open_add_dialog()


class TestAddStaffForm:
    def test_opens_with_url_and_title(self, staff_list, add_form):
        assert staff_list.query_params().get("add") == "true"
        assert add_form.title() == "Add staff"
        assert add_form.description() == "Create a login for a new staff member."

    def test_fields(self, add_form):
        labels = " ".join(add_form.labels())
        for label in ("Name", "Username", "Phone number", "EMP ID", "Joined", "Role", "Password"):
            assert label in labels, add_form.labels()
        assert add_form.input_type("password") == "password"
        assert add_form.input_type("phone") == "tel"

    def test_role_choices_match_old_dashboard(self, add_form):
        assert add_form.role_options() == FORM_ROLES

    def test_groups_wait_for_a_role(self, add_form):
        assert AddStaffDialog.GROUPS_HINT in add_form.text()

    def test_choosing_a_role_shows_its_groups(self, add_form):
        add_form.choose_role("Sales Team")
        assert AddStaffDialog.GROUPS_HINT not in add_form.text()

    def test_empty_form_lists_every_problem(self, add_form):
        assert add_form.submit_without_name() == AddStaffDialog.EMPTY_FORM_ERRORS
        assert sorted(add_form.invalid_fields()) == sorted(["name", "username", "phone", "emp_id", "role", "password"])

    def test_bug_cursor_goes_to_first_problem(self, add_form):
        add_form.submit_without_name()
        assert add_form.focused_field() == "name", (
            f"BUG-STAFF-1: after a rejected submit the cursor is in #{add_form.focused_field()}, "
            "not in Name, the first field with an error"
        )

    @pytest.mark.parametrize("phone, message", [
        ("abcdefghij", "Use digits only (spaces, + and - are fine)"),
        ("12345", "Phone must have 10 to 15 digits, country code included"),
        ("98765432101234567890123", "Phone must have 10 to 15 digits, country code included"),
    ])
    def test_bad_phone_is_rejected(self, add_form, phone, message):
        add_form.type("phone", phone)
        add_form.submit_without_name()
        assert add_form.error_for("phone") == message

    def test_good_phone_formats_pass(self, add_form):
        add_form.type("phone", "+91 98765 43210")
        add_form.submit_without_name()
        assert add_form.error_for("phone") == ""

    def test_emp_id_must_look_like_ep053(self, add_form):
        add_form.type("emp_id", "<b>x</b>")
        add_form.submit_without_name()
        assert add_form.error_for("emp_id") == "Letters followed by digits, like EP053"

    @pytest.mark.parametrize("field", ["username", "emp_id"])
    def test_spaces_only_count_as_empty(self, add_form, field):
        add_form.type(field, "   ")
        add_form.submit_without_name()
        assert add_form.error_for(field), f"{field} of only spaces was accepted"

    @pytest.mark.parametrize("username", ["user name with space", "a"])
    def test_bug_unusable_username_is_rejected(self, add_form, username):
        add_form.type("username", username)
        add_form.submit_without_name()
        assert add_form.error_for("username"), (
            f"BUG-STAFF-2: username {username!r} is accepted; it should be refused "
            "(no spaces, sensible length, usually an email address)"
        )

    def test_bug_all_zero_phone_is_rejected(self, add_form):
        add_form.type("phone", "0000000000")
        add_form.submit_without_name()
        assert add_form.error_for("phone"), "BUG-STAFF-3: phone 0000000000 is accepted"

    @needs_dummy_password
    def test_short_password_is_rejected(self, add_form):
        add_form.type("password", data.FORM_DUMMY_PASSWORD[:7])
        add_form.submit_without_name()
        assert add_form.error_for("password") == "Use at least 8 characters"

    @needs_dummy_password
    def test_bug_spaces_only_password_is_rejected(self, add_form):
        add_form.type("password", " " * 8)
        add_form.submit_without_name()
        assert add_form.error_for("password"), "BUG-STAFF-4: a password of 8 spaces is accepted"

    @needs_dummy_password
    def test_show_password_toggles(self, add_form):
        add_form.type("password", data.FORM_DUMMY_PASSWORD)
        add_form.toggle_show_password()
        assert add_form.input_type("password") == "text"
        add_form.toggle_show_password()
        assert add_form.input_type("password") == "password"

    @pytest.mark.parametrize("how", ["cancel", "close_with_escape"])
    def test_closing_clears_url_and_creates_nothing(self, staff_list, how):
        before = staff_list.total()
        form = staff_list.open_add_dialog()
        form.type("username", "qa-not-saved")
        getattr(form, how)()
        assert "add" not in staff_list.query_params()
        assert staff_list.total() == before

    def test_reopening_starts_empty(self, staff_list):
        form = staff_list.open_add_dialog()
        form.type("username", "qa-not-saved")
        form.cancel()
        form = staff_list.open_add_dialog()
        assert form.value("username") == ""


# ---------------------------------------------------------------------------
# Creating staff. CHANGES DATA: opt-in. Creates up to 3 "QA Test Staff" logins.
# ---------------------------------------------------------------------------
@pytest.mark.mutating
@pytest.mark.skipif(not (data.RUN_MUTATING_TESTS and data.CREATE_PASSWORD),
                    reason="Creates staff logins: set RUN_MUTATING_TESTS=true and STAFF_CREATE_PASSWORD")
class TestCreate:
    def test_1_valid_staff_is_created_and_listed(self, staff_list):
        result = staff_list.open_add_dialog().create(
            data.TEST_NAME, data.TEST_USERNAME, data.TEST_PHONE, data.TEST_EMP_ID, data.TEST_ROLE, data.CREATE_PASSWORD)
        assert result["closed"], result
        staff_list.search(data.TEST_EMP_ID)
        rows = staff_list.rows()
        assert [r["NAME"] for r in rows] == [data.TEST_NAME]
        assert rows[0]["USERNAME"] == data.TEST_USERNAME and rows[0]["ROLE"] == data.TEST_ROLE

    def test_2_duplicate_emp_id_is_refused(self, staff_list):
        before = staff_list.total()
        result = staff_list.open_add_dialog().create(
            data.TEST_NAME + " dup", data.TEST_USERNAME + ".dup", data.TEST_PHONE, data.TEST_EMP_ID,
            data.TEST_ROLE, data.CREATE_PASSWORD)
        assert not result["closed"] and result["errors"], (
            f"Duplicate EMP ID {data.TEST_EMP_ID} was accepted: {result}"
        )
        staff_list.press_escape()
        assert staff_list.total() == before

    def test_3_username_differing_only_in_case_is_refused(self, staff_list):
        before = staff_list.total()
        result = staff_list.open_add_dialog().create(
            data.TEST_NAME + " case", data.TEST_USERNAME.upper(), data.TEST_PHONE, data.TEST_EMP_ID + "9",
            data.TEST_ROLE, data.CREATE_PASSWORD)
        assert not result["closed"] and result["errors"], (
            f"Username {data.TEST_USERNAME.upper()!r} was accepted although {data.TEST_USERNAME!r} exists "
            f"(5 such pairs already exist in the data): {result}"
        )
        staff_list.press_escape()
        assert staff_list.total() == before
