/* check.js - the "Check a Message" page. */
"use strict";

(function () {
  const A = window.ScamApp;
  const box = document.getElementById("message");
  const counter = document.getElementById("count-text");
  const counterWrap = document.getElementById("counter");
  const checkBtn = document.getElementById("check-btn");
  const clearBtn = document.getElementById("clear-btn");
  const errorBox = document.getElementById("error-box");
  const loadingBox = document.getElementById("loading-box");
  const resultBox = document.getElementById("result");
  const exampleList = document.getElementById("example-list");
  const exampleNote = document.getElementById("example-note");
  const exampleToggle = document.getElementById("example-toggle");
  const examplePanel = document.getElementById("example-panel");
  const MAX = parseInt(box.getAttribute("data-max"), 10) || 2000;
  const SEVERITY_TEXT = { high: "Strong warning sign", medium: "Warning sign", low: "Minor note", info: "Note" };
  const BAND_TEXT = { low: "few warning signs", medium: "some warning signs", high: "many warning signs" };
  let busy = false;

  function updateCount() {
    const n = box.value.length;
    counter.textContent = n + " of " + MAX + " characters";
    counterWrap.classList.toggle("over", n > MAX);
  }

  function showError(message) {
    errorBox.replaceChildren(A.el("p", { text: message }));
    errorBox.classList.remove("hidden");
    box.setAttribute("aria-invalid", "true");
  }

  function clearError() {
    errorBox.classList.add("hidden");
    errorBox.replaceChildren();
    box.removeAttribute("aria-invalid");
  }

  function renderResult(data) {
    const heading = A.el("h2", { text: "Result", attrs: { tabindex: "-1", id: "result-title" } });
    const badge = A.el("span", { class: "badge " + data.category, text: data.category_label });
    const meter = A.el("div", {
      class: "meter",
      attrs: { role: "img", "aria-label": "Risk score " + data.risk_score + " out of 100" },
    }, [A.el("div", { class: "meter-fill " + data.score_band })]);
    meter.firstChild.style.setProperty("--score", data.risk_score + "%");

    const signalItems = data.signals.map(function (s) {
      const children = [
        A.el("h4", { text: s.label }),
        A.el("p", { class: "severity", text: SEVERITY_TEXT[s.severity] || "Note" }),
        A.el("p", { text: s.explanation }),
      ];
      if (s.matched && s.matched.length) children.push(A.el("p", { class: "matched", text: "Found in your text: " + s.matched.join(" | ") }));
      return A.el("li", { class: "signal " + s.severity }, children);
    });
    const stepItems = data.next_steps.map(function (text) {
      const phrase = "Safety Guide";
      const phraseIndex = text.includes("If you already clicked") ? text.indexOf(phrase) : -1;
      if (phraseIndex < 0) return A.el("li", { text: text });
      const guideLink = A.el("a", { text: phrase, attrs: { href: "/safety.html" } });
      return A.el("li", {}, [
        document.createTextNode(text.slice(0, phraseIndex)),
        guideLink,
        document.createTextNode(text.slice(phraseIndex + phrase.length)),
      ]);
    });

    const safetyLink = A.el("a", { text: "Safety Guide", attrs: { href: "/safety.html" } });
    const learnLink = A.el("a", { text: "Learning Center", attrs: { href: "/learn.html" } });
    const resultExplanation = A.el("details", { class: "result-explanation" }, [
      A.el("summary", { text: "Why this result?" }),
      A.el("div", { class: "result-explanation-copy" }, [
        A.el("p", { class: "muted", text: data.score_explanation }),
        A.el("p", { text: data.summary }),
      ]),
    ]);
    const signalDetails = A.el("details", { class: "result-explanation signal-explanation" }, [
      A.el("summary", { text: "See warning signs" }),
      A.el("div", { class: "result-explanation-copy" }, [
        A.el("h3", { text: "Signals we found" }),
        signalItems.length
          ? A.el("ul", { class: "signals" }, signalItems)
          : A.el("p", { text: "None of the warning-sign patterns we look for matched this text." }),
      ]),
    ]);
    const nextSteps = A.el("details", { class: "next-steps-disclosure" }, [
      A.el("summary", { text: "What you can do next ?" }),
      A.el("ol", { class: "next-steps-list" }, stepItems),
    ]);

    resultBox.replaceChildren(
      heading,
      A.el("p", {}, [badge]),
      meter,
      A.el("p", { class: "score-line", text: "Risk score: " + data.risk_score + " out of 100 (" + BAND_TEXT[data.score_band] + ")" }),
      A.el("div", { class: "result-disclosures" }, [resultExplanation, signalDetails]),
      nextSteps,
      A.el("div", { class: "note" }, [A.el("p", { text: data.disclaimer })]),
      A.el("p", {}, [document.createTextNode("Learn more in the "), learnLink, document.createTextNode(", or open the "), safetyLink, document.createTextNode(" if you already acted on the message.")])
    );
    resultBox.classList.remove("hidden");
    heading.focus();
    heading.scrollIntoView({ behavior: "smooth", block: "start" });
    A.announce("Result ready: " + data.category_label + ", risk score " + data.risk_score + " out of 100.");
  }

  async function runCheck() {
    if (busy) return;
    clearError();
    const text = box.value;
    if (!text.trim()) {
      showError("Paste a message first, then press Check.");
      A.announce("Paste a message first, then press Check.");
      box.focus();
      return;
    }
    if (text.length > MAX) {
      showError("That message is " + text.length + " characters. The limit is " + MAX + ". Paste only the part you are unsure about.");
      box.focus();
      return;
    }
    busy = true;
    checkBtn.disabled = true;
    checkBtn.textContent = "Checking...";
    resultBox.classList.add("hidden");
    loadingBox.classList.remove("hidden");
    const controller = new AbortController();
    const timer = window.setTimeout(function () { controller.abort(); }, 15000);
    try {
      const response = await fetch("/api/check", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: text }),
        signal: controller.signal,
      });
      let data = null;
      try { data = await response.json(); } catch (err) { /* not JSON */ }
      if (!response.ok) {
        throw new Error((data && data.error && data.error.message) || "The checker returned an error (code " + response.status + ").");
      }
      renderResult(data);
    } catch (err) {
      const message = err.name === "AbortError"
        ? "The check took too long. Make sure the server is still running, then try again."
        : err instanceof TypeError
          ? "Could not reach the checker. Make sure the server is still running, then try again."
          : err.message;
      showError(message);
      A.announce("Error: " + message);
    } finally {
      window.clearTimeout(timer);
      busy = false;
      checkBtn.disabled = false;
      checkBtn.textContent = "Check message";
      loadingBox.classList.add("hidden");
    }
  }

  function clearAll() {
    box.value = "";
    updateCount();
    clearError();
    resultBox.classList.add("hidden");
    resultBox.replaceChildren();
    A.announce("Cleared.");
    box.focus();
  }

  async function loadExamples() {
    try {
      const data = await A.getJSON("/api/examples");
      data.examples.forEach(function (example) {
        const button = A.el("button", { class: "chip", text: example.title, attrs: { type: "button" } });
        button.addEventListener("click", function () {
          box.value = example.message;
          updateCount();
          clearError();
          resultBox.classList.add("hidden");
          examplePanel.hidden = true;
          exampleToggle.setAttribute("aria-expanded", "false");
          exampleToggle.textContent = "Try a safe example";
          A.announce("Example loaded: " + example.title + ". Press Check message.");
          box.focus();
        });
        exampleList.appendChild(A.el("li", {}, [button]));
      });
    } catch (err) {
      exampleNote.textContent = "Examples could not be loaded. You can still paste your own message.";
    }
  }

  box.addEventListener("input", updateCount);
  checkBtn.addEventListener("click", runCheck);
  clearBtn.addEventListener("click", clearAll);
  exampleToggle.addEventListener("click", function () {
    const isOpening = examplePanel.hidden;
    examplePanel.hidden = !isOpening;
    exampleToggle.setAttribute("aria-expanded", String(isOpening));
    exampleToggle.textContent = isOpening ? "Hide examples" : "Try a safe example";
  });
  updateCount();
  loadExamples();
})();
