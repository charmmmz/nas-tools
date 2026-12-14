// The Vue and classic results pages share this control and the same account preference.
(() => {
  const csrf = document.currentScript.dataset.csrf;
  const mobile = window.matchMedia("(max-width: 800px)");
  const path = "/api/web/resource-titles";
  let saving;

  class ResourceTitles extends HTMLElement {
    constructor() {
      super();
      const root = this.attachShadow({mode: "open"});
      root.innerHTML = `
        <style>
          :host { display: inline-flex; flex-wrap: wrap; align-items: center; gap: 8px; }
          div { display:flex; padding:3px; border-radius:10px;
                background:var(--wash, var(--tblr-bg-surface-secondary, #8080801f)); }
          button { border:0; background:none; padding:0 13px; cursor:pointer;
                   color:var(--quiet,var(--tblr-secondary,inherit)); border-radius:7px;
                   font:inherit; font-size:13px; font-weight:550; min-height:32px; }
          button[aria-pressed=true] { color:var(--paper,var(--tblr-bg-surface));
                   background:var(--ink,var(--tblr-body-color)); box-shadow:0 1px 4px #0002; }
          button:focus-visible { outline:2px solid var(--signal,var(--tblr-primary)); outline-offset:2px; }
          button[aria-disabled=true] { cursor:progress }
          span { font-size:13px; color:var(--signal,var(--tblr-danger)) }
          span:empty { display:none }
          @media (pointer:coarse) { button { min-height:38px } }
        </style>
        <div role="group" aria-label="资源标题显示方式">
          <button type="button" value="release">完整发布名</button>
          <button type="button" value="specs">解析规格</button>
        </div>
        <span role="status"></span>`;
      this.buttons = root.querySelectorAll("button");
      this.message = root.querySelector("span");
      this.modes = {desktop: "release", mobile: "specs"};
      for (const button of this.buttons) {
        button.addEventListener("click", () => this.select(button.value));
      }
      this.render = this.render.bind(this);
      this.load = this.load.bind(this);
    }

    connectedCallback() {
      this.list = this.closest("[data-resource-list]");
      mobile.addEventListener("change", this.render);
      window.addEventListener("focus", this.load);
      this.load();
    }

    disconnectedCallback() {
      mobile.removeEventListener("change", this.render);
      window.removeEventListener("focus", this.load);
      this.read?.abort();
    }

    get layout() {
      return mobile.matches ? "mobile" : "desktop";
    }

    render() {
      const mode = this.modes[this.layout];
      this.list.dataset.titleMode = mode;
      for (const button of this.buttons) {
        button.setAttribute("aria-pressed", String(button.value === mode));
        button.setAttribute("aria-disabled", String(!!this.writing || !!this.initializing));
      }
    }

    async load() {
      if (this.writing) return;
      this.read?.abort();
      this.read = new AbortController();
      const controller = this.read;
      const {signal} = controller;
      const timer = setTimeout(() => controller.abort(), 10000);
      this.initializing = !this.loaded;
      this.render();
      try {
        // Returning to a cached page must not race an earlier click.
        await saving?.catch(() => {});
        const response = await fetch(path, {signal, cache: "no-store"});
        if (!response.ok) throw new Error();
        const modes = await response.json();
        if (signal.aborted) return;
        this.modes = modes;
        this.loaded = true;
        this.message.textContent = "";
      } catch {
        if (this.read === controller) this.message.textContent = "读取偏好失败，请刷新重试";
      } finally {
        clearTimeout(timer);
        if (this.read === controller) {
          this.initializing = false;
          this.render();
        }
      }
    }

    async select(mode) {
      const layout = this.layout;
      const previous = this.modes[layout];
      if (this.initializing || this.writing || (previous === mode && !this.message.textContent)) return;
      this.read?.abort();
      this.read = null;
      this.writing = true;
      this.message.textContent = "";
      this.modes[layout] = mode;
      this.render();
      const controller = new AbortController();
      const timer = setTimeout(() => controller.abort(), 10000);
      try {
        saving = fetch(path, {
          method: "POST", keepalive: true, signal: controller.signal,
          headers: {"Content-Type": "application/json", "X-UI-CSRF": csrf},
          body: JSON.stringify({layout, mode}),
        });
        const response = await saving;
        if (!response.ok) throw new Error();
        const saved = await response.json();
        if (saved.layout !== layout || saved.mode !== mode) throw new Error();
      } catch {
        this.modes[layout] = previous;
        this.message.textContent = "保存失败，请重试";
      } finally {
        clearTimeout(timer);
        saving = undefined;
        this.writing = false;
        this.render();
      }
    }
  }
  customElements.define("resource-titles", ResourceTitles);
})();
