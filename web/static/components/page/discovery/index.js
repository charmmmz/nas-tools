import { html, nothing } from "../../utility/lit-core.min.js";
import { CustomElement, Golbal } from "../../utility/utility.js";

export class PageDiscovery extends CustomElement {
  static properties = {
    discovery_type: { attribute: "discovery-type" },
    discovery_tab: { attribute: "discovery-tab" },
    _slide_card_list: { state: true },
    _media_type_list: { state: true },
    _active_tab: { state: true },
    _up_next_items: { state: true },
    _up_next_loading: { state: true },
    _up_next_loading_more: { state: true },
    _up_next_error: { state: true },
    _up_next_region: { state: true },
    _up_next_window_days: { state: true },
    _up_next_has_more: { state: true },
  };

  constructor() {
    super();
    this.discovery_tab = "";
    this._slide_card_list = {};
    this._active_tab = "upnext";
    this._up_next_items = [];
    this._up_next_loading = false;
    this._up_next_loading_more = false;
    this._up_next_error = "";
    this._up_next_region = "US";
    this._up_next_regions = ["US", "CN", "HK", "TW", "JP", "GB"];
    this._up_next_day_steps = [45, 60, 90];
    this._up_next_window_days = this._up_next_day_steps[0];
    this._up_next_has_more = true;
    this._up_next_observer = null;
    this._ranking_loaded = false;
    this._media_type_list = {
      "RANKING": [
        {
          type: "MOV",
          title:"正在热映",
          subtype :"dbom",
        },
        {
          type: "MOV",
          title:"即将上映",
          subtype :"dbnm",
        },
        {
          type: "TRENDING",
          title:"TMDB流行趋势",
          subtype :"tmdb",
        },
        {
          type: "MOV",
          title:"豆瓣最新电影",
          subtype :"dbnm",
        },
        {
          type: "MOV",
          title:"豆瓣热门电影",
          subtype :"dbhm",
        },
        {
          type: "MOV",
          title:"豆瓣电影TOP250",
          subtype :"dbtop",
        },
        {
          type: "TV",
          title:"豆瓣热门电视剧",
          subtype :"dbht",
        },
        {
          type: "TV",
          title:"华语口碑剧集榜",
          subtype :"dbct",
        },
        {
          type: "TV",
          title:"全球口碑剧集榜",
          subtype :"dbgt",
        }
      ],
      "BANGUMI": [
        {
          type: "TV",
          title:"星期一",
          subtype :"bangumi",
          week :"1",
        },
        {
          type: "TV",
          title:"星期二",
          subtype :"bangumi",
          week :"2",
        },
        {
          type: "TV",
          title:"星期三",
          subtype :"bangumi",
          week :"3",
        },
        {
          type: "TV",
          title:"星期四",
          subtype :"bangumi",
          week :"4",
        },
        {
          type: "TV",
          title:"星期五",
          subtype :"bangumi",
          week :"5",
        },
        {
          type: "TV",
          title:"星期六",
          subtype :"bangumi",
          week :"6",
        },
        {
          type: "TV",
          title:"星期日",
          subtype :"bangumi",
          week :"7",
        },
      ]
    }
  }

  firstUpdated() {
    if (this.discovery_type === "RANKING") {
      this._active_tab = this.discovery_tab === "ranking" ? "ranking" : "upnext";
      if (this._active_tab === "ranking") {
        this._load_ranking_slides();
      } else {
        this._load_up_next();
      }
    } else {
      this._active_tab = "ranking";
      this._load_ranking_slides();
    }
  }

  disconnectedCallback() {
    this._disconnect_up_next_observer();
    super.disconnectedCallback();
  }

  updated() {
    if (this.discovery_type === "RANKING" && this._active_tab === "upnext") {
      this._sync_up_next_observer();
    } else {
      this._disconnect_up_next_observer();
    }
  }

  _load_ranking_slides() {
    if (this._ranking_loaded) {
      return;
    }
    this._ranking_loaded = true;
    for (const item of this._media_type_list[this.discovery_type] || []) {
      Golbal.get_cache_or_ajax(
          "get_recommend",
          this.discovery_type + item.title,
          { "type": item.type, "subtype": item.subtype, "page": 1, "week": item.week},
          (ret) => {
            this._slide_card_list = {...this._slide_card_list, [item.title]: ret.Items};
          }
       );
    }
  }

  _load_up_next({loadMore = false} = {}) {
    if (loadMore) {
      this._up_next_loading_more = true;
    } else {
      this._up_next_loading = true;
      this._up_next_error = "";
    }
    const requestRegion = this._up_next_region;
    const requestDays = this._up_next_window_days;
    ajax_post("get_up_next", {
      region: requestRegion,
      days: this._up_next_window_days
    }, (ret) => {
      if (this._up_next_region !== requestRegion || this._up_next_window_days !== requestDays) {
        return;
      }
      this._up_next_loading = false;
      this._up_next_loading_more = false;
      if (!ret || ret.code !== 0) {
        if (!loadMore) {
          this._up_next_error = ret?.msg || "Up Next 加载失败";
          this._up_next_items = [];
        }
        return;
      }
      this._up_next_items = ret.Items || ret.events || [];
      this._up_next_has_more = this._next_up_next_days() !== null;
    });
  }

  _change_up_next_region(event) {
    this._up_next_region = event.target.value;
    this._up_next_window_days = this._up_next_day_steps[0];
    this._up_next_has_more = true;
    this._up_next_items = [];
    this._load_up_next();
  }

  _next_up_next_days() {
    return this._up_next_day_steps.find((days) => days > Number(this._up_next_window_days)) || null;
  }

  _load_more_up_next() {
    if (this._up_next_loading || this._up_next_loading_more) {
      return;
    }
    const nextDays = this._next_up_next_days();
    if (!nextDays) {
      this._up_next_has_more = false;
      return;
    }
    this._up_next_window_days = nextDays;
    this._load_up_next({loadMore: true});
  }

  _disconnect_up_next_observer() {
    if (this._up_next_observer) {
      this._up_next_observer.disconnect();
      this._up_next_observer = null;
    }
  }

  _sync_up_next_observer() {
    this._disconnect_up_next_observer();
    if (!this._up_next_has_more || this._up_next_loading || this._up_next_loading_more) {
      return;
    }
    if (!("IntersectionObserver" in window)) {
      return;
    }
    const sentinel = this.querySelector("[data-up-next-sentinel]");
    if (!sentinel) {
      return;
    }
    this._up_next_observer = new IntersectionObserver((entries) => {
      if (entries.some((entry) => entry.isIntersecting)) {
        this._load_more_up_next();
      }
    }, {root: null, rootMargin: "360px 0px", threshold: 0});
    this._up_next_observer.observe(sentinel);
  }

  _open_detail(item) {
    if (item?.tmdbid) {
      navmenu(`media_detail?type=MOV&id=${item.tmdbid}`);
    }
  }

  _search_item(event, item) {
    event.stopPropagation();
    media_search(item.tmdbid, item.title, "MOV");
  }

  _love_item(event, item) {
    event.stopPropagation();
    Golbal.lit_love_click(item.title, item.year, "MOV", item.tmdbid, item.fav,
      () => this._update_item_fav(item.event_id, "0"),
      () => this._update_item_fav(item.event_id, "1"));
  }

  _update_item_fav(event_id, fav) {
    this._up_next_items = this._up_next_items.map((item) => (
      item.event_id === event_id ? {...item, fav} : item
    ));
  }

  _group_up_next_items() {
    const groups = [];
    const groupMap = new Map();
    for (const item of this._up_next_items || []) {
      const key = item.event_date || "";
      if (!key) {
        continue;
      }
      if (!groupMap.has(key)) {
        const group = {date: key, items: []};
        groupMap.set(key, group);
        groups.push(group);
      }
      groupMap.get(key).items.push(item);
    }
    return groups;
  }

  _format_event_date(value) {
    const date = new Date(`${value}T00:00:00`);
    if (Number.isNaN(date.getTime())) {
      return value;
    }
    return new Intl.DateTimeFormat("zh-CN", {
      month: "numeric",
      day: "numeric",
      weekday: "short"
    }).format(date);
  }

  normalize_rating_source(source) {
    const text = `${source || ""}`.trim().toLowerCase().replace(/\s+/g, "_");
    const aliases = {
      tomatoes: "rotten_tomatoes",
      rt: "rotten_tomatoes",
      rottentomatoes: "rotten_tomatoes",
      popcorn: "rotten_popcorn",
      audience: "rotten_popcorn",
      metacriticuser: "metacritic_user",
      mdb: "mdblist",
      mal: "myanimelist",
      roger_ebert: "rogerebert",
    };
    return aliases[text] || text;
  }

  rating_logo_url(source) {
    const logos = {
      tmdb: "rating-tmdb",
      trakt: "rating-trakt",
      douban: "rating-douban",
      bangumi: "rating-bangumi",
      mdblist: "rating-mdblist",
      rotten_tomatoes: "rating-rotten_tomatoes",
      rotten_popcorn: "rating-rotten_popcorn",
      metacritic: "rating-metacritic",
      metacritic_user: "rating-metacritic_user",
      imdb: "rating-imdb",
      letterboxd: "rating-letterboxd",
      rogerebert: "rating-rogerebert",
      myanimelist: "rating-myanimelist",
      vote: "rating-vote",
    };
    const logo = logos[this.normalize_rating_source(source)];
    return logo ? `../static/img/ratings/${logo}.svg` : "";
  }

  _up_next_rating(item) {
    const rating = (item?.ratings || []).find((entry) => `${entry?.display || ""}`.trim())
      || item?.ratings?.[0]
      || {};
    const display = `${rating.display || item?.vote || ""}`.trim();
    if (!display || display === "0") {
      return null;
    }
    return {
      source: rating.source || item?.source || "tmdb",
      label: rating.label || rating.source || item?.source || "TMDB",
      display,
    };
  }

  _render_up_next_rating_badge(item) {
    const rating = this._up_next_rating(item);
    if (!rating) {
      return nothing;
    }
    const label = `${rating.label || rating.source || ""}`.trim();
    const logoUrl = this.rating_logo_url(rating.source);
    return html`
      <span class="recommendation-card-rating" title=${label}>
        ${logoUrl
          ? html`<img class="rating-platform-logo" src=${logoUrl} alt="">`
          : label ? html`<span>${label}</span>` : nothing}
        <strong>${rating.display}</strong>
      </span>`;
  }

  _render_up_next_status(item) {
    if (item.fav == "2") {
      return html`<span class="up-next-status up-next-status-collected">已入库</span>`;
    }
    if (item.fav == "1") {
      return html`<span class="up-next-status up-next-status-subscribed">已订阅</span>`;
    }
    return nothing;
  }

  _render_up_next_filters() {
    return html`
      <div class="up-next-toolbar">
        <div class="up-next-filters">
          <select class="form-select form-select-sm up-next-select"
                  .value=${this._up_next_region}
                  @change=${this._change_up_next_region}>
            ${this._up_next_regions.map((region) => html`
              <option value=${region}>${region}</option>
            `)}
          </select>
        </div>
      </div>`;
  }

  _render_up_next() {
    if (this._up_next_loading) {
      return html`
        <div class="up-next-timeline">
          ${Array(6).fill(0).map(() => html`
            <div class="up-next-card up-next-card-placeholder placeholder-glow">
              <div class="up-next-poster placeholder"></div>
              <div class="up-next-card-body">
                <div class="placeholder col-3"></div>
                <div class="placeholder col-6"></div>
                <div class="placeholder col-9"></div>
              </div>
            </div>
          `)}
        </div>`;
    }
    if (this._up_next_error) {
      return html`<div class="empty"><p class="empty-title">${this._up_next_error}</p></div>`;
    }
    const groups = this._group_up_next_items();
    if (!groups.length) {
      return html`<div class="empty"><p class="empty-title">暂无 Up Next 条目</p></div>`;
    }
    return html`
      <div class="up-next-timeline">
        ${groups.map((group) => html`
          <section class="up-next-day-group">
            <div class="up-next-date">
              <strong>${this._format_event_date(group.date)}</strong>
              <span>${group.date}</span>
            </div>
            <div class="up-next-day-items">
              ${group.items.map((item) => this._render_up_next_item(item))}
            </div>
          </section>
        `)}
        ${this._up_next_has_more ? html`
          <div class="up-next-load-more ${this._up_next_loading_more ? "placeholder-glow" : ""}"
               data-up-next-sentinel>
            ${this._up_next_loading_more ? html`<span class="placeholder"></span>` : nothing}
          </div>
        ` : nothing}
      </div>`;
  }

  _render_up_next_item(item) {
    const meta = [item.year].filter((value) => value).join(" · ");
    return html`
      <article class="up-next-card cursor-pointer" @click=${() => this._open_detail(item)}>
        ${this._render_up_next_status(item)}
        <div class="up-next-poster">
          <img src=${item.image || Golbal.noImage}
               alt=""
               @error=${(event) => { event.target.src = Golbal.noImage; }}>
          ${this._render_up_next_rating_badge(item)}
        </div>
        <div class="up-next-card-body">
          <div class="up-next-badges">
            <span class="up-next-event-badge ${item.event_class || ""}">${item.event_type_name}</span>
            ${(item.source_labels || []).slice(0, 2).map((label) => html`
              <span class="up-next-source-badge">${label}</span>
            `)}
          </div>
          <h3>${item.title}</h3>
          ${meta ? html`<div class="up-next-meta">${meta}</div>` : nothing}
          ${item.overview
            ? html`<p class="up-next-overview">${item.overview}</p>`
            : html`<p class="up-next-overview text-muted">暂无简介</p>`}
          <div class="up-next-actions">
            <button class="up-next-action"
                    type="button"
                    title="搜索资源"
                    @click=${(event) => this._search_item(event, item)}>
              <svg xmlns="http://www.w3.org/2000/svg" class="icon" width="18" height="18"
                   viewBox="0 0 24 24" stroke-width="2" stroke="currentColor" fill="none"
                   stroke-linecap="round" stroke-linejoin="round">
                <path stroke="none" d="M0 0h24v24H0z" fill="none"></path>
                <circle cx="10" cy="10" r="7"></circle>
                <line x1="21" y1="21" x2="15" y2="15"></line>
              </svg>
              <span>搜索</span>
            </button>
            <button class="up-next-action"
                    type="button"
                    title="加入/取消订阅"
                    @click=${(event) => this._love_item(event, item)}>
              <svg xmlns="http://www.w3.org/2000/svg" class="icon ${item.fav == "1" ? "icon-filled text-red" : ""}" width="18" height="18"
                   viewBox="0 0 24 24" stroke-width="2" stroke="currentColor" fill="none"
                   stroke-linecap="round" stroke-linejoin="round">
                <path stroke="none" d="M0 0h24v24H0z" fill="none"></path>
                <path d="M19.5 12.572l-7.5 7.428l-7.5 -7.428m0 0a5 5 0 1 1 7.5 -6.566a5 5 0 1 1 7.5 6.572"></path>
              </svg>
              <span>订阅</span>
            </button>
          </div>
        </div>
      </article>`;
  }

  _render_ranking_slides() {
    return html`
      ${this._media_type_list[this.discovery_type]?.map((item) => ( html`
        <custom-slide
          slide-title=${item.title}
          slide-click="javascript:navmenu('recommend?type=${item.type}&subtype=${item.subtype}&week=${item.week ?? ""}&title=${item.title}')"
          lazy="recommendation-card"
          .slide_card=${this._slide_card_list[item.title]
            ? this._slide_card_list[item.title].map((card, index) => ( html`
              <recommendation-card
                @fav_change=${(e) => {
                  Golbal.update_fav_data("get_recommend", item.subtype, (extra) => (
                    extra.Items[index].fav = e.detail.fav, extra
                  ));
                }}
                card-compact=1
                lazy=1
                card-tmdbid=${card.id}
                card-mediatype=${card.type}
                card-showsub=1
                card-image=${card.image}
                card-fav=${card.fav}
                card-vote=${card.vote}
                card-year=${card.year}
                card-title=${card.title}
                card-overview=${card.overview}
                card-restype=${card.media_type}
                class="px-2"
              ></recommendation-card>`))
            : Array(20).fill(html`<recommendation-card-placeholder></recommendation-card-placeholder>`)
          }
        ></custom-slide>`
      ))}
    `;
  }

  render() {
    return html`
      <div class="container-xl">
        ${this.discovery_type === "RANKING" && this._active_tab === "upnext" ? this._render_up_next_filters() : nothing}
        ${this.discovery_type === "RANKING" && this._active_tab === "upnext"
          ? this._render_up_next()
          : this._render_ranking_slides()}
      </div>
    `;
  }
}


window.customElements.define("page-discovery", PageDiscovery);
