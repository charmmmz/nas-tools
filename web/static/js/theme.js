(function () {
  "use strict";

  const THEME_STORAGE_KEY = "tabler-theme";
  const LEGACY_THEME_STORAGE_KEY = "tablerTheme";
  const SUPPORTED_THEMES = new Set(["light", "dark"]);
  const APP_THEMES = [
    {id: "nastool-light", mode: "light", name: "Row 9 明亮", colors: ["#f4f4f5", "#18181b", "#2250c9"]},
    {id: "gazette", mode: "light", name: "Gazette", colors: ["#f2f7ff", "#000000", "#5c5c5c"], action: "#34383e", muted: "#5c5c5c"},
    {id: "paper", mode: "light", name: "Paper", colors: ["#f8f6f1", "#4c432e", "#aa9a73"], action: "#6e5734", muted: "#695d47"},
    {id: "nastool-dark", mode: "dark", name: "Row 9 暗黑", colors: ["#09090b", "#d4d4d8", "#9ab6ff"]},
    {id: "espresso", mode: "dark", name: "Espresso", colors: ["#21211f", "#d1b59a", "#4e4e4e"], action: "#d1b59a", muted: "#b2a69a"},
    {id: "one-dark", mode: "dark", name: "One Dark", colors: ["#282c34", "#dfd9d6", "#98c379"], action: "#98c379", muted: "#bcbebb"},
  ];
  const root = document.documentElement;

  function readPreference(key) {
    try {
      return localStorage.getItem(key);
    } catch {
      return null;
    }
  }

  function presetKey(mode) {
    return `nastool-app-theme-${mode}`;
  }

  function storeTheme(preset) {
    try {
      localStorage.setItem(THEME_STORAGE_KEY, preset.mode);
      // Keep the legacy key while Ace editors and older clients still read it.
      localStorage.setItem(LEGACY_THEME_STORAGE_KEY, preset.mode);
      localStorage.setItem(presetKey(preset.mode), preset.id);
    } catch {
      // Storage can be unavailable in private browsing or restricted webviews.
    }
  }

  function rgb(color) {
    return [1, 3, 5].map(offset => parseInt(color.slice(offset, offset + 2), 16)).join(", ");
  }

  function applyTheme(preset) {
    const theme = preset.mode;
    const [background, text, accent] = preset.colors;
    const custom = Boolean(preset.action);
    root.setAttribute("data-bs-theme", theme);
    root.classList.remove("theme-light", "theme-dark");
    root.classList.add(`theme-${theme}`);
    root.dataset.nastoolTheme = preset.id;
    root.toggleAttribute("data-nastool-palette", custom);

    const colors = {
      background,
      "background-rgb": rgb(background),
      text,
      "text-rgb": rgb(text),
      accent,
      muted: preset.muted,
      action: preset.action,
      "action-rgb": custom ? rgb(preset.action) : "",
    };
    for (const [role, value] of Object.entries(colors)) {
      root.style.setProperty(`--nastool-palette-${role}`, custom ? value : "");
    }
    storeTheme(preset);
  }

  function renderThemeOption(preset) {
    const option = document.createElement("label");
    option.className = "nastool-theme-option";
    const input = document.createElement("input");
    input.type = "radio";
    input.name = "nastool-app-theme";
    input.value = preset.id;
    input.className = "visually-hidden";
    input.checked = preset.id === root.dataset.nastoolTheme;

    const card = document.createElement("span");
    card.className = "nastool-theme-option-card";
    const swatches = document.createElement("span");
    swatches.className = "nastool-theme-swatches";
    swatches.setAttribute("aria-hidden", "true");
    for (const color of preset.colors) {
      const swatch = document.createElement("span");
      swatch.style.backgroundColor = color;
      swatches.append(swatch);
    }
    const name = document.createElement("span");
    name.className = "nastool-theme-option-name";
    name.textContent = preset.name;
    card.append(swatches, name);
    option.append(input, card);
    return option;
  }

  function initializePicker() {
    const picker = document.getElementById("nastool-theme-dialog");
    if (!picker) {
      return;
    }
    for (const group of picker.querySelectorAll("[data-nastool-theme-options]")) {
      const choices = APP_THEMES.filter(preset => preset.mode === group.dataset.nastoolThemeOptions);
      group.replaceChildren(...choices.map(renderThemeOption));
    }
    picker.addEventListener("shown.bs.modal", () => {
      picker.querySelector('input[name="nastool-app-theme"]:checked')?.focus();
    });
    picker.addEventListener("hidden.bs.modal", () => {
      document.querySelector(".nastool-user-trigger")?.focus();
    });
    picker.addEventListener("change", event => {
      const preset = APP_THEMES.find(choice => choice.id === event.target.value);
      if (!preset) {
        return;
      }
      applyTheme(preset);
      // Clear a light/dark shortcut so the chosen preset survives reload.
      const url = new URL(window.location.href);
      if (SUPPORTED_THEMES.has(url.searchParams.get("theme"))) {
        url.searchParams.delete("theme");
        window.history.replaceState(window.history.state, "", url);
      }
    });
  }

  function presetFor(mode) {
    const storedPreset = readPreference(presetKey(mode));
    return APP_THEMES.find(preset => preset.id === storedPreset && preset.mode === mode)
      || APP_THEMES.find(preset => preset.id === `nastool-${mode}`);
  }

  const login = document.currentScript?.hasAttribute("data-row9-login");
  const queryTheme = new URLSearchParams(window.location.search).get("theme");
  const mode = [
    queryTheme,
    login && readPreference("nastool-ui-mode"),
    readPreference(THEME_STORAGE_KEY),
    readPreference(LEGACY_THEME_STORAGE_KEY),
  ].find(theme => SUPPORTED_THEMES.has(theme))
    || (login && window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");
  applyTheme(presetFor(mode));
  if (login) {
    document.addEventListener("DOMContentLoaded", () => {
      document.getElementById("login-theme").addEventListener("click", () => {
        const next = root.dataset.bsTheme === "light" ? "dark" : "light";
        applyTheme(presetFor(next));
        try { localStorage.setItem("nastool-ui-mode", next); } catch {}
      });
    }, {once: true});
  }
  window.getNastoolTheme = function () {
    return root.getAttribute("data-bs-theme") || "light";
  };
  document.addEventListener("DOMContentLoaded", initializePicker, {once: true});
})();
