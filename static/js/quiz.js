/* quiz.js - the quiz. All messages are made up for learning. */
"use strict";

(function () {
  const A = window.ScamApp;
  const root = document.getElementById("quiz-root");
  let all = [];
  let questions = [];
  let index = 0;
  let score = 0;

  function shuffled(list) {
    const copy = list.slice();
    for (let i = copy.length - 1; i > 0; i--) {
      const j = Math.floor(Math.random() * (i + 1));
      const tmp = copy[i]; copy[i] = copy[j]; copy[j] = tmp;
    }
    return copy;
  }

  function begin() {
    questions = shuffled(all);
    index = 0;
    score = 0;
    showQuestion();
  }

  function showQuestion() {
    const q = questions[index];
    const heading = A.el("h2", { text: "Question " + (index + 1) + " of " + questions.length, attrs: { tabindex: "-1" } });
    const error = A.el("p", { class: "hidden note warn", attrs: { role: "alert" } });
    const feedback = A.el("div", { attrs: { "aria-live": "polite" } });
    const checkBtn = A.el("button", { class: "btn", text: "Check answer", attrs: { type: "button" } });

    const options = [["scam", "Likely a scam"], ["genuine", "Probably genuine"]].map(function (pair) {
      const input = A.el("input", { attrs: { type: "radio", name: "answer", value: pair[0] } });
      return A.el("label", { class: "option" }, [input, A.el("span", { text: pair[1] })]);
    });
    const fieldset = A.el("fieldset", {}, [
      A.el("legend", { text: "What do you think of this message?" }),
      A.el("blockquote", { class: "sms", text: q.message }),
    ].concat(options));

    checkBtn.addEventListener("click", function () {
      const chosen = root.querySelector("input[name=answer]:checked");
      if (!chosen) {
        error.textContent = "Choose an answer first.";
        error.classList.remove("hidden");
        return;
      }
      error.classList.add("hidden");
      const correct = chosen.value === q.answer;
      if (correct) score++;
      Array.prototype.forEach.call(root.querySelectorAll("input[name=answer]"), function (i) { i.disabled = true; });
      const verdict = q.answer === "scam" ? "This message is likely a scam." : "This message looks genuine.";
      feedback.replaceChildren(
        A.el("div", { class: "note " + (correct ? "ok" : "danger") }, [
          A.el("p", {}, [A.el("strong", { text: correct ? "Correct. " : "Not quite. " }), document.createTextNode(verdict)]),
          A.el("p", { text: q.explanation }),
          A.el("p", {}, [A.el("strong", { text: "Clues: " }), document.createTextNode(q.clues.join("; "))]),
        ])
      );
      const last = index === questions.length - 1;
      const next = A.el("button", { class: "btn", text: last ? "See my score" : "Next question", attrs: { type: "button" } });
      next.addEventListener("click", function () { if (last) showScore(); else { index++; showQuestion(); } });
      checkBtn.replaceWith(next);
      next.focus();
    });

    root.replaceChildren(
      A.el("p", { class: "progress", text: "Score so far: " + score }),
      heading, fieldset, error,
      A.el("div", { class: "btn-row" }, [checkBtn]),
      feedback
    );
    heading.focus();
  }

  function showScore() {
    const total = questions.length;
    const comment = score === total ? "Excellent. You spotted every one."
      : score >= total * 0.6 ? "Good work. Review the explanations for the ones you missed."
      : "A good start. The lessons will help you spot these patterns.";
    const heading = A.el("h2", { text: "Your score", attrs: { tabindex: "-1" } });
    const again = A.el("button", { class: "btn", text: "Try again", attrs: { type: "button" } });
    again.addEventListener("click", begin);
    root.replaceChildren(
      heading,
      A.el("p", { class: "score-big", text: score + " out of " + total }),
      A.el("p", { text: comment }),
      A.el("p", { class: "muted", text: "Remember: real scams change all the time. When in doubt, contact the company using details you find yourself." }),
      A.el("div", { class: "btn-row" }, [again, A.el("a", { class: "btn btn-secondary", text: "Open the Learning Center", attrs: { href: "/learn.html" } })])
    );
    heading.focus();
    A.announce("Quiz finished. You scored " + score + " out of " + total + ".");
  }

  async function start() {
    try {
      all = (await A.getJSON("/api/quiz")).questions;
      begin();
    } catch (err) {
      root.replaceChildren(A.el("div", { class: "note danger" }, [A.el("p", { text: err.message })]));
    }
  }
  start();
})();
