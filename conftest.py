"""Shared pytest fixtures (Playwright)."""

from __future__ import annotations

import os

import pytest
from playwright.sync_api import sync_playwright

from page.add_enrolment_page import AddEnrolmentPage
from page.add_exam_registration_page import AddExamRegistrationPage
from page.add_student_page import AddStudentPage
from page.base_page import LoginFailed
from page.delete_student_page import DeleteStudentPage
from page.home_search_student_page import HomeSearchStudentPage
from page.update_remarks_page import UpdateRemarksPage
from page.staff_page import StaffPage
from page.attended_exam_page import AttendedExamPage
from page.student_activity_page import StudentActivityPage
from page.referrals_page import ReferralsPage
from page.staff_activity_page import StaffActivityPage
from page.bulk_open_page import BulkOpenPage
from page.mentor_bulk_update_page import MentorBulkUpdatePage
from page.discontinue_enrolment_page import DiscontinuedListPage, DiscontinueEnrolmentPage
from page.joined_today_page import JoinedTodayPage
from page.course_mentor_pool_page import CourseMentorPoolPage
from page.merge_mentors_page import MergeMentorsPage
from page.multi_mentor_students_page import MultiMentorStudentsPage
from page.non_mentor_students_page import NonMentorStudentsPage
from page.pay_page import EnrolmentPaymentsPage, PayPage
from page.temp_students_page import TempStudentDetailsPage, TempStudentsPage
from page.mentor_auto_assign_page import AutoAssignPage
from page.refund_details_page import RefundDetailsPage
from page.refund_requests_page import RefundRequestDetailsPage, RefundRequestsPage
from page.student_details_page import StudentDetailsPage
from page.students_page import StudentsPage
from utils.browser_factory import VIEWPORT, launch_browser
from utils.config import config


_SMOKE_WORDS = ("heading", "title", "TestPage", "loads")


def pytest_collection_modifyitems(config, items):
    """Tag tests for CI: ``known_bug`` for every test_bug_* (fails until v3 is fixed)
    and ``smoke`` for a quick check of every page: each file's first test plus its
    page / heading / title tests."""
    first_seen: set[str] = set()
    for item in items:
        if item.name.startswith("test_bug_"):
            item.add_marker(pytest.mark.known_bug)
            continue
        if item.get_closest_marker("mutating"):
            continue
        path = str(item.path)
        if path not in first_seen or any(w in item.nodeid for w in _SMOKE_WORDS):
            item.add_marker(pytest.mark.smoke)
        first_seen.add(path)


@pytest.fixture(scope="session")
def settings():
    return config


@pytest.fixture(scope="session")
def playwright_instance():
    with sync_playwright() as playwright:
        yield playwright


@pytest.fixture(scope="session")
def browser(playwright_instance, settings):
    browser = launch_browser(playwright_instance, settings)
    yield browser
    browser.close()


def _new_page(browser, settings, use_saved_login=False):
    state = settings.auth_state if use_saved_login and os.path.exists(settings.auth_state) else None
    context = browser.new_context(viewport=VIEWPORT, storage_state=state)
    context.set_default_timeout(settings.timeout * 1000)
    page = context.new_page()
    page.on("dialog", lambda dialog: dialog.accept())  # e.g. a "leave page?" prompt
    return page


@pytest.fixture
def driver(browser, settings):
    """A fresh page for tests that don't share the staff login."""
    page = _new_page(browser, settings)
    yield page
    page.context.close()


# ---------------------------------------------------------------------------
# One page and one login shared by every staff dashboard test
# ---------------------------------------------------------------------------
class _Session:
    def __init__(self, page):
        self.page = page
        self.login_count = 0


@pytest.fixture(scope="session")
def staff_session(browser, settings):
    session = _Session(_new_page(browser, settings, use_saved_login=True))
    yield session
    print(f"\nStaff dashboard logins this run: {session.login_count}")
    session.page.context.close()


@pytest.fixture
def staff_browser(staff_session):
    """The shared Playwright page."""
    return staff_session.page


def _reset(page) -> None:
    """Undo what the previous test changed: viewport size and extra tabs."""
    page.set_viewport_size(VIEWPORT)
    for other in page.context.pages:
        if other is not page:
            other.close()


def _save_login(page, settings) -> None:
    """Keep the session so the next run doesn't need to log in."""
    os.makedirs(os.path.dirname(settings.auth_state) or ".", exist_ok=True)
    page.context.storage_state(path=settings.auth_state)
    os.chmod(settings.auth_state, 0o600)


def _log_in_if_asked(page_object, ready_selector, settings, session) -> None:
    """Log in if the app asks. A wrong password stops the whole run at once,
    instead of every test waiting for the login to time out."""
    try:
        if page_object.ensure_logged_in(ready_selector, settings.username, settings.password):
            session.login_count += 1
            _save_login(page_object.page, settings)
    except (LoginFailed, RuntimeError) as error:
        pytest.exit(str(error), returncode=1)


def _open(page_object, url, ready_selector, settings, session):
    """Open ``url``, log in if needed and come back to ``url``."""
    page_object.open_url(url)
    _log_in_if_asked(page_object, ready_selector, settings, session)
    if page_object.page.url.rstrip("/") != url.rstrip("/"):
        page_object.open_url(url)


@pytest.fixture
def refund_list(staff_session, settings):
    """Refund requests list, loaded in the shared logged-in page."""
    _reset(staff_session.page)
    page = RefundRequestsPage(staff_session.page, settings.base_url, settings.timeout)
    _open(page, page.url(), RefundRequestsPage.HEADING, settings, staff_session)
    return page.wait_until_loaded()


@pytest.fixture
def refund_details(refund_list, staff_session, settings):
    """Factory that opens a refund request's details page by ID."""

    def _open_details(request_id):
        page = RefundRequestDetailsPage(staff_session.page, settings.base_url, settings.timeout)
        return page.open(request_id).wait_until_loaded()

    return _open_details


@pytest.fixture
def open_details(staff_session, settings):
    """Factory: open /finance/refund-requests/<id> in the shared page."""

    def _open_details(request_id) -> RefundDetailsPage:
        _reset(staff_session.page)
        page = RefundDetailsPage(staff_session.page, settings.base_url, settings.timeout)
        _open(page, page.url(request_id), RefundDetailsPage.STUDENT_NAME, settings, staff_session)
        return page.wait_until_loaded()

    yield _open_details
    _reset(staff_session.page)


@pytest.fixture
def students_list(staff_session, settings):
    """Students list at /students, in the shared logged-in page."""
    _reset(staff_session.page)
    page = StudentsPage(staff_session.page, settings.base_url, settings.timeout)
    _open(page, page.url(), StudentsPage.SEARCH, settings, staff_session)
    return page.wait_until_loaded()


@pytest.fixture
def home_search(staff_session, settings):
    """Student search on /students, in the shared logged-in page."""
    _reset(staff_session.page)
    page = HomeSearchStudentPage(staff_session.page, settings.base_url, settings.timeout)
    _open(page, page.url(), HomeSearchStudentPage.SEARCH, settings, staff_session)
    return page.wait_until_loaded()


@pytest.fixture
def add_student(students_list, staff_session, settings):
    """The Add student dialog, opened with the button on /students."""
    dialog = AddStudentPage(staff_session.page, settings.base_url, settings.timeout).click_add_button()
    yield dialog
    if dialog.is_open():
        dialog.cancel()


@pytest.fixture
def open_student(staff_session, settings):
    """Factory: open /students/<id> in the shared logged-in page."""

    def _open_student(student_id) -> StudentDetailsPage:
        _reset(staff_session.page)
        page = StudentDetailsPage(staff_session.page, settings.base_url, settings.timeout)
        _open(page, page.url(student_id), StudentDetailsPage.READY, settings, staff_session)
        return page.wait_until_loaded()

    return _open_student


def _dialog_factory(open_student, staff_session, settings, cls, opener, closer):
    pages = []

    def _make(student_id):
        open_student(student_id)
        page = getattr(cls(staff_session.page, settings.base_url, settings.timeout), opener)()
        pages.append(page)
        return page

    def _cleanup():
        for page in pages:
            try:
                if page.is_open():
                    getattr(page, closer)()
            except Exception:
                pass

    return _make, _cleanup


@pytest.fixture
def exam_registration(open_student, staff_session, settings):
    """Factory: open a student's page and the Add Exam Registration dialog."""
    make, cleanup = _dialog_factory(open_student, staff_session, settings, AddExamRegistrationPage, "open_dialog", "cancel")
    yield make
    cleanup()


@pytest.fixture
def discontinue_dialog(open_student, staff_session, settings):
    """Factory: open a student's page and the Discontinue An Enrolment dialog."""
    make, cleanup = _dialog_factory(open_student, staff_session, settings, DiscontinueEnrolmentPage, "open_dialog", "close_with_escape")
    yield make
    cleanup()


@pytest.fixture
def delete_popup(open_student, staff_session, settings):
    """Factory: open a student's page and the Delete Student popup."""
    make, cleanup = _dialog_factory(open_student, staff_session, settings, DeleteStudentPage, "open_popup", "close_with_escape")
    yield make
    cleanup()


@pytest.fixture
def add_enrolment(open_student, staff_session, settings):
    """Factory: open a student's page and the Add Enrolment dialog."""
    pages = []

    def _make(student_id) -> AddEnrolmentPage:
        open_student(student_id)
        page = AddEnrolmentPage(staff_session.page, settings.timeout, settings.base_url).open_dialog()
        pages.append(page)
        return page

    yield _make
    for page in pages:
        try:
            if page.is_open():
                page.close_with_escape()
        except Exception:
            pass


@pytest.fixture
def remarks(open_student, staff_session, settings):
    """Factory: open a student's page and return its Update Remarks helper
    (dialog not opened yet). Closes the dialog if a test leaves it open."""
    pages = []

    def _make(student_id) -> UpdateRemarksPage:
        open_student(student_id)
        page = UpdateRemarksPage(staff_session.page, settings.base_url, settings.timeout)
        pages.append(page)
        return page

    yield _make
    for page in pages:
        try:
            if page.is_open():
                page.close_with_escape()
        except Exception:
            pass


@pytest.fixture
def staff_list(staff_session, settings):
    """Staff list at /staff, in the shared logged-in page. Closes the Add
    staff dialog if a test leaves it open."""
    _reset(staff_session.page)
    page = StaffPage(staff_session.page, settings.base_url, settings.timeout)
    _open(page, page.url(), StaffPage.SEARCH, settings, staff_session)
    page.wait_until_loaded()
    yield page
    try:
        if page.any_visible("[role='dialog']"):
            page.press_escape()
    except Exception:
        pass


@pytest.fixture
def attended_exams(staff_session, settings):
    """Factory: open /students/<id>/exams (with optional URL params) in the
    shared logged-in page."""

    def _open_exams(student_id, **params) -> AttendedExamPage:
        _reset(staff_session.page)
        page = AttendedExamPage(staff_session.page, settings.base_url, settings.timeout)
        page.student_id = str(student_id)
        ready = f"{AttendedExamPage.HEADING} | {AttendedExamPage.LOAD_ERROR[len('xpath='):]}"
        _open(page, page.url(student_id, **params), ready, settings, staff_session)
        return page.wait_until_loaded()

    return _open_exams


@pytest.fixture
def student_activities(staff_session, settings):
    """Factory: open /students/<id>/activities (with optional URL params)."""

    def _open_activities(student_id, **params) -> StudentActivityPage:
        _reset(staff_session.page)
        page = StudentActivityPage(staff_session.page, settings.base_url, settings.timeout)
        page.student_id = str(student_id)
        ready = f"{StudentActivityPage.HEADING} | {StudentActivityPage.LOAD_ERROR[len('xpath='):]}"
        _open(page, page.url(student_id, **params), ready, settings, staff_session)
        page.wait_until_loaded()
        if page.any_visible(StudentActivityPage.CALENDAR):
            page.press_escape()
        return page

    return _open_activities


def _student_sub_page(cls, staff_session, settings):
    """Factory for a student's sub-page object, opened with optional URL params."""

    def _open_sub(student_id, **params):
        _reset(staff_session.page)
        page = cls(staff_session.page, settings.base_url, settings.timeout)
        page.student_id = str(student_id)
        ready = f"{cls.HEADING} | {cls.LOAD_ERROR[len('xpath='):]}"
        _open(page, page.url(student_id, **params), ready, settings, staff_session)
        page.wait_until_loaded()
        if page.any_visible("[data-radix-popper-content-wrapper]"):
            page.press_escape()
        return page

    return _open_sub


@pytest.fixture
def referrals(staff_session, settings):
    """Factory: open /students/<id>/referrals."""
    return _student_sub_page(ReferralsPage, staff_session, settings)


@pytest.fixture
def staff_activities(staff_session, settings):
    """Factory: open /students/<id>/staff-activities."""
    return _student_sub_page(StaffActivityPage, staff_session, settings)


@pytest.fixture
def bulk_open(staff_session, settings):
    """Enrolments > Bulk Open, freshly loaded (so the form starts empty)."""
    _reset(staff_session.page)
    page = BulkOpenPage(staff_session.page, settings.base_url, settings.timeout)
    _open(page, page.url(), BulkOpenPage.FROM, settings, staff_session)
    page.wait_until_loaded()
    yield page
    page.close_picker()


@pytest.fixture
def mentor_bulk_update(staff_session, settings):
    """Factory: open Mentors > Bulk Update (optional URL params). Clears any
    selection and closes the dialog afterwards. Never presses Update."""
    pages = []

    def _open_mbu(**params) -> MentorBulkUpdatePage:
        _reset(staff_session.page)
        page = MentorBulkUpdatePage(staff_session.page, settings.base_url, max(settings.timeout, 30))
        _open(page, page.url(**params), MentorBulkUpdatePage.SEARCH, settings, staff_session)
        pages.append(page)
        return page.wait_until_loaded()

    yield _open_mbu
    for page in pages:
        try:
            if page.any_visible(MentorBulkUpdatePage.DIALOG):
                page.cancel_dialog()
            page.clear_selection()
        except Exception:
            pass


@pytest.fixture
def discontinued_list(staff_session, settings):
    """Enrolments > Discontinued, in the shared logged-in page."""
    _reset(staff_session.page)
    page = DiscontinuedListPage(staff_session.page, settings.base_url, settings.timeout)
    _open(page, page.url(), DiscontinuedListPage.HEADING, settings, staff_session)
    return page.wait_until_loaded()


@pytest.fixture
def temp_students(staff_session, settings):
    """Students > Temp Students, in the shared logged-in page."""
    _reset(staff_session.page)
    page = TempStudentsPage(staff_session.page, settings.base_url, settings.timeout)
    _open(page, page.url(), TempStudentsPage.SEARCH, settings, staff_session)
    return page.wait_until_loaded()


@pytest.fixture
def temp_student(staff_session, settings):
    """Factory: open /students/temp/<id>."""

    def _open_temp(temp_id) -> TempStudentDetailsPage:
        _reset(staff_session.page)
        page = TempStudentDetailsPage(staff_session.page, settings.base_url, settings.timeout)
        _open(page, page.url(temp_id), TempStudentDetailsPage.READY, settings, staff_session)
        return page.wait_until_loaded()

    return _open_temp


@pytest.fixture
def merge_mentors(staff_session, settings):
    """Mentors > Merge, in the shared logged-in page. Data-changing requests are
    blocked for the whole test, so nothing can be merged."""
    _reset(staff_session.page)
    page = MergeMentorsPage(staff_session.page, settings.base_url, settings.timeout)
    _open(page, page.url(), MergeMentorsPage.SEARCH, settings, staff_session)
    page.wait_until_loaded().block_writes()
    yield page
    staff_session.page.unroute("**/*")
    assert not page.sent_writes, f"The page tried to change data: {page.sent_writes}"


@pytest.fixture
def course_pool(staff_session, settings):
    """Mentors > Course Mentor Pool, in the shared logged-in page. Data-changing
    requests are blocked for the whole test (and recorded in ``sent_writes``),
    so Add and Remove can be pressed without changing any pool."""
    _reset(staff_session.page)
    page = CourseMentorPoolPage(staff_session.page, settings.base_url, settings.timeout)
    _open(page, page.url(), CourseMentorPoolPage.COURSE_SEARCH, settings, staff_session)
    page.wait_until_loaded().block_writes()
    yield page
    staff_session.page.unroute("**/*")


@pytest.fixture
def multi_mentor(staff_session, settings):
    """Mentors > Multi Mentor Students, in the shared logged-in page. Ignore is
    kept only in this browser, so its list is cleared before and after each
    test; any request that would change server data is blocked."""
    _reset(staff_session.page)
    page = MultiMentorStudentsPage(staff_session.page, settings.base_url, settings.timeout)
    _open(page, page.url(), MultiMentorStudentsPage.SEARCH, settings, staff_session)
    page.clear_ignored()
    page.block_writes().open()
    yield page
    staff_session.page.unroute("**/*")
    if MultiMentorStudentsPage.PATH in page.current_url() or "/students/" in page.current_url():
        page.clear_ignored()
    assert not page.sent_writes, f"The page tried to change data: {page.sent_writes}"


@pytest.fixture
def non_mentor(staff_session, settings):
    """Mentors > Non Mentor Students, in the shared logged-in page. Ignored
    students and batches are kept only in this browser, so both lists are
    cleared before and after each test; any request that would change server
    data is blocked."""
    _reset(staff_session.page)
    page = NonMentorStudentsPage(staff_session.page, settings.base_url, settings.timeout)
    _open(page, page.url(), NonMentorStudentsPage.SEARCH, settings, staff_session)
    page.clear_ignored()
    page.block_writes().open()
    yield page
    staff_session.page.unroute("**/*")
    if NonMentorStudentsPage.PATH in page.current_url() or "/students/" in page.current_url():
        page.clear_ignored()
    assert not page.sent_writes, f"The page tried to change data: {page.sent_writes}"


@pytest.fixture
def non_mentor_writable(staff_session, settings):
    """Non Mentor Students WITHOUT the write block, for the opt-in scenarios."""
    _reset(staff_session.page)
    page = NonMentorStudentsPage(staff_session.page, settings.base_url, settings.timeout)
    _open(page, page.url(), NonMentorStudentsPage.SEARCH, settings, staff_session)
    page.clear_ignored()
    yield page.open()


@pytest.fixture
def auto_assign(staff_session, settings):
    """Mentors > Auto Assign, in the shared logged-in page."""
    _reset(staff_session.page)
    page = AutoAssignPage(staff_session.page, settings.base_url, settings.timeout)
    _open(page, page.url(), AutoAssignPage.HEADING, settings, staff_session)
    page.wait_until_loaded()
    yield page
    try:
        if page.dialog_open():
            page.escape_dialog()
    except Exception:
        pass


@pytest.fixture
def joined_today(staff_session, settings):
    """Enrolments > Joined Today, in the shared logged-in page."""
    _reset(staff_session.page)
    # This page loads slowly on the dev server, so allow longer waits than usual.
    page = JoinedTodayPage(staff_session.page, settings.base_url, max(settings.timeout, JoinedTodayPage.LOAD_TIMEOUT))
    _open(page, page.url(), JoinedTodayPage.READY, settings, staff_session)
    return page.wait_until_loaded()


@pytest.fixture
def joined_on(staff_session, settings):
    """Factory: open Joined Today with URL params (date=, q=, sort=, dir=)."""

    def _open_joined(**params) -> JoinedTodayPage:
        _reset(staff_session.page)
        # This page loads slowly on the dev server, so allow longer waits than usual.
        page = JoinedTodayPage(staff_session.page, settings.base_url, max(settings.timeout, JoinedTodayPage.LOAD_TIMEOUT))
        _open(page, page.url(**params), JoinedTodayPage.READY, settings, staff_session)
        return page.wait_until_loaded()

    return _open_joined


@pytest.fixture
def enrolment_page(driver, settings):
    page = AddEnrolmentPage(driver, settings.timeout, settings.base_url).open(settings.student_url)
    page.login_if_required(settings.username, settings.password)
    return page


# ---------------------------------------------------------------------------
# Student Pay Page (public, no staff login)
# ---------------------------------------------------------------------------
@pytest.fixture
def pay_page(browser, settings):
    """Factory: open /pay/<token> in a fresh, logged-out page with every write
    blocked (no payment can start). Pass viewport={...} for a phone size."""
    contexts = []

    def _open_pay(tok: str | None = None, viewport=None, wait: bool = True) -> PayPage:
        context = browser.new_context(viewport=viewport or VIEWPORT, is_mobile=bool(viewport),
                                      has_touch=bool(viewport))
        context.set_default_timeout(settings.timeout * 1000)
        contexts.append(context)
        page = PayPage(context.new_page(), settings.base_url, settings.timeout).block_writes()
        if tok is not None:
            page.open_url(page.url(tok))
            if wait:
                page.wait_until_loaded()
        return page

    yield _open_pay
    for context in contexts:
        context.close()


@pytest.fixture
def enrolment_payments(staff_session, settings):
    """Factory: open the staff Payments page of an enrolment (read only)."""

    def _open_payments(enrolment_id) -> EnrolmentPaymentsPage:
        _reset(staff_session.page)
        page = EnrolmentPaymentsPage(staff_session.page, settings.base_url, settings.timeout)
        _open(page, page.url(enrolment_id), EnrolmentPaymentsPage.READY, settings, staff_session)
        return page.wait_until_loaded()

    return _open_payments
