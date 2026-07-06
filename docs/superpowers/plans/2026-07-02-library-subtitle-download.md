# Media Library Subtitle Download Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a dedicated subtitle download page from the synced media-server library, with existing subtitle scanning and Assrt candidate download.

**Architecture:** Add a focused backend helper for querying `MEDIASYNC_ITEMS`, resolving media-server paths to configured local movie paths, and scanning sibling subtitle files. Wire listing through `WebAction` and `/api/v1/library/subtitles/items`, then add a Tabler page and navbar entry under download management that reuse the existing `download_subtitle` Assrt candidate workflow.

**Tech Stack:** Flask/Flask-RESTX, SQLAlchemy SQLite models, Jinja templates, jQuery AJAX, existing `Subtitle` provider abstraction, unittest.

---

### Task 1: Backend Library Subtitle Query

**Files:**
- Create: `app/library_subtitle.py`
- Modify: `app/db/media_db.py`
- Test: `tests/test_library_subtitle.py`

- [ ] Write failing tests for movie item listing and subtitle scanning.
- [ ] Add `MediaDb.get_items(...)` pagination for `MEDIASYNC_ITEMS`.
- [ ] Implement `LibrarySubtitleService.list_items(...)`, media-server path resolution, and sibling subtitle scan.
- [ ] Run `./.venv/bin/python -m unittest tests.test_library_subtitle`.

### Task 2: Backend List Action And Existing Download Reuse

**Files:**
- Modify: `app/library_subtitle.py`
- Modify: `web/action.py`
- Modify: `web/apiv1.py`
- Test: `tests/test_library_subtitle.py`

- [ ] Write failing tests for subtitle item payload construction and action responses.
- [ ] Add a WebAction command for library subtitle list data.
- [ ] Add `/api/v1/library/subtitles/items`.
- [ ] Reuse the existing `download_subtitle` WebAction command for Assrt candidate search and selected candidate download.
- [ ] Run `./.venv/bin/python -m unittest tests.test_library_subtitle tests.test_assrt_subtitle`.

### Task 3: Web Page And Navigation

**Files:**
- Create: `web/templates/library/subtitles.html`
- Modify: `web/main.py`
- Modify: `web/static/components/layout/navbar/index.js`
- Test: `tests/test_library_subtitle_ui.py`

- [ ] Write failing template/navigation tests.
- [ ] Add `/library_subtitles` route.
- [ ] Add page UI with filters, existing subtitle chips, search action, and Assrt candidate modal.
- [ ] Add navbar item under download management.
- [ ] Run focused UI tests and backend tests.

### Task 4: Verification

**Files:**
- Existing backend and template files.

- [ ] Run `./.venv/bin/python -m unittest tests.test_library_subtitle tests.test_library_subtitle_ui tests.test_assrt_subtitle`.
- [ ] Run `./.venv/bin/python -m compileall app web`.
- [ ] Review `git diff --check`.
