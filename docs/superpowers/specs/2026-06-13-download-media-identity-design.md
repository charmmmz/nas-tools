# Download Media Identity Design

## Goal

Downloads opened from iOS should be able to open the matching TMDB media detail without re-guessing from the torrent title.

## Current Behavior

Search result rows already store `TMDBID`, `TYPE`, `YEAR`, `POSTER`, and title data in `SEARCH_RESULT_INFO`. When the user downloads a search result, `WebAction.__download()` adds the torrent but does not persist a stable link from the download task to that search result identity. Later `get_downloading()` asks the downloader for active tasks and only receives task `id`, `name`, speed, state, and progress. The code then tries to identify the media again from the task name, which is unreliable for titles like `The.Punisher.One.Last.Kill.2026...`.

## Approach

Add a small `DOWNLOAD_MEDIA_IDENTITY` table that records the identity known at download-submit time. The table stores the downloader task id when available and always stores the original torrent name, because qBittorrent currently returns only a boolean from `add_torrent()`. Download snapshots merge identity by task id first and task name second.

## Data Flow

1. A web or mobile search result download posts `id` and optional `search_id`.
2. `WebAction.__download()` loads the exact `SEARCH_RESULT_INFO` row.
3. After `Downloader().download()` succeeds, the backend stores a `DOWNLOAD_MEDIA_IDENTITY` record with `download_id` when available, plus `torrent_name`, `tmdbid`, `type`, `title`, `year`, `poster`, and related metadata.
4. `get_downloading()` fetches active downloader tasks, looks up identities for all active task ids and names, and adds `tmdbid`, `type`, `year`, `title`, and `image` to each torrent dict.
5. If no stored identity exists, the current media-name recognition fallback remains in place.

## Scope

This change does not modify downloader clients, torrent tags, or iOS media-detail routing. iOS already decodes `tmdbid` and `type`; it only needs the backend response to include them.

## Verification

Backend unit tests cover schema creation, payload extraction from search result rows, id/name matching, and merging into the downloading response. Existing iOS decoding tests already cover `DownloadTask.mediaDetailItem` when `tmdbid/type` are present.
