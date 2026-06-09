# NAS-Driven Live Activity And Playback Progress Design

## Goal

Make NASTOOL push download progress to iOS Live Activities from the NAS instead of relying on the phone app to stay alive. When a tracked download completes, NASTOOL should end the Live Activity and send an iOS notification. The same work should also expose current Emby playback progress to the iOS app as a read-only status surface.

The first implementation uses the iOS app to create a Live Activity for a selected active download. After creation, the app registers the ActivityKit push token with NASTOOL, and NASTOOL owns all remote progress updates.

## Current Context

The iOS app already has a local Live Activity skeleton:

- `DownloadActivityAttributes` contains title, speed text, state, progress, and update time.
- `DownloadLiveActivityWidget` renders lock screen and Dynamic Island UI.
- `LiveActivityController` can start, update, and end a local activity, but currently requests `pushType: nil`.
- `DownloadsStore` receives active download snapshots from `/api/v1/mobile/downloads/ws`.

The backend already has:

- `POST /api/v1/download/now` and `WebAction.get_downloading()` for active downloads.
- `/api/v1/mobile/downloads/ws`, which polls and emits active download snapshots.
- Scheduler infrastructure through APScheduler.
- Message clients for existing NASTOOL notification channels.
- `MediaServer.get_playing_sessions()`, with Emby implemented through `/emby/Sessions`.

The missing pieces are ActivityKit push token registration, APNs sending from the NAS, tracked-task state persistence, download completion detection, and a mobile playback-progress response model.

## Decisions

- Use NAS-driven APNs updates for Live Activities.
- The app creates the Live Activity; NASTOOL updates and ends it.
- Do not implement push-to-start Live Activities in the first pass.
- Keep the existing local Live Activity path as a fallback when APNs is not configured.
- Store APNs credentials in NASTOOL system config, not in the iOS app.
- Store device tokens and Live Activity tokens in the NASTOOL database.
- Send normal iOS notifications for download completion using the app device token.
- Expose current playback progress as a mobile API and iOS UI card first.
- Defer playback Live Activities until the playback API has proven stable.

## iOS Design

### Device Push Registration

The app requests notification permission, registers for remote notifications, and sends the APNs device token to NASTOOL.

Endpoint:

`POST /api/v1/mobile/device/register`

Fields:

- `device_id`: app-generated stable UUID stored in Keychain.
- `device_token`: APNs token for normal notifications.
- `bundle_id`: app bundle id.
- `environment`: `development` or `production`.
- `app_version`: app version/build.

The app should re-register when the token changes, after login, and after server URL changes.

### Live Activity Registration

`LiveActivityController` changes `Activity.request` to use `pushType: .token`.

After the activity starts, the app listens to `activity.pushTokenUpdates`, converts the token to hex, and registers it with NASTOOL.

Endpoint:

`POST /api/v1/mobile/live-activity/register`

Fields:

- `device_id`
- `download_id`
- `activity_id`
- `push_token`
- `environment`
- `title`
- `state`
- `progress`
- `speed`

The app registers every token update because ActivityKit tokens can rotate.

### Downloads UI

The existing manual `Track Live Activity` action stays. Once tapped, the row should show a tracked state while the activity exists. The WebSocket path can still update the local UI, but Live Activity state comes from APNs after registration.

If NASTOOL reports that APNs is not configured, the app falls back to local Live Activity updates while it is active.

### Playback UI

Add a read-only current playback card, initially on Home or Settings status depending on the existing navigation fit. The card displays title, user/device, playing or paused state, elapsed time, duration, percent, and poster when available.

The card polls a mobile endpoint when the app is foregrounded. It does not create a Live Activity in the first pass.

## Backend Design

### Configuration

Add a `MobilePush` system config object with:

- `enabled`
- `team_id`
- `key_id`
- `bundle_id`
- `environment`
- `private_key`
- `completion_notifications_enabled`
- `live_activity_updates_enabled`
- `poll_interval_seconds`

The default is disabled. If disabled or incomplete, endpoints should still accept registration but report push as unavailable.

### Database

Add two tables through Alembic:

`MOBILE_DEVICE`

- `ID`
- `DEVICE_ID`
- `USER_NAME`
- `DEVICE_TOKEN`
- `BUNDLE_ID`
- `ENVIRONMENT`
- `APP_VERSION`
- `ENABLED`
- `UPDATE_TIME`
- `NOTE`

`MOBILE_LIVE_ACTIVITY`

- `ID`
- `DEVICE_ID`
- `ACTIVITY_ID`
- `DOWNLOAD_ID`
- `PUSH_TOKEN`
- `ENVIRONMENT`
- `TITLE`
- `STATE`
- `PROGRESS`
- `SPEED`
- `LAST_PAYLOAD`
- `LAST_PUSH_TIME`
- `ENDED`
- `END_REASON`
- `UPDATE_TIME`
- `NOTE`

Uniqueness should be enforced by `(DEVICE_ID, ACTIVITY_ID)` for activities and `DEVICE_ID` for devices.

### APNs Sender

Add a backend APNs service responsible for JWT creation and HTTP/2 requests.

Normal notification:

- `apns-push-type: alert`
- `apns-topic: <bundle id>`
- path `/3/device/<device token>`

Live Activity update:

- `apns-push-type: liveactivity`
- `apns-topic: <bundle id>.push-type.liveactivity`
- path `/3/device/<activity push token>`
- payload event `update` with `content-state`

Live Activity end:

- same Live Activity topic
- payload event `end` with final `content-state`

Use PyJWT for provider token generation and add an HTTP/2-capable client dependency. The sender removes invalid tokens after APNs returns permanent token errors.

### Download Monitor

Add a scheduler job that runs when MobilePush is enabled and at least one Live Activity is active.

For each active tracked download:

1. Query the downloader for the specific tracked task id, including downloading and completed states.
2. Normalize title, speed, state, and progress into `DownloadActivityAttributes.ContentState`.
3. Skip unchanged payloads to avoid noisy APNs updates.
4. Push updates when progress, speed, or state changes meaningfully.
5. If the task reaches a completed/seeding state, push a final Live Activity end and send a normal completion notification.
6. If the task disappears before completion, end the Live Activity as removed without a completion notification.

The monitor should tolerate qBittorrent, Transmission, Aria2, 115, and PikPak by adding or reusing per-client normalization helpers instead of parsing UI strings.

### Completion Notification

Download completion notification text:

- title: `下载完成`
- body: `<media title> 已完成下载`
- deep link target: downloads screen or the finished media detail when available.

This notification is independent of existing NASTOOL message clients. Existing message clients continue to handle `新增下载` and `入库完成`.

### Playback Progress API

Endpoint:

`POST /api/v1/mobile/playback/now`

Response:

```json
{
  "code": 0,
  "result": [
    {
      "server": "emby",
      "session_id": "abc",
      "user": "Charm",
      "device": "Apple TV",
      "client": "Emby",
      "title": "Example Movie",
      "subtitle": "S01E02",
      "state": "playing",
      "position_seconds": 620,
      "duration_seconds": 3600,
      "progress": 17.2,
      "image": "https://...",
      "updated_at": "2026-06-10 12:00:00"
    }
  ]
}
```

Emby is supported first because `get_playing_sessions()` is already implemented. Jellyfin and Plex return an empty list until their session adapters are implemented.

## Error Handling

- Missing APNs config: registration succeeds with push unavailable status; app can use local fallback.
- Invalid APNs credentials: log once per failure window and keep registrations intact.
- Invalid or expired APNs tokens: disable or delete the token after permanent APNs errors.
- ActivityKit token rotation: newest token replaces previous token for the same `DEVICE_ID + ACTIVITY_ID`.
- App uninstalls or notification disabled: APNs token errors disable the device record.
- Downloader unavailable: keep activity stale and retry on next monitor tick.
- NAS restart: reload active activity records from the database and resume monitoring.

## Testing

Backend unit tests:

- Device registration inserts and updates a device record.
- Live Activity registration inserts and replaces rotated tokens.
- APNs payloads match alert, update, and end event shapes.
- Download monitor sends update only when state changes.
- Download monitor sends completion end plus notification once.
- Playback progress normalizes Emby sessions into mobile response fields.

iOS unit tests:

- API client encodes device and Live Activity registration forms.
- LiveActivityController requests push-token activities when available.
- Token-to-hex conversion is stable.
- Downloads UI falls back cleanly when APNs is unavailable.
- Playback model decodes empty and active-session responses.

Manual verification:

- Start a download, tap Track Live Activity, lock the phone, and confirm APNs updates continue.
- Complete a download and confirm the Live Activity ends plus an iOS notification appears.
- Restart NASTOOL with an active tracked download and confirm monitoring resumes.
- Start Emby playback and confirm the iOS app shows current progress.

## Scope Boundaries

In scope for the first implementation:

- NAS-driven updates for user-created download Live Activities.
- Download completion iOS notification.
- Mobile APNs settings model and device/activity registration endpoints.
- APNs sender service.
- Scheduler-based download monitor.
- Emby current playback API and iOS display.

Out of scope for the first implementation:

- Push-to-start Live Activities.
- Playback Live Activities.
- Jellyfin and Plex playback normalization.
- Web settings UI for APNs credentials beyond a minimal backend/mobile-compatible config surface.
- Multi-user notification preferences beyond storing the user associated with the registered device.
