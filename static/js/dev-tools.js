/* dev-tools.js - runs the BUILT-IN synthetic examples through the checker.
   This page never accepts, shows or counts anyone's real messages. */
"use strict";

(function () {
  const A = window.ScamApp;
  const runBtn = document.getElementById("run-btn");
  const output = document.getElementById("output");

  function signalTable(signals) {
    if (!signals.length) return A.el("p", { text: "No signals found." });
    const head = A.el("tr", {}, ["Signal", "Group", "Points", "Found in text"].map(function (t) { return A.el("th", { text: t, attrs: { scope: "col" } }); }));
    const rows = signals.map(function (s) {
      return A.el("tr", {}, [s.label, s.group, String(s.points), (s.matched || []).join(" | ")].map(function (t) { return A.el("td", { text: t }); }));
    });
    return A.el("div", { class: "table-wrap" }, [A.el("table", {}, [A.el("thead", {}, [head]), A.el("tbody", {}, rows)])]);
  }

  async function run() {
    runBtn.disabled = true;
    output.replaceChildren(A.el("p", { text: "Running examples..." }));
    try {
      const data = await A.getJSON("/api/dev/run-examples");
      const matched = data.runs.filter(function (r) { return r.matches_expected; }).length;
      const parts = [A.el("p", { class: "note " + (matched === data.runs.length ? "ok" : "warn"), text: matched + " of " + data.runs.length + " examples gave the expected category." })];
      data.runs.forEach(function (r) {
        const verdict = r.matches_expected ? "matches expectation" : "DOES NOT match expectation (expected " + r.expected_category + ")";
        parts.push(A.el("details", {}, [
          A.el("summary", { text: r.title + ": " + r.result.category_label + ", score " + r.result.risk_score + " (" + verdict + ")" }),
          A.el("pre", { class: "message", text: r.message }),
          A.el("p", { text: r.result.summary }),
          signalTable(r.result.signals),
        ]));
      });
      output.replaceChildren.apply(output, parts);
      A.announce("Finished. " + matched + " of " + data.runs.length + " examples matched.");
    } catch (err) {
      output.replaceChildren(A.el("div", { class: "note danger" }, [A.el("p", { text: err.message })]));
    } finally {
      runBtn.disabled = false;
    }
  }

  runBtn.addEventListener("click", run);
})();
