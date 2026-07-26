# NASTOOL repository instructions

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
- Keep fixed image tags in documentation synchronized with the released version.
- Verify GitHub and Forgejo tags resolve to the same release commit.
- GitHub publishes the complete multi-platform image; Forgejo provides the
  faster self-hosted image path.
