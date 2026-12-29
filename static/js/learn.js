/* learn.js - the Learning Center list with search and topic filters. */
"use strict";

(function () {
  const A = window.ScamApp;
  const grid = document.getElementById("lesson-grid");
  const chips = document.getElementById("topic-chips");
  const search = document.getElementById("search");
  const empty = document.getElementById("empty");
  const count = document.getElementById("result-count");
  let lessons = [];
  let topics = [];
  let activeTopic = "all";

  function topicLabel(id) {
    const found = topics.find(function (t) { return t.id === id; });
    return found ? found.label : id;
  }

  function render() {
    const query = search.value.trim().toLowerCase();
    const shown = lessons.filter(function (lesson) {
      const inTopic = activeTopic === "all" || lesson.tags.indexOf(activeTopic) >= 0;
      const haystack = (lesson.title + " " + lesson.summary + " " + lesson.tags.map(topicLabel).join(" ")).toLowerCase();
      return inTopic && (!query || haystack.indexOf(query) >= 0);
    });
    grid.replaceChildren.apply(grid, shown.map(function (lesson) {
      return A.el("article", { class: "lesson-card" }, [
        A.el("h2", {}, [A.el("a", { text: lesson.title, attrs: { href: "/lesson.html?id=" + encodeURIComponent(lesson.id) } })]),
        A.el("p", { text: lesson.summary }),
        A.el("div", {}, lesson.tags.map(function (t) { return A.el("span", { class: "tag", text: topicLabel(t) }); })),
      ]);
    }));
    empty.classList.toggle("hidden", shown.length > 0);
    const message = shown.length === 1 ? "Showing 1 lesson." : "Showing " + shown.length + " lessons.";
    count.textContent = message;
    A.announce(message);
  }

  function setTopic(id) {
    activeTopic = id;
    Array.prototype.forEach.call(chips.querySelectorAll("button"), function (b) {
      b.setAttribute("aria-pressed", String(b.getAttribute("data-topic") === id));
    });
    render();
  }

  async function start() {
    try {
      const data = await A.getJSON("/api/lessons");
      lessons = data.lessons;
      topics = data.topics;
      [{ id: "all", label: "All topics" }].concat(topics).forEach(function (t) {
        const b = A.el("button", { class: "chip", text: t.label, attrs: { type: "button", "aria-pressed": String(t.id === "all"), "data-topic": t.id } });
        b.addEventListener("click", function () { setTopic(t.id); });
        chips.appendChild(b);
      });
      search.addEventListener("input", render);
      render();
    } catch (err) {
      count.textContent = "";
      grid.replaceChildren(A.el("div", { class: "note danger" }, [A.el("p", { text: err.message })]));
    }
  }
  start();
})();
