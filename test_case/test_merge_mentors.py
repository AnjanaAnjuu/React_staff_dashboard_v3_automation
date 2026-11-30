"""Tests for Mentors > Merge (/mentors/merge).

Compared with the old /staff-dashboard/mentor_manager/ on 26 Nov 2026: both
list the same 430 active mentors with the same IDs, dates and usernames.

Read-only and safe: "Merge mentors" is never pressed, and the fixture blocks
every data-changing request, so a test also fails if the page tries to send
one (for example from Continue, Back or Cancel).

Tests named ``test_bug_*`` check a known v3 bug and FAIL until it is fixed:

    BUG-MM-1  Once chosen, Source and Target show only the mentor's name. With
              two mentors of the same name, both fields and the final
              question read "Move all ... of anjana to anjana? This can't be
              undone." The picker shows "#<id>", the chosen value doesn't.
    BUG-MM-2  The dialog doesn't warn "All students of this mentor will be
              transferred and it is irreversible." The old page shows this
              under Source; v3 doesn't show it next to Source.

Run:
    pytest test_case/test_merge_mentors.py -v
"""

from __future__ import annotations

import re
from collections import Counter
from datetime import datetime

import pytest

from page.merge_mentors_page import MergeMentorsPage, parse_created
from test_data import merge_mentors_data as data


def _text_key(text: str) -> str:
    """The server sorts text ignoring case, spaces and punctuation ("aiswaryam..." before "aiswarya r...")."""
    return re.sub(r"[^a-z0-9]", "", text.lower())


def _two(page: MergeMentorsPage) -> tuple[dict, dict]:
    rows = page.rows()
    return rows[0], rows[1]


# ---------------------------------------------------------------------------
# The list
# ---------------------------------------------------------------------------
class TestPage:
    def test_heading_description_and_title(self, merge_mentors):
        assert merge_mentors.heading() == "Merge Mentors"
        assert merge_mentors.description() == MergeMentorsPage.DESCRIPTION_TEXT
        assert merge_mentors.page.title().startswith("Merge Mentors")

    def test_in_the_side_menu(self, merge_mentors):
        page = merge_mentors.page
        link = page.locator("a[href='/mentors/merge']:visible").first
        if not link.count():  # narrow window: the menu is behind a button
            page.locator("[aria-label='Open menu']:visible, button:has-text('Open menu'):visible").first.click()
            link.wait_for(state="visible")
        assert link.inner_text().strip() == "Merge"

    def test_columns_and_default_sort(self, merge_mentors):
        assert merge_mentors.column_headers() == MergeMentorsPage.EXPECTED_COLUMNS
        assert merge_mentors.sort_state() == {"NAME": "ascending"}

    def test_first_page(self, merge_mentors):
        rows = merge_mentors.rows()
        assert len(rows) == MergeMentorsPage.PAGE_SIZE
        assert merge_mentors.total() >= data.TOTAL_MIN
        for r in rows:
            assert r["id"].isdigit() and r["name"] and r["username"], r
            assert parse_created(r["created"]) <= datetime.now()
        names = [_text_key(r["name"]) for r in rows]
        assert names == sorted(names)

    def test_page_sizes(self, merge_mentors):
        assert merge_mentors.page_size_options() == MergeMentorsPage.PAGE_SIZES
        merge_mentors.set_page_size(100)
        assert merge_mentors.query_params().get("pageSize") == "100"
        assert len(merge_mentors.rows()) == 100

    def test_paging(self, merge_mentors):
        first = [r["id"] for r in merge_mentors.rows()]
        assert not merge_mentors.button_enabled(MergeMentorsPage.PREVIOUS_PAGE)
        merge_mentors.go(MergeMentorsPage.NEXT_PAGE)
        assert merge_mentors.query_params().get("page") == "2"
        assert not set(first) & {r["id"] for r in merge_mentors.rows()}
        merge_mentors.go(MergeMentorsPage.LAST_PAGE)
        start, end, total = merge_mentors.showing()
        assert end == total and len(merge_mentors.rows()) == end - start + 1
        assert not merge_mentors.button_enabled(MergeMentorsPage.NEXT_PAGE)


class TestSearch:
    def test_by_name_any_case_and_spaces(self, merge_mentors):
        name = merge_mentors.rows()[0]["name"]
        for term in (name, name.upper(), f"  {name}  "):
            merge_mentors.search(term)
            assert merge_mentors.rows() and all(name.lower() in r["name"].lower() for r in merge_mentors.rows())

    def test_by_id(self, merge_mentors):
        row = merge_mentors.rows()[0]
        merge_mentors.search(row["id"])
        assert [r["id"] for r in merge_mentors.rows()] == [row["id"]]

    def test_by_username(self, merge_mentors):
        row = merge_mentors.rows()[0]
        part = re.split(r"[@ ]", row["username"])[0]
        merge_mentors.search(part)
        assert row["id"] in [r["id"] for r in merge_mentors.rows()]

    def test_search_in_url_and_survives_reload(self, merge_mentors):
        row = merge_mentors.rows()[0]
        merge_mentors.search(row["id"])
        assert merge_mentors.query_params().get("q") == row["id"]
        merge_mentors.page.reload()
        merge_mentors.wait_until_loaded()
        assert [r["id"] for r in merge_mentors.rows()] == [row["id"]]

    def test_no_match(self, merge_mentors):
        merge_mentors.search(data.NO_MATCH)
        assert merge_mentors.is_empty()
        assert merge_mentors.empty_message() == data.NO_MATCH_MESSAGE


class TestSort:
    @pytest.mark.parametrize("column,key,param", [
        ("#", lambda r: int(r["id"]), "id"),
        ("CREATED", lambda r: parse_created(r["created"]), "created"),
        ("USERNAME", lambda r: _text_key(r["username"]), "username"),
    ])
    def test_both_ways(self, merge_mentors, column, key, param):
        for _ in range(2):
            merge_mentors.sort_by(column)
            state = merge_mentors.sort_state()
            assert list(state) == [column] and merge_mentors.query_params().get("sort") == param
            values = [key(r) for r in merge_mentors.rows()]
            assert values == sorted(values, reverse=state[column] == "descending"), (state, values[:5])

    def test_name_z_to_a(self, merge_mentors):
        merge_mentors.sort_by("NAME")
        assert merge_mentors.sort_state() == {"NAME": "descending"}
        names = [_text_key(r["name"]) for r in merge_mentors.rows()]
        assert names == sorted(names, reverse=True)


# ---------------------------------------------------------------------------
# The Merge Mentors dialog (Merge mentors is never pressed)
# ---------------------------------------------------------------------------
class TestDialog:
    def test_opens_empty(self, merge_mentors):
        merge_mentors.open_dialog()
        text = merge_mentors.dialog_text()
        assert MergeMentorsPage.DIALOG_TEXT in text
        assert "The mentor whose students move." in text and "The mentor who takes them over." in text
        assert merge_mentors.label("source") == merge_mentors.label("target") == MergeMentorsPage.PLACEHOLDER

    def test_continue_with_nothing_chosen(self, merge_mentors):
        merge_mentors.open_dialog()
        merge_mentors.press_continue()
        assert merge_mentors.errors() == MergeMentorsPage.EMPTY_ERRORS
        assert merge_mentors.invalid("source") and merge_mentors.invalid("target")
        assert not merge_mentors.on_confirm_step()

    def test_continue_without_target(self, merge_mentors):
        a, _ = _two(merge_mentors)
        merge_mentors.open_dialog()
        merge_mentors.choose("source", a["id"], a["id"])
        merge_mentors.press_continue()
        assert merge_mentors.errors() == [MergeMentorsPage.EMPTY_ERRORS[1]]
        assert not merge_mentors.on_confirm_step()

    def test_picker_lists_every_mentor_with_id(self, merge_mentors):
        total = merge_mentors.total()
        merge_mentors.open_dialog()
        options = merge_mentors.options("source")
        assert len(options) == total
        assert all(oid.isdigit() for _, oid in options)

    @pytest.mark.parametrize("by", ["name", "id"])  # the picker doesn't search usernames
    def test_picker_search(self, merge_mentors, by):
        a, _ = _two(merge_mentors)
        term = {"name": a["name"], "id": a["id"]}[by]
        merge_mentors.open_dialog()
        assert a["id"] in [oid for _, oid in merge_mentors.options("source", term)]

    def test_source_is_not_offered_as_target(self, merge_mentors):
        a, _ = _two(merge_mentors)
        merge_mentors.open_dialog()
        merge_mentors.choose("source", a["id"], a["id"])
        assert a["id"] not in [oid for _, oid in merge_mentors.options("target", a["id"])]

    def test_confirm_step_names_both_mentors(self, merge_mentors):
        a, b = _two(merge_mentors)
        merge_mentors.open_dialog()
        merge_mentors.choose("source", a["id"], a["id"])
        merge_mentors.choose("target", b["id"], b["id"])
        merge_mentors.press_continue()
        assert merge_mentors.on_confirm_step()
        assert (f"Move all active and expired enrolments of {a['name']} to {b['name']}? "
                "This can't be undone.") in merge_mentors.dialog_text()

    def test_back_keeps_the_choices(self, merge_mentors):
        a, b = _two(merge_mentors)
        merge_mentors.open_dialog()
        merge_mentors.choose("source", a["id"], a["id"])
        merge_mentors.choose("target", b["id"], b["id"])
        merge_mentors.press_continue()
        merge_mentors.back()
        assert (merge_mentors.label("source"), merge_mentors.label("target")) == (a["name"], b["name"])

    @pytest.mark.parametrize("how", ["cancel", "close_with_escape"])
    def test_closing_sends_nothing_and_starts_fresh(self, merge_mentors, how):
        a, b = _two(merge_mentors)
        merge_mentors.open_dialog()
        merge_mentors.choose("source", a["id"], a["id"])
        merge_mentors.choose("target", b["id"], b["id"])
        getattr(merge_mentors, how)()
        merge_mentors.open_dialog()
        assert merge_mentors.label("source") == merge_mentors.label("target") == MergeMentorsPage.PLACEHOLDER
        assert not merge_mentors.sent_writes

    def test_escape_on_the_confirm_step_sends_nothing(self, merge_mentors):
        a, b = _two(merge_mentors)
        merge_mentors.open_dialog()
        merge_mentors.choose("source", a["id"], a["id"])
        merge_mentors.choose("target", b["id"], b["id"])
        merge_mentors.press_continue()
        merge_mentors.close_with_escape()
        assert not merge_mentors.sent_writes
        assert merge_mentors.total() >= data.TOTAL_MIN

    def test_bug_same_name_mentors_can_be_told_apart(self, merge_mentors):
        mentors = merge_mentors.all_mentors()
        counts = Counter(m["name"] for m in mentors)
        name = next((n for n, c in counts.items() if c > 1), None)
        if not name:
            pytest.skip("No two active mentors share a name")
        a, b = [m for m in mentors if m["name"] == name][:2]
        merge_mentors.open(q=a["id"])
        merge_mentors.open_dialog()
        merge_mentors.choose("source", a["id"], a["id"])
        merge_mentors.choose("target", b["id"], b["id"])
        labels = (merge_mentors.label("source"), merge_mentors.label("target"))
        merge_mentors.press_continue()
        question = next(line for line in merge_mentors.dialog_text().split("\n") if line.startswith("Move all"))
        assert labels[0] != labels[1], (
            f"BUG-MM-1: merging #{a['id']} into #{b['id']}, both fields read {labels[0]!r} and the "
            f"confirm step asks {question!r}; the IDs shown in the picker are dropped once chosen"
        )

    def test_bug_warns_students_transfer_and_irreversible(self, merge_mentors):
        merge_mentors.open_dialog()
        text = " ".join(merge_mentors.dialog_text().split()).lower()
        assert MergeMentorsPage.TRANSFER_WARNING.lower() in text, (
            f"BUG-MM-2: the Merge Mentors dialog doesn't say {MergeMentorsPage.TRANSFER_WARNING!r} "
            "(the old dashboard shows it under Source)"
        )
