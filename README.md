# Staff Dashboard UI Tests

[![UI Tests](https://github.com/AnjanaAnjuu/React_staff_dashboard_v3_automation/actions/workflows/ui-tests.yml/badge.svg)](https://github.com/AnjanaAnjuu/React_staff_dashboard_v3_automation/actions/workflows/ui-tests.yml)

Pytest and Playwright (Python) tests for the Staff Dashboard enrolment workflow.

## CI/CD (GitHub Actions)

`.github/workflows/ui-tests.yml` runs the suite against the **develop** dashboard (never production):

| When | What runs |
| --- | --- |
| Every push and pull request to `main` | **check** (install + collect, no browser), then **smoke**: one quick check per page (~100 tests) |
| Every night at 02:00 IST | **regression**: every test except the known bugs, then the **known-bug** tests |
| Actions tab → "Run workflow" | choose `smoke`, `regression`, `known-bugs` or `custom` (a file or test id) |

- `smoke` and `known_bug` are set automatically in `conftest.py`: `known_bug` on every `test_bug_*`, `smoke` on each file's first test and its page / heading / title tests. Run them locally with `pytest -m smoke` or `pytest -m known_bug`.
- Known-bug tests fail until v3 is fixed, so they run in their own step that never fails the build. The run's **Summary** page lists the counts, the failed tests, and any known-bug test that now passes (the bug may be fixed: retest it by hand). Only test names are shown there, never failure messages.
- The HTML and JUnit reports are uploaded as the `test-report-…` artifact (kept 7 days).
- CI never creates data (`RUN_MUTATING_TESTS=false`), and it stops if `BASE_URL` points at production.
- Runs are queued, never parallel: the dashboard allows one session per login.

Set these under Settings → Secrets and variables → Actions:

- Secrets: `STAFF_USERNAME`, `STAFF_PASSWORD` (preferably a login nobody else uses), and the private values listed under "Private test values" below (`HOME_SEARCH_FULL_NAME`, `HOME_SEARCH_PART_NAME`, `STAFF_KNOWN_NAME`, `STAFF_KNOWN_USERNAME`, `ENROL_MAIN_STUDENT_NAME`, `MBU_MENTOR`, `DISCONTINUE_CASES_PHONE`). Tests whose value is missing are skipped.
- Variable (optional): `BASE_URL`, default `https://develop.staff-dashboard-v3.pages.dev`.

## Setup

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m playwright install chromium
pytest
```

Chromium runs headless by default. Firefox and WebKit also work after `python -m playwright install firefox webkit`.

## Private test values

Some tests search for real students or staff on the dev server. Their names are kept out of the repository: put them in `test_data/private_values.json` (git-ignored) or set the same names as environment variables. Without them those tests are skipped.

```json
{
  "HOME_SEARCH_FULL_NAME": "...",
  "HOME_SEARCH_PART_NAME": "...",
  "STAFF_KNOWN_NAME": "...",
  "STAFF_KNOWN_USERNAME": "...",
  "ENROL_MAIN_STUDENT_NAME": "...",
  "MBU_MENTOR": "...",
  "DISCONTINUE_CASES_PHONE": "..."
}
```

The saved login (`.auth/`, from `python3 -m utils.save_login`) and test reports (`reports/`) are also git-ignored.

## Configuration

All settings are optional environment variables:

| Variable | Default | Purpose |
| --- | --- | --- |
| `BASE_URL` | `https://staff-dashboard-v3.pages.dev` | Dashboard base URL |
| `STUDENT_ID` | `720134` | Student used by the test |
| `STUDENT_URL` | derived from the values above | Full override for the student page |
| `BROWSER` | `chromium` | `chromium`, `firefox` or `webkit` (`chrome` and `safari` are aliases) |
| `HEADLESS` | `true` | Run without a visible browser |
| `SLOW_MO` | `0` | Milliseconds to pause between browser actions (handy with `HEADLESS=false`) |
| `TIMEOUT` | `20` | Wait timeout in seconds |
| `STAFF_USERNAME` / `STAFF_PASSWORD` | unset | Credentials when login is required |
| `TEST_GRADE` / `TEST_COURSE` / `TEST_BATCH` | first available option | Requested enrolment values |
| `RUN_MUTATING_TESTS` | `false` | Allow the submission test to create data |

Example:

```bash
HEADLESS=false SLOW_MO=200 BROWSER=chromium pytest -v
```

The normal test stops at the review step. Real enrolment creation remains opt-in to avoid accidental data changes.

## Refund requests tests

`test_case/test_refund_requests.py` covers Finance > Refund Requests using the page objects in `page/refund_requests_page.py`. It tests the list (columns, filters, date range, pagination, rows per page, URL state, search) and the details page. Every test is read-only: none of them click Process Refund, Cancel Refund or Cancel To Process.

```bash
STAFF_USERNAME=... STAFF_PASSWORD=... pytest test_case/test_refund_requests.py -v
```

All refund tests share one browser and log in only once, on the first test. Each test reloads the list page in that browser and resets the viewport size, so tests stay independent. If the dashboard logs the browser out partway through, the next test logs in again. Add `-s` to print how many logins the run needed.

Tests marked `xfail` are known bugs (BUG-1 to BUG-9). When a bug is fixed its test passes, `strict=True` reports that as a failure, and the marker should be removed.

| Variable | Default | Purpose |
| --- | --- | --- |
| `REFUND_ACTIVE_ID` | `2838` | An open ("To Process") request |
| `REFUND_PROCESSED_ID` | `2836` | A processed request |
| `REFUND_MISSING_ID` | `99999999` | An ID that does not exist |
| `REFUND_SEARCH_EPS` | `EPS768178` | EPS ID that matches exactly one request |
| `REFUND_COURSE` | `JEE Repeater 2027` | A course with at least one request |

## Refund request details tests

`test_case/test_refund_details.py` tests one request (`/finance/refund-requests/<id>`) using `page/refund_details_page.py`. It covers the student name, the EPS ID and Enrolment ID links, course details, amount paid and refund amount limits, the refund reason and method, the follow-up form, bank details and the buttons for each status.

```bash
STAFF_USERNAME=... STAFF_PASSWORD=... pytest test_case/test_refund_details.py -v
```

By default nothing is saved or submitted. `TestActionsThatChangeData` clicks Save remarks, Follow-Up, To Process, Fund Transferred and Cancel Refund, so it runs only with `RUN_MUTATING_TESTS=true` plus a throwaway Pending request for each flow:

| Variable | Default | Purpose |
| --- | --- | --- |
| `REFUND_DETAILS_ID` | `2844` | Pending, Offline request used by the read-only tests |
| `REFUND_REMARK_ID` | unset | Pending request for the Save remarks tests |
| `REFUND_CONTACT_NO_ID` | unset | Pending request for "contacted parent = No" |
| `REFUND_FOLLOW_UP_ID` | unset | Pending request moved to Follow Up |
| `REFUND_PROCESS_ID` | unset | Pending request moved To Process, then Processed |
| `REFUND_CANCEL_ID` | unset | Pending request that gets cancelled |

## Students tests

`test_case/test_students.py` tests the Students list at `/students` using `page/students_page.py`: columns and formats, search (EPS ID, name, phone, city, pincode, special characters), sorting, pages and rows per page, URL values, Details and going back, and layout.

```bash
STAFF_USERNAME=... STAFF_PASSWORD=... pytest test_case/test_students.py -v
```

Every test is read-only. Add student has its own tests, below.

These tests check known bugs and fail until they are fixed:

| Test | Bug |
| --- | --- |
| `test_search_by_phone_as_displayed` (3 cases) | Phone with spaces or +91 finds nothing |
| `test_no_false_empty_state_while_loading` | "No students match" shows while results load |
| `test_old_dashboard_sort_columns_are_kept` | Unique ID, Phone, City, Pincode can't be sorted |
| `test_name_a_to_z_does_not_start_with_no_name` | Name A–Z starts with "No name" |
| `test_page_zero_in_url`, `test_page_past_the_end_in_url` | Wrong counts for page 0 and past the end |
| `test_students_link_on_profile_keeps_search_page_and_sort` | Profile "Students" link loses filters |
| `test_details_links_have_distinct_labels` | Many "Details of anjana" labels |
| `test_all_columns_fit_on_a_laptop` | Columns cut off at 1366 px |

| Variable | Default | Purpose |
| --- | --- | --- |
| `STUDENTS_SEARCH_EPS` | `EPS772016` | EPS ID that matches exactly one student |
| `STUDENTS_SEARCH_NAME` | `anjana` | Part of a name that matches many students |
| `STUDENTS_SEARCH_CITY` | `Alappuzha` | City with students |
| `STUDENTS_SEARCH_PINCODE` | `671315` | Pincode with students |
| `STUDENTS_SEARCH_PHONE` | unset | 10-digit phone of `STUDENTS_SEARCH_EPS`; phone tests skip without it |

## Add student tests

`test_case/test_add_student.py` tests the Add student dialog using `page/add_student_page.py`: opening it from the button and from `/students?add=true`, Cancel, and validation of the name and both phone numbers.

```bash
STAFF_USERNAME=... STAFF_PASSWORD=... pytest test_case/test_add_student.py -v
```

By default nothing is saved: the validation tests only press "Add student" while the Name is empty, and the page object refuses to submit otherwise.

These tests check known bugs and fail until they are fixed:

| Test | Bug |
| --- | --- |
| `test_too_long_phone_is_rejected_not_cut` | 15-digit phone silently cut to 10 |
| `test_impossible_mobile_number_is_rejected` (3 cases) | 0000000000 and similar are accepted |

### Creating a student (opt-in)

`TestCreateStudent` really adds a student, then checks the new row (name, phone, joined today, Referred No, lead score 0), that it is near the top of the list, the profile (EPS ID, name, both phones), and that the same phone can't be added twice. It runs only when all three are set:

```bash
RUN_MUTATING_TESTS=true STUDENTS_NEW_PHONE=<unused 10-digit number> STUDENTS_NEW_PARENT_PHONE=<another unused number> \
STAFF_USERNAME=... STAFF_PASSWORD=... pytest test_case/test_add_student.py -v -k TestCreateStudent
```

Use test numbers that no real person owns, and new numbers on every run. The student's name is `QA Test Student <date-time>` (change the prefix with `STUDENTS_NEW_NAME_PREFIX`).

## Student details tests

`test_case/test_student_details.py` tests one student's page (`/students/<id>`) using `page/student_details_page.py`: header, profile fields, remarks and tags, action buttons (checked, never clicked), premium and trial subscriptions, the four sub-pages, the Students breadcrumb, missing students, and layout.

```bash
STAFF_USERNAME=... STAFF_PASSWORD=... pytest test_case/test_student_details.py -v
```

Every test is read-only. These tests check known bugs and fail until they are fixed:

| Test | Bug |
| --- | --- |
| `test_mentor_name_and_phone_are_shown` | Mentor name and phone missing (the old dashboard shows them) |
| `test_last_otp_is_not_shown_in_full` | Last OTP visible in full to all staff (also on the old dashboard) |
| `test_active_subscription_has_not_expired` | Active subscription with an expiry in the past after a course change |
| `test_refund_amount_after_course_change` | Paid more than the new fee, but no refund amount |
| `test_missing_student_says_not_found` (2 cases) | Generic "This page couldn't load" for a missing student |
| `test_subscription_columns_fit_on_a_laptop` | Payment, Refund Amount and Actions cut off at 1366 px |

| Variable | Default | Purpose |
| --- | --- | --- |
| `STUDENT_DETAILS_ID` | `772007` | Student with a premium subscription and a trial |
| `STUDENT_DETAILS_NEW_ID` | `772025` | New student with nothing on the account |
| `STUDENT_DETAILS_PAST_EXPIRY_ID` | `772008` | Student with an Active subscription that has a past expiry |
| `STUDENT_DETAILS_REFUND_ID` | `770843` | Student who paid more than the new course fee |
| `STUDENT_DETAILS_EXPECTED_REFUND` | `2500` | Refund that student should show |

## Add Exam Registration tests

`test_case/test_add_exam_registration.py` tests the Add Exam Registration dialog on a student's page using `page/add_exam_registration_page.py`: opening, closing (Cancel, X, Escape), the exam list, both required fields, and validation.

```bash
STAFF_USERNAME=... STAFF_PASSWORD=... pytest test_case/test_add_exam_registration.py -v
```

By default nothing is saved: Save is only pressed while no exam is chosen, and the page object refuses to press it otherwise.

These tests fail until the issue is fixed or the rule is agreed:

| Test | Issue |
| --- | --- |
| `test_error_messages_are_written_for_staff` | Errors are the browser's default text ("Please fill in this field.") |
| `test_number_of_only_spaces_is_rejected` | A number of only spaces passes the required check |
| `test_number_rejects_unlikely_values` (3 cases) | Proposed rule: HTML, emoji and 80-character numbers are accepted |
| `test_exam_list_order_matches_old_dashboard` | Exam order differs from the old dashboard (NEET was first) |

`TestSaveRegistration` really adds registrations (a NEET one, then tries the same exam again and a spaces-only number). It runs only with `RUN_MUTATING_TESTS=true EXAM_REG_SAVE_STUDENT_ID=<throwaway student>`; change the exam with `EXAM_REG_SAVE_EXAM`.

| Variable | Default | Purpose |
| --- | --- | --- |
| `EXAM_REG_STUDENT_ID` | `772007` | Student whose page is used (nothing saved) |
| `EXAM_REG_SAVE_STUDENT_ID` | unset | Throwaway student for the saving tests |
| `EXAM_REG_SAVE_EXAM` | `NEET` | Exam used by the saving tests |

## Discontinue enrolment tests

`test_case/test_discontinue_enrolment.py` tests the "Discontinue An Enrolment" dialog on a student's page and Enrolments > Discontinued, using `page/discontinue_enrolment_page.py`.

```bash
STAFF_USERNAME=... STAFF_PASSWORD=... pytest test_case/test_discontinue_enrolment.py -v
```

By default nothing is discontinued: the dialog is opened, read and closed with X or Escape; Submit is never pressed.

### Really discontinuing (opt-in)

`TestDiscontinueSubmit` discontinues one enrolment and checks: its status becomes Discontinued, the student's other enrolment stays Active, only the discontinued one is in the Discontinued list, the student stays in the Students list, and the Batch list no longer offers it. This can't easily be undone, so it needs a throwaway student with two Active enrolments:

```bash
RUN_MUTATING_TESTS=true DISCONTINUE_SUBMIT_STUDENT_ID=<id> \
DISCONTINUE_SUBMIT_BATCH="<batch to discontinue>" DISCONTINUE_SUBMIT_KEEP_BATCH="<batch that stays>" \
STAFF_USERNAME=... STAFF_PASSWORD=... pytest test_case/test_discontinue_enrolment.py -v -k TestDiscontinueSubmit
```

`TestDiscontinueCases` (opt-in) discontinues an Active enrolment without refund, an Expired one, and a paid one with refund, then checks the student and the Discontinued tab. It also checks DIS-3 (`test_bug_expired_keeps_its_expiry`): discontinuing an Expired enrolment moves its expiry to today; it fails until that is fixed. Name the batches to use:

```bash
RUN_MUTATING_TESTS=true DISCONTINUE_CASE_ACTIVE_BATCH="<batch>" DISCONTINUE_CASE_EXPIRED_BATCH="<batch>" \
DISCONTINUE_CASE_PAID_BATCH="<batch>" pytest test_case/test_discontinue_enrolment.py -v -k TestDiscontinueCases
```

## Discontinued tab tests

`test_case/test_discontinued_tab.py` tests Enrolments > Discontinued (`DiscontinuedListPage` in `page/discontinue_enrolment_page.py`): heading, side menu, columns, rows, a discontinued student's rows and their Discontinued status, search, sorting, and paging. Read-only.

```bash
pytest test_case/test_discontinued_tab.py -v
```

## Temp Students tests

`test_case/test_temp_students.py` tests Students > Temp Students (`/students/temp`) and a sign-up's details page (`/students/temp/<id>`), using `page/temp_students_page.py`: heading, side menu, columns, rows, search, sorting, paging, the details page and its OTPs. Read-only. Rows are taken from the live list, so no phone numbers are stored in the test data.

```bash
pytest test_case/test_temp_students.py -v
```

These tests fail until the issue is fixed:

| Test | Issue |
| --- | --- |
| `test_bug_search_by_id` | TS-1: searching an ID (899600) doesn't find that sign-up; the old page does |
| `test_bug_lists_only_phones_without_an_account` | TS-2: "never created an account", but 9 of the 10 newest have a student account |

## Merge Mentors tests

`test_case/test_merge_mentors.py` tests Mentors > Merge (`/mentors/merge`), using `page/merge_mentors_page.py`: the mentor list (search by name, ID and username, sorting, 25/50/100 per page, paging) and the Merge Mentors dialog (empty and half-filled Continue, picker search, the source not offered as target, the confirm step, Back, Cancel and Escape).

Merging can't be undone, so "Merge mentors" is never pressed, and the `merge_mentors` fixture blocks every data-changing request. A test also fails if the page tries to send one. Mentors are taken from the live list, so no names are stored in the test data.

```bash
pytest test_case/test_merge_mentors.py -v
```

These tests fail until the issue is fixed:

| Test | Issue |
| --- | --- |
| `test_bug_same_name_mentors_can_be_told_apart` | MM-1: two mentors with the same name both show as "anjana" once chosen, and the confirm step asks "Move all … of anjana to anjana?" |
| `test_bug_warns_students_transfer_and_irreversible` | MM-2: the dialog doesn't say "All students of this mentor will be transferred and it is irreversible." (the old page shows it under Source) |

`utils/bug_screenshots_merge_mentors.py` saves annotated screenshots of these bugs in `reports/bugs/merge_mentors/` (`utils/bug_screenshots_temp_students.py` does the same for Temp Students).

## Course Mentor Pool tests

`test_case/test_course_mentor_pool.py` tests Mentors > Course Mentor Pool (`/mentors/course-pool`), using `page/course_mentor_pool_page.py`:

- the list: columns, Live / Hidden status, "No mentors", inactive mentors, 25/50/100 per page, paging and opening `?page=2` directly;
- course search: case, outer spaces, full titles, brackets, special characters (`% _ ' " <b> \`), no match, the URL and reload;
- mentor search: by name, part of a name, inactive mentors, together with the course search, no match;
- Add Mentors: the empty-Add error, mentors already in the pool and inactive mentors not offered, picker search, choosing two, Cancel / Escape, and a failed save;
- Remove Mentor: the question, Cancel / Escape, and a failed remove.

The `course_pool` fixture makes the browser abort every data-changing request, so Add and Remove are pressed only to check what would be sent and how a failed save is shown. No pool is changed. Courses and mentors are taken from the live list, so no names are stored in the test data.

```bash
pytest test_case/test_course_mentor_pool.py -v
```

## Multi Mentor Students tests

`test_case/test_multi_mentor_students.py` tests Mentors > Multi Mentor Students (`/mentors/multi-mentor-students`), using `page/multi_mentor_students_page.py`:

- the list: tabs, columns, every student having two or more enrolments with a mentor, 25/50/100 per page, paging;
- Details: it opens `/students/<id>`, and each listed Standard enrolment is Active there with the same mentor; Back keeps the search;
- Ignore and Restore: the student moves to the Ignored tab and back, several at once, after a reload, hidden from the Students tab's search, and kept only in this browser (a second browser doesn't see it);
- search: names in any case or with extra spaces, part of a name, phone digits (10, 91 + 10, last 5), student ID, special characters, no match, the URL and reload, and the Ignored tab.

Ignore is saved only in the browser, so the tests press it for real; the `multi_mentor` fixture clears the ignore list before and after each test and blocks any request that would change server data. Students are taken from the live list, so no names or phones are stored in the test data.

```bash
pytest test_case/test_multi_mentor_students.py -v
```

These tests fail until the issue is fixed:

| Test | Issue |
| --- | --- |
| `test_bug_monthly_enrolment_mentor_is_shown` | MMS-1: Details can't confirm a Monthly enrolment's mentor; the student page's Monthly tab has no Mentor |
| `test_bug_only_live_enrolments_are_counted` | MMS-5: 772008 is listed because of two Expired enrolments; only one is Active |

## Non Mentor Students tests

`test_case/test_non_mentor_students.py` tests Mentors > Non Mentor Students (`/mentors/non-mentor-students`), using `page/non_mentor_students_page.py`:

- the list: tabs, columns, newest student first, every row having a batch and no mentor, 25/50/100 per page, paging, and the batch counts matching the list;
- Details: each listed batch is on the student page, paid and without a mentor, and no listed student has a mentor on any live enrolment (one student per batch is checked); a Pending enrolment without a mentor (772079's "next yr") is not listed;
- Ignore and Restore: the student moves to the Ignored tab and back, several at once, after a reload, hidden from the Students tab's search, and kept only in this browser;
- Ignored Batches: the dialog, searching batches by title or ID, closing it, ignoring a batch (its students move to the Ignored tab with "Batch ignored"), a student with another batch staying, Restore, and after a reload;
- search: names, phone digits, student ID, special characters, no match, the URL and reload, and the Ignored tab.

Ignored students and batches are saved only in the browser, so the tests press Ignore for real; the `non_mentor` fixture clears both before and after each test and blocks any request that would change server data.

```bash
pytest test_case/test_non_mentor_students.py -v
```

`TestScenarios` changes data and is opt-in (`RUN_MUTATING_TESTS=true`):

- `test_enrolment_in_batch_without_auto_assign_gets_no_mentor`: adds an enrolment in a batch with no auto-assign mentors (default "next course" / "next yr") for `NON_MENTOR_ENROL_STUDENT`, and checks it has no mentor, is Pending and the student is not listed until it is paid;
- `test_remove_mentor_from_paid_enrolment_lists_the_student`: removes the mentor from `NON_MENTOR_PAID_BATCH` of `NON_MENTOR_PAID_STUDENT` (a paid, Active enrolment), checks the student is listed, then puts the mentor back with Bulk Update (`NON_MENTOR_PAID_STUDENT_PHONE`) and checks they are gone.

These tests fail until the issue is fixed:

| Test | Issue |
| --- | --- |
| `test_bug_ignored_tab_count_includes_ignored_batches` | NMS-1: with a batch ignored, the Ignored tab lists its students but its count stays "Ignored 0" |
| `test_bug_only_live_enrolments_are_listed` | NMS-2: students are listed for Expired enrolments (e.g. 726909, Class 9 Malayalam Medium B17); the old dashboard lists them too |

## Delete Student tests

`test_case/test_delete_student.py` tests Delete Student in the Danger zone of a student's page, using `page/delete_student_page.py`: the confirmation popup, and that Cancel, X and Escape keep the student (profile and Students list).

```bash
STAFF_USERNAME=... STAFF_PASSWORD=... pytest test_case/test_delete_student.py -v
```

By default nothing is deleted: the popup is opened and closed. These tests fail until the issue is fixed or the rule is agreed:

| Test | Issue |
| --- | --- |
| `test_popup_is_an_alert_dialog` | Popup has role "dialog", not "alertdialog" |
| `test_title_reads_well_for_a_student_without_a_name` | Title is "Delete No name?" |
| `test_warns_about_active_enrolments` | No mention of Active, paid enrolments |
| `test_delete_needs_more_than_one_click_for_active_student` | Proposed rule: one click deletes a student with Active enrolments |

### Really deleting (opt-in, permanent)

`TestDeleteStudent` deletes `DELETE_STUDENT_ID`, then checks you land on `/students`, the student is gone from the Students list, and their page says not found. Use a throwaway student created for the test:

```bash
RUN_MUTATING_TESTS=true DELETE_STUDENT_ID=<throwaway id> STAFF_USERNAME=... STAFF_PASSWORD=... \
pytest test_case/test_delete_student.py -v -k TestDeleteStudent
```

| Variable | Default | Purpose |
| --- | --- | --- |
| `DELETE_CANCEL_STUDENT_ID` | `772025` | Student whose popup is opened and cancelled |
| `DELETE_ACTIVE_STUDENT_ID` | `772007` | Student with Active, paid enrolments (cancelled only) |
| `DELETE_STUDENT_ID` | unset | Throwaway student for the real delete |

## Mentor Auto Assign tests

`test_case/test_mentor_auto_assign.py` tests Mentors > Auto Assign and the auto-assignment of new enrolments, using `page/mentor_auto_assign_page.py` (Auto Assign and Joined Today) and the existing `page/add_enrolment_page.py`.

```bash
STAFF_USERNAME=... STAFF_PASSWORD=... pytest test_case/test_mentor_auto_assign.py -v
```

Read-only by default: list, search, the Add / Sync / Remove dialogs (opened and cancelled), and a check that today's real enrolments on Joined Today got a mentor from their batch (or none when the batch has none), matching the student profile.

These tests fail until the issue is fixed:

| Test | Issue |
| --- | --- |
| `test_search_batch_by_id` | Searching a batch ID finds nothing (same on the old dashboard) |
| `test_search_mentor_by_ep_code` | Searching a mentor's EP code finds nothing (same on the old dashboard) |
| `test_mentor_picker_names_are_unique` | Two mentors are both listed as "anjana" |

### Scenarios (opt-in, change data)

`TestAutoAssignScenarios` runs in order on a test batch: removes all its mentors and enrols a student (no mentor expected), adds one mentor and enrols a student (that mentor expected), adds more mentors and enrols several students (shared equally), then removes a mentor.

```bash
RUN_MUTATING_TESTS=true AA_TEST_BATCH="<batch title>" AA_ENROL_GRADE="<grade>" AA_ENROL_COURSE="<course>" \
AA_ENROL_BATCH="<batch as in Add Enrolment>" AA_TEST_MENTORS="Mentor A,Mentor B" AA_TEST_STUDENTS="772101,772102,772103,772104,772105,772106" \
STAFF_USERNAME=... STAFF_PASSWORD=... pytest test_case/test_mentor_auto_assign.py -v -k TestAutoAssignScenarios
```

## Add Enrolment tests

`test_case/test_add_enrolment.py` tests the Add Enrolment dialog on a student's page using `page/add_enrolment_page.py` (grade/course/batch, fee, discount and reason, Full / Partial / EMI, subject wise, tag, sales person, Review summary and payment schedule). Several students are used: `ENROL_STUDENT_IDS` (default `772079,772031,779533`).

```bash
STAFF_USERNAME=... STAFF_PASSWORD=... pytest test_case/test_add_enrolment.py -v
```

Read-only by default: forms are filled and the Review screen opened, but "Confirm enrolment" is never pressed. `TestCreateEnrolment` creates a real (Pending) enrolment and needs `RUN_MUTATING_TESTS=true ENROL_CREATE_STUDENT_ID=<throwaway id>`.

The dialog no longer has a "Monthly subscription" tab (develop, Dec 2026), so `TestMonthly` is skipped.

These tests fail until the issue is fixed:

| Test | Issue |
| --- | --- |
| `test_bug_form_first_payment_and_balance_add_up` | ADE-1: EMI where the balance doesn't split evenly. The form shows the typed first payment and a balance that is ₹1–2 short of the fee (₹3,000 + ₹4,998 on ₹7,999), and Review quietly raises the first payment (₹3,001) |

## Student Pay Page tests

`test_case/test_pay_page.py` tests the public Student Pay Page (`/pay/<token>`, no login), using `page/pay_page.py`. The token is base64 of `<enrolment id>U<student id>`; staff copy it from the enrolment's Payments page (`/enrolments/<id>/payments`, "Student Pay Page").

The data lives on develop (`test_data/pay_page_data.py`): two test students made for these tests, each with an EMI enrolment in Class 10 CBSE (Tuition) 2026-27_B17 (₹7,999: ₹3,001 now, then 3 × ₹1,666):

| | Student | Enrolment | Pay page |
| --- | --- | --- | --- |
| Offline | QA Offline, EPS779533 | 2639526, converted to Ordinary Payment | "Pay ₹3,001" on the instalment that is due |
| Online | QA Online, EPS779534 | 2639527, Razorpay autopay | "Set Up EMI Autopay" |

What is checked:

- the page: heading, title, intro, footer, no login, no console errors, nothing sent on load;
- student details, Amount due, Course fee, Paid, the schedule (labels, amounts, due dates, statuses), "0 of 4 paid" and the progress bar, all matching the API;
- offline: one Pay button on the due instalment, no autopay, Pay sends one request and shows "Opening the secure payment page", a second click is blocked;
- online: the autopay card, no Pay buttons, one request with the overlay;
- failures (faked, nothing is paid): no network, a server error and a rejection with a message each show the right message for about 5 seconds, and the button is offered again;
- other enrolments: discontinued ("Payments are closed"), a ₹0 Active enrolment, an Expired one with money due (Pay on the unpaid EMI only);
- invalid links: mixed-up enrolment and student, wrong IDs, a lowercase "u", extra parts, missing padding, not base64 (page and API), and an empty token ("Page not found");
- phone size (375 px): no sideways scroll, the Pay button fits;
- the old pay page (`dev.eduport.co.in/payment/v2/razorpay/<token>/`) shows the same amounts;
- staff side: the Payments page shows the right pay link with Copy, and Autopay "Not applicable" / "Pending".

No test pays: the `pay_page` fixture blocks every request that isn't a read. The tests skip unless `BASE_URL` is develop.

```bash
BASE_URL=https://develop.staff-dashboard-v3.pages.dev pytest test_case/test_pay_page.py -v
```

These tests fail until the issue is fixed:

| Test | Issue |
| --- | --- |
| `test_bug_free_enrolment_is_not_called_fully_paid` | PAY-2: a ₹0 enrolment says "Your course fee is fully paid. Thank you!" while the schedule says "No payments yet." |

## Student search tests (`test_home_student_search.py`)

Search on `/students`, compared with the old Student Manager (`/staff-dashboard/student/manager/`) on 18 Nov 2026. v3 has no search on the home page or a Cmd+K quick search, so this box is where staff look a student up. Page object: `page/home_search_student_page.py`; data: `test_data/home_search_data.py` (override with `HOME_SEARCH_*` env vars). Read-only.

Tests named `test_bug_*` fail until the bug is fixed:

| Bug | What happens |
| --- | --- |
| BUG-SEARCH-1 | The phone exactly as the list shows it (`+91 98765 43210`) finds nobody; so do `+91XXXXXXXXXX`, `XXXXX XXXXX` and `0XXXXXXXXXX`. Only bare digits work. |
| BUG-SEARCH-2 | Two spaces between first and last name find nobody. |

v3 is better than the old dashboard at: EPS ID search (`EPS776650`, `eps…`, `EPS 776650`, `EPS0776650`; the old one finds none), ignoring spaces around the term, and speed. Unlike the old dashboard, v3 does not match part of an EPS number (`80896` no longer finds EPS680896).

## Update Remarks tests (`test_update_remarks.py`)

The "Update Remarks" dialog on `/students/<id>`, compared with the old dashboard's "Student Remark" dialog on 18 Nov 2026. Page object: `page/update_remarks_page.py`; data: `test_data/remarks_data.py`.

Read-only tests open the dialog on `REMARKS_VIEW_STUDENT_ID` (default 772079) and close it without saving. `TestSave` saves remarks and runs only with `RUN_MUTATING_TESTS=true REMARKS_EDIT_STUDENT_ID=<id>`; it restores the original remark afterwards.

| Bug | What happens |
| --- | --- |
| BUG-REMARK-1 | A long remark without spaces (e.g. a pasted link) spills out of the Remarks section and the whole page scrolls sideways. |
| BUG-REMARK-2 | The 2000-character limit only appears after pressing Save: no counter or maxlength while typing/pasting. |
| BUG-REMARK-3 | The toast after saving a remark says "Student details saved." |

v3 is better than the old dashboard at: Save disabled until the remark changes (spaces only don't count), a 2000-character limit with a clear message, line breaks kept on screen (the old page joins them into one line), Cancel/X/Escape, and an empty box removes the remark.

## Staff tests (`test_staff.py`)

The Staff page `/staff` (list, search, role filter, sorting, Add staff), compared with the old Staff Manager (`/staff-dashboard/staff/manager/`) on 18 Nov 2026. Page objects: `page/staff_page.py` (`StaffPage`, `AddStaffDialog`); data: `test_data/staff_data.py`.

Read-only by default: the Add staff checks always leave Name empty, so nothing is created. Password-box checks need `STAFF_FORM_DUMMY_PASSWORD` (any dummy value). `TestCreate` creates up to 3 "QA Test Staff" logins and needs `RUN_MUTATING_TESTS=true STAFF_CREATE_PASSWORD=<password for the test logins>`.

| Bug | What happens |
| --- | --- |
| BUG-STAFF-1 | After a rejected submit the cursor goes to Password (the last field), not Name (the first error). |
| BUG-STAFF-2 | A username with spaces, or a single letter, is accepted. |
| BUG-STAFF-3 | Phone `0000000000` is accepted. |
| BUG-STAFF-4 | A password of 8 spaces is accepted (checked only with `STAFF_FORM_DUMMY_PASSWORD`). |
| BUG-STAFF-5 | Sorting "Joined on" oldest first lists staff without a join date first. |

v3 adds over the old page: role filter (counts match the old data; old "Faculty" is v3 "Teacher"), sortable columns, username/role columns, search/filter/sort kept in the URL, hidden password with a toggle, and clear per-field errors. Five pairs of existing usernames differ only in capital letters; `TestCreate` checks v3 refuses a new one.

## Attended Exams tests (`test_attended_exam.py`)

A student's Attended Exams page `/students/<id>/exams`, compared with the old dashboard's `/staff-dashboard/user/exams/<id>/` on 19 Nov 2026: all 176 attempts of EPS397925 matched (right, wrong, unanswered, mark, rank). Page object: `page/attended_exam_page.py`; data: `test_data/attended_exam_data.py` (`EXAMS_STUDENT_ID`, `EXAMS_EMPTY_STUDENT_ID`). Read-only; the tests check logic, not fixed counts.

| Bug | What happens |
| --- | --- |
| BUG-EXAM-1 | QUESTIONS shows 0 for older attempts (38 for EPS397925, all before 16 Jan 2026) although right + wrong + unanswered is more. |
| BUG-EXAM-2 | RANK shows 0 for unranked attempts instead of "—" (157 of 176). |
| BUG-EXAM-3 | `?page=99` shows "Showing 4,901–4,900 of 4,900" and "This student hasn't attended any exams yet." |
| BUG-EXAM-4 | Empty attempts (0 questions, nothing answered) are listed — 20 for EPS397925, often next to the real attempt. Same on the old dashboard. |
| BUG-EXAM-5 | Some attempts have a rank although nothing was answered (e.g. rank 916). Same on the old dashboard. |
| BUG-EXAM-6 | A student that doesn't exist gets "This page couldn't load", not "not found". |

v3 adds over the old page: QUESTIONS column, the batch under each exam, newest-first order with paging kept in the URL, and a clear empty state. It drops the old #, User and Phone columns.

Note: in the long-lived shared browser, Playwright's `page.url` can miss the app's in-page URL updates, so page objects use `BasePage.current_url()` (reads `location.href`).

## Student Activities tests (`test_student_activity.py`)

A student's Student Activities page `/students/<id>/activities`, compared with the old `/staff-dashboard/user/activities/<id>/` on 19 Nov 2026: for EPS397925 the default 30 days had the same 84 activities in the same order, and tag / single-day filters gave the same counts. Page object: `page/student_activity_page.py`; data: `test_data/student_activity_data.py`. Read-only; logic checks, not fixed counts.

| Bug | What happens |
| --- | --- |
| BUG-ACT-1 | The Tags menu has no "User logout" or "Course switched" (also missing on the old page), though students produce them and the API filters them. |
| BUG-ACT-2 | A range over 31 days in the URL silently shows the last 30 days, no message; the URL keeps the asked range. |
| BUG-ACT-3 | A reversed range (`from` after `to`) shows a different month (`from=19 Nov&to=20 Oct` → 20 Sep – 20 Oct). |
| BUG-ACT-4 | The 31-day limit isn't mentioned anywhere. |

v3 adds over the old page: readable activity types ("User login" instead of `user_login`), a date-range picker with future days disabled, filters kept in the URL, paging, and an empty state ("No activity in these dates.").

## Referrals tests (`test_referrals.py`)

A student's `/students/<id>/referrals`, compared with the old `/staff-dashboard/user/referrals/<id>/` on 25 Nov 2026 (EPS397925: no referrals on either). Page object: `page/referrals_page.py`; data: `test_data/referrals_data.py`. No student with referrals was found on dev, so the row checks need `REFERRALS_STUDENT_ID`.

| Bug | What happens |
| --- | --- |
| BUG-REF-1 | `?page=99` shows "Showing 4,901–4,900 of 4,900". |
| BUG-REF-2 | A student that doesn't exist gets "This page couldn't load", not "not found". |

## Staff Activities tests (`test_staff_activity.py`)

A student's `/students/<id>/staff-activities`, compared with the old `/staff-dashboard/staff/activities/<id>/` on 25 Nov 2026: EPS397925 has 138 activities; the newest 100 matched the old first page (staff, type, text, remarks). Page object: `page/staff_activity_page.py`; data: `test_data/staff_activity_data.py`.

| Bug | What happens |
| --- | --- |
| BUG-SA-1 | System events (no staff member) show STAFF "Deleted account" — 29 of 138. The old page showed "None". |
| BUG-SA-2 | The Tags menu has only the old page's 6 tags; 14 of the 17 types the student has (Call added, Enrolment added, …) can't be filtered, and `?tag=call_added` is ignored, though the API filters it. |
| BUG-SA-3 | `?page=99` shows "Showing 4,901–4,900 of 4,900" and "No staff activity on this account." |
| BUG-SA-4 | A student that doesn't exist gets "This page couldn't load". |

## Joined Today tests (`test_joined_today.py`)

`/enrolments/joined-today`, checked on develop on 25 Nov 2026: a new student who paid in full showed once Active (not while Pending). Page objects: `page/joined_today_page.py` (`JoinedTodayPage`, `EnrolmentPaymentsPage`); data: `test_data/joined_today_data.py`. `TestEndToEnd` adds a student, enrols and pays, and needs `RUN_MUTATING_TESTS=true`. The list API is slow on dev, so this page waits up to 60 s.

| Bug | What happens |
| --- | --- |
| BUG-JT-1 | The list request takes 7–47 s; the page gives up after 15 s and retries silently ("Loading results…", no error or retry button). |
| BUG-JT-2 | Searching a phone as shown ("+91 64586 47614") finds nothing. |
| BUG-JT-3 | The heading stays "Joined Today" when another day is picked. |
| BUG-JT-4 | A future date in the URL is accepted although the picker disables it. |
| BUG-JT-5 | No column shows the default sort. |
| BUG-JT-6 | Export CSV writes phones as bare numbers (Excel shows 9.16459E+11). |

Running against develop: `BASE_URL=https://develop.staff-dashboard-v3.pages.dev AUTH_STATE=.auth/develop_state.json`. The dashboard allows one session per user, so a test run logs out a browser signed in as the same user.

## Bulk Open tests (`test_bulk_open.py`)

`/enrolments/bulk-open`, compared with the old `/staff-dashboard/batch_bulk_open/` on 25 Nov 2026: same 1,689 batches and the same history. Page object: `page/bulk_open_page.py`; data: `test_data/bulk_open_data.py`. The tests never submit a filled form (a bulk open enrols every student of the source batches); only an empty Submit is pressed to check the errors.

| Bug | What happens |
| --- | --- |
| BUG-BO-1 | The To batch can also be picked in From batches; no error and Submit stays enabled (a batch opened into itself). |
| BUG-BO-2 | Two batches named "Offline Integrated Batch" look identical in the pickers (also on the old page). |
| BUG-BO-3 | History marks bulk opens "Success" with COUNT 0 (13 of 168). |
| BUG-BO-4 | FROM BATCHES is narrow, so a bulk open from 13 batches makes a 749 px tall row. |

v3 is better than the old page at: required-field errors on Submit, Make call disabled (and cleared) until Mentor required is ticked, searchable pickers that list the chosen batches, and the full paged history (old page: last 20).

## Mentor Bulk Update tests (`test_mentor_bulk_update.py`)

`/mentors/bulk-update`, compared with the old `/staff-dashboard/mentor_bulk_update/` on 25 Nov 2026: both list 97,241 enrolments, the same 430 mentors and the same counts/batches per mentor. Page object: `page/mentor_bulk_update_page.py`; data: `test_data/mentor_bulk_update_data.py`. Read-only: rows are ticked and the Update Mentor dialog is opened and cancelled; Update is never pressed.

| Bug | What happens |
| --- | --- |
| BUG-MBU-1 | "Selected students" lists `<name> · <phone>` only, so two enrolments of one student look identical. |
| BUG-MBU-2 | Row checkboxes are labelled "Select <name>" only; a student with several enrolments gets identical labels. |
| BUG-MBU-3 | Two mentors named "anjana" look identical in the mentor filter and the New mentor picker (also on the old page). |
| BUG-MBU-4 | "Recently assigned only" gives 652 in v3 but 50,590 on the old dashboard. |

v3 adds over the old page: search by name/phone/batch (kept in the URL), a MENTOR column, select-all per page, a selection panel that keeps ticks across searches, Update disabled until something is ticked, and a dialog that states how many enrolments will change.
