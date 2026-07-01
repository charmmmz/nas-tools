# Assrt Subtitle Provider Design

## Goal

Add Assrt as a third subtitle download server in the existing subtitle settings and download flow. The Assrt API token is maintained in the current subtitle server settings page, not in a standalone account page.

## Scope

- Add `subtitle.server: assrt` support.
- Add `subtitle.assrt.token` to configuration.
- Optionally support `subtitle.assrt.base_url`, defaulting to `https://api.assrt.net`.
- Add an Assrt card and modal to `web/templates/setting/subtitle.html`.
- Keep the existing `Subtitle().download_subtitle(...)` entry point for automatic and manual subtitle downloads.

## Data Flow

1. The user opens the subtitle settings page and selects Assrt.
2. The settings page saves `subtitle.server=assrt` and `subtitle.assrt.token`.
3. File transfer or manual subtitle download calls `Subtitle().download_subtitle(...)`.
4. The Assrt branch searches `/v1/sub/search` using the organized media file name.
5. For each candidate, it calls `/v1/sub/detail`.
6. It prefers supported subtitle files from `filelist` entries (`.srt`, `.ass`, `.ssa`).
7. It downloads at most three supported subtitle files and writes them next to the media using the existing `.chi.zh-cn` naming behavior.

## Error Handling

- Missing token returns `未配置Assrt Token`.
- Non-zero Assrt `status`, missing candidates, or missing supported download links are treated as no subtitle found for that item.
- Direct `.zip` package downloads are supported with existing zip extraction. Rar packages are skipped unless Assrt exposes supported subtitle files through `filelist`.

## Testing

- Unit test the Assrt subtitle branch with fake API responses.
- Verify search, detail, and download calls are made in order.
- Verify the downloaded subtitle is copied to the expected media-adjacent `.chi.zh-cn.srt` path.
