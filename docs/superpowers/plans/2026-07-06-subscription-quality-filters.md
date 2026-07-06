# Subscription Quality Filters Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Split subscription filtering into multi-select video quality and multi-select audio quality.

**Architecture:** Keep existing `FILTER_RESTYPE` for video quality and store new edits as JSON arrays for backward-compatible multi-select. Add `FILTER_AUDIO` to movie and TV subscription tables, normalize single strings or JSON arrays at filtering boundaries, and match selected values with OR within each dimension and AND across video/audio dimensions.

**Tech Stack:** Python, SQLite, SQLAlchemy models, Flask templates, existing Tabler form controls, unittest.

---

### Task 1: Backend Filter Behavior

**Files:**
- Create: `app/subscription_filters.py`
- Modify: `app/conf/moduleconf.py`
- Modify: `app/filter.py`
- Test: `tests/test_subscription_quality_filters.py`

- [x] Write failing tests for multi-select video OR, multi-select audio OR, and video/audio AND.
- [x] Run `./.venv/bin/python -m unittest tests.test_subscription_quality_filters` and confirm the current code fails.
- [x] Add normalization, serialization, and matching helpers in `app/subscription_filters.py`.
- [x] Add audio quality regexes under `ModuleConf.TORRENT_SEARCH_PARAMS["audio"]`.
- [x] Update `Filter.check_torrent_filter()` to use helper matching for `restype` and new `audio`.
- [x] Re-run `./.venv/bin/python -m unittest tests.test_subscription_quality_filters`.

### Task 2: Subscription Persistence And Schema Upgrade

**Files:**
- Create: `app/subscription_filter_schema.py`
- Modify: `app/db/models.py`
- Modify: `app/db/__init__.py`
- Modify: `app/helper/db_helper.py`
- Modify: `app/subscribe.py`
- Modify: `web/action.py`
- Modify: `web/apiv1.py`
- Test: `tests/test_subscription_quality_filters.py`

- [x] Write a failing schema test proving legacy `RSS_MOVIES` and `RSS_TVS` tables gain `FILTER_AUDIO`.
- [x] Add `FILTER_AUDIO` model columns and an `ensure_subscription_filter_schema()` upgrade helper.
- [x] Wire the schema helper into `app/db/__init__.py:update_db()`.
- [x] Persist `filter_audio` through WebAction, Subscribe, and DbHelper.
- [x] Return normalized video/audio lists from subscription detail APIs.
- [x] Re-run `./.venv/bin/python -m unittest tests.test_subscription_quality_filters`.

### Task 3: Web Subscription UI

**Files:**
- Modify: `web/templates/navigation.html`
- Modify: `web/templates/rss/movie_rss.html`
- Modify: `web/templates/rss/tv_rss.html`

- [x] Convert subscription video quality to checkbox multi-select using existing `select_GetSelectedVAL()` helpers.
- [x] Add audio quality checkbox multi-select using `AudioDict`.
- [x] Store and restore video/audio arrays in localStorage.
- [x] Show video and audio quality badges separately in movie and TV subscription cards.
- [x] Re-run targeted unit tests and `git diff --check`.
