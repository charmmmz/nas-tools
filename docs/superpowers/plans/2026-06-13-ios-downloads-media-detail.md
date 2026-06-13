# iOS Downloads Media Detail Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add poster-backed iOS download rows, a reliable download task detail sheet, and richer shared media detail content reused by Home and Downloads.

**Architecture:** Keep `/api/v1/media/detail` as the shared media detail source and introduce a small `MediaDetailItem` value model so Home and Downloads can open the same SwiftUI detail view. Downloads always opens a task detail sheet first; that sheet can open media detail when `tmdbid/type` is available and otherwise stays useful without pretending to know the media identity.

**Tech Stack:** SwiftUI, Observation, async/await, XCTest, existing NASTOOL mobile REST APIs.

---

## File Structure

- Modify `ios/NASTOOLMobile/NASTOOLMobileApp/API/NastoolModels.swift`: extend `DownloadTask`, add richer `HomeMediaDetail` fields, and add actor/fact/crew decoding value types.
- Modify `ios/NASTOOLMobile/NASTOOLMobileApp/Features/Home/HomeStore.swift`: add `MediaDetailItem` and cache key support for the shared detail input.
- Modify `ios/NASTOOLMobile/NASTOOLMobileApp/Features/Home/HomeView.swift`: adapt `HomeMediaDetailView` to `MediaDetailItem`, use selected detent state, and render large-detent detail sections.
- Modify `ios/NASTOOLMobile/NASTOOLMobileApp/Features/Downloads/DownloadsView.swift`: pass `imageBaseURL`, render poster rows, present task detail, and bridge to media detail.
- Modify `ios/NASTOOLMobile/NASTOOLMobileApp/AppRootView.swift`: pass `apiClient.baseURL` into `DownloadsView`.
- Modify `ios/NASTOOLMobile/NASTOOLMobileTests/NastoolModelDecodingTests.swift`: add decoding coverage for download identity and rich media detail.
- Modify `ios/NASTOOLMobile/NASTOOLMobileTests/NastoolAPIClientTests.swift`: extend media detail response assertions.
- Modify `ios/NASTOOLMobile/NASTOOLMobileTests/DownloadsStoreTests.swift`: cover download identity state at store boundary.

## Task 1: Add Shared Detail Data Models

**Files:**
- Modify: `ios/NASTOOLMobile/NASTOOLMobileApp/API/NastoolModels.swift`
- Modify: `ios/NASTOOLMobile/NASTOOLMobileApp/Features/Home/HomeStore.swift`
- Test: `ios/NASTOOLMobile/NASTOOLMobileTests/NastoolModelDecodingTests.swift`

- [ ] **Step 1: Write failing model decoding tests**

Add assertions that a download task decodes `tmdbid`, `type`, and `year`, and that media detail decodes `genres`, `runtime`, `fact`, `crews`, `actors`, `link`, and `douban_link`.

```swift
func testDownloadTaskDecodesOptionalMediaIdentity() throws {
    let data = Data("""
    {
      "id": "hash",
      "name": "Raw Torrent",
      "title": "Movie Title",
      "tmdbid": 278,
      "type": "MOV",
      "year": 1994,
      "speed": "1 MB/s",
      "state": "Downloading",
      "progress": 42,
      "image": "/poster.jpg"
    }
    """.utf8)

    let task = try JSONDecoder().decode(DownloadTask.self, from: data)

    XCTAssertEqual(task.tmdbID, "278")
    XCTAssertEqual(task.mediaType, "MOV")
    XCTAssertEqual(task.year, "1994")
    XCTAssertEqual(task.mediaDetailItem?.tmdbID, "278")
}

func testHomeMediaDetailDecodesRichWebFields() throws {
    let data = Data("""
    {
      "tmdbid": 278,
      "title": "The Shawshank Redemption",
      "year": 1994,
      "runtime": "2h 22m",
      "genres": ["Drama", "Crime"],
      "fact": {"状态": "Released", "原始语言": "English"},
      "crews": [{"导演": "Frank Darabont"}],
      "actors": [
        {"id": 1, "name": "Tim Robbins", "role": "Andy", "image": "/actor.jpg"}
      ],
      "link": "https://www.themoviedb.org/movie/278",
      "douban_link": "https://movie.douban.com/subject/1292052/"
    }
    """.utf8)

    let detail = try JSONDecoder().decode(HomeMediaDetail.self, from: data)

    XCTAssertEqual(detail.runtime, "2h 22m")
    XCTAssertEqual(detail.genres, ["Drama", "Crime"])
    XCTAssertEqual(detail.facts.map(\\.title), ["状态", "原始语言"])
    XCTAssertEqual(detail.crews.first?.title, "导演")
    XCTAssertEqual(detail.actors.first?.role, "Andy")
    XCTAssertEqual(detail.link?.absoluteString, "https://www.themoviedb.org/movie/278")
}
```

- [ ] **Step 2: Run the focused tests and confirm failure**

Run:

```bash
cd ios/NASTOOLMobile && xcodebuild test -scheme NASTOOLMobile -destination 'platform=iOS Simulator,name=iPhone 17,OS=26.5' -only-testing:NASTOOLMobileTests/NastoolModelDecodingTests
```

Expected: fail because `DownloadTask.tmdbID`, `DownloadTask.mediaDetailItem`, and rich detail properties are not implemented.

- [ ] **Step 3: Implement minimal model support**

Add optional media identity fields to `DownloadTask`, rich fields to `HomeMediaDetail`, and `MediaDetailItem` in Home feature state.

```swift
struct MediaDetailItem: Identifiable, Equatable, Hashable {
    let tmdbID: String
    let mediaType: String
    let title: String
    let year: String?
    let posterPath: String?
    let backdropPath: String?
    let overview: String?
    let voteText: String?
    let ratings: [HomeMediaRating]
    let isFavorite: Bool
    let rssID: String?

    var id: String { "\(mediaType.uppercased())-\(tmdbID)" }
}
```

The download bridge should return `nil` unless both `tmdbID` and `mediaType` are non-empty.

- [ ] **Step 4: Re-run model tests**

Run the same `xcodebuild test` command.

Expected: pass.

- [ ] **Step 5: Commit**

```bash
git add ios/NASTOOLMobile/NASTOOLMobileApp/API/NastoolModels.swift ios/NASTOOLMobile/NASTOOLMobileApp/Features/Home/HomeStore.swift ios/NASTOOLMobile/NASTOOLMobileTests/NastoolModelDecodingTests.swift
git commit -m "feat(ios): decode download media detail data"
```

## Task 2: Adapt Shared Home Media Detail View

**Files:**
- Modify: `ios/NASTOOLMobile/NASTOOLMobileApp/Features/Home/HomeView.swift`
- Modify: `ios/NASTOOLMobile/NASTOOLMobileApp/Features/Home/HomeStore.swift`
- Test: `ios/NASTOOLMobile/NASTOOLMobileTests/NastoolAPIClientTests.swift`

- [ ] **Step 1: Extend the existing media detail API test**

Add response fields to `testFetchHomeMediaDetailPostsMediaDetailEndpoint` and assert they decode.

```swift
XCTAssertEqual(response.data?.genres, ["Drama"])
XCTAssertEqual(response.data?.runtime, "2h 22m")
XCTAssertEqual(response.data?.actors.first?.name, "Tim Robbins")
```

- [ ] **Step 2: Run focused API client tests**

Run:

```bash
cd ios/NASTOOLMobile && xcodebuild test -scheme NASTOOLMobile -destination 'platform=iOS Simulator,name=iPhone 17,OS=26.5' -only-testing:NASTOOLMobileTests/NastoolAPIClientTests
```

Expected: pass after Task 1, or fail only where assertions point to missing decode fields.

- [ ] **Step 3: Change `HomeMediaDetailView` input**

Change the detail view from `HomePosterItem` to `MediaDetailItem`, and let `HomePosterItem` create that value with a computed property.

```swift
HomeMediaDetailView(
    item: item.mediaDetailItem,
    api: detailAPI,
    detailCache: $detailCache,
    imageBaseURL: imageBaseURL
)
```

- [ ] **Step 4: Track selected detent and render large-only content**

Add local state and render the rich sections only when the sheet is large.

```swift
@State private var selectedDetailDetent: PresentationDetent = .medium

.presentationDetents([.medium, .large], selection: $selectedDetailDetent)
```

Inside `HomeMediaDetailView`, add `let selectedDetent: PresentationDetent` and render detail facts when `selectedDetent == .large`.

- [ ] **Step 5: Implement rich sections**

Add compact helper views in `HomeView.swift`:

- `HomeDetailInfoChips`
- `HomeDetailFactsSection`
- `HomeDetailCrewSection`
- `HomeDetailActorsSection`
- `HomeDetailExternalLinksSection`

Each section must hide itself when its data is empty.

- [ ] **Step 6: Run focused tests**

Run the same `NastoolAPIClientTests` command.

Expected: pass.

- [ ] **Step 7: Commit**

```bash
git add ios/NASTOOLMobile/NASTOOLMobileApp/Features/Home/HomeView.swift ios/NASTOOLMobile/NASTOOLMobileApp/Features/Home/HomeStore.swift ios/NASTOOLMobile/NASTOOLMobileTests/NastoolAPIClientTests.swift
git commit -m "feat(ios): enrich media detail sheet"
```

## Task 3: Add Downloads Poster Rows And Task Detail

**Files:**
- Modify: `ios/NASTOOLMobile/NASTOOLMobileApp/Features/Downloads/DownloadsView.swift`
- Modify: `ios/NASTOOLMobile/NASTOOLMobileApp/AppRootView.swift`
- Test: `ios/NASTOOLMobile/NASTOOLMobileTests/DownloadsStoreTests.swift`

- [ ] **Step 1: Add a download identity store test**

Extend `DownloadsStoreTests.testLoadDownloadsUpdatesState` with a task containing identity fields and assert that `mediaDetailItem` survives store sorting.

```swift
XCTAssertEqual(store.tasks.first?.mediaDetailItem?.tmdbID, "278")
XCTAssertEqual(store.tasks.first?.mediaDetailItem?.mediaType, "MOV")
```

- [ ] **Step 2: Run focused downloads tests**

Run:

```bash
cd ios/NASTOOLMobile && xcodebuild test -scheme NASTOOLMobile -destination 'platform=iOS Simulator,name=iPhone 17,OS=26.5' -only-testing:NASTOOLMobileTests/DownloadsStoreTests
```

Expected: fail until test data and model bridge are wired.

- [ ] **Step 3: Pass `imageBaseURL` into Downloads**

Change root wiring:

```swift
DownloadsView(api: apiClient, imageBaseURL: apiClient.baseURL)
```

Update preview call to pass `nil`.

- [ ] **Step 4: Render poster rows**

Update `DownloadTaskRow` to accept `imageBaseURL` and render `HomeRemoteImage` with `HomePosterLayout.posterAspectRatio`.

```swift
HomeRemoteImage(path: task.imagePath, baseURL: imageBaseURL, contentMode: .fit)
    .aspectRatio(HomePosterLayout.posterAspectRatio, contentMode: .fit)
    .frame(width: 56)
    .clipShape(RoundedRectangle(cornerRadius: 7, style: .continuous))
```

- [ ] **Step 5: Add task detail sheet**

Add `@State private var selectedTask: DownloadTask?` and present `DownloadTaskDetailView` with `.sheet(item:)`.

The detail view shows poster, title, progress, state, speed, id, raw name, and the existing task actions. It exposes a media detail action only when `task.mediaDetailItem` is non-nil; otherwise it shows disabled best-effort matching copy for this first pass.

- [ ] **Step 6: Bridge task detail to shared media detail**

Add `@State private var selectedMediaDetailItem: MediaDetailItem?` and present `HomeMediaDetailView` from Downloads using a local `HomeMediaDetailCache`.

- [ ] **Step 7: Run focused downloads tests**

Run the same `DownloadsStoreTests` command.

Expected: pass.

- [ ] **Step 8: Commit**

```bash
git add ios/NASTOOLMobile/NASTOOLMobileApp/Features/Downloads/DownloadsView.swift ios/NASTOOLMobile/NASTOOLMobileApp/AppRootView.swift ios/NASTOOLMobile/NASTOOLMobileTests/DownloadsStoreTests.swift
git commit -m "feat(ios): add download task detail"
```

## Task 4: Full Verification

**Files:**
- Verify all iOS app/test changes.

- [ ] **Step 1: Run complete iOS unit tests**

Run:

```bash
cd ios/NASTOOLMobile && xcodebuild test -scheme NASTOOLMobile -destination 'platform=iOS Simulator,name=iPhone 17,OS=26.5'
```

Expected: all `NASTOOLMobileTests` pass.

- [ ] **Step 2: Run whitespace check**

Run:

```bash
git diff --check
```

Expected: no output.

- [ ] **Step 3: Inspect final diff**

Run:

```bash
git diff --stat HEAD
git diff -- docs/superpowers/plans/2026-06-13-ios-downloads-media-detail.md
```

Expected: implementation commits are separate from the plan commit; unrelated dirty files are not reverted.

- [ ] **Step 4: Commit the plan if still uncommitted**

```bash
git add docs/superpowers/plans/2026-06-13-ios-downloads-media-detail.md
git commit -m "docs: plan ios downloads media detail"
```
