import { html } from "../../utility/lit-core.min.js";
import { CustomElement } from "../../utility/utility.js";

export class LayoutNavbarButton extends CustomElement {
  static properties = {
    _sidebar_collapsed: { state: true },
  };

  constructor() {
    super();
    try {
      this._sidebar_collapsed = window.localStorage.getItem("nastoolSidebarCollapsed") === "1";
    } catch {
      this._sidebar_collapsed = false;
    }
  }

  firstUpdated() {
    this._apply_sidebar_state();
  }

  _apply_sidebar_state() {
    document.documentElement.classList.toggle("nastool-sidebar-collapsed", this._sidebar_collapsed);
  }

  _toggle_sidebar() {
    this._sidebar_collapsed = !this._sidebar_collapsed;
    this._apply_sidebar_state();
    try {
      window.localStorage.setItem("nastoolSidebarCollapsed", this._sidebar_collapsed ? "1" : "0");
    } catch {
      // 折叠状态仍在当前页面生效。
    }
  }

  render() {
    const label = this._sidebar_collapsed ? "展开侧栏" : "收起侧栏";
    const panel_icon = html`
      <svg class="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75"
           stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
        <rect x="3" y="4" width="18" height="16" rx="2"></rect>
        <path d="M9 4v16"></path>
      </svg>
    `;
    return html`
      <button type="button" class="nastool-chrome-button d-lg-none"
              data-bs-toggle="offcanvas" data-bs-target="#litLayoutNavbar"
              aria-label="打开导航" aria-controls="litLayoutNavbar">
        ${panel_icon}
      </button>
      <button type="button" class="nastool-chrome-button d-none d-lg-inline-flex"
              title=${label} aria-label=${label} aria-controls="litLayoutNavbar"
              aria-expanded=${String(!this._sidebar_collapsed)} @click=${this._toggle_sidebar}>
        ${panel_icon}
      </button>
    `;
  }
}

window.customElements.define("layout-navbar-button", LayoutNavbarButton);
