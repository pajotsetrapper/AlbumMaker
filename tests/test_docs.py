"""The product site: the English and Dutch guides stay in step, the pages are up to date and links work."""
from __future__ import annotations

import re
import sys
import unittest
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlparse

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
sys.path.insert(0, str(ROOT / "tools"))

import build_docs  # noqa: E402
from docs_guides import GUIDES  # noqa: E402

VOID = {"meta", "link", "img", "br", "hr", "input", "source", "path", "circle", "rect", "stop", "use", "wbr"}


class _Outline(HTMLParser):
    """Tags in order (with ids), plus every link and image address; checks the tags are balanced."""

    def __init__(self):
        super().__init__()
        self.tags, self.links, self.stack, self.problems = [], [], [], []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        self.tags.append((tag, attrs.get("id", "")))
        for key in ("href", "src"):
            if attrs.get(key):
                self.links.append(attrs[key])
        if tag not in VOID:
            self.stack.append(tag)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID and self.stack and self.stack[-1] == tag:
            self.stack.pop()

    def handle_endtag(self, tag):
        if tag in VOID:
            return
        if not self.stack or self.stack[-1] != tag:
            self.problems.append(f"unexpected </{tag}> after {self.stack[-3:]}")
            if tag in self.stack:
                while self.stack and self.stack.pop() != tag:
                    pass
        else:
            self.stack.pop()


def outline(path: Path) -> _Outline:
    parser = _Outline()
    parser.feed(path.read_text(encoding="utf-8"))
    parser.close()
    return parser


def all_pages() -> list[Path]:
    return [DOCS / "index.html", DOCS / "nl" / "index.html",
            *sorted((DOCS / "guide").glob("*.html")), *sorted((DOCS / "nl" / "guide").glob("*.html"))]


class GuideContentTests(unittest.TestCase):
    def test_both_languages_have_the_same_steps_and_sections(self):
        for guide in GUIDES:
            en, nl = guide["en"], guide["nl"]
            with self.subTest(guide=guide["slug"]):
                self.assertEqual(len(en["steps"]), len(nl["steps"]))
                self.assertEqual(len(en["trouble"]), len(nl["trouble"]))
                self.assertEqual(len(en["needs"]), len(nl["needs"]))
                self.assertEqual(bool(en["see"]), bool(nl["see"]))
                self.assertEqual(bool(en.get("more")), bool(nl.get("more")))
                self.assertEqual(en["next"], nl["next"])
                self.assertEqual(bool(en["time"]), bool(nl["time"]))
                for key in ("title", "summary", "lead"):
                    self.assertTrue(en[key] and nl[key], key)

    def test_the_markup_inside_each_step_matches_between_languages(self):
        def shape(html_text: str) -> list:
            parser = _Outline()
            parser.feed(html_text)
            return [tag for tag, _id in parser.tags if tag != "a"]
        for guide in GUIDES:
            for kind in ("steps", "trouble"):
                for (_h1, body_en), (_h2, body_nl) in zip(guide["en"][kind], guide["nl"][kind]):
                    with self.subTest(guide=guide["slug"], kind=kind, step=_h1):
                        self.assertEqual(shape(body_en), shape(body_nl))

    def test_next_links_and_slugs_are_valid(self):
        slugs = [g["slug"] for g in GUIDES]
        self.assertEqual(len(slugs), len(set(slugs)))
        for guide in GUIDES:
            for slug in guide["en"]["next"]:
                self.assertIn(slug, slugs)

    def test_app_buttons_keep_their_english_names_in_dutch(self):
        # the app is English only: every <b>name</b> that is a button in English is in the Dutch step too
        for guide in GUIDES:
            en = " ".join(body for _h, body in guide["en"]["steps"])
            nl = " ".join(body for _h, body in guide["nl"]["steps"])
            for name in ("Start live server", "Export a print album", "Set trip cover", "Edit title &amp; description"):
                if f"<b>{name}</b>" in en:
                    with self.subTest(guide=guide["slug"], name=name):
                        self.assertIn(f"<b>{name}</b>", nl)


class GeneratedPageTests(unittest.TestCase):
    def test_the_written_pages_are_up_to_date(self):
        for lang, folder in (("en", DOCS / "guide"), ("nl", DOCS / "nl" / "guide")):
            self.assertEqual((folder / "index.html").read_text(encoding="utf-8"), build_docs.render_hub(lang),
                             f"run python tools/build_docs.py ({lang} guides page)")
            for index, guide in enumerate(GUIDES):
                with self.subTest(lang=lang, guide=guide["slug"]):
                    self.assertEqual((folder / f"{guide['slug']}.html").read_text(encoding="utf-8"),
                                     build_docs.render_guide(guide, lang, index),
                                     "run python tools/build_docs.py")

    def test_every_page_is_balanced_html(self):
        for page in all_pages():
            with self.subTest(page=str(page.relative_to(DOCS))):
                parsed = outline(page)
                self.assertEqual(parsed.problems, [])
                self.assertEqual(parsed.stack, [])

    def test_local_links_and_images_exist(self):
        for page in all_pages():
            for link in outline(page).links:
                parsed = urlparse(link)
                if parsed.scheme or link.startswith(("#", "mailto:", "data:")) or not parsed.path:
                    continue
                with self.subTest(page=str(page.relative_to(DOCS)), link=link):
                    self.assertTrue((page.parent / unquote(parsed.path)).exists(), f"{link} is missing")

    def test_each_language_links_to_the_other(self):
        for page in all_pages():
            text = page.read_text(encoding="utf-8")
            other = "nl" if "nl" not in page.relative_to(DOCS).parts else "en"
            with self.subTest(page=str(page.relative_to(DOCS))):
                self.assertRegex(text, rf'hreflang="{other}"')

    def test_the_dutch_product_page_has_the_same_structure_as_the_english_one(self):
        en = [t for t in outline(DOCS / "index.html").tags if t[0] != "a"]
        nl = [t for t in outline(DOCS / "nl" / "index.html").tags if t[0] != "a"]
        self.assertEqual(en, nl)
        text = (DOCS / "nl" / "index.html").read_text(encoding="utf-8")
        self.assertIn('<html lang="nl">', text)
        for anchor in re.findall(r'href="#([\w-]+)"', (DOCS / "index.html").read_text(encoding="utf-8")):
            self.assertIn(f'id="{anchor}"', text)

    def test_the_product_pages_link_to_the_guides(self):
        self.assertIn('href="guide/index.html"', (DOCS / "index.html").read_text(encoding="utf-8"))
        self.assertIn('href="guide/index.html"', (DOCS / "nl" / "index.html").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
