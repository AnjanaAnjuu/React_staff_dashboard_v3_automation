"""Tests for Update Remarks on a student's page (/students/<id>).

Compared with the old dashboard's "Student Remark" dialog on 18 Nov 2026.

Read-only by default: they open the dialog, type, and close it without
saving. TestSave saves remarks and runs only with RUN_MUTATING_TESTS=true and
REMARKS_EDIT_STUDENT_ID; it puts the original remark back afterwards.

Tests named ``test_bug_*`` check a known v3 bug and FAIL until it is fixed:

    BUG-REMARK-1  A long remark without spaces (e.g. a pasted link) spills out
                  of the Remarks section and the whole page scrolls sideways.
    BUG-REMARK-2  The 2000-character limit is only shown after pressing Save:
                  no counter and no maxlength while typing or pasting.
    BUG-REMARK-3  The toast after saving a remark says "Student details saved."

Run:
    pytest test_case/test_update_remarks.py -v
    RUN_MUTATING_TESTS=true REMARKS_EDIT_STUDENT_ID=772079 pytest test_case/test_update_remarks.py -v
"""

from __future__ import annotations

import pytest

from page.update_remarks_page import UpdateRemarksPage
from test_data import remarks_data as data


@pytest.fixture
def student(remarks) -> UpdateRemarksPage:
    """VIEW_STUDENT_ID's page; the dialog is not open yet."""
    return remarks(data.VIEW_STUDENT_ID)


@pytest.fixture
def dialog(student) -> UpdateRemarksPage:
    return student.open_dialog()


# ---------------------------------------------------------------------------
# Opening and closing (read-only)
# ---------------------------------------------------------------------------
class TestDialog:
    def test_button_is_in_remarks_section_and_named(self, student):
        assert student.has_open_button()
        assert student.open_button_name() == "Update Remarks"

    def test_title_label_and_focus(self, dialog):
        assert dialog.title() == "Update Remarks"
        assert dialog.label() == "Remarks"
        assert dialog.textarea_has_focus(), "The cursor should be in the Remarks box"

    def test_box_shows_the_current_remark(self, student):
        shown = student.shown_remark()
        student.open_dialog()
        expected = "" if shown == UpdateRemarksPage.EMPTY_TEXT else shown
        assert " ".join(student.value().split()) == " ".join(expected.split())

    def test_save_disabled_until_text_changes(self, dialog):
        assert not dialog.save_enabled()

    def test_spaces_only_do_not_enable_save(self, dialog):
        dialog.type_remark("   ")
        assert not dialog.save_enabled()

    def test_text_enables_save(self, dialog):
        dialog.type_remark(data.REMARK)
        assert dialog.save_enabled()

    @pytest.mark.parametrize("how", ["cancel", "close_with_x", "close_with_escape"])
    def test_closing_discards_the_draft(self, student, how):
        before = student.shown_remark()
        student.open_dialog().type_remark(data.REMARK)
        getattr(student, how)()
        assert student.shown_remark() == before
        student.open_dialog()
        assert data.REMARK not in student.value(), "The unsaved draft came back on reopening"

    def test_typing_and_deleting_keeps_save_disabled(self, dialog):
        box = dialog.loc(dialog.TEXTAREA).first
        box.press("End")
        box.press_sequentially("x")   # type a letter...
        box.press("Backspace")        # ...and delete it again, as a user would
        assert not dialog.save_enabled(), "The remark is unchanged after typing and deleting, but Save is enabled"

    def test_bug_limit_is_shown_while_typing(self, dialog):
        assert dialog.max_length() == UpdateRemarksPage.LIMIT or dialog.shows_character_count(), (
            f"BUG-REMARK-2: the box has no maxlength and no character count; the {UpdateRemarksPage.LIMIT}-"
            f"character limit only appears after pressing Save ({UpdateRemarksPage.LIMIT_MESSAGE!r})"
        )


# ---------------------------------------------------------------------------
# Saving. CHANGES DATA: opt-in, and the original remark is restored.
# ---------------------------------------------------------------------------
@pytest.mark.mutating
@pytest.mark.skipif(not (data.RUN_MUTATING_TESTS and data.EDIT_STUDENT_ID),
                    reason="Saves remarks: set RUN_MUTATING_TESTS=true and REMARKS_EDIT_STUDENT_ID")
class TestSave:
    @pytest.fixture
    def editor(self, remarks):
        page = remarks(data.EDIT_STUDENT_ID)
        page.open_dialog()
        original = page.value()
        page.close_with_escape()
        yield page
        # Put the original remark back.
        page.open_url(page.page.url)
        page.wait_until(page.has_open_button)
        page.open_dialog()
        if page.value() != original:
            page.paste_remark(original)
            page.save()
        elif page.is_open():
            page.close_with_escape()

    def _save(self, editor, text, paste=False):
        editor.open_dialog()
        (editor.paste_remark if paste else editor.type_remark)(text)
        return editor.save()

    def test_saved_remark_is_shown(self, editor):
        result = self._save(editor, data.REMARK)
        assert result["closed"], result
        assert editor.shown_remark() == data.REMARK

    def test_saved_remark_survives_reload_and_fills_the_box(self, editor):
        self._save(editor, data.REMARK)
        editor.page.reload()
        editor.wait_until(editor.has_open_button)
        assert editor.shown_remark() == data.REMARK
        editor.open_dialog()
        assert editor.value() == data.REMARK
        assert not editor.save_enabled()

    def test_saving_replaces_the_old_remark(self, editor):
        self._save(editor, data.REMARK)
        self._save(editor, data.REMARK + " 2")
        assert editor.shown_remark() == data.REMARK + " 2"

    def test_line_breaks_are_kept(self, editor):
        self._save(editor, data.MULTI_LINE, paste=True)
        assert editor.shown_remark() == data.MULTI_LINE

    def test_html_is_shown_as_text(self, editor):
        self._save(editor, data.HTML_REMARK)
        assert editor.shown_remark() == data.HTML_REMARK
        assert not editor.section_has_html("b")

    def test_limit_is_accepted(self, editor):
        text = "QA " + "x" * (UpdateRemarksPage.LIMIT - 3)
        result = self._save(editor, text, paste=True)
        assert result["closed"], result
        assert len(editor.shown_remark()) == UpdateRemarksPage.LIMIT

    def test_over_limit_is_refused(self, editor):
        before = editor.shown_remark()
        result = self._save(editor, "x" * (UpdateRemarksPage.LIMIT + 1), paste=True)
        assert not result["closed"]
        assert UpdateRemarksPage.LIMIT_MESSAGE in result["errors"]
        editor.close_with_escape()
        assert editor.shown_remark() == before

    def test_empty_box_removes_the_remark(self, editor):
        self._save(editor, data.REMARK)
        result = self._save(editor, "", paste=True)
        assert result["closed"], result
        assert editor.shown_remark() == UpdateRemarksPage.EMPTY_TEXT

    def test_bug_toast_says_remarks_were_saved(self, editor):
        result = self._save(editor, data.REMARK)
        assert any("remark" in t.lower() for t in result["toasts"]), (
            f"BUG-REMARK-3: after saving a remark the toast says {result['toasts']}; it should mention remarks"
        )

    def test_bug_long_word_stays_inside_the_section(self, editor):
        self._save(editor, "https://example.com/" + "a" * 300, paste=True)
        overflow = editor.overflow()
        assert not overflow["section"] and not overflow["page"], (
            f"BUG-REMARK-1: a long remark without spaces spills out of the Remarks section "
            f"(section overflows: {overflow['section']}, page scrolls sideways: {overflow['page']})"
        )
