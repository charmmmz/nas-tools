# NAS-Driven Live Activity Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build NAS-driven iOS Live Activity updates for tracked downloads, send iOS completion notifications, and expose current Emby playback progress in the iOS app.

**Architecture:** The iOS app creates Live Activities and registers APNs device/activity tokens with NASTOOL. NASTOOL stores those tokens, polls downloader state in a scheduler job, sends ActivityKit update/end payloads through APNs, and exposes normalized Emby sessions through a mobile playback endpoint. The first implementation keeps local Live Activity updates as a fallback when APNs is unavailable.

**Tech Stack:** Python Flask/Flask-RESTX, SQLAlchemy/Alembic, APScheduler, PyJWT, httpx with HTTP/2, SwiftUI, ActivityKit, UserNotifications, XCTest.

---

## File Structure

- Create `app/mobile_push.py`: pure helpers for MobilePush config, APNs payload building, token normalization, and registration response shapes.
- Create `app/mobile_push_store.py`: database-facing helper for devices and Live Activity rows.
- Create `app/mobile_apns.py`: APNs JWT generation and HTTP/2 sender wrapper.
- Create `app/mobile_download_monitor.py`: scheduled monitor that normalizes tracked downloads and calls APNs sender.
- Create `app/mobile_playback.py`: normalize current media-server sessions for mobile.
- Modify `app/db/models.py`: add `MOBILEDEVICE` and `MOBILELIVEACTIVITY` models.
- Add Alembic revision under `db_scripts/versions/`: create mobile push tables.
- Modify `app/conf/systemconfig.py`: add `MobilePush` default config.
- Modify `app/scheduler.py`: start the mobile download monitor when configured.
- Modify `web/apiv1.py`: add mobile device, Live Activity, push settings, and playback endpoints.
- Modify `requirements.txt`: add `httpx[http2]`.
- Modify `ios/NASTOOLMobile/NASTOOLMobileApp/API/NastoolAPIClient.swift`: add registration and playback API methods.
- Modify `ios/NASTOOLMobile/NASTOOLMobileApp/API/NastoolModels.swift`: add mobile push and playback models.
- Modify `ios/NASTOOLMobile/NASTOOLMobileApp/LiveActivity/LiveActivityController.swift`: request push-token Live Activities and register token updates.
- Create `ios/NASTOOLMobile/NASTOOLMobileApp/Push/MobilePushRegistrar.swift`: APNs device token registration coordinator.
- Modify `ios/NASTOOLMobile/NASTOOLMobileApp/NASTOOLMobileApp.swift`: install push registrar lifecycle.
- Modify `ios/NASTOOLMobile/NASTOOLMobileApp/Features/Downloads/DownloadsView.swift`: pass API into Live Activity controller and show tracking feedback.
- Modify `ios/NASTOOLMobile/NASTOOLMobileApp/Features/Home/HomeView.swift` or Settings status area: show current playback card using the new endpoint.
- Add tests:
  - `tests/test_mobile_push.py`
  - `tests/test_mobile_playback.py`
  - `ios/NASTOOLMobile/NASTOOLMobileTests/MobilePushTests.swift`
  - `ios/NASTOOLMobile/NASTOOLMobileTests/PlaybackStoreTests.swift`

## Task 1: Backend Mobile Push Models And Store

**Files:**
- Modify: `app/db/models.py`
- Create: `db_scripts/versions/d4f6a8b2c901_add_mobile_push_tables.py`
- Create: `app/mobile_push_store.py`
- Test: `tests/test_mobile_push.py`

- [ ] **Step 1: Write failing registration tests**

Add tests that create an in-memory fake store or monkeypatch `MainDb` access and verify:

```python
def test_normalize_token_strips_spaces_and_angle_brackets():
    assert normalize_apns_token("<AA bb 00>") == "aabb00"

def test_device_registration_payload_keeps_latest_token():
    store = InMemoryMobilePushStore()
    store.register_device(device_id="phone-1", user_name="admin", device_token="aaa", bundle_id="com.charm.nastool.mobile", environment="development", app_version="0.1")
    store.register_device(device_id="phone-1", user_name="admin", device_token="bbb", bundle_id="com.charm.nastool.mobile", environment="development", app_version="0.2")
    assert store.devices["phone-1"]["device_token"] == "bbb"
    assert store.devices["phone-1"]["app_version"] == "0.2"

def test_live_activity_registration_replaces_rotated_token():
    store = InMemoryMobilePushStore()
    store.register_live_activity(device_id="phone-1", activity_id="activity-1", download_id="hash-1", push_token="old", environment="development", title="Movie", state="Downloading", progress=12, speed="down 1MB/s")
    store.register_live_activity(device_id="phone-1", activity_id="activity-1", download_id="hash-1", push_token="new", environment="development", title="Movie", state="Downloading", progress=18, speed="down 2MB/s")
    activity = store.activities[("phone-1", "activity-1")]
    assert activity["push_token"] == "new"
    assert activity["progress"] == 18
```

- [ ] **Step 2: Run backend tests to confirm failure**

Run: `python3 -m unittest tests.test_mobile_push`

Expected: FAIL because `app.mobile_push` and `app.mobile_push_store` do not exist.

- [ ] **Step 3: Add SQLAlchemy models and Alembic migration**

Add `MOBILEDEVICE` and `MOBILELIVEACTIVITY` to `app/db/models.py`, mirroring existing uppercase model style. Add Alembic revision that creates `MOBILE_DEVICE` and `MOBILE_LIVE_ACTIVITY` with indexes on device id, activity id, download id, and ended state.

- [ ] **Step 4: Implement token helpers and store**

Implement:

```python
def normalize_apns_token(token):
    return "".join(str(token or "").replace("<", "").replace(">", "").split()).lower()
```

Implement `MobilePushStore.register_device`, `register_live_activity`, `list_active_activities`, `mark_activity_ended`, and `disable_device` using `MainDb` and `DbPersist`.

- [ ] **Step 5: Run backend tests**

Run: `python3 -m unittest tests.test_mobile_push`

Expected: PASS for token normalization and in-memory registration tests. Add database-backed tests only if existing DB test helpers make isolation straightforward.

## Task 2: Backend APNs Payloads And Config

**Files:**
- Create: `app/mobile_push.py`
- Create: `app/mobile_apns.py`
- Modify: `app/conf/systemconfig.py`
- Modify: `requirements.txt`
- Test: `tests/test_mobile_push.py`

- [ ] **Step 1: Write failing APNs payload tests**

Add tests:

```python
def test_live_activity_update_payload_matches_activitykit_shape():
    payload = build_live_activity_payload(event="update", title="Movie", speed="down 1MB/s", state="Downloading", progress=42)
    assert payload["aps"]["event"] == "update"
    assert payload["aps"]["content-state"]["title"] == "Movie"
    assert payload["aps"]["content-state"]["progress"] == 42

def test_live_activity_end_payload_uses_final_content_state():
    payload = build_live_activity_payload(event="end", title="Movie", speed="", state="Finished", progress=100)
    assert payload["aps"]["event"] == "end"
    assert payload["aps"]["content-state"]["state"] == "Finished"

def test_notification_payload_contains_download_completion_alert():
    payload = build_download_completion_notification(title="Movie")
    assert payload["aps"]["alert"]["title"] == "下载完成"
    assert "Movie" in payload["aps"]["alert"]["body"]
```

- [ ] **Step 2: Run tests to confirm failure**

Run: `python3 -m unittest tests.test_mobile_push`

Expected: FAIL because payload builders are not defined.

- [ ] **Step 3: Implement MobilePush config default**

Add `MobilePush` to `SystemConfig.systemconfig` with disabled defaults:

```python
"MobilePush": {
    "enabled": False,
    "team_id": "",
    "key_id": "",
    "bundle_id": "com.charm.nastool.mobile",
    "environment": "development",
    "private_key": "",
    "completion_notifications_enabled": True,
    "live_activity_updates_enabled": True,
    "poll_interval_seconds": 15
}
```

- [ ] **Step 4: Implement payload builders and APNs sender**

Implement payload builders in `app/mobile_push.py`. Implement `APNsClient` in `app/mobile_apns.py` with:

- ES256 JWT via PyJWT.
- Sandbox host `https://api.sandbox.push.apple.com` for development.
- Production host `https://api.push.apple.com` for production.
- `send_alert(device_token, payload)`.
- `send_live_activity(activity_token, payload)`.

Use `httpx.Client(http2=True, timeout=10)` and return a small result object with status code, reason, and permanent-token-invalid flag.

- [ ] **Step 5: Run payload tests and syntax checks**

Run:

```bash
python3 -m unittest tests.test_mobile_push
python3 -m py_compile app/mobile_push.py app/mobile_apns.py app/conf/systemconfig.py
```

Expected: PASS and no syntax errors.

## Task 3: Backend API Endpoints

**Files:**
- Modify: `web/apiv1.py`
- Test: `tests/test_mobile_push.py`

- [ ] **Step 1: Write endpoint-level helper tests**

Keep Flask integration light. Test parser-independent helper functions for:

- device registration response contains `push_available`.
- Live Activity registration response contains `activity_registered`.
- settings response hides raw private key.

- [ ] **Step 2: Implement endpoints**

Add endpoints:

- `POST /api/v1/mobile/device/register`
- `POST /api/v1/mobile/live-activity/register`
- `POST /api/v1/mobile/live-activity/end`
- `POST /api/v1/mobile/push/settings`

Each endpoint uses the authenticated user where available, calls `MobilePushStore`, and returns a standard `{code: 0, success: true, data: ...}` response.

- [ ] **Step 3: Verify backend**

Run:

```bash
python3 -m unittest tests.test_mobile_push
python3 -m py_compile web/apiv1.py app/mobile_push_store.py
```

Expected: PASS.

## Task 4: Download Monitor And Completion Notification

**Files:**
- Create: `app/mobile_download_monitor.py`
- Modify: `app/scheduler.py`
- Test: `tests/test_mobile_push.py`

- [ ] **Step 1: Write monitor tests with fakes**

Add fake store, downloader, and APNs sender tests:

```python
def test_monitor_pushes_update_when_payload_changes():
    store = FakeActivityStore(active=[activity_record(download_id="hash-1", last_payload="")])
    downloader = FakeDownloader(tasks=[download_task(id="hash-1", title="Movie", progress=35, state="Downloading")])
    sender = FakeAPNsSender()
    monitor = MobileDownloadMonitor(store=store, downloader=downloader, sender=sender)
    monitor.run_once()
    assert sender.live_activity_events == ["update"]

def test_monitor_ends_and_notifies_once_when_download_finishes():
    store = FakeActivityStore(active=[activity_record(download_id="hash-1", device_token="device-token")])
    downloader = FakeDownloader(tasks=[download_task(id="hash-1", title="Movie", progress=100, state="Finished")])
    sender = FakeAPNsSender()
    monitor = MobileDownloadMonitor(store=store, downloader=downloader, sender=sender)
    monitor.run_once()
    assert sender.live_activity_events == ["end"]
    assert sender.alert_titles == ["下载完成"]
    assert store.ended_download_ids == ["hash-1"]
```

- [ ] **Step 2: Run tests to confirm failure**

Run: `python3 -m unittest tests.test_mobile_push`

Expected: FAIL because monitor does not exist.

- [ ] **Step 3: Implement monitor**

Implement `MobileDownloadMonitor.run_once()`:

- Read active activities from store.
- Query `Downloader().get_downloading_progress()` and, if needed, completed torrent helpers.
- Match by `download_id`.
- Build stable payload hash using title, speed, state, and rounded progress.
- Send update only when payload hash differs.
- End and notify once when progress is 100 or state is finished/seeding.
- End without notification when task disappears and previous progress was below 95.

- [ ] **Step 4: Register scheduler job**

In `Scheduler.run_service`, read `SystemConfig().get_system_config("MobilePush")`. If enabled, add `MobileDownloadMonitor().run_once` as an interval job using `poll_interval_seconds` clamped to 5-300 seconds.

- [ ] **Step 5: Verify**

Run:

```bash
python3 -m unittest tests.test_mobile_push
python3 -m py_compile app/mobile_download_monitor.py app/scheduler.py
```

Expected: PASS.

## Task 5: Emby Playback Progress API

**Files:**
- Create: `app/mobile_playback.py`
- Modify: `web/apiv1.py`
- Modify: `app/mediaserver/media_server.py` if a small helper is cleaner
- Test: `tests/test_mobile_playback.py`

- [ ] **Step 1: Write playback normalization tests**

Add tests:

```python
def test_emby_session_normalizes_progress_percent_and_title():
    session = {
        "Id": "session-1",
        "UserName": "Charm",
        "DeviceName": "Apple TV",
        "Client": "Emby",
        "PlayState": {"PositionTicks": 6000000000, "IsPaused": False},
        "NowPlayingItem": {"Id": "item-1", "Name": "Movie", "RunTimeTicks": 36000000000, "MediaType": "Video"}
    }
    result = normalize_emby_session(session, image_resolver=lambda item_id: "poster-url")
    assert result["session_id"] == "session-1"
    assert result["title"] == "Movie"
    assert result["position_seconds"] == 600
    assert result["duration_seconds"] == 3600
    assert result["progress"] == 16.7
    assert result["state"] == "playing"
```

- [ ] **Step 2: Run tests to confirm failure**

Run: `python3 -m unittest tests.test_mobile_playback`

Expected: FAIL because module does not exist.

- [ ] **Step 3: Implement playback helpers and endpoint**

Implement:

- `normalize_emby_session(session, image_resolver=None)`.
- `build_mobile_playback(media_server=None)`.
- `POST /api/v1/mobile/playback/now`.

Return empty list when media server is missing, not Emby, or the current adapter returns no sessions.

- [ ] **Step 4: Verify**

Run:

```bash
python3 -m unittest tests.test_mobile_playback
python3 -m py_compile app/mobile_playback.py web/apiv1.py
```

Expected: PASS.

## Task 6: iOS API Models And Client Methods

**Files:**
- Modify: `ios/NASTOOLMobile/NASTOOLMobileApp/API/NastoolModels.swift`
- Modify: `ios/NASTOOLMobile/NASTOOLMobileApp/API/NastoolAPIClient.swift`
- Test: `ios/NASTOOLMobile/NASTOOLMobileTests/NastoolAPIClientTests.swift`
- Test: `ios/NASTOOLMobile/NASTOOLMobileTests/MobilePushTests.swift`

- [ ] **Step 1: Write failing API client tests**

Add XCTest cases that assert:

- `registerDevice` posts to `/api/v1/mobile/device/register`.
- `registerLiveActivity` posts to `/api/v1/mobile/live-activity/register`.
- `fetchCurrentPlayback` posts to `/api/v1/mobile/playback/now`.
- Playback response decodes `progress`, `position_seconds`, and `duration_seconds`.

- [ ] **Step 2: Run selected iOS tests to confirm failure**

Run via XcodeBuildMCP:

`test_sim test_class=NASTOOLMobileTests/NastoolAPIClientTests`

Expected: FAIL because methods/models are missing.

- [ ] **Step 3: Implement models and API methods**

Add models:

- `MobilePushRegistrationResponse`
- `MobileLiveActivityRegistrationResponse`
- `MobilePlaybackResponse`
- `MobilePlaybackSession`

Add API methods:

- `registerDevice(deviceID:deviceToken:bundleID:environment:appVersion:)`
- `registerLiveActivity(deviceID:downloadID:activityID:pushToken:environment:title:state:progress:speed:)`
- `endLiveActivity(deviceID:activityID:)`
- `fetchCurrentPlayback()`

- [ ] **Step 4: Verify**

Run selected iOS API tests again.

Expected: PASS.

## Task 7: iOS Push Registrar And Live Activity Token Registration

**Files:**
- Create: `ios/NASTOOLMobile/NASTOOLMobileApp/Push/MobilePushRegistrar.swift`
- Modify: `ios/NASTOOLMobile/NASTOOLMobileApp/LiveActivity/LiveActivityController.swift`
- Modify: `ios/NASTOOLMobile/NASTOOLMobileApp/Features/Downloads/DownloadsView.swift`
- Test: `ios/NASTOOLMobile/NASTOOLMobileTests/MobilePushTests.swift`

- [ ] **Step 1: Write failing token conversion and registrar tests**

Add tests:

```swift
func testDeviceTokenHexEncodingIsStable() {
    let data = Data([0x0a, 0xff, 0x10])
    XCTAssertEqual(MobilePushRegistrar.hexString(from: data), "0aff10")
}

func testLiveActivityRegistrationPayloadUsesTaskFields() async {
    let api = MobilePushAPISpy()
    let controller = LiveActivityController(api: api, deviceIDProvider: { "device-1" })
    await controller.registerForTest(task: DownloadTask(id: "hash", title: "Movie", speedText: "down", state: "Downloading", progress: 12), activityID: "activity", pushToken: Data([0x01]))
    XCTAssertEqual(api.liveActivityRegistrations.first?.downloadID, "hash")
    XCTAssertEqual(api.liveActivityRegistrations.first?.pushToken, "01")
}
```

- [ ] **Step 2: Run tests to confirm failure**

Run selected iOS tests.

Expected: FAIL because registrar and test hooks do not exist.

- [ ] **Step 3: Implement registrar**

`MobilePushRegistrar` should:

- Request notification authorization.
- Register for remote notifications.
- Keep stable `device_id` in Keychain or existing credential store.
- Submit APNs token through `NastoolAPIClient.registerDevice`.

If app delegate hooks are not already present, add a small `UIApplicationDelegateAdaptor` bridge in `NASTOOLMobileApp.swift`.

- [ ] **Step 4: Implement Live Activity token registration**

Update `LiveActivityController`:

- Request activity with `pushType: .token`.
- Listen for `activity.pushTokenUpdates`.
- Call `registerLiveActivity`.
- Fall back to local updates if request with push token fails or server reports push unavailable.

- [ ] **Step 5: Verify**

Run:

`test_sim test_class=NASTOOLMobileTests/MobilePushTests`

Expected: PASS.

## Task 8: iOS Playback Store And UI

**Files:**
- Create: `ios/NASTOOLMobile/NASTOOLMobileApp/Features/Playback/PlaybackStore.swift`
- Modify: `ios/NASTOOLMobile/NASTOOLMobileApp/Features/Home/HomeView.swift`
- Test: `ios/NASTOOLMobile/NASTOOLMobileTests/PlaybackStoreTests.swift`

- [ ] **Step 1: Write failing playback store tests**

Add tests:

```swift
func testLoadPlaybackUpdatesSessions() async {
    let api = PlaybackAPISpy()
    api.sessions = [MobilePlaybackSession(sessionID: "session", server: "emby", user: "Charm", device: "Apple TV", client: "Emby", title: "Movie", subtitle: nil, state: "playing", positionSeconds: 60, durationSeconds: 120, progress: 50, imagePath: nil, updatedAt: "2026-06-10 12:00:00")]
    let store = PlaybackStore(api: api)
    await store.load()
    XCTAssertEqual(store.sessions.first?.title, "Movie")
}
```

- [ ] **Step 2: Run tests to confirm failure**

Run selected playback tests.

Expected: FAIL because playback store is missing.

- [ ] **Step 3: Implement store and UI card**

Add `PlaybackStore` with `load()` and `sessions`. Add a compact card to the existing Home screen:

- Hide card when no active sessions.
- Show title, user/device, progress, elapsed/duration, and paused/playing state.
- Use existing image-loading conventions if Home already has a poster helper.

- [ ] **Step 4: Verify**

Run:

`test_sim test_class=NASTOOLMobileTests/PlaybackStoreTests`

Expected: PASS.

## Task 9: Full Verification

**Files:**
- All touched implementation files.

- [ ] **Step 1: Run backend tests**

Run:

```bash
python3 -m unittest tests.test_mobile_push tests.test_mobile_playback tests.test_mobile_settings
python3 -m py_compile app/mobile_push.py app/mobile_push_store.py app/mobile_apns.py app/mobile_download_monitor.py app/mobile_playback.py web/apiv1.py app/scheduler.py app/conf/systemconfig.py
```

Expected: PASS.

- [ ] **Step 2: Run iOS tests**

Run via XcodeBuildMCP:

- `test_sim test_class=NASTOOLMobileTests/NastoolAPIClientTests`
- `test_sim test_class=NASTOOLMobileTests/MobilePushTests`
- `test_sim test_class=NASTOOLMobileTests/PlaybackStoreTests`
- `test_sim test_class=NASTOOLMobileTests/DownloadsStoreTests`

Expected: PASS.

- [ ] **Step 3: Inspect git status**

Run: `git status --short`

Expected: only intended Live Activity/playback implementation files plus pre-existing unrelated dirty files. Stage only files changed for this implementation when committing is requested.

## Self-Review Notes

- Spec coverage: the plan covers APNs config, device token registration, Live Activity token registration, APNs sender, download monitor, completion notification, Emby playback API, and iOS playback display.
- Deferred scope remains explicit: push-to-start Live Activities, playback Live Activities, Jellyfin/Plex playback adapters, and full web settings UI.
- The plan keeps local iOS Live Activity behavior as fallback instead of removing it.
