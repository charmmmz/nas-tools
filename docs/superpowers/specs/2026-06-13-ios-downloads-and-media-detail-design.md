# NASTOOL iOS Downloads And Media Detail Design

## Goal

Improve the iOS app's Downloads and media detail experience so it matches the richer information structure users already see in the NASTOOL web UI.

The first implementation should:

- Show poster artwork in the Downloads tab.
- Let users tap a download task and see a reliable task detail screen.
- Reuse one shared media detail sheet from Home and Downloads.
- Reveal richer web-like media information when the detail sheet is pulled up.

The design intentionally avoids a full web parity rewrite. Similar media, recommended media, actor profile navigation, and person detail pages stay out of the first pass.

## Current Context

The iOS app already has these pieces:

- `DownloadsView` renders active download tasks from `DownloadTask`.
- `DownloadTask` already decodes `imagePath` from the backend's `image` field.
- Home poster cards open `HomeMediaDetailView` in a sheet with medium and large detents.
- `HomeMediaDetailView` calls `/api/v1/media/detail` through `NastoolAPIClient.fetchHomeMediaDetail`.
- The detail API already returns richer web fields: genres, runtime, facts, crews, actors, external links, poster, backdrop, ratings, favorite state, and subscription id.

The missing pieces are:

- Downloads does not pass an image base URL or render poster artwork.
- Downloads has no task detail route.
- Download tasks do not consistently expose enough media identity to jump directly into `/api/v1/media/detail`.
- The iOS media detail model decodes only a subset of the existing backend detail payload.
- The iOS media detail sheet does not yet render web-like facts, crews, or actors.

## Decisions

- Use a Downloads task detail screen as the reliable tap target.
- Reuse the existing media detail sheet instead of creating separate Home and Downloads detail implementations.
- Treat `tmdbid` plus media `type` as the canonical identity for opening media detail.
- If a download task lacks canonical media identity, keep the task detail usable and offer a best-effort match action.
- Use portrait poster sizing for downloads artwork, with a 2:3 aspect ratio.
- Add richer media detail content only at the large sheet detent.
- Keep existing Home medium-sheet behavior familiar and lightweight.

## Downloads Experience

### Downloads List

Each task row shows:

- Poster thumbnail with 2:3 aspect ratio.
- Title or task name.
- Progress.
- Speed.
- State.
- Existing task actions.

Poster behavior:

- Resolve `DownloadTask.imagePath` against the authenticated server base URL when it is relative.
- Use the absolute image URL unchanged when the backend already returns one.
- Show a stable placeholder when the image is missing or fails to load.
- Keep row height stable while images load.

Row interaction:

- Tapping the task row opens a task detail screen.
- Buttons inside the row keep their existing behavior and do not trigger row navigation.

### Download Task Detail

The task detail screen is the fallback-safe destination for every download task.

It shows:

- Large poster or placeholder.
- Task title.
- State and progress.
- Speed.
- Download id or hash when available.
- Raw task name when it differs from the display title.
- Existing download actions that are safe in the current state.

If the task has canonical media identity, the detail screen shows a `查看媒体详情` action.

If the task does not have canonical media identity, it shows a `尝试匹配媒体详情` action. Matching is best-effort and does not block or modify the download task. A failed match leaves the user on the task detail screen with a clear message.

## Shared Media Detail

### Entry Points

Home continues to open media detail directly from poster taps.

Downloads opens media detail from the task detail screen when:

- The task includes canonical `tmdbid` and `type`, or
- A best-effort match resolves to canonical media identity.

The shared detail input should be a small value model, for example:

- `tmdbID`
- `mediaType`
- `title`
- `year`
- `posterPath`

Home and Downloads can both construct this model without depending on each other's feature-specific row models.

### Sheet Behavior

The detail sheet keeps two detents:

- Medium: title, rating badges, primary actions, and overview.
- Large: medium content plus facts, creators, actors, and external links.

Use SwiftUI's `presentationDetents(_:selection:)` so the view can adapt visible sections to the selected detent. Apple's documentation describes this modifier as the way to set available sheet detents and control the selected detent.

The sheet should not reload media detail solely because the detent changes.

## Media Detail Content

Extend the iOS detail model to decode the backend fields that already exist:

- `genres`
- `runtime`
- `fact`
- `crews`
- `actors`
- `link`
- `douban_link`

### Medium Detent

Keep the current compact experience:

- Backdrop or poster hero.
- Title and year.
- Rating badges.
- Search resources action.
- Subscribe or subscription state action.
- Overview.

### Large Detent

Add richer content below the overview:

- Compact info chips for runtime and genres.
- Facts section with key-value rows from backend `fact`.
- Creators section from backend `crews`.
- Actor carousel from backend `actors`.
- External links for TMDB and Douban when present.

Actor cards show:

- Profile image or placeholder.
- Actor name.
- Role name when present.

The first pass does not open actor detail pages from these cards.

## Backend Contract

The first implementation should reuse `/api/v1/media/detail` for media detail. No new detail endpoint is needed.

Downloads may need backend payload additions so each task can optionally include canonical media identity:

- `tmdbid`
- `type`
- `year`
- normalized display title if available

These fields are additive. Existing clients should continue to work when the fields are missing.

If the backend cannot determine identity for a task, it should omit these fields rather than inventing a low-confidence id.

## Best-Effort Matching

Matching is only used when a download task lacks canonical identity.

Input:

- Task title or name.
- Optional year parsed or supplied by the backend.

Output:

- A single canonical `tmdbid` and `type`, or
- A no-match result.

Rules:

- Do not auto-open a media detail page for ambiguous matches.
- Do not change the download task metadata as part of matching.
- Prefer an existing backend search or recognition path over direct TMDB calls from the iOS app.

## Error Handling

Downloads poster loading:

- Missing or failing artwork falls back to placeholder UI.

Task detail:

- Missing media identity is not an error.
- Failed matching shows an inline message and keeps task details visible.

Media detail:

- Detail API failures show the existing retry affordance.
- Missing optional sections are hidden instead of rendered as empty headers.
- Actor and crew image failures use placeholders.

## Testing

Add or update tests for:

- Relative and absolute image URL resolution for download posters.
- Decoding richer `HomeMediaDetail` fields.
- Decoding additive download task media identity fields.
- Task detail state when canonical media identity is present.
- Task detail state when canonical media identity is absent.
- Matching failure keeping the user on task detail.

Manual verification should cover:

- Downloads list with posters, missing posters, and long titles.
- Tapping a row while row action buttons remain independent.
- Home media detail still opens and behaves as before at medium detent.
- Pulling the sheet to large reveals facts, creators, actors, and links.
- Downloads task detail can open media detail when identity exists.

## Out Of Scope

- Similar media carousel.
- Recommended media carousel.
- Actor/person detail pages.
- Full web media detail parity.
- Replacing the existing Home poster wall.
- Changing download task lifecycle behavior.
