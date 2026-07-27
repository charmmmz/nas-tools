import { html } from "../../utility/lit-core.min.js";
import { CustomElement } from "../../utility/utility.js";


export class LayoutNavbarButton extends CustomElement {
  static properties = {
    _sidebar_collapsed: { state: true },
  };

  constructor() {
    super();
    this._sidebar_collapsed = false;
  }

  firstUpdated() {
    try {
      this._sidebar_collapsed =
        window.localStorage.getItem("nastoolSidebarCollapsed") === "1";
    } catch (error) {
      this._sidebar_collapsed = false;
    }
    document.documentElement.classList.toggle(
      "nastool-sidebar-collapsed",
      this._sidebar_collapsed
    );
  }

  _toggle_sidebar() {
    this._sidebar_collapsed = !this._sidebar_collapsed;
    document.documentElement.classList.toggle(
      "nastool-sidebar-collapsed",
      this._sidebar_collapsed
    );
    try {
      window.localStorage.setItem(
        "nastoolSidebarCollapsed",
        this._sidebar_collapsed ? "1" : "0"
      );
    } catch (error) {
      // 本地存储不可用时仍允许当前页面折叠。
    }
  }

  render() {
    return html`
      <style>
        .nastool-sidebar-toggle {
          width:2.75rem;
          height:2.75rem;
          flex:0 0 2.75rem;
          margin-left:0.375rem;
          align-items:center;
          justify-content:center;
          border:1px solid var(--nastool-border);
          border-radius:0.9rem;
          background:rgba(9,9,11,0.48);
          color:var(--tblr-body-color);
          backdrop-filter:blur(18px);
          -webkit-backdrop-filter:blur(18px);
          transition:background-color 160ms ease, transform 160ms ease;
        }

        .nastool-sidebar-toggle:hover {
          background:rgba(63,63,70,0.72);
          transform:translateY(-1px);
        }

        [data-bs-theme="light"] .nastool-sidebar-toggle {
          background:rgba(244,244,245,0.68);
        }
      </style>
      <button class="navbar-toggler d-lg-none ms-2" type="button" data-bs-toggle="offcanvas" data-bs-target="#litLayoutNavbar">
        <span class="navbar-toggler-icon"></span>
      </button>
      <button class="nastool-sidebar-toggle d-none d-lg-inline-flex"
              type="button"
              title=${this._sidebar_collapsed ? "展开侧栏" : "收起侧栏"}
              aria-label=${this._sidebar_collapsed ? "展开侧栏" : "收起侧栏"}
              aria-pressed=${this._sidebar_collapsed ? "true" : "false"}
              @click=${this._toggle_sidebar}>
        ${this._sidebar_collapsed
          ? html`
            <svg xmlns="http://www.w3.org/2000/svg" class="icon" width="20" height="20"
                 viewBox="0 0 24 24" stroke-width="2" stroke="currentColor"
                 fill="none" stroke-linecap="round" stroke-linejoin="round">
              <path stroke="none" d="M0 0h24v24H0z" fill="none"></path>
              <path d="M9 6l6 6l-6 6"></path>
            </svg>`
          : html`
            <svg xmlns="http://www.w3.org/2000/svg" class="icon" width="20" height="20"
                 viewBox="0 0 24 24" stroke-width="2" stroke="currentColor"
                 fill="none" stroke-linecap="round" stroke-linejoin="round">
              <path stroke="none" d="M0 0h24v24H0z" fill="none"></path>
              <path d="M15 6l-6 6l6 6"></path>
            </svg>`}
      </button>
    `;
  }
}


window.customElements.define("layout-navbar-button", LayoutNavbarButton);
