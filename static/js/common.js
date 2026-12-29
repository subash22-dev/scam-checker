/* common.js - small helpers shared by every page.
   SAFETY RULE: page text is always added with textContent (never by building HTML from strings),
   so text from a user or a data file can never run as code. */
"use strict";

window.ScamApp = (function () {
  // el("p", { class: "muted", text: "Hello" }, [childNode, ...]) -> <p class="muted">Hello</p>
  function el(tag, options, children) {
    const node = document.createElement(tag);
    const opts = options || {};
    if (opts.class) node.className = opts.class;
    if (opts.text !== undefined) node.textContent = opts.text;
    if (opts.attrs) {
      Object.keys(opts.attrs).forEach(function (name) { node.setAttribute(name, opts.attrs[name]); });
    }
    (children || []).forEach(function (child) { if (child) node.appendChild(child); });
    return node;
  }

  // Says something to screen readers through the hidden status area on each page.
  function announce(message) {
    const box = document.getElementById("live-status");
    if (!box) return;
    box.textContent = "";
    window.setTimeout(function () { box.textContent = message; }, 50);
  }

  // Loads JSON from our own server. Throws an Error with a friendly message on failure.
  async function getJSON(url) {
    let response;
    try {
      response = await fetch(url, { headers: { Accept: "application/json" } });
    } catch (err) {
      throw new Error("Could not reach the app. Check that the server is still running, then reload this page.");
    }
    let data = null;
    try { data = await response.json(); } catch (err) { /* not JSON */ }
    if (!response.ok) {
      throw new Error((data && data.error && data.error.message) || "Something went wrong (code " + response.status + ").");
    }
    return data;
  }

  // One accessible menu button is shared by every page.
  function initMenu() {
    const button = document.querySelector(".menu-toggle");
    const menu = document.getElementById("site-nav");
    const backdrop = document.querySelector(".menu-backdrop");
    if (!button || !menu || !backdrop) return;
    button.hidden = false;
    menu.hidden = true;
    backdrop.hidden = true;
    let closeTimer = 0;

    function closeMenu(returnFocus) {
      button.setAttribute("aria-expanded", "false");
      button.setAttribute("aria-label", "Open menu");
      menu.classList.remove("is-open");
      backdrop.classList.remove("is-visible");
      document.body.classList.remove("menu-open");
      window.clearTimeout(closeTimer);
      closeTimer = window.setTimeout(function () {
        menu.hidden = true;
        backdrop.hidden = true;
      }, 270);
      if (returnFocus) button.focus();
    }

    button.addEventListener("click", function () {
      const isOpen = button.getAttribute("aria-expanded") === "true";
      if (isOpen) {
        closeMenu(false);
        return;
      }
      window.clearTimeout(closeTimer);
      button.setAttribute("aria-expanded", "true");
      button.setAttribute("aria-label", "Close menu");
      menu.hidden = false;
      backdrop.hidden = false;
      document.body.classList.add("menu-open");
      window.requestAnimationFrame(function () {
        menu.classList.add("is-open");
        backdrop.classList.add("is-visible");
      });
      menu.querySelector("a")?.focus();
    });

    menu.addEventListener("click", function (event) {
      if (event.target.closest("a")) closeMenu(false);
    });

    backdrop.addEventListener("click", function () { closeMenu(false); });

    document.addEventListener("keydown", function (event) {
      if (menu.hidden) return;
      if (event.key === "Escape") {
        closeMenu(true);
      } else if (event.key === "Tab") {
        const links = Array.from(menu.querySelectorAll("a[href]"));
        if (!links.length) return;
        const first = links[0];
        const last = links[links.length - 1];
        if (event.shiftKey && document.activeElement === first) {
          event.preventDefault();
          last.focus();
        } else if (!event.shiftKey && document.activeElement === last) {
          event.preventDefault();
          first.focus();
        }
      }
    });
  }

  initMenu();

  // Builds a node containing `message` with each phrase in `phrases` wrapped in <mark>.
  function highlight(message, phrases) {
    const lower = message.toLowerCase();
    const spans = [];
    phrases.forEach(function (phrase) {
      const start = lower.indexOf(phrase.toLowerCase());
      if (start >= 0) spans.push([start, start + phrase.length]);
    });
    spans.sort(function (a, b) { return a[0] - b[0]; });
    const wrapper = document.createDocumentFragment();
    let cursor = 0;
    spans.forEach(function (span) {
      if (span[0] < cursor) return; // skip overlaps
      if (span[0] > cursor) wrapper.appendChild(document.createTextNode(message.slice(cursor, span[0])));
      wrapper.appendChild(el("mark", { text: message.slice(span[0], span[1]) }));
      cursor = span[1];
    });
    if (cursor < message.length) wrapper.appendChild(document.createTextNode(message.slice(cursor)));
    return wrapper;
  }

  return { el: el, announce: announce, getJSON: getJSON, highlight: highlight };
})();
