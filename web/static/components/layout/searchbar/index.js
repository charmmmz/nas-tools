import { html, nothing } from "../../utility/lit-core.min.js";
import { CustomElement } from "../../utility/utility.js";

const search_source_icon = {
  tmdb: html`
    <!-- http://tabler-icons.io/i/square-letter-t -->
    <svg xmlns="http://www.w3.org/2000/svg" class="icon icon-tabler icon-tabler-square-letter-t text-blue" width="24" height="24"
       viewBox="0 0 24 24" stroke-width="2" stroke="currentColor" fill="none" stroke-linecap="round"
       stroke-linejoin="round">
      <path stroke="none" d="M0 0h24v24H0z" fill="none"></path>
      <path d="M4 4m0 2a2 2 0 0 1 2 -2h12a2 2 0 0 1 2 2v12a2 2 0 0 1 -2 2h-12a2 2 0 0 1 -2 -2z"></path>
      <path d="M10 8h4"></path>
      <path d="M12 8v8"></path>
    </svg>`,
  douban: html`
    <!-- http://tabler-icons.io/i/circle-letter-d -->
    <svg xmlns="http://www.w3.org/2000/svg" class="icon icon-tabler icon-tabler-circle-letter-d text-green" width="24" height="24"
        viewBox="0 0 24 24" stroke-width="2" stroke="currentColor" fill="none" stroke-linecap="round"
        stroke-linejoin="round">
      <path stroke="none" d="M0 0h24v24H0z" fill="none"></path>
      <path d="M12 12m-9 0a9 9 0 1 0 18 0a9 9 0 1 0 -18 0"></path>
      <path d="M10 8v8h2a2 2 0 0 0 2 -2v-4a2 2 0 0 0 -2 -2h-2z"></path>
    </svg>
  `
}

export class LayoutSearchbar extends CustomElement {
  static properties = {
    layout_systemflag: { attribute: "layout-systemflag" },
    layout_username: { attribute: "layout-username" },
    layout_search_source: { attribute: "layout-search-source" },
    layout_userpris: { attribute: "layout-userpris", type: Array },
    _search_source: { state: true },
  };

  constructor() {
    super();
    this.layout_systemflag = "Docker";
    this.layout_username = "admin";
    this.layout_userpris = ["系统设置"];
    this.layout_search_source = "tmdb";
    this._search_source = "tmdb";
    this.classList.add("navbar", "fixed-top", "lit-searchbar");
  }

  firstUpdated() {
    this._search_source = localStorage.getItem("SearchSource") ?? this.layout_search_source;
    // 当前状态：是否模糊
    let blur = false;
    window.addEventListener("scroll", () => {
      const scroll_length = document.body.scrollTop || window.pageYOffset;
      // 滚动发生时改变模糊状态
      if (!blur && scroll_length >= 5) {
        // 模糊状态
        blur = true;
        this.classList.add("lit-searchbar-blur");
      } else if (blur && scroll_length < 5) {
        // 非模糊状态
       blur = false
       this.classList.remove("lit-searchbar-blur");
      }
    });

  }

  // 卸载事件
  disconnectedCallback() {
    super.disconnectedCallback();
  }

  get input() {
    return this.querySelector(".home_search_bar") ?? null;
  }

  render() {
    return html`
      <style>

        .lit-searchbar {
          min-height:4.35rem;
          border:0!important;
          background:linear-gradient(180deg, var(--nastool-shell-bg) 54%, transparent)!important;
          box-shadow:none!important;
          transition:background-color 160ms ease, box-shadow 160ms ease, border-color 160ms ease;
        }

        .lit-searchbar-blur {
          border-bottom:1px solid var(--nastool-border)!important;
          background:var(--nastool-topbar-bg)!important;
          box-shadow:0 0.5rem 1.6rem rgba(15,23,42,0.06)!important;
          backdrop-filter:blur(22px) saturate(135%);
          -webkit-backdrop-filter:blur(22px) saturate(135%);
        }

        .nav-search-bar {
          padding-inline:0.8rem 1rem;
        }

        .nastool-command-search {
          min-height:2.85rem;
          max-width:58rem;
          border:1px solid var(--nastool-border);
          border-radius:0.9rem;
          background:var(--nastool-surface);
          box-shadow:0 0.35rem 1.2rem rgba(15,23,42,0.065);
          transition:border-color 150ms ease, box-shadow 150ms ease, transform 150ms ease;
        }

        .nastool-command-search:focus-within {
          border-color:rgba(var(--tblr-primary-rgb),0.46);
          box-shadow:0 0 0 0.22rem var(--nastool-focus-ring), 0 0.55rem 1.4rem rgba(15,23,42,0.09);
          transform:translateY(-1px);
        }

        .nastool-command-search .input-group-text,
        .nastool-command-search .form-control {
          min-height:auto;
          border:0;
          background:transparent;
          box-shadow:none;
        }

        .nastool-command-search .form-control {
          font-size:0.93rem;
        }

        .nastool-user-trigger {
          display:flex!important;
          align-items:center;
          gap:0.6rem;
          min-height:2.85rem;
          border:1px solid var(--nastool-border);
          border-radius:0.9rem;
          padding:0.35rem 0.65rem!important;
          background:var(--nastool-surface);
          box-shadow:0 0.3rem 1rem rgba(15,23,42,0.055);
        }

        .nastool-user-avatar {
          display:inline-flex;
          align-items:center;
          justify-content:center;
          width:2rem;
          height:2rem;
          border-radius:0.68rem;
          background:linear-gradient(135deg, rgba(59,130,246,0.16), rgba(79,70,229,0.14));
          color:var(--tblr-primary);
        }

        .nastool-user-meta {
          display:flex;
          min-width:5rem;
          flex-direction:column;
          line-height:1.05;
        }

        .nastool-user-meta strong {
          max-width:8rem;
          overflow:hidden;
          font-size:0.78rem;
          text-overflow:ellipsis;
          white-space:nowrap;
        }

        .nastool-user-meta small {
          margin-top:0.28rem;
          color:var(--tblr-muted);
          font-size:0.64rem;
          letter-spacing:0.04em;
          text-transform:uppercase;
        }

        @media (max-width: 767.98px) {
          .nav-search-bar {
            padding-inline:0.15rem 0.55rem;
          }

          .nastool-user-meta {
            display:none;
          }

          .nastool-user-trigger {
            min-height:2.65rem;
            padding:0.25rem!important;
          }
        }

      </style>
      <div class="container-fluid nav-search-bar">
        <div class="d-flex flex-row flex-grow-1 align-items-center py-1">
          <!-- 导航展开按钮 -->
          <layout-navbar-button></layout-navbar-button>
          <!-- 搜索栏 -->
          <div class="input-group input-group-flat mx-2 nastool-command-search">
            <span class="input-group-text form-control-rounded">
              <a href="#" class="link-secondary" aria-label="切换搜索来源"
                @click=${ (event) => {
                  event.preventDefault();
                  this._search_source = this._search_source === "tmdb" ? "douban" : "tmdb";
                  localStorage.setItem("SearchSource", this._search_source);
                }}>
                ${search_source_icon[this._search_source]}
              </a>
            </span>
            <input type="text" class="home_search_bar form-control form-control-rounded" placeholder="搜索电影、电视剧" autocomplete="new-password"
              @keydown=${ (e) => {
                if(e.key === "Enter" && this.input.value){
                  navmenu("recommend?type=SEARCH&title=搜索结果&subtitle=" + this.input.value + "&keyword=" + this.input.value + "&source=" + this._search_source);
                  this.input.value = "";
                }
              }}>
            <span class="input-group-text form-control-rounded">
              <a href="#" class="link-secondary" aria-label="高级搜索"
                @click=${ (event) => {
                  event.preventDefault();
                  show_search_advanced_modal();
                }}>
                <!-- http://tabler-icons.io/i/adjustments -->
                <svg xmlns="http://www.w3.org/2000/svg" class="icon" width="24" height="24" viewBox="0 0 24 24" stroke-width="2"
                    stroke="currentColor" fill="none" stroke-linecap="round" stroke-linejoin="round">
                  <path stroke="none" d="M0 0h24v24H0z" fill="none"></path>
                  <circle cx="6" cy="10" r="2"></circle>
                  <line x1="6" y1="4" x2="6" y2="8"></line>
                  <line x1="6" y1="12" x2="6" y2="20"></line>
                  <circle cx="12" cy="16" r="2"></circle>
                  <line x1="12" y1="4" x2="12" y2="14"></line>
                  <line x1="12" y1="18" x2="12" y2="20"></line>
                  <circle cx="18" cy="7" r="2"></circle>
                  <line x1="18" y1="4" x2="18" y2="5"></line>
                  <line x1="18" y1="9" x2="18" y2="20"></line>
                </svg>
              </a>
            </span>
          </div>
          <!-- 头像 -->
          <div class="nav-item dropdown me-2">
              <a href="#" class="nav-link text-reset ms-1 nastool-user-trigger" data-bs-toggle="dropdown"
                 aria-label="打开用户菜单">
                <span class="nastool-user-avatar">
                <!-- http://tabler-icons.io/i/user -->
                <svg xmlns="http://www.w3.org/2000/svg" class="icon icon-tabler icon-tabler-user"
                    width="24" height="24" viewBox="0 0 24 24"
                    stroke-width="2" stroke="currentColor" fill="none" stroke-linecap="round" stroke-linejoin="round">
                  <path stroke="none" d="M0 0h24v24H0z" fill="none"></path>
                  <circle cx="12" cy="7" r="4"></circle>
                  <path d="M6 21v-2a4 4 0 0 1 4 -4h4a4 4 0 0 1 4 4v2"></path>
                </svg>
                </span>
                <span class="nastool-user-meta">
                  <strong>${this.layout_username}</strong>
                  <small>${this.layout_systemflag}</small>
                </span>
              </a>
              <div class="dropdown-menu dropdown-menu-end dropdown-menu-arrow">
                <a class="dropdown-item hide-theme-dark" href="?theme=dark" role="button">暗黑风格</a>
                <a class="dropdown-item hide-theme-light" href="?theme=light" role="button">明亮风格</a>
                <div class="dropdown-divider"></div>
                ${this.layout_userpris.includes("系统设置")
                ? html`
                    <a class="dropdown-item" data-bs-toggle="offcanvas" href="#offcanvasEnd" role="button"
                      aria-controls="offcanvasEnd">消息中心</a>
                    <a class="dropdown-item" href="#" role="button"
                       @click=${(event) => {
                         event.preventDefault();
                         show_logging_modal();
                       }}>实时日志</a>
                    <div class="dropdown-divider"></div>
                    ${["Docker", "Synology"].includes(this.layout_systemflag)
                    ? html`
                      <a href="#" class="dropdown-item"
                         @click=${(event) => {
                           event.preventDefault();
                           restart();
                         }}>重启</a>
                      <a href="#" class="dropdown-item"
                         @click=${(event) => {
                           event.preventDefault();
                           update();
                         }}>更新</a>`
                    : nothing }
                  `
                : nothing }
                <a href="#" class="dropdown-item"
                   @click=${(event) => {
                     event.preventDefault();
                     logout();
                   }}>
                  注销 <span class="text-muted mx-3">${this.layout_username}</span>
                </a>
              </div>
            </div>
          </div>
      </div>
    `;
  }

}


window.customElements.define("layout-searchbar", LayoutSearchbar);
