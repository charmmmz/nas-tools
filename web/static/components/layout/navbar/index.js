import { LayoutNavbarButton } from "./button.js"; export { LayoutNavbarButton };
import { html, nothing } from "../../utility/lit-core.min.js";
import { CustomElement } from "../../utility/utility.js";

const repoUrl = "https://github.com/charmmmz/nas-tools";

function navIcon(paths) {
  return html`<svg class="icon" aria-hidden="true" viewBox="0 0 24 24" fill="none"
                   stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round">
    <path d=${paths}></path>
  </svg>`;
}

// name also identifies the permission stored for existing accounts.
const navbar_list = [
  {
    name: "我的媒体库",
    also: "媒体库",
    page: "index",
    icon: navIcon("M4 5h4v14H4zM9 5h4v14H9zM15 6l3-1 4 13-3 1z"),
  },
  {
    name: "探索",
    section: "explore",
    icon: navIcon("M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM15.5 8.5l-2 5-5 2 2-5z"),
    list: [
      {
        name: "为你推荐",
        page: "for_you",
        icon: html`
          <svg xmlns="http://www.w3.org/2000/svg" class="icon icon-tabler icon-tabler-sparkles" width="24" height="24" viewBox="0 0 24 24" stroke-width="2" stroke="currentColor" fill="none" stroke-linecap="round" stroke-linejoin="round">
            <path stroke="none" d="M0 0h24v24H0z" fill="none"></path>
            <path d="M12 3l1.912 5.813a2 2 0 0 0 1.275 1.275l5.813 1.912l-5.813 1.912a2 2 0 0 0 -1.275 1.275l-1.912 5.813l-1.912 -5.813a2 2 0 0 0 -1.275 -1.275l-5.813 -1.912l5.813 -1.912a2 2 0 0 0 1.275 -1.275z"></path>
            <path d="M5 3v4"></path>
            <path d="M3 5h4"></path>
          </svg>
        `,
      },
      {
        name: "Up Next",
        page: "ranking?tab=upnext",
        icon: html`
          <!-- https://tabler-icons.io/static/tabler-icons/icons-png/calendar-event.png -->
          <svg xmlns="http://www.w3.org/2000/svg" class="icon icon-tabler icon-tabler-calendar-event" width="24" height="24" viewBox="0 0 24 24" stroke-width="2" stroke="currentColor" fill="none" stroke-linecap="round" stroke-linejoin="round">
            <path stroke="none" d="M0 0h24v24H0z" fill="none"></path>
            <path d="M4 5m0 2a2 2 0 0 1 2 -2h12a2 2 0 0 1 2 2v12a2 2 0 0 1 -2 2h-12a2 2 0 0 1 -2 -2z"></path>
            <path d="M16 3l0 4"></path>
            <path d="M8 3l0 4"></path>
            <path d="M4 11l16 0"></path>
            <path d="M8 15h2v2h-2z"></path>
          </svg>
        `,
      },
      {
        name: "榜单推荐",
        page: "ranking?tab=ranking",
        icon: html`
          <!-- https://tabler-icons.io/static/tabler-icons/icons-png/align-box-bottom-center.png -->
          <svg xmlns="http://www.w3.org/2000/svg" class="icon icon-tabler icon-tabler-align-box-bottom-center" width="24" height="24" viewBox="0 0 24 24" stroke-width="2" stroke="currentColor" fill="none" stroke-linecap="round" stroke-linejoin="round">
            <path stroke="none" d="M0 0h24v24H0z" fill="none"></path>
            <path d="M4 4m0 2a2 2 0 0 1 2 -2h12a2 2 0 0 1 2 2v12a2 2 0 0 1 -2 2h-12a2 2 0 0 1 -2 -2z"></path>
            <path d="M9 15v2"></path>
            <path d="M12 11v6"></path>
            <path d="M15 13v4"></path>
          </svg>
        `,
      },
      {
        name: "豆瓣电影",
        page: "douban_movie",
        icon: html`
          <!-- https://tabler-icons.io/static/tabler-icons/icons-png/movie.png -->
          <svg xmlns="http://www.w3.org/2000/svg" class="icon icon-tabler icon-tabler-movie" width="24" height="24" viewBox="0 0 24 24" stroke-width="2" stroke="currentColor" fill="none" stroke-linecap="round" stroke-linejoin="round">
            <path stroke="none" d="M0 0h24v24H0z" fill="none"></path>
            <path d="M4 4m0 2a2 2 0 0 1 2 -2h12a2 2 0 0 1 2 2v12a2 2 0 0 1 -2 2h-12a2 2 0 0 1 -2 -2z"></path>
            <path d="M8 4l0 16"></path>
            <path d="M16 4l0 16"></path>
            <path d="M4 8l4 0"></path>
            <path d="M4 16l4 0"></path>
            <path d="M4 12l16 0"></path>
            <path d="M16 8l4 0"></path>
            <path d="M16 16l4 0"></path>
          </svg>
        `,
      },
      {
        name: "豆瓣电视剧",
        page: "douban_tv",
        icon: html`
          <!-- https://tabler-icons.io/static/tabler-icons/icons-png/device-tv.png -->
          <svg xmlns="http://www.w3.org/2000/svg" class="icon icon-tabler icon-tabler-device-tv" width="24" height="24" viewBox="0 0 24 24" stroke-width="2" stroke="currentColor" fill="none" stroke-linecap="round" stroke-linejoin="round">
            <path stroke="none" d="M0 0h24v24H0z" fill="none"></path>
            <path d="M3 7m0 2a2 2 0 0 1 2 -2h14a2 2 0 0 1 2 2v9a2 2 0 0 1 -2 2h-14a2 2 0 0 1 -2 -2z"></path>
            <path d="M16 3l-4 4l-4 -4"></path>
          </svg>
        `,
      },
      {
        name: "TMDB电影",
        page: "tmdb_movie",
        icon: html`
          <!-- https://tabler-icons.io/static/tabler-icons/icons-png/movie.png -->
          <svg xmlns="http://www.w3.org/2000/svg" class="icon icon-tabler icon-tabler-movie" width="24" height="24" viewBox="0 0 24 24" stroke-width="2" stroke="currentColor" fill="none" stroke-linecap="round" stroke-linejoin="round">
            <path stroke="none" d="M0 0h24v24H0z" fill="none"></path>
            <path d="M4 4m0 2a2 2 0 0 1 2 -2h12a2 2 0 0 1 2 2v12a2 2 0 0 1 -2 2h-12a2 2 0 0 1 -2 -2z"></path>
            <path d="M8 4l0 16"></path>
            <path d="M16 4l0 16"></path>
            <path d="M4 8l4 0"></path>
            <path d="M4 16l4 0"></path>
            <path d="M4 12l16 0"></path>
            <path d="M16 8l4 0"></path>
            <path d="M16 16l4 0"></path>
          </svg>
        `,
      },
      {
        name: "TMDB电视剧",
        page: "tmdb_tv",
        icon: html`
          <!-- https://tabler-icons.io/static/tabler-icons/icons-png/device-tv.png -->
          <svg xmlns="http://www.w3.org/2000/svg" class="icon icon-tabler icon-tabler-device-tv" width="24" height="24" viewBox="0 0 24 24" stroke-width="2" stroke="currentColor" fill="none" stroke-linecap="round" stroke-linejoin="round">
            <path stroke="none" d="M0 0h24v24H0z" fill="none"></path>
            <path d="M3 7m0 2a2 2 0 0 1 2 -2h14a2 2 0 0 1 2 2v9a2 2 0 0 1 -2 2h-14a2 2 0 0 1 -2 -2z"></path>
            <path d="M16 3l-4 4l-4 -4"></path>
          </svg>
        `,
      },
      {
        name: "Trakt电影推荐",
        page: "recommend?type=TRAKT&subtype=movie&title=Trakt电影推荐&filter=trakt",
        icon: html`
          <!-- https://tabler-icons.io/static/tabler-icons/icons-png/movie.png -->
          <svg xmlns="http://www.w3.org/2000/svg" class="icon icon-tabler icon-tabler-movie" width="24" height="24" viewBox="0 0 24 24" stroke-width="2" stroke="currentColor" fill="none" stroke-linecap="round" stroke-linejoin="round">
            <path stroke="none" d="M0 0h24v24H0z" fill="none"></path>
            <path d="M4 4m0 2a2 2 0 0 1 2 -2h12a2 2 0 0 1 2 2v12a2 2 0 0 1 -2 2h-12a2 2 0 0 1 -2 -2z"></path>
            <path d="M8 4l0 16"></path>
            <path d="M16 4l0 16"></path>
            <path d="M4 8l4 0"></path>
            <path d="M4 16l4 0"></path>
            <path d="M4 12l16 0"></path>
            <path d="M16 8l4 0"></path>
            <path d="M16 16l4 0"></path>
          </svg>
        `,
      },
      {
        name: "Trakt电视剧推荐",
        page: "recommend?type=TRAKT&subtype=show&title=Trakt电视剧推荐&filter=trakt",
        icon: html`
          <!-- https://tabler-icons.io/static/tabler-icons/icons-png/device-tv.png -->
          <svg xmlns="http://www.w3.org/2000/svg" class="icon icon-tabler icon-tabler-device-tv" width="24" height="24" viewBox="0 0 24 24" stroke-width="2" stroke="currentColor" fill="none" stroke-linecap="round" stroke-linejoin="round">
            <path stroke="none" d="M0 0h24v24H0z" fill="none"></path>
            <path d="M3 7m0 2a2 2 0 0 1 2 -2h14a2 2 0 0 1 2 2v9a2 2 0 0 1 -2 2h-14a2 2 0 0 1 -2 -2z"></path>
            <path d="M16 3l-4 4l-4 -4"></path>
          </svg>
        `,
      },
      {
        name: "BANGUMI",
        page: "bangumi",
        icon: html`
          <!-- https://tabler-icons.io/static/tabler-icons/icons-png/device-tv-old.png -->
          <svg xmlns="http://www.w3.org/2000/svg" class="icon icon-tabler icon-tabler-device-tv-old" width="24" height="24" viewBox="0 0 24 24" stroke-width="2" stroke="currentColor" fill="none" stroke-linecap="round" stroke-linejoin="round">
             <path stroke="none" d="M0 0h24v24H0z" fill="none"></path>
             <path d="M3 7m0 2a2 2 0 0 1 2 -2h14a2 2 0 0 1 2 2v9a2 2 0 0 1 -2 2h-14a2 2 0 0 1 -2 -2z"></path>
             <path d="M16 3l-4 4l-4 -4"></path>
             <path d="M15 7v13"></path>
             <path d="M18 15v.01"></path>
             <path d="M18 12v.01"></path>
          </svg>
        `,
      },
    ],
  },
  {
    name: "资源搜索",
    page: "search",
  },
  {
    name: "站点管理",
    also: "站点",
    section: "sites",
    icon: navIcon("M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM3 12h18M12 3c5 5 5 13 0 18-5-5-5-13 0-18"),
    list: [
      {
        name: "站点维护",
        page: "site",
        icon: html`
          <svg xmlns="http://www.w3.org/2000/svg" class="icon icon-tabler icon-tabler-server-2" width="24" height="24" viewBox="0 0 24 24" stroke-width="2" stroke="currentColor" fill="none" stroke-linecap="round" stroke-linejoin="round"><path stroke="none" d="M0 0h24v24H0z" fill="none"></path><rect x="3" y="4" width="18" height="8" rx="3"></rect><rect x="3" y="12" width="18" height="8" rx="3"></rect><line x1="7" y1="8" x2="7" y2="8.01"></line><line x1="7" y1="16" x2="7" y2="16.01"></line><path d="M11 8h6"></path><path d="M11 16h6"></path></svg>
        `,
      },
      {
        name: "数据统计",
        page: "statistics",
        icon: html`
          <!-- https://tabler-icons.io/static/tabler-icons/icons-png/chart-pie.png -->
          <svg xmlns="http://www.w3.org/2000/svg" class="icon icon-tabler icon-tabler-chart-pie" width="24" height="24" viewBox="0 0 24 24" stroke-width="2" stroke="currentColor" fill="none" stroke-linecap="round" stroke-linejoin="round">
             <path stroke="none" d="M0 0h24v24H0z" fill="none"></path>
             <path d="M10 3.2a9 9 0 1 0 10.8 10.8a1 1 0 0 0 -1 -1h-6.8a2 2 0 0 1 -2 -2v-7a.9 .9 0 0 0 -1 -.8"></path>
             <path d="M15 3.5a9 9 0 0 1 5.5 5.5h-4.5a1 1 0 0 1 -1 -1v-4.5"></path>
          </svg>
        `,
      },
      {
        name: "刷流任务",
        page: "brushtask",
        icon: html`
          <!-- https://tabler-icons.io/static/tabler-icons/icons-png/checklist.png -->
          <svg xmlns="http://www.w3.org/2000/svg" class="icon icon-tabler icon-tabler-checklist" width="24" height="24" viewBox="0 0 24 24" stroke-width="2" stroke="currentColor" fill="none" stroke-linecap="round" stroke-linejoin="round">
            <path stroke="none" d="M0 0h24v24H0z" fill="none"></path>
            <path d="M9.615 20h-2.615a2 2 0 0 1 -2 -2v-12a2 2 0 0 1 2 -2h8a2 2 0 0 1 2 2v8"></path>
            <path d="M14 19l2 2l4 -4"></path>
            <path d="M9 8h4"></path>
            <path d="M9 12h2"></path>
          </svg>
        `,
      },
      {
        name: "站点资源",
        page: "sitelist",
        icon: html`
          <!-- https://tabler-icons.io/static/tabler-icons/icons-png/cloud-computing.png -->
          <svg xmlns="http://www.w3.org/2000/svg" class="icon icon-tabler icon-tabler-cloud-computing" width="24" height="24" viewBox="0 0 24 24" stroke-width="2" stroke="currentColor" fill="none" stroke-linecap="round" stroke-linejoin="round">
            <path stroke="none" d="M0 0h24v24H0z" fill="none"></path>
            <path d="M6.657 16c-2.572 0 -4.657 -2.007 -4.657 -4.483c0 -2.475 2.085 -4.482 4.657 -4.482c.393 -1.762 1.794 -3.2 3.675 -3.773c1.88 -.572 3.956 -.193 5.444 1c1.488 1.19 2.162 3.007 1.77 4.769h.99c1.913 0 3.464 1.56 3.464 3.486c0 1.927 -1.551 3.487 -3.465 3.487h-11.878"></path>
            <path d="M12 16v5"></path>
            <path d="M16 16v4a1 1 0 0 0 1 1h4"></path>
            <path d="M8 16v4a1 1 0 0 1 -1 1h-4"></path>
          </svg>
        `,
      },
    ],
  },
  {
    name: "订阅管理",
    also: "订阅",
    section: "subscriptions",
    icon: navIcon("M6 5a1 1 0 0 1 1-1h10a1 1 0 0 1 1 1v15l-6-4-6 4z"),
    list: [
      {
        name: "电影订阅",
        page: "movie_rss",
        icon: html`
          <!-- https://tabler-icons.io/static/tabler-icons/icons-png/movie.png -->
          <svg xmlns="http://www.w3.org/2000/svg" class="icon icon-tabler icon-tabler-movie" width="24" height="24" viewBox="0 0 24 24" stroke-width="2" stroke="currentColor" fill="none" stroke-linecap="round" stroke-linejoin="round">
            <path stroke="none" d="M0 0h24v24H0z" fill="none"></path>
            <path d="M4 4m0 2a2 2 0 0 1 2 -2h12a2 2 0 0 1 2 2v12a2 2 0 0 1 -2 2h-12a2 2 0 0 1 -2 -2z"></path>
            <path d="M8 4l0 16"></path>
            <path d="M16 4l0 16"></path>
            <path d="M4 8l4 0"></path>
            <path d="M4 16l4 0"></path>
            <path d="M4 12l16 0"></path>
            <path d="M16 8l4 0"></path>
            <path d="M16 16l4 0"></path>
          </svg>
        `,
      },
      {
        name: "电视剧订阅",
        page: "tv_rss",
        icon: html`
          <!-- https://tabler-icons.io/static/tabler-icons/icons-png/device-tv.png -->
          <svg xmlns="http://www.w3.org/2000/svg" class="icon icon-tabler icon-tabler-device-tv" width="24" height="24" viewBox="0 0 24 24" stroke-width="2" stroke="currentColor" fill="none" stroke-linecap="round" stroke-linejoin="round">
            <path stroke="none" d="M0 0h24v24H0z" fill="none"></path>
            <path d="M3 7m0 2a2 2 0 0 1 2 -2h14a2 2 0 0 1 2 2v9a2 2 0 0 1 -2 2h-14a2 2 0 0 1 -2 -2z"></path>
            <path d="M16 3l-4 4l-4 -4"></path>
          </svg>
        `,
      },
      {
        name: "自定义订阅",
        page: "user_rss",
        icon: html`
          <!-- https://tabler-icons.io/static/tabler-icons/icons-png/file-rss.png -->
          <svg xmlns="http://www.w3.org/2000/svg" class="icon icon-tabler icon-tabler-file-rss" width="24" height="24" viewBox="0 0 24 24" stroke-width="2" stroke="currentColor" fill="none" stroke-linecap="round" stroke-linejoin="round">
            <path stroke="none" d="M0 0h24v24H0z" fill="none"></path>
            <path d="M14 3v4a1 1 0 0 0 1 1h4"></path>
            <path d="M17 21h-10a2 2 0 0 1 -2 -2v-14a2 2 0 0 1 2 -2h7l5 5v11a2 2 0 0 1 -2 2z"></path>
            <path d="M12 17a3 3 0 0 0 -3 -3"></path>
            <path d="M15 17a6 6 0 0 0 -6 -6"></path>
            <path d="M9 17h.01"></path>
          </svg>
        `,
      },
      {
        name: "订阅日历",
        page: "rss_calendar",
        icon: html`
          <!-- https://tabler-icons.io/static/tabler-icons/icons-png/calendar.png -->
          <svg xmlns="http://www.w3.org/2000/svg" class="icon icon-tabler icon-tabler-calendar" width="24" height="24" viewBox="0 0 24 24" stroke-width="2" stroke="currentColor" fill="none" stroke-linecap="round" stroke-linejoin="round">
            <path stroke="none" d="M0 0h24v24H0z" fill="none"></path>
            <path d="M4 5m0 2a2 2 0 0 1 2 -2h12a2 2 0 0 1 2 2v12a2 2 0 0 1 -2 2h-12a2 2 0 0 1 -2 -2z"></path>
            <path d="M16 3l0 4"></path>
            <path d="M8 3l0 4"></path>
            <path d="M4 11l16 0"></path>
            <path d="M11 15l1 0"></path>
            <path d="M12 15l0 3"></path>
          </svg>
        `,
      },
    ],
  },
  {
    name: "下载管理",
    also: "下载",
    section: "downloads",
    icon: navIcon("M12 3v12m-4-4 4 4 4-4M4 16v3a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-3"),
    list: [
      {
        name: "正在下载",
        page: "downloading",
        icon: html`
          <!-- https://tabler-icons.io/static/tabler-icons/icons-png/loader.png -->
          <svg xmlns="http://www.w3.org/2000/svg" class="icon icon-tabler icon-tabler-loader" width="24" height="24" viewBox="0 0 24 24" stroke-width="2" stroke="currentColor" fill="none" stroke-linecap="round" stroke-linejoin="round">
            <path stroke="none" d="M0 0h24v24H0z" fill="none"></path>
            <path d="M12 6l0 -3"></path>
            <path d="M16.25 7.75l2.15 -2.15"></path>
            <path d="M18 12l3 0"></path>
            <path d="M16.25 16.25l2.15 2.15"></path>
            <path d="M12 18l0 3"></path>
            <path d="M7.75 16.25l-2.15 2.15"></path>
            <path d="M6 12l-3 0"></path>
            <path d="M7.75 7.75l-2.15 -2.15"></path>
          </svg>
        `,
      },
      {
        name: "近期下载",
        page: "downloaded",
        icon: html`
          <svg xmlns="http://www.w3.org/2000/svg" class="icon icon-tabler icon-tabler-download" width="24" height="24" viewBox="0 0 24 24" stroke-width="2" stroke="currentColor" fill="none" stroke-linecap="round" stroke-linejoin="round"><path stroke="none" d="M0 0h24v24H0z" fill="none"></path><path d="M4 17v2a2 2 0 0 0 2 2h12a2 2 0 0 0 2 -2v-2"></path><polyline points="7 11 12 16 17 11"></polyline><line x1="12" y1="4" x2="12" y2="16"></line></svg>
        `,
      },
      {
        name: "字幕下载",
        page: "library_subtitles",
        icon: html`
          <!-- https://tabler-icons.io/static/tabler-icons/icons-png/subtitles.png -->
          <svg xmlns="http://www.w3.org/2000/svg" class="icon icon-tabler icon-tabler-subtitles" width="24" height="24" viewBox="0 0 24 24" stroke-width="2" stroke="currentColor" fill="none" stroke-linecap="round" stroke-linejoin="round">
            <path stroke="none" d="M0 0h24v24H0z" fill="none"></path>
            <path d="M7 13h4"></path>
            <path d="M15 13h2"></path>
            <path d="M7 9h2"></path>
            <path d="M13 9h4"></path>
            <path d="M21 15v2a2 2 0 0 1 -2 2h-14a2 2 0 0 1 -2 -2v-2"></path>
            <path d="M21 9v-2a2 2 0 0 0 -2 -2h-14a2 2 0 0 0 -2 2v2"></path>
          </svg>
        `,
      },
      {
        name: "自动删种",
        page: "torrent_remove",
        icon: html`
          <!-- https://tabler-icons.io/static/tabler-icons/icons-png/download-off.png -->
          <svg xmlns="http://www.w3.org/2000/svg" class="icon icon-tabler icon-tabler-download-off" width="24" height="24" viewBox="0 0 24 24" stroke-width="2" stroke="currentColor" fill="none" stroke-linecap="round" stroke-linejoin="round">
            <path stroke="none" d="M0 0h24v24H0z" fill="none"></path>
            <path d="M4 17v2a2 2 0 0 0 2 2h12a2 2 0 0 0 1.83 -1.19"></path>
            <path d="M7 11l5 5l2 -2m2 -2l1 -1"></path>
            <path d="M12 4v4m0 4v4"></path>
            <path d="M3 3l18 18"></path>
          </svg>
        `,
      },
    ],
  },
  {
    name: "媒体整理",
    also: "整理",
    section: "organize",
    icon: navIcon("M4 7a2 2 0 0 1 2-2h4l2 2h6a2 2 0 0 1 2 2v2M4 7v11a1 1 0 0 0 1 1h5m2-4h7l-2-2m3 6h-7l2 2"),
    list: [
      {
        name: "文件管理",
        page: "mediafile",
        icon: html`
          <!-- https://tabler-icons.io/static/tabler-icons/icons-png/file-pencil.png -->
          <svg xmlns="http://www.w3.org/2000/svg" class="icon icon-tabler icon-tabler-file-pencil" width="24" height="24" viewBox="0 0 24 24" stroke-width="2" stroke="currentColor" fill="none" stroke-linecap="round" stroke-linejoin="round">
            <path stroke="none" d="M0 0h24v24H0z" fill="none"></path>
            <path d="M14 3v4a1 1 0 0 0 1 1h4"></path>
            <path d="M17 21h-10a2 2 0 0 1 -2 -2v-14a2 2 0 0 1 2 -2h7l5 5v11a2 2 0 0 1 -2 2z"></path>
            <path d="M10 18l5 -5a1.414 1.414 0 0 0 -2 -2l-5 5v2h2z"></path>
          </svg>
        `,
      },
      {
        name: "手动识别",
        page: "unidentification",
        icon: html`
          <!-- https://tabler-icons.io/static/tabler-icons/icons-png/accessible.png -->
          <svg xmlns="http://www.w3.org/2000/svg" class="icon icon-tabler icon-tabler-accessible" width="24" height="24" viewBox="0 0 24 24" stroke-width="2" stroke="currentColor" fill="none" stroke-linecap="round" stroke-linejoin="round">
            <path stroke="none" d="M0 0h24v24H0z" fill="none"></path>
            <path d="M12 12m-9 0a9 9 0 1 0 18 0a9 9 0 1 0 -18 0"></path>
            <path d="M10 16.5l2 -3l2 3m-2 -3v-2l3 -1m-6 0l3 1"></path>
            <circle cx="12" cy="7.5" r=".5" fill="currentColor"></circle>
          </svg>
        `,
      },
      {
        name: "历史记录",
        page: "history",
        icon: html`
          <!-- https://tabler-icons.io/static/tabler-icons/icons-png/history.png -->
          <svg xmlns="http://www.w3.org/2000/svg" class="icon icon-tabler icon-tabler-history" width="24" height="24" viewBox="0 0 24 24" stroke-width="2" stroke="currentColor" fill="none" stroke-linecap="round" stroke-linejoin="round">
            <path stroke="none" d="M0 0h24v24H0z" fill="none"></path>
            <path d="M12 8l0 4l2 2"></path>
            <path d="M3.05 11a9 9 0 1 1 .5 4m-.5 5v-5h5"></path>
          </svg>
        `,
      },
      {
        name: "TMDB缓存",
        page: "tmdbcache",
        icon: html`
          <!-- https://tabler-icons.io/static/tabler-icons/icons-png/brand-headlessui.png -->
          <svg xmlns="http://www.w3.org/2000/svg" class="icon icon-tabler icon-tabler-brand-headlessui" width="24" height="24" viewBox="0 0 24 24" stroke-width="2" stroke="currentColor" fill="none" stroke-linecap="round" stroke-linejoin="round">
            <path stroke="none" d="M0 0h24v24H0z" fill="none"></path>
            <path d="M6.744 4.325l7.82 -1.267a4.456 4.456 0 0 1 5.111 3.686l1.267 7.82a4.456 4.456 0 0 1 -3.686 5.111l-7.82 1.267a4.456 4.456 0 0 1 -5.111 -3.686l-1.267 -7.82a4.456 4.456 0 0 1 3.686 -5.111z"></path>
            <path d="M7.252 7.704l7.897 -1.28a1 1 0 0 1 1.147 .828l.36 2.223l-9.562 3.51l-.67 -4.134a1 1 0 0 1 .828 -1.147z"></path>
          </svg>
        `,
      },
    ],
  },
  {
    name: "服务",
    page: "service",
    footer: true,
    icon: html`
      <svg xmlns="http://www.w3.org/2000/svg" class="icon icon-tabler icon-tabler-layout-2" width="24" height="24" viewBox="0 0 24 24" stroke-width="2" stroke="currentColor" fill="none" stroke-linecap="round" stroke-linejoin="round"><path stroke="none" d="M0 0h24v24H0z" fill="none"></path><rect x="4" y="4" width="6" height="5" rx="2"></rect><rect x="4" y="13" width="6" height="7" rx="2"></rect><rect x="14" y="4" width="6" height="7" rx="2"></rect><rect x="14" y="15" width="6" height="5" rx="2"></rect></svg>
    `,
  },
  {
    name: "系统设置",
    also: "设置",
    section: "settings",
    footer: true,
    icon: navIcon("M4 7h5m4 0h7M4 17h9m4 0h3M9 7a2 2 0 1 0 4 0 2 2 0 0 0-4 0zm4 10a2 2 0 1 0 4 0 2 2 0 0 0-4 0z"),
    list: [
      {
        name: "基础设置",
        page: "basic",
        icon: html`
          <svg xmlns="http://www.w3.org/2000/svg" class="icon icon-tabler icon-tabler-settings" width="24" height="24" viewBox="0 0 24 24" stroke-width="2" stroke="currentColor" fill="none" stroke-linecap="round" stroke-linejoin="round"><path stroke="none" d="M0 0h24v24H0z" fill="none"></path><path d="M10.325 4.317c.426 -1.756 2.924 -1.756 3.35 0a1.724 1.724 0 0 0 2.573 1.066c1.543 -.94 3.31 .826 2.37 2.37a1.724 1.724 0 0 0 1.065 2.572c1.756 .426 1.756 2.924 0 3.35a1.724 1.724 0 0 0 -1.066 2.573c.94 1.543 -.826 3.31 -2.37 2.37a1.724 1.724 0 0 0 -2.572 1.065c-.426 1.756 -2.924 1.756 -3.35 0a1.724 1.724 0 0 0 -2.573 -1.066c-1.543 .94 -3.31 -.826 -2.37 -2.37a1.724 1.724 0 0 0 -1.065 -2.572c-1.756 -.426 -1.756 -2.924 0 -3.35a1.724 1.724 0 0 0 1.066 -2.573c-.94 -1.543 .826 -3.31 2.37 -2.37c1 .608 2.296 .07 2.572 -1.065z"></path><circle cx="12" cy="12" r="3"></circle></svg>
        `,
      },
      {
        name: "用户管理",
        page: "users",
        icon: html`
          <!-- https://tabler-icons.io/static/tabler-icons/icons-png/users.png -->
          <svg xmlns="http://www.w3.org/2000/svg" class="icon icon-tabler icon-tabler-users" width="24" height="24" viewBox="0 0 24 24" stroke-width="2" stroke="currentColor" fill="none" stroke-linecap="round" stroke-linejoin="round">
            <path stroke="none" d="M0 0h24v24H0z" fill="none"></path>
            <path d="M9 7m-4 0a4 4 0 1 0 8 0a4 4 0 1 0 -8 0"></path>
            <path d="M3 21v-2a4 4 0 0 1 4 -4h4a4 4 0 0 1 4 4v2"></path>
            <path d="M16 3.13a4 4 0 0 1 0 7.75"></path>
            <path d="M21 21v-2a4 4 0 0 0 -3 -3.85"></path>
          </svg>
        `,
      },
      {
        name: "媒体库",
        page: "library",
        icon: html`
          <!-- https://tabler-icons.io/static/tabler-icons/icons-png/stereo-glasses.png -->
          <svg xmlns="http://www.w3.org/2000/svg" class="icon icon-tabler icon-tabler-stereo-glasses" width="24" height="24" viewBox="0 0 24 24" stroke-width="2" stroke="currentColor" fill="none" stroke-linecap="round" stroke-linejoin="round">
            <path stroke="none" d="M0 0h24v24H0z" fill="none"></path>
            <path d="M8 3h-2l-3 9"></path>
            <path d="M16 3h2l3 9"></path>
            <path d="M3 12v7a1 1 0 0 0 1 1h4.586a1 1 0 0 0 .707 -.293l2 -2a1 1 0 0 1 1.414 0l2 2a1 1 0 0 0 .707 .293h4.586a1 1 0 0 0 1 -1v-7h-18z"></path>
            <path d="M7 16h1"></path>
            <path d="M16 16h1"></path>
          </svg>
        `,
      },
      {
        name: "目录同步",
        page: "directorysync",
        icon: html`
          <!-- https://tabler-icons.io/static/tabler-icons/icons-png/refresh.png -->
          <svg xmlns="http://www.w3.org/2000/svg" class="icon icon-tabler icon-tabler-refresh" width="24" height="24" viewBox="0 0 24 24" stroke-width="2" stroke="currentColor" fill="none" stroke-linecap="round" stroke-linejoin="round">
            <path stroke="none" d="M0 0h24v24H0z" fill="none"></path>
            <path d="M20 11a8.1 8.1 0 0 0 -15.5 -2m-.5 -4v4h4"></path>
            <path d="M4 13a8.1 8.1 0 0 0 15.5 2m.5 4v-4h-4"></path>
          </svg>
        `,
      },
      {
        name: "消息通知",
        page: "notification",
        icon: html`
          <!-- https://tabler-icons.io/static/tabler-icons/icons-png/bell.png -->
          <svg xmlns="http://www.w3.org/2000/svg" class="icon icon-tabler icon-tabler-bell" width="24" height="24" viewBox="0 0 24 24" stroke-width="2" stroke="currentColor" fill="none" stroke-linecap="round" stroke-linejoin="round">
            <path stroke="none" d="M0 0h24v24H0z" fill="none"></path>
            <path d="M10 5a2 2 0 0 1 4 0a7 7 0 0 1 4 6v3a4 4 0 0 0 2 3h-16a4 4 0 0 0 2 -3v-3a7 7 0 0 1 4 -6"></path>
            <path d="M9 17v1a3 3 0 0 0 6 0v-1"></path>
          </svg>
        `,
      },
      {
        name: "过滤规则",
        page: "filterrule",
        icon: html`
          <!-- https://tabler-icons.io/static/tabler-icons/icons-png/filter.png -->
          <svg xmlns="http://www.w3.org/2000/svg" class="icon icon-tabler icon-tabler-filter" width="24" height="24" viewBox="0 0 24 24" stroke-width="2" stroke="currentColor" fill="none" stroke-linecap="round" stroke-linejoin="round">
            <path stroke="none" d="M0 0h24v24H0z" fill="none"></path>
            <path d="M5.5 5h13a1 1 0 0 1 .5 1.5l-5 5.5l0 7l-4 -3l0 -4l-5 -5.5a1 1 0 0 1 .5 -1.5"></path>
          </svg>
        `,
      },
      {
        name: "自定义识别词",
        page: "customwords",
        icon: html`
          <!-- https://tabler-icons.io/static/tabler-icons/icons-png/a-b.png -->
          <svg xmlns="http://www.w3.org/2000/svg" class="icon icon-tabler icon-tabler-a-b" width="24" height="24" viewBox="0 0 24 24" stroke-width="2" stroke="currentColor" fill="none" stroke-linecap="round" stroke-linejoin="round">
            <path stroke="none" d="M0 0h24v24H0z" fill="none"></path>
            <path d="M3 16v-5.5a2.5 2.5 0 0 1 5 0v5.5m0 -4h-5"></path>
            <path d="M12 6l0 12"></path>
            <path d="M16 16v-8h3a2 2 0 0 1 0 4h-3m3 0a2 2 0 0 1 0 4h-3"></path>
          </svg>
        `,
      },
      {
        name: "索引器",
        page: "indexer",
        icon: html`
          <!-- https://tabler-icons.io/static/tabler-icons/icons-png/list-search.png -->
          <svg xmlns="http://www.w3.org/2000/svg" class="icon icon-tabler icon-tabler-list-search" width="24" height="24" viewBox="0 0 24 24" stroke-width="2" stroke="currentColor" fill="none" stroke-linecap="round" stroke-linejoin="round">
            <path stroke="none" d="M0 0h24v24H0z" fill="none"></path>
            <path d="M15 15m-4 0a4 4 0 1 0 8 0a4 4 0 1 0 -8 0"></path>
            <path d="M18.5 18.5l2.5 2.5"></path>
            <path d="M4 6h16"></path>
            <path d="M4 12h4"></path>
            <path d="M4 18h4"></path>
          </svg>
        `,
      },
      {
        name: "下载器",
        page: "downloader",
        icon: html`
          <!-- https://tabler-icons.io/static/tabler-icons/icons-png/download.png -->
          <svg xmlns="http://www.w3.org/2000/svg" class="icon icon-tabler icon-tabler-download" width="24" height="24" viewBox="0 0 24 24" stroke-width="2" stroke="currentColor" fill="none" stroke-linecap="round" stroke-linejoin="round">
            <path stroke="none" d="M0 0h24v24H0z" fill="none"></path>
            <path d="M4 17v2a2 2 0 0 0 2 2h12a2 2 0 0 0 2 -2v-2"></path>
            <path d="M7 11l5 5l5 -5"></path>
            <path d="M12 4l0 12"></path>
          </svg>
        `,
      },
      {
        name: "媒体服务器",
        page: "mediaserver",
        icon: html`
          <!-- https://tabler-icons.io/static/tabler-icons/icons-png/server-cog.png -->
          <svg xmlns="http://www.w3.org/2000/svg" class="icon icon-tabler icon-tabler-server-cog" width="24" height="24" viewBox="0 0 24 24" stroke-width="2" stroke="currentColor" fill="none" stroke-linecap="round" stroke-linejoin="round">
            <path stroke="none" d="M0 0h24v24H0z" fill="none"></path>
            <path d="M3 4m0 3a3 3 0 0 1 3 -3h12a3 3 0 0 1 3 3v2a3 3 0 0 1 -3 3h-12a3 3 0 0 1 -3 -3z"></path>
            <path d="M12 20h-6a3 3 0 0 1 -3 -3v-2a3 3 0 0 1 3 -3h10.5"></path>
            <path d="M18 18m-2 0a2 2 0 1 0 4 0a2 2 0 1 0 -4 0"></path>
            <path d="M18 14.5v1.5"></path>
            <path d="M18 20v1.5"></path>
            <path d="M21.032 16.25l-1.299 .75"></path>
            <path d="M16.27 19l-1.3 .75"></path>
            <path d="M14.97 16.25l1.3 .75"></path>
            <path d="M19.733 19l1.3 .75"></path>
            <path d="M7 8v.01"></path>
            <path d="M7 16v.01"></path>
          </svg>
        `,
      },
      {
        name: "字幕",
        page: "subtitle",
        icon: html`
          <!-- https://tabler-icons.io/static/tabler-icons/icons-png/badge-cc.png -->
          <svg xmlns="http://www.w3.org/2000/svg" class="icon icon-tabler icon-tabler-badge-cc" width="24" height="24" viewBox="0 0 24 24" stroke-width="2" stroke="currentColor" fill="none" stroke-linecap="round" stroke-linejoin="round">
            <path stroke="none" d="M0 0h24v24H0z" fill="none"></path>
            <path d="M3 5m0 2a2 2 0 0 1 2 -2h14a2 2 0 0 1 2 2v10a2 2 0 0 1 -2 2h-14a2 2 0 0 1 -2 -2z"></path>
            <path d="M10 10.5a1.5 1.5 0 0 0 -3 0v3a1.5 1.5 0 0 0 3 0"></path>
            <path d="M17 10.5a1.5 1.5 0 0 0 -3 0v3a1.5 1.5 0 0 0 3 0"></path>
          </svg>
        `,
      },
      {
        name: "豆瓣",
        page: "douban",
        icon: html`
          <!-- https://tabler-icons.io/static/tabler-icons/icons-png/brand-douban.png -->
          <svg xmlns="http://www.w3.org/2000/svg" class="icon icon-tabler icon-tabler-brand-douban" width="24" height="24" viewBox="0 0 24 24" stroke-width="2" stroke="currentColor" fill="none" stroke-linecap="round" stroke-linejoin="round">
            <path stroke="none" d="M0 0h24v24H0z" fill="none"></path>
            <path d="M4 20h16"></path>
            <path d="M5 4h14"></path>
            <path d="M8 8h8a2 2 0 0 1 2 2v2a2 2 0 0 1 -2 2h-8a2 2 0 0 1 -2 -2v-2a2 2 0 0 1 2 -2z"></path>
            <path d="M16 14l-2 6"></path>
            <path d="M8 17l1 3"></path>
          </svg>
        `,
      },
      {
        name: "Trakt",
        page: "trakt",
        icon: html`
          <!-- https://tabler-icons.io/static/tabler-icons/icons-png/route.png -->
          <svg xmlns="http://www.w3.org/2000/svg" class="icon icon-tabler icon-tabler-route" width="24" height="24" viewBox="0 0 24 24" stroke-width="2" stroke="currentColor" fill="none" stroke-linecap="round" stroke-linejoin="round">
            <path stroke="none" d="M0 0h24v24H0z" fill="none"></path>
            <path d="M3 19a2 2 0 1 0 4 0a2 2 0 0 0 -4 0"></path>
            <path d="M17 5a2 2 0 1 0 4 0a2 2 0 0 0 -4 0"></path>
            <path d="M7 19h3a2 2 0 0 0 2 -2v-8a2 2 0 0 1 2 -2h3"></path>
          </svg>
        `,
      },
      {
        name: "MDBList",
        page: "mdblist",
        icon: html`
          <!-- https://tabler-icons.io/i/star -->
          <svg xmlns="http://www.w3.org/2000/svg" class="icon icon-tabler icon-tabler-star" width="24" height="24" viewBox="0 0 24 24" stroke-width="2" stroke="currentColor" fill="none" stroke-linecap="round" stroke-linejoin="round">
            <path stroke="none" d="M0 0h24v24H0z" fill="none"></path>
            <path d="M12 17.75l-6.172 3.245l1.179 -6.873l-5 -4.867l6.9 -1.002l3.086 -6.253l3.086 6.253l6.9 1.002l-5 4.867l1.179 6.873z"></path>
          </svg>
        `,
      },
    ],
  },
];

const section_order = ["我的媒体库", "探索", "订阅管理", "下载管理", "媒体整理", "站点管理"];
const brand_icon = navIcon("M12 3 3 8l9 5 9-5-9-5zM3 13l9 5 9-5M3 18l9 5 9-5");
const chevron_icon = navIcon("m9 6 6 6-6 6");
const close_icon = navIcon("M6 6l12 12M18 6 6 18");

export class LayoutNavbar extends CustomElement {
  static properties = {
    layout_gopage: { attribute: "layout-gopage" },
    layout_appversion: { attribute: "layout-appversion" },
    layout_userpris: { attribute: "layout-userpris", type: Array },
    _active_name: { state: true },
    _open_section: { state: true },
    _update_appversion: { state: true },
    _update_url: { state: true },
    _is_update: { state: true },
  };

  constructor() {
    super();
    this.layout_gopage = "";
    this.layout_appversion = "";
    this.layout_userpris = navbar_list.map((item) => item.name);
    this._active_name = "";
    this._open_section = "";
    this._update_appversion = "";
    this._update_url = repoUrl;
    this._is_update = false;
    this._close_on_outside_click = (event) => {
      if (!this._open_section) {
        return;
      }
      const menuId = `nastool-section-${this._open_section}`;
      const menu = this.querySelector(`#${menuId}`);
      const trigger = this.querySelector(`[aria-controls="${menuId}"]`);
      const path = event.composedPath();
      if (!path.includes(menu) && !path.includes(trigger)) {
        this._open_section = "";
      }
    };
  }

  connectedCallback() {
    super.connectedCallback();
    document.addEventListener("click", this._close_on_outside_click, true);
    window.addEventListener("resize", this._position_open_section);
  }

  disconnectedCallback() {
    document.removeEventListener("click", this._close_on_outside_click, true);
    window.removeEventListener("resize", this._position_open_section);
    super.disconnectedCallback();
  }

  firstUpdated() {
    if (this.layout_gopage) {
      navmenu(this.layout_gopage);
    } else if (window.history.state?.page) {
      window_history_refresh();
    } else {
      const item = navbar_list.find((entry) => entry.name === this.layout_userpris[0]);
      if (item) {
        navmenu(item.page ?? item.list[0].page);
      }
    }

    setTimeout(() => {
      document.querySelector("#logo_animation")?.remove();
      this.removeAttribute("hidden");
      document.querySelector("#page_content")?.removeAttribute("hidden");
      document.querySelector("layout-searchbar")?.removeAttribute("hidden");
    }, 200);

    if (this.layout_userpris.includes("系统设置")) {
      this._check_new_version();
    }
  }

  _check_new_version() {
    ajax_post("version", {}, (ret) => {
      if (ret.code === 0) {
        let url = null;
        switch (compareVersion(ret.version, this.layout_appversion)) {
          case 1:
            url = ret.url;
            break;
          case 2:
            url = ret.url || `${repoUrl}/commits/branch/main`;
            break;
        }
        if (url) {
          this._update_url = url;
          this._update_appversion = ret.version;
          this._is_update = true;
        }
      }
    });
  }

  updated(changed) {
    if (changed.has("_open_section")) {
      this._position_open_section();
    }
  }

  update_active(page) {
    this._active_name = page ?? window.history.state?.page ?? "";
    this._open_section = "";
  }

  _is_current_page(page) {
    const [path, params] = page.split("?");
    const [activePath, activeParams] = this._active_name.split("?");
    if (path !== activePath) {
      return false;
    }
    const current = new URLSearchParams(activeParams);
    return [...new URLSearchParams(params)].every(([key, value]) => current.get(key) === value);
  }

  _position_open_section = () => {
    if (!this._open_section || !window.matchMedia("(min-width: 992px)").matches) {
      return;
    }
    const menu = this.querySelector(`#nastool-section-${this._open_section}`);
    if (!menu || menu.hidden) {
      return;
    }
    const trigger = this.querySelector(`[aria-controls="${menu.id}"]`);
    const top = Math.min(
      trigger.getBoundingClientRect().top,
      window.innerHeight - menu.offsetHeight - 8
    );
    menu.style.setProperty("--nastool-flyout-top", `${Math.max(8, top)}px`);
  };

  _handle_sidebar_keydown(event) {
    if (event.key !== "Escape" || !this._open_section) {
      return;
    }
    this.querySelector(`[aria-controls="nastool-section-${this._open_section}"]`)?.focus();
    this._open_section = "";
    event.stopPropagation();
  }

  _handle_sidebar_focusout(event) {
    if (event.relatedTarget && !this.contains(event.relatedTarget)) {
      this._open_section = "";
    }
  }

  render() {
    const primary = section_order
      .map((name) => navbar_list.find((item) => item.name === name))
      .filter((item) => this.layout_userpris.includes(item.name));
    const footer = navbar_list.filter((item) => item.footer && this.layout_userpris.includes(item.name));

    return html`
      <aside class="nastool-sidebar offcanvas-lg offcanvas-start" id="litLayoutNavbar" tabindex="-1"
             aria-label="主导航" @keydown=${this._handle_sidebar_keydown}
             @focusout=${this._handle_sidebar_focusout}
             @hidden.bs.offcanvas=${() => { this._open_section = "" }}>
        <div class="nastool-sidebar-brand">
          <span class="nastool-sidebar-mark">${brand_icon}</span>
          <span class="nastool-nav-label">NAStool</span>
          <button type="button" class="nastool-chrome-button nastool-sidebar-close d-lg-none"
                  aria-label="关闭导航" data-bs-dismiss="offcanvas" data-bs-target="#litLayoutNavbar">
            ${close_icon}
          </button>
        </div>
        <nav class="nastool-sidebar-main" aria-label="媒体管理" @scroll=${this._position_open_section}>
          ${primary.map((item) => this._render_nav_item(item))}
        </nav>
        <div class="nastool-sidebar-footer">
          ${footer.length ? html`
            <nav aria-label="系统">
              ${footer.map((item) => this._render_nav_item(item))}
            </nav>
          ` : nothing}
          ${this._render_version()}
        </div>
      </aside>
    `;
  }

  _render_nav_item(item) {
    if (!item.list) {
      return this._render_page_item(item);
    }

    const label = item.also ?? item.name;
    const active = item.list.some((child) => this._is_current_page(child.page));
    const open = this._open_section === item.section;
    return html`
      <button type="button" class="nastool-nav-item" title=${label} aria-label=${label}
              aria-controls="nastool-section-${item.section}" aria-expanded=${String(open)}
              ?data-active=${active}
              @click=${() => { this._open_section = open ? "" : item.section }}>
        ${item.icon}<span class="nastool-nav-label">${label}</span>
        <span class="nastool-nav-chevron" aria-hidden="true">${chevron_icon}</span>
      </button>
      <div class="nastool-nav-submenu" id="nastool-section-${item.section}" ?hidden=${!open}>
        <div class="nastool-nav-submenu-heading">${label}</div>
        ${item.list.map((child) => this._render_page_item(child, true))}
      </div>
    `;
  }

  _render_page_item(item, child = false) {
    if (!this.hasAttribute("data-admin") &&
        (["users", "mediaserver", "basic", "trakt"].includes(item.page) ||
         item.page?.startsWith("recommend?type=TRAKT"))) return null;
    const label = item.also ?? item.name;
    const active = this._is_current_page(item.page);
    return html`
      <a class=${child ? "nastool-nav-subitem" : "nastool-nav-item"} title=${label} aria-label=${label}
         href="#" data-bs-dismiss="offcanvas" data-bs-target="#litLayoutNavbar" data-lit-page=${item.page}
         aria-current=${active ? "page" : nothing}
         @click=${(event) => {
           event.preventDefault();
           navmenu(item.page);
         }}>
        <span class="nastool-nav-icon" aria-hidden="true">${item.icon ?? nothing}</span>
        <span class=${child ? "" : "nastool-nav-label"}>${label}</span>
      </a>
    `;
  }

  _render_version() {
    if (!this.layout_appversion) {
      return nothing;
    }

    const version_label = `NAStool ${this.layout_appversion}`;
    return html`
      <div class="nastool-nav-version">
        <a href=${this._update_url} target="_blank" rel="noreferrer" aria-label=${version_label} title=${version_label}>
          ${navIcon("M9 19c-4.3 1.4-4.3-2.5-6-3m12 5v-3.5a3 3 0 0 0-.6-2.3c2.8-.3 5.6-1.4 5.6-6a4.6 4.6 0 0 0-1.2-3.2 4.4 4.4 0 0 0-.1-3.2s-1.1-.3-3.7 1.2a13 13 0 0 0-6.2 0C6.3 2.5 5.2 2.8 5.2 2.8A4.4 4.4 0 0 0 5.1 6 4.6 4.6 0 0 0 4 9.2c0 4.6 2.8 5.7 5.6 6a3 3 0 0 0-.6 2.3V21")}
          <span class="nastool-nav-label">${this.layout_appversion}</span>
        </a>
        ${this._is_update ? html`
          <button type="button" class="nastool-chrome-button nastool-update-button"
                  title=${`更新至 ${this._update_appversion}`} aria-label=${`更新至 ${this._update_appversion}`}
                  @click=${() => update(this._update_appversion)}>
            ${navIcon("M12 19V5m-5 5 5-5 5 5")}
          </button>
        ` : nothing}
      </div>
    `;
  }
}

window.customElements.define("layout-navbar", LayoutNavbar);
