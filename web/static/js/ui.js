(function () {
  "use strict";

  let generatedDialogId = 0;
  const fallbackDialogLabels = {
    "modal-scraper": "刮削设置",
    "modal-user-script": "自定义 CSS 和 JavaScript",
    "modal-wait": "正在处理"
  };

  function resolveElement(target) {
    if (!target) {
      return null;
    }
    if (typeof target === "string") {
      return document.querySelector(target);
    }
    if (target.jquery) {
      return target[0] ?? null;
    }
    return target;
  }

  function getComponent(name, target, options) {
    const element = resolveElement(target);
    const Component = window.tabler?.[name];

    if (!element || !Component) {
      return null;
    }
    return Component.getOrCreateInstance(element, options);
  }

  function callComponent(name, method, target, options) {
    const component = getComponent(name, target, options);
    if (component && typeof component[method] === "function") {
      component[method]();
    }
    return component;
  }

  function enhanceDialog(modal) {
    modal.setAttribute("role", modal.getAttribute("role") || "dialog");
    if (modal.hasAttribute("aria-labelledby")) {
      return;
    }

    const title = modal.querySelector(".modal-title, h1, h2, h3, h4");
    if (title) {
      if (!title.id) {
        generatedDialogId += 1;
        title.id = `nastool-dialog-title-${generatedDialogId}`;
      }
      if (modal.dataset.nastoolGeneratedLabel === "true") {
        modal.removeAttribute("aria-label");
        delete modal.dataset.nastoolGeneratedLabel;
      }
      modal.setAttribute("aria-labelledby", title.id);
      return;
    }

    if (!modal.hasAttribute("aria-label")) {
      modal.setAttribute(
        "aria-label",
        fallbackDialogLabels[modal.id] || "对话框"
      );
      modal.dataset.nastoolGeneratedLabel = "true";
    }
  }

  function enhanceDialogs(root) {
    if (root.matches?.(".modal")) {
      enhanceDialog(root);
    }
    root.querySelectorAll(".modal").forEach(enhanceDialog);
  }

  function observeDynamicDialogs() {
    if (!document.body || typeof MutationObserver === "undefined") {
      return;
    }

    new MutationObserver((mutations) => {
      mutations.forEach((mutation) => {
        mutation.addedNodes.forEach((node) => {
          if (!(node instanceof Element)) {
            return;
          }
          enhanceDialogs(node);
          const parentDialog = node.closest(".modal");
          if (parentDialog) {
            enhanceDialog(parentDialog);
          }
        });
      });
    }).observe(document.body, {
      childList: true,
      subtree: true
    });
  }

  function enhancePage(root) {
    if (!root) {
      return;
    }

    enhanceDialogs(root);
    root.querySelectorAll(".page-header").forEach((header) => {
      header.classList.add("nastool-page-header");
    });
    root.querySelectorAll(".page-title").forEach((title) => {
      title.classList.add("nastool-page-title");
    });
    root.querySelectorAll(".page-body").forEach((body) => {
      body.classList.add("nastool-page-body");
    });

    root.dispatchEvent(new CustomEvent("nastool:page-ready", {
      bubbles: true
    }));
  }

  window.NastoolUI = Object.freeze({
    enhancePage,
    getComponent,
    hideModal(target) {
      return callComponent("Modal", "hide", target);
    },
    showModal(target, options) {
      return callComponent("Modal", "show", target, options);
    },
    toggleDropdown(target, options) {
      return callComponent("Dropdown", "toggle", target, options);
    }
  });

  document.documentElement.classList.add("nastool-ui-ready");
  observeDynamicDialogs();
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", () => enhancePage(document));
  } else {
    enhancePage(document);
  }
})();
