(() => {
  "use strict";

  const root = document.documentElement;
  // Preserve existing local login palettes. Authenticated preferences are scoped to the account.
  const palettes = {
    light: {
      gazette: ["#f2f7ff", "#000000", "#5c5c5c", "#34383e"],
      paper: ["#f8f6f1", "#4c432e", "#695d47", "#6e5734"],
    },
    dark: {
      espresso: ["#21211f", "#d1b59a", "#b2a69a", "#d1b59a"],
      "one-dark": ["#282c34", "#dfd9d6", "#bcbebb", "#98c379"],
    },
  };

  function read(key) {
    try { return localStorage.getItem(key); } catch { return null; }
  }

  function apply(mode) {
    root.dataset.theme = mode;
    const preset = read("nastool-app-theme-" + mode);
    const colors = Object.hasOwn(palettes[mode], preset) ? palettes[mode][preset] : [];
    ["background", "text", "muted", "action"].forEach((name, i) => {
      root.style.setProperty("--nastool-palette-" + name, colors[i] || "");
    });
  }

  const requested = new URLSearchParams(location.search).get("theme");
  const mode = [requested, read("nastool-ui-mode")].find(value => value === "light" || value === "dark");
  apply(mode || (matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light"));

  document.addEventListener("DOMContentLoaded", () => {
    document.getElementById("login-theme").addEventListener("click", () => {
      const next = root.dataset.theme === "light" ? "dark" : "light";
      apply(next);
      try { localStorage.setItem("nastool-ui-mode", next); } catch {}
    });
  }, {once: true});
})();
