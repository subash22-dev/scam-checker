"""Checks the static website files (navigation, safety rules). Needs only Python itself."""
import re
import unittest
from html.parser import HTMLParser
from pathlib import Path

from app.checker import MAX_MESSAGE_LENGTH
from app.content import lessons

STATIC = Path(__file__).resolve().parent.parent / "static"
PAGES = sorted(STATIC.glob("*.html"))


class PageInfo(HTMLParser):
    """Collects the things we want to check from one HTML page."""

    def __init__(self):
        super().__init__()
        self.links, self.ids, self.scripts, self.current = [], set(), [], 0
        self.inline_scripts, self.style_attrs, self.title = 0, 0, ""
        self.has_h1 = self.has_lang = self.has_viewport = self.has_main = False
        self.nav_links = 0
        self._in_nav = self._in_title = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if "id" in a:
            self.ids.add(a["id"])
        if "style" in a:
            self.style_attrs += 1
        if tag == "html" and a.get("lang"):
            self.has_lang = True
        if tag == "meta" and a.get("name") == "viewport":
            self.has_viewport = True
        if tag == "h1":
            self.has_h1 = True
        if tag == "main" and a.get("id") == "main":
            self.has_main = True
        if tag == "title":
            self._in_title = True
        if tag == "nav" and a.get("aria-label") == "Main":
            self._in_nav = True
        if tag == "a" and "href" in a:
            self.links.append(a["href"])
            if self._in_nav:
                self.nav_links += 1
            if a.get("aria-current") == "page":
                self.current += 1
        if tag == "link" and "href" in a:
            self.links.append(a["href"])
        if tag == "script":
            if "src" in a:
                self.scripts.append(a["src"])
            else:
                self.inline_scripts += 1

    def handle_endtag(self, tag):
        if tag == "nav":
            self._in_nav = False
        if tag == "title":
            self._in_title = False

    def handle_data(self, data):
        if self._in_title:
            self.title += data


def parse(path):
    info = PageInfo()
    info.feed(path.read_text(encoding="utf-8"))
    return info


def target_file(href):
    path = href.split("#")[0].split("?")[0]
    return STATIC / ("index.html" if path in ("", "/") else path.lstrip("/"))


class SiteTests(unittest.TestCase):
    def test_all_expected_pages_exist(self):
        names = {p.name for p in PAGES}
        for name in ["index.html", "check.html", "learn.html", "lesson.html", "quiz.html", "safety.html",
                     "about.html", "dev-tools.html", "404.html"]:
            self.assertIn(name, names)

    def test_each_page_has_basics_and_the_same_navigation(self):
        for path in PAGES:
            with self.subTest(page=path.name):
                info = parse(path)
                self.assertTrue(info.title.strip() and info.has_lang and info.has_viewport and info.has_main)
                self.assertIn("#main", info.links)  # skip link
                self.assertEqual(info.nav_links, 7)
                self.assertEqual(info.current, 0 if path.name == "404.html" else 1)
                if path.name != "lesson.html":  # the lesson page's heading is added by JavaScript
                    self.assertTrue(info.has_h1)

    def test_internal_links_and_anchors_resolve(self):
        pages = {p.name: parse(p) for p in PAGES}
        for path in PAGES:
            for href in pages[path.name].links:
                with self.subTest(page=path.name, href=href):
                    self.assertFalse(href.startswith(("http:", "https:", "//")), "no external links")
                    if href.startswith("#"):
                        self.assertIn(href[1:], pages[path.name].ids)
                        continue
                    target = target_file(href)
                    self.assertTrue(target.is_file(), f"{href} does not exist")
                    if "#" in href and target.suffix == ".html":
                        self.assertIn(href.split("#")[1], pages[target.name].ids)

    def test_scripts_exist_and_nothing_is_inline(self):
        for path in PAGES:
            info = parse(path)
            with self.subTest(page=path.name):
                self.assertEqual(info.inline_scripts, 0)
                self.assertEqual(info.style_attrs, 0)  # the content-security policy blocks inline styles
                for src in info.scripts:
                    self.assertTrue(target_file(src).is_file(), src)

    def test_checker_page_limit_matches_server_limit(self):
        self.assertIn(f'data-max="{MAX_MESSAGE_LENGTH}"', (STATIC / "check.html").read_text(encoding="utf-8"))

    def test_javascript_never_uses_unsafe_html_or_browser_storage(self):
        banned = ["innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval(", "new Function",
                  "localStorage", "sessionStorage", "XMLHttpRequest", "navigator.sendBeacon", "console.log"]
        for path in (STATIC / "js").glob("*.js"):
            text = path.read_text(encoding="utf-8")
            for word in banned:
                with self.subTest(file=path.name, word=word):
                    self.assertNotIn(word, text)

    def test_javascript_only_talks_to_our_own_server(self):
        for path in (STATIC / "js").glob("*.js"):
            self.assertIsNone(re.search(r"https?://", path.read_text(encoding="utf-8")), path.name)

    def test_css_loads_nothing_external(self):
        css = (STATIC / "css" / "styles.css").read_text(encoding="utf-8")
        self.assertNotIn("@import", css)
        self.assertNotIn("http", css)

    def test_every_lesson_page_link_target_is_valid(self):
        data = lessons()
        ids = {l["id"] for l in data["lessons"]}
        self.assertEqual(len(ids), 7)
        topics = {t["id"] for t in data["topics"]}
        for lesson in data["lessons"]:
            self.assertTrue(set(lesson["tags"]) <= topics)
            self.assertTrue(lesson["sections"] and lesson["tips"] and lesson["example"]["flags"])
            for flag in lesson["example"]["flags"]:  # highlighted phrases must really appear in the example
                self.assertIn(flag["phrase"].lower(), lesson["example"]["message"].lower())


if __name__ == "__main__":
    unittest.main()
