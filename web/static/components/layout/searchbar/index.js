import { html, nothing } from "../../utility/lit-core.min.js";
import { CustomElement, Golbal } from "../../utility/utility.js";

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
    _query: { state: true },
    _suggestions: { state: true },
    _suggestion_state: { state: true },
    _active_suggestion_index: { state: true },
  };

  constructor() {
    super();
    this.layout_systemflag = "Docker";
    this.layout_username = "admin";
    this.layout_userpris = ["系统设置"];
    this.layout_search_source = "tmdb";
    this._search_source = "tmdb";
    this._query = "";
    this._suggestions = [];
    this._suggestion_state = "closed";
    this._active_suggestion_index = -1;
    this._suggestion_timer = null;
    this._search_request_seq = 0;
    this._suggestion_cache = new Map();
    this._document_pointer_handler = null;
    this._scroll_handler = null;
    this.classList.add("navbar", "fixed-top", "lit-searchbar");
  }

  firstUpdated() {
    this._search_source = localStorage.getItem("SearchSource") ?? this.layout_search_source;
    // 当前状态：是否模糊
    let blur = false;
    this._scroll_handler = () => {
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
    };
    window.addEventListener("scroll", this._scroll_handler);
    this._document_pointer_handler = (event) => {
      if (!this.contains(event.target)) {
        this._close_suggestions();
      }
    };
    document.addEventListener("pointerdown", this._document_pointer_handler);
  }

  // 卸载事件
  disconnectedCallback() {
    window.removeEventListener("scroll", this._scroll_handler);
    document.removeEventListener("pointerdown", this._document_pointer_handler);
    clearTimeout(this._suggestion_timer);
    this._search_request_seq++;
    super.disconnectedCallback();
  }

  get input() {
    return this.querySelector(".home_search_bar") ?? null;
  }

  _normalize_query(value) {
    return `${value || ""}`.trim();
  }

  _toggle_search_source(event) {
    event.preventDefault();
    this._search_source = this._search_source === "tmdb" ? "douban" : "tmdb";
    localStorage.setItem("SearchSource", this._search_source);
    if (this._normalize_query(this._query).length >= 2) {
      this._schedule_suggestions(this._query);
    }
  }

  _handle_input(event) {
    this._query = event.target.value;
    this._schedule_suggestions(this._query);
  }

  _handle_focus() {
    if (this._normalize_query(this._query).length >= 2 && this._suggestion_state === "closed") {
      this._schedule_suggestions(this._query);
    }
  }

  _handle_focusout(event) {
    if (!event.currentTarget.contains(event.relatedTarget)) {
      this._close_suggestions();
    }
  }

  _schedule_suggestions(value) {
    const query = this._normalize_query(value);
    clearTimeout(this._suggestion_timer);
    this._search_request_seq++;
    this._active_suggestion_index = -1;
    if (query.length < 2) {
      this._suggestions = [];
      this._suggestion_state = "closed";
      return;
    }

    const cacheKey = `${this._search_source}:${query.toLocaleLowerCase()}`;
    if (this._suggestion_cache.has(cacheKey)) {
      this._apply_suggestions(this._suggestion_cache.get(cacheKey));
      return;
    }

    this._suggestion_state = "loading";
    this._suggestions = [];
    this._suggestion_timer = setTimeout(() => {
      const requestSeq = ++this._search_request_seq;
      const requestSource = this._search_source;
      ajax_post("search_media_suggestions", {
        keyword: query,
        searchtype: requestSource,
        limit: 8
      }, (ret) => {
        if (requestSeq !== this._search_request_seq
          || query !== this._normalize_query(this._query)
          || requestSource !== this._search_source) {
          return;
        }
        if (!ret || ret.code !== 0) {
          this._suggestions = [];
          this._suggestion_state = "error";
          return;
        }
        const suggestions = Array.isArray(ret.result) ? ret.result : [];
        this._suggestion_cache.set(cacheKey, suggestions);
        if (this._suggestion_cache.size > 24) {
          this._suggestion_cache.delete(this._suggestion_cache.keys().next().value);
        }
        this._apply_suggestions(suggestions);
      }, true, false);
    }, 320);
  }

  _apply_suggestions(suggestions) {
    this._suggestions = suggestions;
    this._active_suggestion_index = -1;
    this._suggestion_state = suggestions.length ? "ready" : "empty";
  }

  _close_suggestions() {
    clearTimeout(this._suggestion_timer);
    this._search_request_seq++;
    this._suggestions = [];
    this._active_suggestion_index = -1;
    this._suggestion_state = "closed";
  }

  _submit_full_search() {
    const query = this._normalize_query(this._query);
    if (!query) {
      return;
    }
    this._close_suggestions();
    navmenu(
      "recommend?type=SEARCH&title=搜索结果"
      + "&subtitle=" + encodeURIComponent(query)
      + "&keyword=" + encodeURIComponent(query)
      + "&source=" + encodeURIComponent(this._search_source)
    );
    this._query = "";
  }

  _open_suggestion(item) {
    const detailId = item?.tmdbid || item?.id;
    const mediaType = item?.type
      || (item?.media_type === "电影" ? "MOV" : item?.media_type === "电视剧" ? "TV" : "");
    if (!detailId || !mediaType) {
      return;
    }
    this._close_suggestions();
    this._query = "";
    navmenu(`media_detail?type=${encodeURIComponent(mediaType)}&id=${encodeURIComponent(detailId)}`);
  }

  _search_suggestion(item) {
    const detailId = item?.tmdbid || item?.id;
    const mediaType = item?.type
      || (item?.media_type === "电影" ? "MOV" : item?.media_type === "电视剧" ? "TV" : "");
    const title = this._normalize_query(item?.title);
    if (!detailId || !mediaType || !title) {
      return;
    }
    this._close_suggestions();
    this._query = "";
    media_search(`${detailId}`, title, mediaType);
  }

  _handle_keydown(event) {
    if (event.isComposing || event.keyCode === 229) {
      return;
    }
    if (event.key === "Escape") {
      this._close_suggestions();
      return;
    }
    if (event.key === "ArrowDown" && this._suggestions.length) {
      event.preventDefault();
      this._active_suggestion_index = Math.min(
        this._active_suggestion_index + 1,
        this._suggestions.length - 1
      );
      return;
    }
    if (event.key === "ArrowUp" && this._suggestions.length) {
      event.preventDefault();
      this._active_suggestion_index = Math.max(this._active_suggestion_index - 1, -1);
      return;
    }
    if (event.key === "Enter") {
      event.preventDefault();
      if (this._active_suggestion_index >= 0) {
        this._open_suggestion(this._suggestions[this._active_suggestion_index]);
      } else {
        this._submit_full_search();
      }
    }
  }

  _suggestions_visible() {
    return this._normalize_query(this._query).length >= 2
      && this._suggestion_state !== "closed";
  }

  _suggestion_source_label() {
    return this._search_source === "douban" ? "豆瓣" : "TMDB";
  }

  _render_suggestions() {
    if (!this._suggestions_visible()) {
      return nothing;
    }
    return html`
      <div class="nastool-search-suggestions" id="nastool-search-suggestions"
           role="listbox" aria-label="影视搜索建议">
        ${this._suggestion_state === "loading" ? html`
          <div class="nastool-search-message">
            <span class="spinner-border spinner-border-sm" aria-hidden="true"></span>
            <span>正在搜索影视条目…</span>
          </div>
        ` : nothing}
        ${this._suggestion_state === "error" ? html`
          <div class="nastool-search-message text-danger">搜索暂时不可用，请稍后重试</div>
        ` : nothing}
        ${this._suggestion_state === "empty" ? html`
          <div class="nastool-search-message">没有找到相关影视条目</div>
        ` : nothing}
        ${this._suggestion_state === "ready" ? html`
          <div class="nastool-search-suggestion-list">
            ${this._suggestions.map((item, index) => html`
              <div class="nastool-search-suggestion-row ${index === this._active_suggestion_index ? "is-active" : ""}"
                   @mouseenter=${() => { this._active_suggestion_index = index; }}>
                <button type="button"
                        id=${`nastool-search-option-${index}`}
                        class="nastool-search-suggestion"
                        role="option"
                        aria-label=${`查看 ${item.title} 详情${item.in_library ? "，已入库" : ""}`}
                        aria-selected=${index === this._active_suggestion_index ? "true" : "false"}
                        @click=${() => this._open_suggestion(item)}>
                  <span class="nastool-search-suggestion-poster">
                    <img src=${item.image || Golbal.noImage} alt=""
                         @error=${(event) => { event.target.src = Golbal.noImage; }}>
                    ${item.in_library
                      ? html`
                        <span class="nastool-search-suggestion-library-state"
                              title="已入库" aria-hidden="true">
                          <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14"
                               viewBox="0 0 24 24" fill="none" stroke="currentColor"
                               stroke-width="3" stroke-linecap="round" stroke-linejoin="round">
                            <path d="M5 12l4 4L19 6"></path>
                          </svg>
                        </span>
                      `
                      : nothing}
                  </span>
                  <span class="nastool-search-suggestion-copy">
                    <strong>${item.title}</strong>
                    <span>
                      ${[item.year, item.media_type].filter(Boolean).join(" · ")}
                      ${item.vote ? html` · ${this._suggestion_source_label()} ${Number(item.vote).toFixed(1)}` : nothing}
                    </span>
                    ${item.original_title && item.original_title !== item.title
                      ? html`<small>${item.original_title}</small>`
                      : nothing}
                  </span>
                </button>
                <button type="button"
                        class="nastool-search-suggestion-action"
                        title=${`直接搜索 ${item.title}`}
                        aria-label=${`搜索 ${item.title}`}
                        @click=${() => this._search_suggestion(item)}>
                  <svg xmlns="http://www.w3.org/2000/svg" class="icon" width="17" height="17"
                       viewBox="0 0 24 24" stroke-width="2" stroke="currentColor" fill="none"
                       stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                    <path stroke="none" d="M0 0h24v24H0z" fill="none"></path>
                    <circle cx="10" cy="10" r="7"></circle>
                    <line x1="21" y1="21" x2="15" y2="15"></line>
                  </svg>
                  <span>搜索</span>
                </button>
              </div>
            `)}
          </div>
          <button type="button" class="nastool-search-all" @click=${this._submit_full_search}>
            <span>查看“${this._normalize_query(this._query)}”的全部结果</span>
            <small>按相关性与热度排序</small>
          </button>
        ` : nothing}
      </div>
    `;
  }

  render() {
    return html`
      <style>

        .lit-searchbar {
          min-height:4.35rem;
          border:0!important;
          background:linear-gradient(180deg, var(--nastool-topbar-bg) 54%, transparent)!important;
          box-shadow:none!important;
          backdrop-filter:blur(22px) saturate(125%);
          -webkit-backdrop-filter:blur(22px) saturate(125%);
          transition:background-color 160ms ease, box-shadow 160ms ease, border-color 160ms ease;
        }

        .lit-searchbar-blur {
          border-bottom:1px solid var(--nastool-border)!important;
          background:var(--nastool-topbar-bg)!important;
          box-shadow:0 0.5rem 1.6rem rgba(0,0,0,0.06)!important;
          backdrop-filter:blur(22px) saturate(135%);
          -webkit-backdrop-filter:blur(22px) saturate(135%);
        }

        .nav-search-bar {
          padding-inline:0.8rem 1rem;
        }

        .nav-search-bar > .d-flex {
          width:100%;
        }

        .nastool-command-search {
          position:relative;
          min-height:2.85rem;
          max-width:40rem;
          border:1px solid var(--nastool-border);
          border-radius:0.9rem;
          background:var(--nastool-surface);
          box-shadow:0 0.35rem 1.2rem rgba(0,0,0,0.065);
          transition:border-color 150ms ease, box-shadow 150ms ease, transform 150ms ease;
        }

        .nastool-user-menu {
          flex:0 0 auto;
          margin-left:auto!important;
        }

        .page.nastool-has-ambient .nastool-command-search,
        .page.nastool-has-ambient .nastool-user-trigger {
          background:rgba(9,9,11,0.54);
          backdrop-filter:blur(22px) saturate(130%);
          -webkit-backdrop-filter:blur(22px) saturate(130%);
        }

        [data-bs-theme="light"] .page.nastool-has-ambient .nastool-command-search,
        [data-bs-theme="light"] .page.nastool-has-ambient .nastool-user-trigger {
          background:rgba(244,244,245,0.62);
        }

        @media (min-width: 992px) {
          .nav-search-bar > .d-flex {
            position:relative;
            min-height:3rem;
          }

          .nastool-command-search {
            position:absolute;
            left:50%;
            width:min(40rem, calc(100% - 22rem));
            margin-inline:0!important;
            transform:translateX(-50%);
          }

          .nav-search-bar .nastool-command-search:focus-within {
            transform:translateX(-50%) translateY(-1px);
          }
        }

        .nastool-command-search:focus-within {
          border-color:rgba(var(--tblr-primary-rgb),0.46);
          box-shadow:0 0 0 0.22rem var(--nastool-focus-ring), 0 0.55rem 1.4rem rgba(0,0,0,0.09);
          transform:translateY(-1px);
        }

        .nastool-search-suggestions {
          position:absolute;
          top:calc(100% + 0.45rem);
          right:0;
          left:0;
          z-index:1055;
          overflow:hidden;
          border:1px solid var(--nastool-border);
          border-radius:0.9rem;
          background:var(--nastool-surface);
          box-shadow:0 1rem 2.5rem rgba(0,0,0,0.18);
        }

        .nastool-search-suggestion-list {
          max-height:min(31rem, calc(100vh - 8rem));
          overflow:auto;
          padding:0.35rem;
        }

        .nastool-search-suggestion-row {
          display:flex;
          align-items:center;
          gap:0.25rem;
          border-radius:0.7rem;
          padding:0.15rem;
          transition:background-color 140ms ease;
        }

        .nastool-search-suggestion-row:hover,
        .nastool-search-suggestion-row.is-active {
          background:var(--nastool-surface-muted);
        }

        .nastool-search-suggestion {
          display:flex;
          min-width:0;
          flex:1;
          align-items:center;
          gap:0.75rem;
          border:0;
          border-radius:0.58rem;
          padding:0.35rem;
          background:transparent;
          color:var(--tblr-body-color);
          text-align:left;
        }

        .nastool-search-suggestion:focus-visible,
        .nastool-search-suggestion-action:focus-visible {
          outline:2px solid rgba(var(--tblr-primary-rgb),0.48);
          outline-offset:1px;
        }

        .nastool-search-suggestion-poster {
          position:relative;
          width:2.5rem;
          height:3.55rem;
          flex:0 0 auto;
          overflow:hidden;
          border-radius:0.42rem;
          background:var(--nastool-surface-muted);
        }

        .nastool-search-suggestion-poster img {
          display:block;
          width:100%;
          height:100%;
          border-radius:inherit;
          object-fit:cover;
        }

        .nastool-search-suggestion-library-state {
          position:absolute;
          top:0.24rem;
          left:0.24rem;
          display:inline-flex;
          width:1.18rem;
          height:1.18rem;
          align-items:center;
          justify-content:center;
          border-radius:999px;
          background:rgba(255,255,255,0.94);
          box-shadow:0 0.18rem 0.45rem rgba(0,0,0,0.28);
          color:rgb(var(--tblr-success-rgb));
        }

        .nastool-search-suggestion-library-state svg {
          display:block;
        }

        .nastool-search-suggestion-copy {
          display:flex;
          min-width:0;
          flex:1;
          flex-direction:column;
        }

        .nastool-search-suggestion-copy strong,
        .nastool-search-suggestion-copy small {
          overflow:hidden;
          text-overflow:ellipsis;
          white-space:nowrap;
        }

        .nastool-search-suggestion-copy strong {
          font-size:0.9rem;
        }

        .nastool-search-suggestion-copy span,
        .nastool-search-suggestion-copy small {
          margin-top:0.18rem;
          color:var(--tblr-muted);
          font-size:0.73rem;
        }

        .nastool-search-suggestion-action {
          display:inline-flex;
          min-height:2.2rem;
          flex:0 0 auto;
          align-items:center;
          justify-content:center;
          gap:0.28rem;
          border:1px solid var(--nastool-border);
          border-radius:0.58rem;
          padding:0.42rem 0.55rem;
          background:var(--nastool-surface);
          color:var(--tblr-muted);
          font-size:0.7rem;
          font-weight:750;
          transition:border-color 140ms ease, background-color 140ms ease, color 140ms ease;
        }

        .nastool-search-suggestion-action:hover {
          border-color:var(--nastool-border-strong);
          background:var(--nastool-surface-solid);
          color:var(--nastool-accent-text);
        }

        .nastool-search-suggestion-action .icon {
          flex:0 0 auto;
        }

        .nastool-search-message {
          display:flex;
          min-height:5rem;
          align-items:center;
          justify-content:center;
          gap:0.6rem;
          padding:1rem;
          color:var(--tblr-muted);
          font-size:0.84rem;
        }

        .nastool-search-all {
          display:flex;
          width:100%;
          align-items:center;
          justify-content:space-between;
          gap:1rem;
          border:0;
          border-top:1px solid var(--nastool-border);
          padding:0.68rem 0.85rem;
          background:var(--nastool-surface-muted);
          color:var(--tblr-primary);
          font-size:0.78rem;
          text-align:left;
        }

        .nastool-search-all small {
          color:var(--tblr-muted);
          white-space:nowrap;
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
          box-shadow:0 0.3rem 1rem rgba(0,0,0,0.055);
        }

        .nastool-user-avatar {
          display:inline-flex;
          align-items:center;
          justify-content:center;
          width:2rem;
          height:2rem;
          border-radius:0.68rem;
          background:linear-gradient(135deg, rgba(var(--tblr-primary-rgb),0.16), rgba(113,113,122,0.14));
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

          .nastool-search-suggestions {
            right:-3.5rem;
            left:-0.5rem;
          }

          .nastool-search-suggestion-action span {
            display:none;
          }

          .nastool-search-all {
            align-items:flex-start;
            flex-direction:column;
            gap:0.15rem;
          }
        }

      </style>
      <div class="container-fluid nav-search-bar">
        <div class="d-flex flex-row flex-grow-1 align-items-center py-1">
          <!-- 导航展开按钮 -->
          <layout-navbar-button></layout-navbar-button>
          <!-- 搜索栏 -->
          <div class="input-group input-group-flat mx-2 nastool-command-search"
               @focusout=${this._handle_focusout}>
            <span class="input-group-text form-control-rounded">
              <a href="#" class="link-secondary" aria-label="切换搜索来源"
                @click=${this._toggle_search_source}>
                ${search_source_icon[this._search_source]}
              </a>
            </span>
            <input type="text" class="home_search_bar form-control form-control-rounded"
              placeholder="搜索电影、电视剧" autocomplete="off"
              role="combobox" aria-autocomplete="list"
              aria-controls="nastool-search-suggestions"
              aria-expanded=${this._suggestions_visible() ? "true" : "false"}
              aria-activedescendant=${this._active_suggestion_index >= 0
                ? `nastool-search-option-${this._active_suggestion_index}`
                : ""}
              .value=${this._query}
              @input=${this._handle_input}
              @focus=${this._handle_focus}
              @keydown=${this._handle_keydown}>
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
            ${this._render_suggestions()}
          </div>
          <!-- 头像 -->
          <div class="nav-item dropdown me-2 ms-auto nastool-user-menu">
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
