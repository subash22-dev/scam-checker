/* intro.js - a short, skippable opening animation for the home page only. */
"use strict";

(function () {
  const screen = document.getElementById("intro-screen");
  const skip = document.getElementById("skip-intro");
  if (!screen) return;

  // Show the opening once per browser tab session, not every time Home is revisited.
  try {
    if (window.sessionStorage.getItem("scamCheckerIntroShown") === "1") {
      screen.remove();
      return;
    }
    window.sessionStorage.setItem("scamCheckerIntroShown", "1");
  } catch (_) {
    // If storage is unavailable, keep the intro usable for this page load.
  }

  if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
    screen.remove();
    return;
  }

  let closed = false;
  let timer;
  function closeIntro() {
    if (closed) return;
    closed = true;
    window.clearTimeout(timer);
    screen.classList.add("is-leaving");
    window.setTimeout(function () { screen.remove(); }, 450);
  }

  skip.addEventListener("click", closeIntro);
  timer = window.setTimeout(closeIntro, 1850);
})();
