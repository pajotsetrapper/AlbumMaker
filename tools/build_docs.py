#!/usr/bin/env python3
"""Write the step-by-step guides of the product site.

    python tools/build_docs.py

Reads tools/docs_guides.py and writes docs/guide/*.html (English) and
docs/nl/guide/*.html (Dutch), plus a guides overview page in each language.
The product page itself (docs/index.html, docs/nl/index.html) is written by hand.
"""
from __future__ import annotations

import html
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from docs_guides import GROUPS, GUIDES  # noqa: E402

DOCS = ROOT / "docs"
SITE = "https://pajotsetrapper.github.io/AlbumMaker/"

UI = {
    "en": {
        "lang": "en", "home": "Home", "guides": "Guides", "all_guides": "All guides",
        "time": "Time", "need": "What you need", "do": "What you will do", "steps": "Steps",
        "see": "What you should see", "trouble": "If something looks different", "more": "Good to know",
        "next": "Next", "support": "Support", "other_lang": "Nederlands", "other_lang_code": "nl", "get": "Get the app",
        "hub_title": "AlbumMaker guides", "hub_lead": "Step-by-step guides for the things most people do with AlbumMaker, from the first install to an ordered photo book.",
        "hub_note": "The AlbumMaker app is in English, so button and menu names are written in English, in bold.",
        "page_suffix": "AlbumMaker guides", "source": "Source code", "license": "License",
        "docs": "Documentation", "tagline": "Keep your trip stories close.", "skip": "Skip to the guide",
        "step": "Step",
    },
    "nl": {
        "lang": "nl", "home": "Home", "guides": "Handleidingen", "all_guides": "Alle handleidingen",
        "time": "Duur", "need": "Wat je nodig hebt", "do": "Wat je gaat doen", "steps": "Stappen",
        "see": "Wat je zou moeten zien", "trouble": "Als het er anders uitziet", "more": "Goed om te weten",
        "next": "Volgende", "support": "Steun", "other_lang": "English", "other_lang_code": "en", "get": "Download de app",
        "hub_title": "AlbumMaker-handleidingen", "hub_lead": "Stap-voor-stap handleidingen voor wat de meeste mensen met AlbumMaker doen, van de eerste installatie tot een besteld fotoboek.",
        "hub_note": "De AlbumMaker-app is Engelstalig, daarom staan knop- en menunamen in het Engels, in vet.",
        "page_suffix": "AlbumMaker-handleidingen", "source": "Broncode", "license": "Licentie",
        "docs": "Documentatie", "tagline": "Hou je reisverhalen dichtbij.", "skip": "Ga naar de handleiding",
        "step": "Stap",
    },
}
def esc(text: str) -> str:
    return html.escape(text, quote=True)


def prefix(lang: str) -> str:
    """Path from a page in docs/guide (or docs/nl/guide) up to docs/."""
    return "../" if lang == "en" else "../../"


def page_url(lang: str, slug: str) -> str:
    base = "guide" if lang == "en" else "nl/guide"
    return f"{SITE}{base}/{slug}.html"


def head(lang: str, title: str, description: str, slug: str) -> str:
    ui = UI[lang]
    up = prefix(lang)
    other = UI[lang]["other_lang_code"]
    here = f"{slug}.html"
    return f"""<!doctype html>
<html lang="{ui['lang']}">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="description" content="{esc(description)}">
  <meta name="theme-color" content="#141c30">
  <meta property="og:title" content="{esc(title)} · {esc(ui['page_suffix'])}">
  <meta property="og:description" content="{esc(description)}">
  <meta property="og:image" content="{up}assets/template-cinema-home.webp">
  <title>{esc(title)} · {esc(ui['page_suffix'])}</title>
  <link rel="alternate" hreflang="{ui['lang']}" href="{here}">
  <link rel="alternate" hreflang="{other}" href="{'../nl/guide/' if lang == 'en' else '../../guide/'}{here}">
  <link rel="stylesheet" href="{up}demo/assets/vendor/fonts/fonts.css">
  <link rel="stylesheet" href="{up}assets/guide.css">
</head>"""


HEART = ('<svg viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="M12 21.35l-1.45-1.32C5.4 15.36 2 12.28 2 8.5 '
         '2 5.42 4.42 3 7.5 3c1.74 0 3.41.81 4.5 2.09C13.09 3.81 14.76 3 16.5 3 19.58 3 22 5.42 22 8.5c0 3.78-3.4 6.86-8.55 11.54L12 21.35z"/></svg>')


def lang_switch(lang: str, other_home: str) -> str:
    """The EN | NL pill: the current language is a filled label, the other one a link."""
    if lang == "en":
        inner = (f'<span aria-current="true" lang="en" title="English">EN</span>'
                 f'<a href="{other_home}" hreflang="nl" lang="nl" title="Nederlands">NL</a>')
    else:
        inner = (f'<a href="{other_home}" hreflang="en" lang="en" title="English">EN</a>'
                 f'<span aria-current="true" lang="nl" title="Nederlands">NL</span>')
    return f'<span class="lang" role="group" aria-label="Language">{inner}</span>'


def top(lang: str, slug: str) -> str:
    ui = UI[lang]
    up = prefix(lang)
    home = f"{up}index.html" if lang == "en" else f"{up}nl/index.html"
    other_home = f"{up}nl/guide/{slug}.html" if lang == "en" else f"{up}guide/{slug}.html"
    return f"""<body>
  <a class="skip" href="#guide">{esc(ui['skip'])}</a>
  <header class="top">
    <div class="wrap">
      <a class="brand" href="{home}">Album<i>Maker</i></a>
      <nav aria-label="Main">
        <a href="{home}">{esc(ui['home'])}</a>
        <a href="index.html" aria-current="page">{esc(ui['guides'])}</a>
        <a href="{home}#get">{esc(ui['get'])}</a>
        <a class="sponsor-link" href="{home}#support">{HEART}{esc(ui['support'])}</a>
        {lang_switch(lang, other_home)}
      </nav>
    </div>
  </header>"""


def foot(lang: str) -> str:
    ui = UI[lang]
    return f"""  <footer>
    <div class="wrap">
      <p><strong>AlbumMaker.</strong> {esc(ui['tagline'])}</p>
      <p><a href="https://github.com/pajotsetrapper/AlbumMaker">{esc(ui['source'])}</a> &nbsp;·&nbsp;
      <a href="https://github.com/pajotsetrapper/AlbumMaker/blob/main/README.md">{esc(ui['docs'])}</a> &nbsp;·&nbsp;
      <a href="https://github.com/pajotsetrapper/AlbumMaker/blob/main/LICENSE">{esc(ui['license'])}</a></p>
    </div>
  </footer>
</body>
</html>
"""


def render_guide(guide: dict, lang: str, index: int) -> str:
    ui = UI[lang]
    g = guide[lang]
    by_slug = {item["slug"]: item for item in GUIDES}
    parts = [head(lang, g["title"], g["summary"], guide["slug"]), top(lang, guide["slug"]),
             '  <main id="guide"><div class="wrap article">',
             f'    <p class="crumbs"><a href="index.html">{esc(ui["guides"])}</a> / {esc(GROUPS[lang][guide["group"]])}</p>',
             f'    <h1>{html.escape(g["title"])}</h1>',
             f'    <p class="lead">{g["lead"]}</p>']
    facts = []
    if g["time"]:
        facts.append(f'<div><dt>{esc(ui["time"])}</dt><dd>{html.escape(g["time"])}</dd></div>')
    if g["needs"]:
        needs = "".join(f"<li>{item}</li>" for item in g["needs"])
        facts.append(f'<div><dt>{esc(ui["need"])}</dt><dd><ul>{needs}</ul></dd></div>')
    if facts:
        parts.append('    <dl class="facts">' + "".join(facts) + "</dl>")
    parts.append('    <ol class="steps-list">')
    for heading, body in g["steps"]:
        parts.append(f"      <li><h2>{html.escape(heading)}</h2>\n{body}</li>")
    parts.append("    </ol>")
    if g["see"]:
        parts.append(f'    <aside class="see"><h2>{esc(ui["see"])}</h2>{g["see"]}</aside>')
    if g.get("more"):
        parts.append(f'    <section class="more">{g["more"]}</section>')
    if g["trouble"]:
        parts.append(f'    <section class="trouble"><h2>{esc(ui["trouble"])}</h2>')
        for question, answer in g["trouble"]:
            parts.append(f"      <details><summary>{html.escape(question)}</summary>{answer}</details>")
        parts.append("    </section>")
    if g["next"]:
        links = "".join(
            f'<a class="next" href="{slug}.html"><span>{esc(ui["next"])}</span>{html.escape(by_slug[slug][lang]["title"])}</a>'
            for slug in g["next"])
        parts.append(f'    <nav class="nextrow" aria-label="{esc(ui["next"])}">{links}</nav>')
    parts.append("  </div></main>")
    parts.append(foot(lang))
    return "\n".join(parts)


def render_hub(lang: str) -> str:
    ui = UI[lang]
    parts = [head(lang, ui["hub_title"], ui["hub_lead"], "index"), top(lang, "index"),
             '  <main id="guide"><div class="wrap article hub">',
             f'    <h1>{esc(ui["hub_title"])}</h1>',
             f'    <p class="lead">{esc(ui["hub_lead"])}</p>',
             f'    <p class="note">{esc(ui["hub_note"])}</p>']
    for key, label in GROUPS[lang].items():
        cards = [g for g in GUIDES if g["group"] == key]
        if not cards:
            continue
        parts.append(f'    <h2 class="group">{esc(label)}</h2>\n    <div class="cards">')
        for guide in cards:
            g = guide[lang]
            number = GUIDES.index(guide) + 1
            minutes = f'<small>{html.escape(g["time"])}</small>' if g["time"] else ""
            parts.append(f'      <a class="card" href="{guide["slug"]}.html"><b class="n">{number}</b>'
                         f'<h3>{html.escape(g["title"])}</h3><p>{html.escape(g["summary"])}</p>{minutes}</a>')
        parts.append("    </div>")
    parts.append("  </div></main>")
    parts.append(foot(lang))
    return "\n".join(parts)


def main() -> None:
    for lang, folder in (("en", DOCS / "guide"), ("nl", DOCS / "nl" / "guide")):
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "index.html").write_text(render_hub(lang), encoding="utf-8", newline="\n")
        for index, guide in enumerate(GUIDES):
            (folder / f"{guide['slug']}.html").write_text(render_guide(guide, lang, index),
                                                          encoding="utf-8", newline="\n")
        print(f"{lang}: {len(GUIDES) + 1} pages in {folder.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
