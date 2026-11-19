"""Tests for searching students on /students (v3).

Compared with the old Student Manager (/staff-dashboard/student/manager/) on
18 Nov 2026. v3 has no search on the home page, so this is where staff look a
student up.

All tests are read-only. Tests named ``test_bug_*`` check a known v3 bug: they
FAIL until it is fixed, and the message says what went wrong.

    BUG-SEARCH-1  The phone number exactly as the list shows it
                  ("+91 98765 43210") finds nobody. So do "+91XXXXXXXXXX",
                  "XXXXX XXXXX" and "0XXXXXXXXXX". Only bare digits work.
    BUG-SEARCH-2  Two spaces between first and last name find nobody.

Run:
    pytest test_case/test_home_student_search.py -v
"""

from __future__ import annotations

import re

import pytest

from page.home_search_student_page import HomeSearchStudentPage
from test_data import home_search_data as data

# Most checks search for a real student's name, kept out of the repository.
pytestmark = pytest.mark.skipif(
    not (data.SEARCH_FULL_NAME and data.SEARCH_PART_NAME),
    reason="Set HOME_SEARCH_FULL_NAME and HOME_SEARCH_PART_NAME (see test_data/private.py)",
)


@pytest.fixture
def student(home_search):
    """The test student's row, found by EPS ID."""
    home_search.search(data.SEARCH_EPS_ID)
    rows = [r for r in home_search.results() if r.eps_id == data.SEARCH_EPS_ID]
    assert rows, f"{data.SEARCH_EPS_ID} not found; set HOME_SEARCH_EPS to a student that exists"
    return rows[0]


def _assert_every_row_matches(page: HomeSearchStudentPage, term: str) -> None:
    rows = page.results()
    assert rows, f"No results for {term!r}"
    wrong = [f"{r.eps_id} {r.name}" for r in rows if not page.row_matches(r, term)]
    assert not wrong, f"Rows that don't contain {term!r} in any searchable column: {wrong[:5]}"


# ---------------------------------------------------------------------------
# The search box
# ---------------------------------------------------------------------------
class TestSearchBox:
    def test_label_and_placeholder(self, home_search):
        assert home_search.label_text() == HomeSearchStudentPage.LABEL
        assert home_search.placeholder() == HomeSearchStudentPage.PLACEHOLDER

    def test_screen_reader_name_is_the_label(self, home_search):
        assert home_search.accessible_name() == HomeSearchStudentPage.LABEL

    def test_starts_empty_with_everyone_listed(self, home_search):
        assert home_search.search_value() == ""
        assert not home_search.query_in_url()
        assert home_search.total() > 1000
        assert not home_search.has_clear_button()

    def test_clear_button_appears_with_text(self, home_search):
        home_search.search(data.SEARCH_PART_NAME)
        assert home_search.has_clear_button()

    def test_clear_shows_everyone_again(self, home_search):
        everyone = home_search.total()
        home_search.search(data.SEARCH_PART_NAME)
        assert home_search.total() < everyone
        home_search.clear()
        assert home_search.search_value() == ""
        assert home_search.total() == everyone
        assert not home_search.has_clear_button()


# ---------------------------------------------------------------------------
# Finding a student by each field the placeholder promises
# ---------------------------------------------------------------------------
class TestFindsStudent:
    @pytest.mark.parametrize("variant", ["as_is", "lower", "spaced", "leading_zero"])
    def test_by_eps_id(self, home_search, variant):
        number = data.SEARCH_EPS_ID[3:]
        term = {
            "as_is": data.SEARCH_EPS_ID,
            "lower": data.SEARCH_EPS_ID.lower(),
            "spaced": f"EPS {number}",
            "leading_zero": f"EPS0{number}",
        }[variant]
        home_search.search(term)
        assert home_search.eps_ids() == [data.SEARCH_EPS_ID], (
            f"Searching {term!r} should find exactly {data.SEARCH_EPS_ID}, got {home_search.eps_ids()[:5]}"
        )

    def test_by_eps_number_without_prefix(self, home_search):
        home_search.search(data.SEARCH_EPS_ID[3:])
        assert home_search.finds(data.SEARCH_EPS_ID)

    def test_by_full_name(self, home_search):
        home_search.search(data.SEARCH_FULL_NAME)
        assert home_search.eps_ids() == [data.SEARCH_EPS_ID]

    @pytest.mark.parametrize("case", [str.upper, str.lower, str.title])
    def test_name_ignores_case(self, home_search, case):
        home_search.search(case(data.SEARCH_FULL_NAME))
        assert home_search.finds(data.SEARCH_EPS_ID)

    def test_by_start_of_full_name(self, home_search):
        home_search.search(data.SEARCH_FULL_NAME[:-3])
        assert home_search.finds(data.SEARCH_EPS_ID)

    def test_by_part_of_name(self, home_search):
        home_search.search(data.SEARCH_PART_NAME)
        assert home_search.finds(data.SEARCH_EPS_ID)
        _assert_every_row_matches(home_search, data.SEARCH_PART_NAME)

    def test_by_ten_digit_phone(self, home_search, student):
        ten = student.phone_digits[-10:]
        home_search.search(ten)
        assert home_search.finds(data.SEARCH_EPS_ID)

    def test_by_phone_with_country_code_digits(self, home_search, student):
        home_search.search(student.phone_digits)  # 91XXXXXXXXXX
        assert home_search.finds(data.SEARCH_EPS_ID)

    def test_by_part_of_phone(self, home_search, student):
        part = student.phone_digits[-10:][:5]
        home_search.search(part)
        assert home_search.finds(data.SEARCH_EPS_ID) or home_search.total() > len(home_search.results())
        _assert_every_row_matches(home_search, part)

    def test_by_city(self, home_search):
        home_search.search(data.SEARCH_CITY)
        _assert_every_row_matches(home_search, data.SEARCH_CITY)

    def test_by_pincode(self, home_search):
        home_search.search(data.SEARCH_PINCODE)
        _assert_every_row_matches(home_search, data.SEARCH_PINCODE)


# ---------------------------------------------------------------------------
# Phone formats (BUG-SEARCH-1)
# ---------------------------------------------------------------------------
class TestPhoneFormats:
    def test_list_shows_phone_as_plus91_groups(self, student):
        assert re.fullmatch(r"\+91 \d{5} \d{5}", student.phone), student.phone

    def test_bug_phone_as_shown_in_the_list_finds_the_student(self, home_search, student):
        home_search.search(student.phone)
        assert home_search.finds(data.SEARCH_EPS_ID), (
            f"BUG-SEARCH-1: the list shows this student's phone as {student.phone!r}, but searching for "
            f"exactly that finds: {home_search.matching_text()!r}. Staff copy numbers in this format."
        )

    @pytest.mark.parametrize("fmt", ["+91XXXXXXXXXX", "XXXXX XXXXX", "0XXXXXXXXXX"])
    def test_bug_common_phone_formats_find_the_student(self, home_search, student, fmt):
        ten = student.phone_digits[-10:]
        term = {"+91XXXXXXXXXX": f"+91{ten}", "XXXXX XXXXX": f"{ten[:5]} {ten[5:]}", "0XXXXXXXXXX": f"0{ten}"}[fmt]
        home_search.search(term)
        assert home_search.finds(data.SEARCH_EPS_ID), (
            f"BUG-SEARCH-1: a phone written as {fmt} finds nobody ({home_search.matching_text()!r}); "
            f"only bare digits work. Search should ignore +, spaces and a leading 0."
        )


# ---------------------------------------------------------------------------
# What people type by accident
# ---------------------------------------------------------------------------
class TestTypingMistakes:
    def test_spaces_around_the_term_are_ignored(self, home_search):
        home_search.search(data.SEARCH_PART_NAME)
        expected = home_search.total()
        home_search.search(f"  {data.SEARCH_PART_NAME}  ")
        assert home_search.total() == expected

    def test_bug_double_space_inside_name_still_finds(self, home_search):
        first, _, last = data.SEARCH_FULL_NAME.partition(" ")
        home_search.search(f"{first}  {last}")
        assert home_search.finds(data.SEARCH_EPS_ID), (
            f"BUG-SEARCH-2: '{first}  {last}' (two spaces) finds nobody, "
            f"while '{data.SEARCH_FULL_NAME}' finds {data.SEARCH_EPS_ID}."
        )

    def test_last_typed_term_wins(self, home_search):
        """A slow search for one letter must not overwrite the newer one."""
        home_search.type_quickly("a", data.SEARCH_FULL_NAME)
        assert home_search.search_value() == data.SEARCH_FULL_NAME
        assert home_search.eps_ids() == [data.SEARCH_EPS_ID]

    def test_enter_keeps_the_results(self, home_search):
        home_search.search(data.SEARCH_FULL_NAME)
        home_search.press_enter_in_search()
        assert home_search.eps_ids() == [data.SEARCH_EPS_ID]


# ---------------------------------------------------------------------------
# No match, odd characters and links
# ---------------------------------------------------------------------------
class TestResults:
    def test_no_match_message_names_the_term(self, home_search):
        home_search.search(data.NO_MATCH_TERM)
        assert home_search.is_empty()
        assert data.NO_MATCH_TERM in home_search.empty_message()
        assert home_search.matching_text().startswith("No students matching")

    def test_match_count_says_matching(self, home_search):
        home_search.search(data.SEARCH_PART_NAME)
        first, last, total = home_search.showing()
        assert first == 1 and last == len(home_search.results()) and total >= last
        assert f"matching “{data.SEARCH_PART_NAME}”" in home_search.matching_text()

    @pytest.mark.parametrize("char", data.LIKE_WILDCARDS)
    def test_wildcards_are_plain_text(self, home_search, char):
        home_search.search(char)
        _assert_every_row_matches(home_search, char)

    def test_apostrophe_does_not_break_search(self, home_search):
        home_search.search("'")
        _assert_every_row_matches(home_search, "'")

    def test_html_is_shown_as_text(self, home_search):
        home_search.search(data.HTML_TERM)
        assert not home_search.table_has_html("b")
        assert data.HTML_TERM in home_search.matching_text()

    def test_search_term_is_in_url_and_survives_reload(self, home_search):
        home_search.search(data.SEARCH_FULL_NAME)
        assert home_search.query_in_url() == data.SEARCH_FULL_NAME
        home_search.page.reload()
        home_search.wait_until_loaded()
        assert home_search.search_value() == data.SEARCH_FULL_NAME
        assert home_search.eps_ids() == [data.SEARCH_EPS_ID]

    def test_shared_link_opens_the_search(self, home_search):
        home_search.open_search(data.SEARCH_FULL_NAME)
        assert home_search.search_value() == data.SEARCH_FULL_NAME
        assert home_search.eps_ids() == [data.SEARCH_EPS_ID]

    def test_result_opens_the_right_student(self, home_search):
        home_search.search(data.SEARCH_FULL_NAME)
        profile = home_search.open_details(0)
        assert profile.eps_id() == data.SEARCH_EPS_ID
