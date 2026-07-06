# Media Library Subtitle Download Design

## Goal

Add a dedicated subtitle download page backed by the synced media-server library, so users can find existing movies and download subtitles beside the matched video file without using the file manager.

## Scope

- Show movie entries from the local media-server sync database.
- Resolve media-server paths from the sync database to configured local movie paths before file checks.
- Scan each movie directory for existing external subtitle files and show them in the list.
- Reuse the existing configured subtitle provider flow, including Assrt candidate selection.
- Download selected subtitles to the video path using the current Emby-friendly Assrt naming rules.
- Leave TV subtitle downloads out of the first write path unless a concrete episode file path is available.

## Architecture

The local media-server sync database remains the source of truth for the list. A focused helper will query `MEDIASYNC_ITEMS`, resolve synced media-server paths against configured local movie paths, filter entries with real file paths, and enrich each item with existing subtitle files found beside the video. WebAction exposes a listing command for the new page, while subtitle search and download reuse the existing `download_subtitle` command. The page reuses the existing Assrt candidate UI pattern, but lives outside file management.

## Data Flow

1. The page requests paginated subtitle library items.
2. The backend reads `media.db`, returns movie title/year/library/path and existing subtitles.
3. User clicks search subtitles on a movie row.
4. Backend builds the same subtitle item payload used by file-manager subtitle download.
5. Assrt returns candidates, the page shows names, language, format, downloads, views, score, upload time, and bundled files.
6. User selects one candidate and backend downloads it next to the movie file.
7. The row refreshes existing subtitles so the new file is visible immediately.

## Error Handling

- Missing or stale media path returns a clear message and keeps the row visible.
- Non-movie synced items are not offered for first-phase download.
- Existing subtitle scan ignores unreadable directories and returns an empty list instead of failing the page.
- Assrt/provider errors are surfaced through the same modal pattern currently used by file-manager subtitle downloads.

## Testing

Backend tests cover local sync item listing, subtitle file scanning, and search/download payload construction without calling Assrt. Existing Assrt tests continue to cover candidate normalization and file naming.
