# NASTOOL repository instructions

## Inline disclosures

- Follow [the shared iOS and Web disclosure pattern](docs/inline-disclosure.md)
  when revealing extra content in place. Keep the existing items anchored,
  animate the height and chevron together over 220 ms, and respect reduced
  motion. Keep the trigger visible without a separate fade.

## Loading states

- Follow [the Web and iOS loading pattern](docs/loading-states.md). Show one
  status per operation. Reuse `LoadingStatus` or `CinemaLoading`, preserve
  visible results during refresh, and keep waiting, error and empty states
  mutually exclusive for the same request.

## Media details on Web and iOS

- Keep one detail screen per platform. Discovery, search, library, following,
  favorites and activity pass the title identity, season, episode, version
  and initial tab to Web `FilmDetail` → `FilmPanel` or iOS `FilmSummary`.
  Gate individual actions and paths by permissions and server capabilities.
  Keep available metadata visible on older servers and for unidentified items.
- Let the available width choose the layout. Keep the backdrop and its height
  stable across tabs and async updates. Preserve the active tab, episode, file
  and expanded content when resizing. Use the cover and actions, then overview,
  seasons/episodes when relevant, versions and files, and task history.
- In overview show ratings, owned versions, synopsis, credits and similar titles
  when available. Wide layouts may place ratings under the cover. Selecting
  a version opens that file. Reuse Web `LibraryVersionFiles` / `LibraryStreams`
  and iOS `FilmEditions` / `FileStreams` for inspection and version selection.
- Keep one-time playback queue options on the 待播 button. Tap to use the
  saved preference and long-press to choose once. Web also supports right-click
  and Shift+F10. Keep the cover free of duplicate queue menus.
- Show the first four people as portrait cards, creators first, with character
  names where known. Reveal additional cards in place. Use initials for each
  missing or failed image. Without browsing access keep names and roles visible
  and omit the filmography action.
- On filmography pages, center a circular portrait above the name. Link both
  to the confirmed TMDB person ID. Allow biographies longer than three lines
  to expand inline. Keep works available if the profile fails to load.
- Use the server's `app.tmdb_language` for TMDB metadata across Web and iOS.
  Keep region filters independent and separate localized cache entries by language.

## Picture and audio marks

- Reuse `FilmListFormats` on both platforms for inline rows, including file
  review, search, release selection and confirmation. Use the shared
  `frontend/src/assets/formats/format-metrics.json` and monochrome artwork.
  Order resolution (4K UHD, FHD, HD, SD), dynamic range, IMAX, then audio.
  Draw one thin divider only between picture and sound on the same line.
  Two-line posters have no divider. Keep precise values in technical details.
- Use one file and one track per summary. In media details, prefer the best
  main track, falling back to the default main track and then the first main
  track. Show it first and use its codec and channels in the overview, version
  picker and collapsed audio header. Use ordering alone to show priority in
  track lists and summaries. Omit best, default and unknown-default labels.
  Preserve the server's playback default. Keep release claims, inferred fields
  and verified streams distinct. Omit inferred sound in unqualified lists.
  Never infer SDR from missing data or combine audio attributes across tracks.
  Retain raw release names, provenance and individual comparison values.
- Keep each audio stream in its own expandable row, even for identical mixes.
  Show a language heading and count for multiple tracks in one language. Use
  the language inline for single tracks and number unknown tracks. Put explicit
  isolated scores and commentary in a separate section after the main tracks.
  Keep the original title and bitrate in the disclosure. Align the lossless
  mark, channel and chevron columns. Use the shared interwoven waveform only
  for confirmed lossless audio, with a text equivalent for touch and screen readers.
- Use the shared `StreamFields` grid inside Web `LibraryStreams` and iOS
  `FileStreams` for video and individual audio disclosures. Keep format marks
  and channel labels in the header. Omit repeated values, unknown fields and
  help buttons. Match MediaInfo to the selected file and original stream index
  before ranking. Only show objects or height channels from explicit metadata.
- For changes to these views, test the same film from multiple entry points.
  Check narrow and full Web, iPhone and split iPad, light and dark themes,
  missing artwork, restricted access, multiple versions and repeated languages.
  Include a default FLAC 1.0 track alongside a best TrueHD + Atmos 7.1 track.

## Changelog

- Read `CHANGELOG.md` and `docs/changelog-workflow.md` before making user-visible,
  deployment, configuration, API, compatibility, or security changes.
- Record every notable unreleased change under `## [Unreleased]` in the same
  change set.
- Use only the applicable Keep a Changelog categories: `Added`, `Changed`,
  `Deprecated`, `Removed`, `Fixed`, and `Security`.
- Write entries for users and operators. Do not paste commit logs or list
  implementation-only details.
- Do not create a release section, tag, or GitHub Release unless the task
  explicitly includes releasing a version.

## Releases

- Treat `version.py` as the source of truth for the application version.
- Ordinary `main` builds may publish only `edge` and Git SHA image tags. Stable
  version tags and `latest` require an explicit `v*` Git tag matching
  `version.py`.
- Ordinary `dev` builds may publish only the moving `beta` channel and an
  immutable Git SHA beta tag.
- Keep fixed image tags in documentation synchronized with the released version.
- Verify the GitHub tag resolves to the intended release commit.
- GitHub Actions builds the complete `linux/amd64` and `linux/arm64` images and
  publishes them to GitHub Container Registry.
