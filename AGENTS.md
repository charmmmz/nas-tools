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
