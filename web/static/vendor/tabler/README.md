# Tabler vendored assets

NASTOOL serves Tabler directly from `web/static`; production images do not need
Node.js or npm. The package version, source integrity, and generated-file
checksums are pinned in `manifest.json`.

To refresh these assets, download the exact package version with
`npm pack @tabler/core@<version>`, copy `dist/css/tabler.min.css` and
`dist/js/tabler.min.js` into a versioned directory, then update the manifest and
the paths in `web/templates/navigation.html`.

The Tabler license is copied from the matching upstream release tag because the
npm package does not include its root license file.
