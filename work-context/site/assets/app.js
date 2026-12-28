(function () {
  "use strict";

  const root = document.documentElement;
  const body = document.body;
  const page = body.dataset.page || "index";
  const themeKey = "deliveryai-context-theme";

  function applyTheme(theme) {
    root.classList.toggle("dark", theme === "dark");
    root.dataset.theme = theme;
    try {
      localStorage.setItem(themeKey, theme);
    } catch (_) {
      /* local file / privacy mode */
    }
  }

  function initTheme() {
    let saved = null;
    try {
      saved = localStorage.getItem(themeKey);
    } catch (_) {
      saved = null;
    }
    if (saved === "dark" || saved === "light") {
      applyTheme(saved);
      return;
    }
    const prefersDark = window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches;
    applyTheme(prefersDark ? "dark" : "light");
  }

  initTheme();

  const reviewItems = Array.from(document.querySelectorAll("[data-review-item]"));
  const resumeReview = document.querySelector("[data-review-resume]");
  if (reviewItems.length || resumeReview) {
    // 同一 Pages 站点共用一份进度；路径前缀用来区分同域名下的其他站点。
    const reviewKey = "interview-review-v1:" + location.pathname.replace(/[^/]*$/, "");
    let review = { ratings: {}, last: null };
    try {
      const saved = JSON.parse(localStorage.getItem(reviewKey));
      if (saved && saved.ratings) review = saved;
    } catch (_) {
      // 存储不可用时仍可在当前页练习。
    }
    if (resumeReview && review.last && /^review-(java|agent|resume)\.html#[a-z][a-z0-9-]*$/.test(review.last.href)) {
      resumeReview.href = review.last.href;
      resumeReview.textContent = "继续复习：" + review.last.title;
      resumeReview.hidden = false;
    }
    if (reviewItems.length) {
      const filter = document.querySelector("[data-review-filter]");
      const count = document.querySelector("[data-review-count]");
      const empty = document.querySelector("[data-review-empty]");
      const itemKey = function (item) { return page + ".html#" + item.id; };
      let weakOnly = false;

      function updateReview() {
        let weak = 0;
        let done = 0;
        reviewItems.forEach(function (item) {
          const rating = review.ratings[itemKey(item)];
          if (rating === "again" || rating === "hard") weak += 1;
          if (rating === "known") done += 1;
          item.hidden = weakOnly && rating !== "again" && rating !== "hard";
          item.querySelectorAll("[data-review-rate]").forEach(function (button) {
            button.setAttribute("aria-pressed", String(button.dataset.reviewRate === rating));
          });
        });
        filter.setAttribute("aria-pressed", String(weakOnly));
        count.textContent = "熟练 " + done + " / " + reviewItems.length + " · 待重练 " + weak;
        empty.hidden = !weakOnly || weak > 0;
      }

      document.querySelector(".review-toolbar").hidden = false;
      filter.addEventListener("click", function () {
        weakOnly = !weakOnly;
        updateReview();
      });
      reviewItems.forEach(function (item) {
        item.querySelector(".review-ratings").hidden = false;
        item.querySelector(".review-ratings").addEventListener("click", function (event) {
          const button = event.target.closest("[data-review-rate]");
          if (!button) return;
          const href = itemKey(item);
          review.ratings[href] = button.dataset.reviewRate;
          review.last = { href: href, title: item.querySelector("h2").textContent };
          try {
            localStorage.setItem(reviewKey, JSON.stringify(review));
          } catch (_) {
            // 页面中的标记照常生效。
          }
          updateReview();
          if (item.hidden) filter.focus();
        });
      });
      window.addEventListener("hashchange", function () {
        const target = reviewItems.find(function (item) { return "#" + item.id === location.hash; });
        if (!target || !target.hidden) return;
        weakOnly = false;
        updateReview();
        target.scrollIntoView();
      });
      updateReview();
    }
  }

  const themeButton = document.getElementById("themeButton");
  if (themeButton) {
    themeButton.addEventListener("click", function () {
      applyTheme(root.classList.contains("dark") ? "light" : "dark");
    });
  }

  const printButton = document.getElementById("printButton");
  if (printButton) {
    printButton.addEventListener("click", function () {
      window.print();
    });
  }

  const menuButton = document.getElementById("menuButton");
  const sidebar = document.getElementById("sidebar");
  if (menuButton && sidebar) {
    const setMenu = function (open) {
      sidebar.classList.toggle("open", open);
      document.body.classList.toggle("menu-open", open);
      menuButton.setAttribute("aria-expanded", open ? "true" : "false");
    };
    menuButton.setAttribute("aria-controls", "sidebar");
    menuButton.setAttribute("aria-expanded", "false");
    menuButton.addEventListener("click", function (event) {
      event.stopPropagation();
      setMenu(!sidebar.classList.contains("open"));
    });
    document.addEventListener("click", function (event) {
      if (window.innerWidth > 980) return;
      if (!sidebar.classList.contains("open")) return;
      if (sidebar.contains(event.target) || menuButton.contains(event.target)) return;
      setMenu(false);
    });
    sidebar.addEventListener("click", function (event) {
      if (event.target.tagName === "A") setMenu(false);
    });
    document.addEventListener("keydown", function (event) {
      if (event.key === "Escape" && sidebar.classList.contains("open")) setMenu(false);
    });
    window.addEventListener("resize", function () {
      if (window.innerWidth > 980 && sidebar.classList.contains("open")) setMenu(false);
    });
  }

  const progress = document.getElementById("readingProgress");
  const backToTop = document.getElementById("backToTop");
  function updateProgress() {
    const doc = document.documentElement;
    const max = doc.scrollHeight - window.innerHeight;
    const ratio = max > 0 ? Math.min(1, Math.max(0, window.scrollY / max)) : 0;
    if (progress) progress.style.width = (ratio * 100).toFixed(2) + "%";
    if (backToTop) backToTop.classList.toggle("visible", window.scrollY > 640);
  }
  window.addEventListener("scroll", updateProgress, { passive: true });
  window.addEventListener("resize", updateProgress);
  updateProgress();

  if (backToTop) {
    backToTop.addEventListener("click", function () {
      window.scrollTo({ top: 0, behavior: "smooth" });
    });
  }

  const tocLinks = Array.from(document.querySelectorAll(".toc a"));
  if (tocLinks.length) {
    const targets = tocLinks
      .map(function (link) {
        const id = decodeURIComponent(link.getAttribute("href").slice(1));
        return { link: link, el: document.getElementById(id) };
      })
      .filter(function (item) {
        return item.el;
      });
    if ("IntersectionObserver" in window && targets.length) {
      const observer = new IntersectionObserver(
        function (entries) {
          entries.forEach(function (entry) {
            if (!entry.isIntersecting) return;
            const found = targets.find(function (item) {
              return item.el === entry.target;
            });
            if (!found) return;
            tocLinks.forEach(function (link) {
              link.classList.remove("active");
            });
            found.link.classList.add("active");
          });
        },
        { rootMargin: "-12% 0px -72% 0px", threshold: 0 }
      );
      targets.forEach(function (item) {
        observer.observe(item.el);
      });
    }
  }

  // Copy button for code blocks.
  document.querySelectorAll(".code-wrap").forEach(function (wrap) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "copy-button";
    button.textContent = "复制";
    button.addEventListener("click", function () {
      const code = wrap.querySelector("code");
      if (!code) return;
      const text = code.textContent || "";
      const done = function () {
        button.textContent = "已复制";
        window.setTimeout(function () {
          button.textContent = "复制";
        }, 1400);
      };
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).then(done).catch(function () {
          fallbackCopy(text, done);
        });
      } else {
        fallbackCopy(text, done);
      }
    });
    wrap.appendChild(button);
  });

  function fallbackCopy(text, done) {
    const textarea = document.createElement("textarea");
    textarea.value = text;
    textarea.style.position = "fixed";
    textarea.style.opacity = "0";
    document.body.appendChild(textarea);
    textarea.select();
    try {
      document.execCommand("copy");
      done();
    } catch (_) {
      /* ignore */
    }
    document.body.removeChild(textarea);
  }

  // Client-side search over generated headings.
  const searchInput = document.getElementById("searchInput");
  const searchResults = document.getElementById("searchResults");
  const index = Array.isArray(window.SEARCH_INDEX) ? window.SEARCH_INDEX : [];

  function closeSearch() {
    if (searchResults) searchResults.hidden = true;
  }

  function renderSearch(query) {
    if (!searchResults) return;
    const q = query.trim().toLowerCase();
    if (!q) {
      closeSearch();
      return;
    }
    const matches = index
      .filter(function (item) {
        const hay = (item.title + " " + item.heading + " " + item.page).toLowerCase();
        return hay.indexOf(q) !== -1;
      })
      .slice(0, 14);
    searchResults.replaceChildren();
    if (!matches.length) {
      const empty = document.createElement("div");
      empty.className = "search-empty";
      empty.textContent = "没有找到匹配内容";
      searchResults.appendChild(empty);
    } else {
      matches.forEach(function (item) {
        const a = document.createElement("a");
        a.className = "search-item";
        a.href = item.href;
        const strong = document.createElement("strong");
        strong.textContent = item.heading;
        const span = document.createElement("span");
        span.textContent = item.title;
        a.appendChild(strong);
        a.appendChild(span);
        a.addEventListener("click", closeSearch);
        searchResults.appendChild(a);
      });
    }
    searchResults.hidden = false;
  }

  if (searchInput) {
    searchInput.addEventListener("input", function () {
      renderSearch(searchInput.value);
    });
    searchInput.addEventListener("focus", function () {
      if (searchInput.value.trim()) renderSearch(searchInput.value);
    });
    searchInput.addEventListener("keydown", function (event) {
      if (event.key === "Escape") {
        searchInput.value = "";
        closeSearch();
        searchInput.blur();
      }
    });
  }

  document.addEventListener("click", function (event) {
    if (!searchResults || searchResults.hidden) return;
    if (searchResults.contains(event.target) || (searchInput && searchInput.contains(event.target))) return;
    closeSearch();
  });

  // Page-specific scroll hint: keep the active nav item visible.
  const activeNav = document.querySelector(".nav-link.active");
  if (activeNav && activeNav.scrollIntoView) {
    try {
      activeNav.scrollIntoView({ block: "nearest", inline: "center" });
    } catch (_) {
      /* ignore */
    }
  }

  // Wide tables and diagrams scroll horizontally on narrow screens; show a hint when they do.
  function updateScrollHints() {
    document.querySelectorAll(".table-wrap, .diagram-body, .code-wrap").forEach(function (el) {
      const inner = el.classList.contains("code-wrap") ? el.querySelector("pre") : el;
      const scrollable = inner ? inner.scrollWidth > inner.clientWidth + 4 : false;
      let hint = el.nextElementSibling;
      if (!hint || !hint.classList || !hint.classList.contains("scroll-hint")) {
        hint = document.createElement("div");
        hint.className = "scroll-hint";
        hint.textContent = "左右滑动查看 →";
        el.insertAdjacentElement("afterend", hint);
      }
      hint.classList.toggle("visible", scrollable);
    });
  }
  updateScrollHints();
  window.addEventListener("resize", updateScrollHints);
})();
