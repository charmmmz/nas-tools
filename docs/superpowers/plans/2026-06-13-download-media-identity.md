# Download Media Identity Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Persist the TMDB identity attached to search-result downloads and return that identity in active download snapshots.

**Architecture:** Add a focused backend helper for download identity schema, extraction, indexing, and merge behavior. Wire it into `WebAction.__download()` after successful downloader submission and into `get_downloading()` before falling back to title-based media recognition.

**Tech Stack:** Python, SQLite, SQLAlchemy model definitions, existing unittest suite.

---

## File Structure

- Create `app/download_media_identity.py`: schema guard and pure helper functions for extracting and merging identity data.
- Modify `app/db/models.py`: add `DOWNLOADMEDIAIDENTITY` model.
- Modify `app/db/__init__.py`: call the new schema guard from `update_db()`.
- Modify `app/helper/db_helper.py`: add upsert and lookup methods for download identity records.
- Modify `web/action.py`: record identity after successful download and merge identity into downloading snapshots.
- Create `tests/test_download_media_identity.py`: unit coverage for schema and pure helper behavior.

## Task 1: Add Helper And Tests

- [x] Write tests for schema creation, download id extraction, identity payload extraction, identity indexing, and torrent merge behavior.
- [x] Run `python3 -m unittest tests.test_download_media_identity` and confirm failure because the helper does not exist.
- [x] Create `app/download_media_identity.py` with the minimal helper functions.
- [x] Re-run `python3 -m unittest tests.test_download_media_identity` and confirm pass.

## Task 2: Persist Identity Records

- [x] Add `DOWNLOADMEDIAIDENTITY` to `app/db/models.py`.
- [x] Add `ensure_download_media_identity_schema()` to `app/db/__init__.py`.
- [x] Add `upsert_download_media_identity()` and `get_download_media_identities()` to `DbHelper`.
- [x] Wire `WebAction.__download()` to persist a record after successful `Downloader().download()`.
- [x] Add or extend tests to assert the expected method calls.

## Task 3: Merge Identity Into Downloads

- [x] Update `WebAction.get_downloading()` to fetch identity records for active ids and names.
- [x] Merge `tmdbid`, `type`, `year`, `title`, and poster image into each torrent when identity exists.
- [x] Keep the existing `Media().get_media_info()` fallback for unmatched legacy tasks.
- [x] Run focused backend tests for download identity and search result scope behavior.

## Task 4: Verification

- [x] Run `python3 -m unittest tests.test_download_media_identity tests.test_search_result_scope`.
- [x] Run `python3 -m py_compile app/download_media_identity.py app/db/__init__.py app/db/models.py app/helper/db_helper.py web/action.py`.
- [x] Run `git diff --check`.
- [x] Inspect staged diff carefully to avoid unrelated dirty files.
