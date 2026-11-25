"""Tests for Enrolments > Joined Today (/enrolments/joined-today).

Checked by hand on develop.staff-dashboard-v3.pages.dev on 25 Nov 2026: a new
student (Add student -> Add Enrolment -> offline payment) showed on Joined
Today once the enrolment was Active, and not while it was Pending.

Read-only by default. TestEndToEnd creates a student, an enrolment and a
payment and runs only with RUN_MUTATING_TESTS=true.

Tests named ``test_bug_*`` check a known v3 bug and FAIL until it is fixed:

    BUG-JT-1  The list request takes 7-47 s on the dev server; the page gives
              up after 15 s and retries silently, so it can stay on
              "Loading results…" with no error and no retry button.
    BUG-JT-2  Searching a phone as the list shows it ("+91 64586 47614")
              finds nothing; only bare digits work.
    BUG-JT-3  The heading stays "Joined Today" when another day is picked.
    BUG-JT-4  A future date in the URL is accepted ("No enrolments were
              activated on 1 Dec 2026."), though the picker disables it.
    BUG-JT-5  No column shows the default sort.
    BUG-JT-6  Export CSV writes phones as bare numbers (916458647614), which
              Excel turns into 9.16459E+11.

Run:
    pytest test_case/test_joined_today.py -v
    RUN_MUTATING_TESTS=true pytest test_case/test_joined_today.py::TestEndToEnd -v
"""

from __future__ import annotations

import random
import re
import struct
import zlib
from datetime import date

import pytest

from page.add_enrolment_page import AddEnrolmentPage
from page.add_student_page import AddStudentPage
from page.joined_today_page import EnrolmentPaymentsPage, JoinedTodayPage, parse_created, parse_day, rupees
from page.students_page import StudentsPage
from test_data import joined_today_data as data


@pytest.fixture
def today_list(joined_on) -> JoinedTodayPage:
    return joined_on()


@pytest.fixture
def past_list(joined_on) -> JoinedTodayPage:
    page = joined_on(date=data.PAST_DAY.isoformat())
    if not page.rows():
        pytest.skip(f"No activations on {data.PAST_DAY}; set JOINED_PAST_DAY to a day with some")
    return page


def _digits(text: str) -> str:
    return re.sub(r"\D", "", text)


# ---------------------------------------------------------------------------
# Page
# ---------------------------------------------------------------------------
class TestPage:
    def test_heading_description_and_title(self, today_list):
        assert today_list.heading() == "Joined Today"
        assert today_list.description() == "Premium enrolments activated on a day, today unless you pick another."
        assert today_list.page.title().startswith("Joined Today")

    def test_columns(self, today_list):
        assert today_list.column_headers() == JoinedTodayPage.EXPECTED_COLUMNS
        assert today_list.sortable_columns() == JoinedTodayPage.SORTABLE

    def test_defaults_to_today(self, today_list):
        assert today_list.date_label() == "Activated today"
        rows = today_list.rows()
        assert all(parse_day(r["activation"]) == date.today() for r in rows), [r["activation"] for r in rows]

    def test_bug_list_loads_within_the_page_limit(self, today_list):
        seconds = today_list.time_list_request()
        assert seconds < JoinedTodayPage.CLIENT_LIMIT, (
            f"BUG-JT-1: the list request took {seconds:.1f} s; the page gives up after "
            f"{JoinedTodayPage.CLIENT_LIMIT} s and keeps showing 'Loading results…'"
        )

    def test_bug_default_sort_is_shown(self, today_list):
        assert today_list.sort_state(), "BUG-JT-5: no column shows how the list is sorted by default"


# ---------------------------------------------------------------------------
# Rows
# ---------------------------------------------------------------------------
class TestRows:
    def test_every_row_is_from_the_chosen_day(self, past_list):
        days = {parse_day(r["activation"]) for r in past_list.all_rows()}
        assert days == {data.PAST_DAY}

    def test_created_not_after_activation(self, past_list):
        late = [r["name"] for r in past_list.all_rows() if parse_created(r["created"]).date() > parse_day(r["activation"])]
        assert not late, f"Created after their activation day: {late}"

    def test_every_row_has_name_phone_batch_and_link(self, past_list):
        for r in past_list.all_rows():
            assert r["name"] and r["batch"], r
            assert re.fullmatch(r"\+91 \d{5} \d{5}", r["phone"]), r["phone"]
            assert r["details_label"] == f"Details of {r['name']}"

    def test_received_never_more_than_payable(self, past_list):
        bad = [(r["name"], r["fee"], r["discount"], r["received"]) for r in past_list.all_rows()
               if rupees(r["received"]) > rupees(r["fee"]) - rupees(r["discount"])]
        assert not bad, f"Received more than fee - discount: {bad}"

    def test_amounts_are_not_negative(self, past_list):
        for r in past_list.all_rows():
            assert min(rupees(r["fee"]), rupees(r["discount"]), rupees(r["received"])) >= 0, r

    def test_total_matches_rows(self, past_list):
        assert len(past_list.all_rows()) == past_list.total()

    def test_details_opens_the_student(self, past_list, open_student):
        row = past_list.rows()[0]
        student = open_student(row["student_id"])
        assert student.eps_id() == f"EPS{row['student_id']}"


# ---------------------------------------------------------------------------
# Search
# ---------------------------------------------------------------------------
class TestSearch:
    def test_by_name_any_case(self, past_list):
        name = past_list.rows()[0]["name"]
        past_list.search(name.upper())
        assert name in [r["name"] for r in past_list.rows()]
        assert past_list.query_params().get("q") == name.upper()

    def test_by_phone_digits(self, past_list):
        row = past_list.rows()[0]
        past_list.search(_digits(row["phone"])[-10:])
        assert row["student_id"] in [r["student_id"] for r in past_list.rows()]

    def test_bug_by_phone_as_shown(self, past_list):
        row = past_list.rows()[0]
        past_list.search(row["phone"])
        assert row["student_id"] in [r["student_id"] for r in past_list.rows()], (
            f"BUG-JT-2: searching the phone exactly as shown ({row['phone']!r}) finds nothing"
        )

    def test_every_result_matches(self, past_list):
        term = past_list.rows()[0]["name"].split()[0].lower()
        past_list.search(term)
        assert all(term in r["name"].lower() for r in past_list.rows())

    def test_no_match_message_names_term_and_day(self, past_list):
        past_list.search(data.NO_MATCH)
        assert past_list.is_empty()
        assert past_list.empty_message() == f"No enrolments match “{data.NO_MATCH}” on {data.PAST_DAY:%-d %b %Y}."

    def test_search_survives_reload(self, past_list):
        name = past_list.rows()[0]["name"]
        past_list.search(name)
        past_list.page.reload()
        past_list.wait_until_loaded()
        assert past_list.visible(JoinedTodayPage.SEARCH).input_value() == name
        assert name in [r["name"] for r in past_list.rows()]


# ---------------------------------------------------------------------------
# Day picker and URL
# ---------------------------------------------------------------------------
class TestDays:
    def test_future_days_are_disabled_in_the_picker(self, today_list):
        today_list.open_calendar()
        later = date.today().replace(day=min(date.today().day + 1, 28)) if date.today().day < 28 else None
        if later and later > date.today():
            assert today_list.day_enabled(later) is False
        assert today_list.day_enabled(date.today()) is True
        today_list.press_escape()

    def test_picking_a_day_updates_label_and_url(self, today_list):
        if data.PAST_DAY.month != date.today().month or data.PAST_DAY.year != date.today().year:
            pytest.skip("PAST_DAY is not in this month's calendar view")
        today_list.pick_day(data.PAST_DAY)
        assert today_list.query_params().get("date") == data.PAST_DAY.isoformat()
        assert data.PAST_DAY.strftime("%-d %b %Y") in today_list.date_label() or "yesterday" in today_list.date_label()

    def test_day_from_url(self, past_list):
        assert past_list.query_params().get("date") == data.PAST_DAY.isoformat()

    def test_invalid_date_falls_back_to_today(self, joined_on):
        page = joined_on(date="abc")
        assert page.date_label() == "Activated today"

    def test_bug_heading_follows_the_day(self, past_list):
        heading = past_list.heading()
        assert heading != "Joined Today", (
            f"BUG-JT-3: showing {data.PAST_DAY} ({past_list.date_label()!r}) but the heading still says {heading!r}"
        )

    def test_bug_future_date_in_url_is_refused(self, joined_on):
        page = joined_on(date=data.FUTURE_DAY.isoformat())
        assert page.date_label() == "Activated today", (
            f"BUG-JT-4: ?date={data.FUTURE_DAY} is accepted ({page.date_label()!r}, "
            f"{page.empty_message()!r}) although the picker disables future days"
        )


# ---------------------------------------------------------------------------
# Sorting
# ---------------------------------------------------------------------------
class TestSort:
    def test_fee_both_ways(self, past_list):
        past_list.sort_by("FEE")
        assert past_list.query_params().get("sort") == "fee"
        fees = [rupees(r["fee"]) for r in past_list.all_rows()]
        expected = sorted(fees, reverse=past_list.query_params().get("dir") == "desc")
        assert fees == expected
        past_list.sort_by("FEE")
        fees = [rupees(r["fee"]) for r in past_list.all_rows()]
        assert fees == sorted(fees, reverse=past_list.query_params().get("dir") == "desc")

    @pytest.mark.parametrize("column, key", [("NAME", "name"), ("BATCH", "batch")])
    def test_text_columns(self, past_list, column, key):
        past_list.sort_by(column)
        values = [r[key].lower() for r in past_list.all_rows()]
        descending = past_list.query_params().get("dir") == "desc"
        assert values == sorted(values, reverse=descending)

    def test_created_date(self, past_list):
        past_list.sort_by("CREATED DATE")
        times = [parse_created(r["created"]) for r in past_list.all_rows()]
        assert times == sorted(times, reverse=past_list.query_params().get("dir") == "desc")


# ---------------------------------------------------------------------------
# Export CSV (downloads a file into pytest's tmp_path)
# ---------------------------------------------------------------------------
class TestExport:
    def test_export_matches_the_list(self, past_list, tmp_path):
        rows = past_list.all_rows()
        csv_file = past_list.export_csv(str(tmp_path))
        assert csv_file["filename"] == f"joined-{data.PAST_DAY.isoformat()}.csv"
        assert csv_file["header"] == JoinedTodayPage.CSV_COLUMNS
        assert [c[2] for c in csv_file["rows"]] == [r["name"] for r in rows]
        assert "CSV downloaded." in csv_file["toasts"]

    def test_export_amounts_match(self, past_list, tmp_path):
        rows = {r["name"] + r["batch"]: r for r in past_list.all_rows()}
        for line in past_list.export_csv(str(tmp_path))["rows"]:
            r = rows[line[2] + line[4]]
            assert (int(line[5]), int(line[6]), int(line[7])) == (rupees(r["fee"]), rupees(r["discount"]), rupees(r["received"]))

    def test_export_follows_search(self, past_list, tmp_path):
        name = past_list.rows()[0]["name"]
        past_list.search(name)
        names = {c[2] for c in past_list.export_csv(str(tmp_path))["rows"]}
        assert names == {r["name"] for r in past_list.rows()}

    def test_export_has_utf8_bom_for_excel(self, past_list, tmp_path):
        assert past_list.export_csv(str(tmp_path))["bom"]

    def test_bug_phone_is_text_in_csv(self, past_list, tmp_path):
        phones = [c[3] for c in past_list.export_csv(str(tmp_path))["rows"]]
        bare = [p for p in phones if re.fullmatch(r"\d{11,}", p)]
        assert not bare, (
            f"BUG-JT-6: phones are written as bare numbers {bare[:2]}; Excel shows them as 9.1E+11. "
            "Write them as text (e.g. '+91 98765 43210')."
        )


# ---------------------------------------------------------------------------
# End to end. CREATES a student, an enrolment and a payment: opt-in only.
# ---------------------------------------------------------------------------
def _blank_png(path) -> str:
    """A 1x1 white PNG, used as the offline-payment screenshot."""
    def chunk(kind: bytes, payload: bytes) -> bytes:
        return struct.pack(">I", len(payload)) + kind + payload + struct.pack(">I", zlib.crc32(kind + payload) & 0xFFFFFFFF)
    png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(b"\x00\xff\xff\xff")) + chunk(b"IEND", b""))
    path.write_bytes(png)
    return str(path)


@pytest.mark.mutating
@pytest.mark.skipif(not data.RUN_MUTATING_TESTS, reason="Creates a student, enrolment and payment: set RUN_MUTATING_TESTS=true")
class TestEndToEnd:
    def test_paid_enrolment_shows_on_joined_today(self, students_list, open_student, joined_on, staff_session, settings, tmp_path):
        page = staff_session.page
        # 1. A phone number nobody has yet.
        for _ in range(5):
            phone = random.choice("6789") + "".join(random.choice("0123456789") for _ in range(9))
            if students_list.search(phone).is_empty():
                break
        parent = str(int(phone) + 1)[-10:]
        result = AddStudentPage(page, settings.base_url, settings.timeout).click_add_button().create(data.E2E_NAME, phone, parent)
        assert result["closed"] or "Student added." in result["toasts"], result
        student_id = StudentsPage(page, settings.base_url, settings.timeout).open(q=phone).wait_until_loaded().rows()[0].student_id

        # 2. Enrol (Pending until paid) - not on Joined Today yet.
        open_student(student_id)
        form = AddEnrolmentPage(page, settings.timeout, settings.base_url).open_dialog()
        form.choose_course(course=data.E2E_COURSE, batch=data.E2E_BATCH)
        form.review()
        assert "Enrolment added" in form.confirm()
        assert not joined_on(q=phone).rows_for(student_id), "A Pending enrolment is listed on Joined Today"

        # 3. Pay the first payment offline -> Active.
        details = open_student(student_id)
        details.visible(f"main button[aria-label='Actions for {data.E2E_BATCH}']").click()
        href = details.visible("[role='menuitem'][href$='/payments']").get_attribute("href")
        details.press_escape()
        enrolment_id = href.rstrip("/").split("/")[-2]
        payments = EnrolmentPaymentsPage(page, settings.base_url, settings.timeout).open(enrolment_id)
        assert "Payment added" in payments.add_offline_payment(_blank_png(tmp_path / "qa-payment.png"))
        payments.wait_until(lambda: payments.summary().get("Enrolment") == "Active", "Enrolment did not become Active")

        # 4. Listed on Joined Today with the right amounts.
        rows = joined_on(q=phone).rows_for(student_id)
        assert len(rows) == 1, rows
        row = rows[0]
        assert parse_day(row["activation"]) == date.today()
        assert row["batch"] == data.E2E_BATCH
        assert rupees(row["fee"]) == data.E2E_FEE and rupees(row["received"]) == data.E2E_FEE
