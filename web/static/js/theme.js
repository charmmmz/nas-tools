(function () {
  "use strict";

  const THEME_STORAGE_KEY = "tabler-theme";
  const LEGACY_THEME_STORAGE_KEY = "tablerTheme";
  const SUPPORTED_THEMES = new Set(["light", "dark"]);
  const root = document.documentElement;
  const queryTheme = new URLSearchParams(window.location.search).get("theme");

  function readStoredTheme() {
    try {
      return localStorage.getItem(THEME_STORAGE_KEY)
        || localStorage.getItem(LEGACY_THEME_STORAGE_KEY);
    } catch (error) {
      return null;
    }
  }

  function storeTheme(theme) {
    try {
      localStorage.setItem(THEME_STORAGE_KEY, theme);
      // Keep the legacy key while Ace editors and older clients still read it.
      localStorage.setItem(LEGACY_THEME_STORAGE_KEY, theme);
    } catch (error) {
      // Storage can be unavailable in private browsing or restricted webviews.
    }
  }

  const requestedTheme = SUPPORTED_THEMES.has(queryTheme)
    ? queryTheme
    : readStoredTheme();
  const theme = SUPPORTED_THEMES.has(requestedTheme)
    ? requestedTheme
    : "light";

  root.setAttribute("data-bs-theme", theme);
  root.classList.remove("theme-light", "theme-dark");
  root.classList.add(`theme-${theme}`);
  storeTheme(theme);

  window.getNastoolTheme = function () {
    return root.getAttribute("data-bs-theme") || "light";
  };
})();
