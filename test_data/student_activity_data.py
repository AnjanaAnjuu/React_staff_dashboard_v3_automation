"""Inputs for the Student Activities tests. Override any value with an env var.

The tests check logic, not exact numbers (students keep using the app). On
19 Nov 2026 STUDENT_ID had 84 activities in the default 30 days and the old
dashboard and v3 listed the same 84, in the same order.
"""

from __future__ import annotations

import os

STUDENT_ID = os.getenv("ACTIVITY_STUDENT_ID", "397925")
# A range in which STUDENT_ID did nothing (before they joined on 28 Feb 2024).
EMPTY_RANGE = {"from": os.getenv("ACTIVITY_EMPTY_FROM", "2024-01-01"), "to": os.getenv("ACTIVITY_EMPTY_TO", "2024-01-31")}
EMPTY_TEXT = "No activity in these dates."

# Tags in the old dashboard's Tag list (v3 shows the same, made readable).
OLD_TAGS = [
    "chapter_quiz_completed", "checkpoint_quiz_completed", "concept_video_completed", "concept_video_watched",
    "custom_practice_problem_quiz_completed", "custom_practice_theory_quiz_completed",
    "custom_quick_practice_quiz_completed", "custom_revision_quiz_completed", "exam_attended",
    "exam_started_current", "exam_started_past", "exam_submitted", "lesson_pdf_downloaded", "lesson_pdf_opened",
    "lesson_video_completed", "lesson_video_watched", "problem_based_quiz_completed", "profile_avatar_updated",
    "profile_name_updated", "profile_updated", "quick_practice_completed", "resource_file_downloaded",
    "resource_file_opened", "resource_pdf_opened", "resource_video_completed", "resource_video_downloaded",
    "resource_video_watched", "scheduled_revision_daily_task_completed", "scheduled_revision_quiz_completed",
    "study_daily_task_completed", "subtopic_pdf_downloaded", "subtopic_pdf_opened", "subtopic_quiz_attended",
    "subtopic_video_completed", "subtopic_video_downloaded", "subtopic_video_progress_force_update",
    "subtopic_video_watched", "syllabus_changed", "topic_problem_quiz_completed",
    "topic_quick_practice_quiz_completed", "topic_quiz_completed", "topic_theory_quiz_completed",
    "user_login", "user_signup",
]
# Activity types students produce that neither Tag list offers (the API filters them fine).
MISSING_TAGS = ["user_logout", "course_switched"]
# Tags to filter by in the tests.
FILTER_TAGS = ["user_login", "exam_submitted"]
