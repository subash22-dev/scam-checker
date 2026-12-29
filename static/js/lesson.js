/* lesson.js - shows one lesson. The lesson is chosen by ?id=... in the address. */
"use strict";

(function () {
  const A = window.ScamApp;
  const root = document.getElementById("lesson-root");

  function showProblem(message) {
    root.replaceChildren(
      A.el("div", { class: "note danger" }, [A.el("p", { text: message })]),
      A.el("p", {}, [A.el("a", { class: "btn", text: "Back to all lessons", attrs: { href: "/learn.html" } })])
    );
  }

  function pagerLink(lesson, label) {
    return A.el("a", { class: "btn btn-secondary", text: label + ": " + lesson.title, attrs: { href: "/lesson.html?id=" + encodeURIComponent(lesson.id) } });
  }

  async function start() {
    const id = new URLSearchParams(window.location.search).get("id");
    let data;
    try {
      data = await A.getJSON("/api/lessons");
    } catch (err) {
      showProblem(err.message);
      return;
    }
    const index = data.lessons.findIndex(function (l) { return l.id === id; });
    if (index < 0) {
      showProblem("We could not find that lesson. Pick one from the Learning Center.");
      return;
    }
    const lesson = data.lessons[index];
    document.title = lesson.title + " - Scam Message Checker";

    const parts = [
      A.el("p", { class: "crumbs" }, [A.el("a", { text: "All lessons", attrs: { href: "/learn.html" } })]),
      A.el("h1", { text: lesson.title, attrs: { tabindex: "-1", id: "lesson-title" } }),
      A.el("p", { class: "lead", text: lesson.summary }),
    ];
    lesson.sections.forEach(function (section) {
      parts.push(A.el("h2", { text: section.heading }));
      section.paragraphs.forEach(function (p) { parts.push(A.el("p", { text: p })); });
    });

    const quote = A.el("blockquote", { class: "sms" });
    quote.appendChild(A.highlight(lesson.example.message, lesson.example.flags.map(function (f) { return f.phrase; })));
    parts.push(
      A.el("h2", { text: "Example (made up for learning)" }),
      A.el("div", { class: "example-box" }, [
        quote,
        A.el("h3", { text: "Why this message is suspicious" }),
        A.el("ul", {}, lesson.example.flags.map(function (f) {
          return A.el("li", {}, [A.el("mark", { text: f.phrase }), document.createTextNode(": " + f.why)]);
        })),
      ]),
      A.el("h2", { text: "Safety tips" }),
      A.el("ul", {}, lesson.tips.map(function (t) { return A.el("li", { text: t }); })),
      A.el("div", { class: "btn-row" }, [
        A.el("a", { class: "btn", text: "Check a message", attrs: { href: "/check.html" } }),
        A.el("a", { class: "btn btn-secondary", text: "Try the quiz", attrs: { href: "/quiz.html" } }),
        A.el("a", { class: "btn btn-secondary", text: "Safety Guide", attrs: { href: "/safety.html" } }),
      ])
    );
    const pager = [];
    if (index > 0) pager.push(pagerLink(data.lessons[index - 1], "Previous"));
    if (index < data.lessons.length - 1) pager.push(pagerLink(data.lessons[index + 1], "Next"));
    if (pager.length) parts.push(A.el("nav", { class: "pager", attrs: { "aria-label": "More lessons" } }, pager));
    root.replaceChildren.apply(root, parts);
  }
  start();
})();
