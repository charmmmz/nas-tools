// Invalidate open tabs and history snapshots after login, logout or a profile change.
(() => {
  const version = document.currentScript.dataset.version;
  if (!version) return;
  const channel = typeof BroadcastChannel === "function" ? new BroadcastChannel("nastool-account") : null;
  const refresh = () => {
    document.documentElement.style.visibility = "hidden";
    location.reload();
  };
  let checking = false;
  let checkAgain = false;
  async function check() {
    if (document.hidden) return;
    if (checking) {
      // A logout or account change can arrive after this request was sent.
      checkAgain = true;
      return;
    }
    checking = true;
    try {
      const response = await fetch("/api/web/account-version", {cache: "no-store"});
      if (response.status === 401 && document.querySelector('#app[data-session] main, #app[data-session] .r9-state')) {
        window.dispatchEvent(new Event('row9:expired'));
      } else if (response.status === 401 || (response.ok && (await response.json()).version !== version)) refresh();
    } catch {
      // Retry when the browser reconnects.
    } finally {
      checking = false;
      if (checkAgain) {
        checkAgain = false;
        check();
      }
    }
  }
  if (channel) {
    channel.onmessage = check;
    channel.postMessage("check");
  }
  window.addEventListener("pageshow", event => { if (event.persisted) refresh(); });
  window.addEventListener("online", check);
  window.addEventListener("focus", check);
  document.addEventListener("visibilitychange", check);
  window.setInterval(check, 60000);
})();
