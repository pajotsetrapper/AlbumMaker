# AlbumMaker

> **Your trips, *told by the photos.***

[![Latest release](https://img.shields.io/github/v/release/pajotsetrapper/AlbumMaker?label=download&color=2f6fdb)](https://github.com/pajotsetrapper/AlbumMaker/releases/latest)
[![License: PolyForm Noncommercial](https://img.shields.io/badge/license-PolyForm%20Noncommercial-6e7b91)](./LICENSE)
[![Support on Ko-fi](https://img.shields.io/badge/Ko--fi-buy%20me%20a%20coffee-e0565b?logo=kofi&logoColor=white)](https://ko-fi.com/pietercoppens)
[![GitHub Sponsors](https://img.shields.io/badge/GitHub%20Sponsors-%E2%99%A5-9d4ba6?logo=githubsponsors&logoColor=white)](https://github.com/sponsors/pajotsetrapper)

Turn a folder of trip photos, videos, and GPS tracks into a website. It has one
chapter per day, a route map per day, an overview map and title on the
homepage, and a full-screen slideshow you can drive with the keyboard. Pick
one of four looks (classic, journal, scrapbook or cinema) without changing a
word of your content.

It reads EXIF (for photos) and container metadata (for videos) to work
out *when* and *where* each file was captured. You don't type anything
in by hand except the titles and descriptions, if you want them. With the
live server you can also add captions, mark favorites, hide photos and
pick each day's cover photo right in the page.

It also names the places you visited (offline, no account needed), can
use a GPS track from a watch or phone app to put camera photos on the map
and draw the route you travelled, and can gather all your trips on one
page, wherever their folders are.

🌐 **[Explore the Live Sample Trip](https://pajotsetrapper.github.io/AlbumMaker/demo-cinema/index.html)** · 📖 **[Official Product Page](https://pajotsetrapper.github.io/AlbumMaker/)** · 🧭 **[Step-by-step guides](https://pajotsetrapper.github.io/AlbumMaker/guide/index.html)** ([Nederlands](https://pajotsetrapper.github.io/AlbumMaker/nl/guide/index.html))

The same sample trip in every template: [Cinema (default)](https://pajotsetrapper.github.io/AlbumMaker/demo-cinema/index.html) · [Journal](https://pajotsetrapper.github.io/AlbumMaker/demo-journal/index.html) · [Scrapbook](https://pajotsetrapper.github.io/AlbumMaker/demo-scrapbook/index.html) · [Classic](https://pajotsetrapper.github.io/AlbumMaker/demo/index.html)

---

## What you get

- **A chapter per day.** A trip homepage with an overview map and a card per
  day, and a page per day with its story, route map and photos. Files without
  a usable date go to an *Unsorted* page.
- **Four templates.** `classic`, `journal`, `scrapbook` and `cinema`: same
  content, same viewer and editing, a completely different look (see
  [Templates](#3b-templates---template-name)).
- **A full-screen slideshow.** Keyboard control, autoplay with adjustable speed and an optional Ken Burns pan-and-zoom that visitors can switch on or off (button or `K`),
  zoom, Live Photo playback, a details panel (camera settings, place, a small
  map, a link to the original file), a favorites-only mode, and a link to any
  single photo.
- **Maps and GPS.** Every geotagged photo is a point on the maps. A `.gpx` track
  puts camera photos without GPS on the map and draws your route.
- **Place names, offline.** The nearest town to each photo, from a built-in
  list of about 160,000 towns. No account, no internet.
- **Live editing.** Titles, day descriptions, captions, favorites, hidden photos
  and covers, saved straight into `trip_content.json`. You can also fix a camera
  whose clock was wrong, set a photo's date or location by hand, and drag a
  day's photos into the order you like. Your photo files are never changed.
- **Printed photo books.** Export your favourite photos, with captions, day
  stories, route maps and covers, as print-ready PDFs for Fotofabriek and CEWE or
  as page-sized JPGs for the Albelli and smartphoto online editors (see
  [Print a photo album](#print-a-photo-album)).
- **Many trips on one page.** A trip library page with a card per trip and a map
  of all trips; with the live server the owner can switch its template from a
  menu.
- **Photos, HEIC and video.** JPEG, PNG, WebP, BMP, TIFF and HEIC/HEIF photos
  (iPhone), and MP4, MOV, M4V, AVI, MKV and 3GP videos (with FFmpeg). Exact
  duplicates are skipped and Live Photo clips are attached to their photos.
  Dates that look wrong are checked.
- **Works offline.** Once the map library and fonts are downloaded, pages work
  without internet (map tiles can be cached too).
- **Desktop app** for Windows, macOS and Linux, with in-app help for every
  control, and **command-line scripts** for everything else.

---

## 💡 The Core Workflow: Live Server vs. Static Export

AlbumMaker offers two ways to enjoy your trips, designed to fit different needs:

1. **The Live Server (Your Primary, Everyday Experience):** For most users, running the live server is all you need. It turns your photo folder into a responsive, editable website right on your computer (or shared locally over your home Wi-Fi). You can instantly curate titles, captions, cover photos, and hide private items. Everything saves automatically into a clean `trip_content.json` file. Hidden photos remain dimmed and visible only to you.
2. **Static Site Export (For Public Hosting & Sharing a Copy):** Exporting is entirely optional. Use it when you want to publish a public-facing website or share a permanent standalone copy. When you export a static site, hidden photos are left out entirely. Keep in mind that the copies of your photos are the untouched originals, so metadata embedded in them (including GPS positions) is part of the published files, and photos with a location appear on the maps. Use `--no-gpx` to leave GPS tracks (routes) out and `--no-places` to leave out place names.

---

## Quick start

```bash
pip install -r requirements.txt

# Live and editable (open http://127.0.0.1:8000/):
python album_server.py -i /path/to/your/photos

# Or build a standalone folder you can copy anywhere:
python generate_site.py -i /path/to/your/photos -o site

# Optional, once, while online: so the pages work without internet
# (see "Offline assets & caching" in the technical reference below):
python album_server.py --fetch-offline-assets

# Several trips at once, one page linking them (see "Library" below):
python generate_site.py --library trips.txt -o ~/AlbumMakerSites

# Optional desktop app (Mac, Windows, Linux):
python -m pip install -r requirements-gui.txt
python album_gui.py

# Give the site another look (see "Templates" below):
python generate_site.py -i /path/to/your/photos -o site --template journal

# Export favourites as print pages and a Fotofabriek PDF interior and cover:
python -m albummaker album -i /path/to/your/photos -o print-album --template journal

# Which version is this? (works with every script):
python album_server.py --version
```

A `.gpx` track in the photos folder is picked up by itself (see "GPS tracks
and place names" in the technical reference below).

For videos you also need FFmpeg, which is installed separately (see
[Installing FFmpeg](#installing-ffmpeg)); photos work without it. On
Python 3.15, see [HEIC photos and your Python version](#heic-photos-and-your-python-version).

There are two scripts. Both produce the same site with the same look and
features; they differ in how it's delivered, and in whether you can edit
in the page:

| | `generate_site.py` | `album_server.py` |
|---|---|---|
| What it does | Builds a folder of static HTML, thumbnails and media copies | Runs a small local web server that builds every page and image on request |
| Python needed while viewing? | No. Copy the folder to a web host, a USB drive, etc. (maps need the site to be served over http(s); see [Viewing a static site](#viewing-a-static-site-maps-need-a-web-server)) | Yes, the whole time |
| Disk space | A site folder with thumbnails, copies of visible media and browser-ready conversions where needed | No generated site; optionally `trip_content.json`, metadata and map-tile caches |
| Without internet | Everything works except the map tiles; the map library and fonts can be bundled into the site | The same, and map tiles you have already viewed can be kept in a local cache |
| After adding or changing photos | Re-run the script (only new or changed files are processed) | Click **Look for new photos** on the trip page (or restart the server) |
| Editing titles, descriptions, captions, favorites, hidden photos, covers | Edit `trip_content.json`, then re-run the script | In the page itself (from the computer running the server, or any browser with the editor link), or edit the file and refresh |
| Cost | A build step | A little CPU on first view of each day |

Both use the same `requirements.txt` and the same `trip_content.json`
format, so you can switch between them, or use both, at any time. A
typical workflow is to curate in the live server, then run
`generate_site.py` to produce the version you share.

The same programs are also available as one command, `python -m albummaker`
(`serve`, `build`, `album`, `gui`, `install-ffmpeg`); see [Other ways to run it](#2d-other-ways-to-run-it).

### Print a photo album

> **Check before you print.** After uploading the files to a print service, review its
> preview yourself (crop, margins, page order, spine and cover) to make sure the album
> looks right. AlbumMaker prepares the files but cannot guarantee the printed result and
> accepts no liability for printing, ordering or delivery.

After marking the trip's favourite photos and choosing its cover in the live
server, export the album from the same photos folder:

```bash
npm ci
python -m albummaker album -i "/path/to/your/photos" -o print-album --template journal
```

For exports run from source, `npm ci` installs the VersaTiles renderer and its
pinned Node.js 22 runtime. The packaged desktop app includes the same runtime.
Map tiles are fetched from VersaTiles while exporting, so an internet
connection is needed for maps with GPS data. Temporary network failures are
retried, while persistent tile errors still stop the export rather than produce
an incomplete map. The renderer is experimental; inspect the maps before
ordering a printed album.

In the desktop app, select one trip row, choose **Export a print album**, and
select an empty output folder. Choose its look with **Print design** (Classic,
Journal, Scrapbook or Cinema); the default, *Same as site template*, follows the
**Site template** setting.

The export uses `trip_content.json` without changing it. It includes visible
favourite photos and their captions, day titles and descriptions, route maps
from GPS/GPX data, a selected-photo front cover and a matching back cover.
Emoji in album text use the operating system's emoji font when available. The
photos are scaled to fit without cropping or distorting their original aspect
ratio. The print design is `classic`, `journal`,
`scrapbook` or `cinema` (`--template`, by default the site theme). Photo pages are planned in consecutive batches: nearby
days without story pages can share a page, while story pages keep their place in
the sequence. Each page is laid out as a tidy block: photos sit side by side
(equal heights) or stacked (equal widths), so every page has straight outer
edges and no blank corners. The planner prefers full, varied pages of two to
four photos and uses a single large photo only now and then, never in long runs.
No photo is cropped or distorted. Text keeps the print service's 20 mm safe zone,
while photos may use more of the page (7 mm of paper beyond the bleed, 3.5 mm
between photos). Fotofabriek JPG previews use the selected PDF page's
dimensions. Photo pages are planned with the book's spreads in mind: page 1 is a
right-hand page, so pages 2-3, 4-5, ... face each other. A panorama (about 2:1 or
wider) may cross the fold of a double page that starts on a left page, with
a few other photos beside it; every other photo keeps clear of the fold, and a
crossing panorama never has an edge hidden by it. Photo pages keep 5 mm of
extra paper on the binding side, and a story page gently prefers to start on a
left page, facing its photos. `--spreads off|few|some|many` (default `some`) sets how readily a
panorama gets such a double page. The level also caps how many an album gets, about
one per 30 photos for `few`, one per 15 for `some` and one per 8 for `many`, spread
out over the album; `off` (or `--no-spreads`) keeps every photo on a single page. The
desktop app has the same choice under "Panoramas across two pages".

**When the album has more pages than the book takes.** Every book has a page limit.
If the album is over it, AlbumMaker first plans it again with fewer panorama double
pages, as few fewer as will do, and says so in the log (`--no-auto-fit` turns this
off and fails instead). If it still does not fit, the message says how many pages
are too many, about how many favourites to remove, and which other books take the
album. Those books are checked by planning your album for the likeliest formats
(the same service, the same cover type and a similar size first, bigger pages
included), so the page counts are real; at most five are listed, and the search
stops after about three minutes and then asks whether to keep going for another three. On the
command line the search starts by itself and prints which book it is checking (in a
terminal it asks, elsewhere it stops). The desktop app first asks whether to search; if you
agree, its status line shows the book being checked (and the Activity log lists them
all), and you can stop it at any time. If you stop, the problem pop-up lists what was
found together with the ways to reduce the page count. The problem pop-up then has a **Use ...** button
for each of the first three: it selects that book and exports again.

**Layout hints.** In the live editor every favorite has three more toggles, "Full
page", "Spread" and "Keep ordinary" (under its star; keys `P`, `D` and `N` in the
viewer). A photo has at most one. "Full page" makes the photo the highlight of a
page, inside the normal margins. "Spread" makes it the highlight of a double page,
whatever its shape and whatever the panorama setting says (`off` only stops the
program from choosing double pages itself, and a hint does not use up the cap
above). By default a highlight may share its page with one or two smaller photos
when there is room (see below); with sharing off it is printed alone. Photos are never
cropped, so a photo that is not wide leaves wide margins on a double page, and the
fold runs through it; `EXPORT-INFO.html` lists such photos, and the usual DPI check
covers them. A double page always starts on a left page: if the pages before it
would put it on a right page, the planner first tries other groupings of the
earlier photos, and only then adds one blank lined page (the export reports it).

**Reorder photos to avoid blank pages** (on by default) can often avoid that page. Only
when time order would force it, one or two unflagged photos from the same day may swap
places with the double page: a later photo goes first, or the double page goes before
an earlier one. Photos flagged "Full page" or "Spread" are never the ones passed, and
`EXPORT-INFO.html` names the photos that moved. Turn it off to keep the pages in time
order: in the editor's **Print album** panel, in the desktop app, or with
`--no-reorder-for-spreads`. Either way, the photos *within* one page are arranged to fit
it best, so their left-to-right order is not always the order they were taken.
Neither hint puts a photo on a story page. A hint only counts while the photo is a
visible favorite, never shows up on a static site, and is stored as `"layout":
"full"`, `"layout": "spread"` or `"layout": "plain"` in the content file. The chips
next to the Favorites filter show how many photos carry each hint and filter the day page.

**Highlights that share a page.** A photo marked "Full page" or "Spread" stays the
highlight, but when it leaves room the planner may put one or two smaller photos
beside, above or below it. The highlight keeps its shape and at least about two
thirds of the area it would have alone (a double-page highlight about half), stays
at least twice as big as any photo it shares with, and is not stretched to match
them, so it need not be centred on the page, or in the middle of a double page. On a
double page the highlight still crosses the fold and the others keep clear of it. A
highlight that fills its page stays alone, and a shared page is only used when it
scores better than the highlight alone, so it does not always save a page. This is
the setting **Let other photos share the page of a highlighted photo** (on by
default): in the editor's **Print album** panel, in the desktop app, and as
`--shared-highlights` / `--no-shared-highlights` on the command line. `EXPORT-INFO.html`
says how many highlights share a page.

**Keep ordinary.** A photo marked "Keep ordinary" never gets a page or a double page
of its own and never crosses the fold, whatever the panorama setting says. It goes in
the ordinary layout with its neighbours. It can still end up alone on a page when the
pages around it leave no other photo to share it (a lone photo of a day, a photo between
two highlights, or a double page that has to start on a left page); the export note
lists such photos. Turning on "Let other photos share the page of a highlighted photo"
often avoids it.

Story pages are planned by scoring three arrangements and keeping the best: the
route map beside the text, the map in a band at the bottom (the text then gets the
full width, which suits long stories), or no map. A day without GPS data gets no
empty map panel. Photos fill the space left under the text when they remain large
enough to view comfortably; smaller photos are deferred to photo pages. Story
continuation pages use the full text width without repeating the map.

Route maps are always flat (never a globe with black corners). The route comes from
the day's GPX track when there is one, otherwise from the photo positions; GPS jitter
is smoothed away, long legs such as flights follow the great circle, and photo
markers that would overlap are merged. The map's attribution wraps to fit narrow maps.

Captions sit in their own strip under the photo, in about 8 pt type, and never cover
the picture. Room is reserved for up to five lines per caption; text that still
does not fit continues on a notes page. Only captions entered in the editor are
printed; capture times and page numbers are omitted. Day titles and descriptions
remain available on story pages. Every page is drawn once; a failed export removes
its partial output so the same folder can be used again.

The interior PDFs carry their trim and bleed boxes and a title, so print services can
read where the page is cut. Each export checks the effective resolution of every
printed photo (its pixels over the size it is printed at; about 300 DPI is ideal)
and lists the lowest ones in `EXPORT-INFO.html`; photos below 200 DPI also get a
warning when the export finishes. `--min-dpi N` changes that limit (0 turns the
warning off). `--cover-only` creates only the cover files for the same album,
sized for the page count of the full export, which suits a cover redo (for example
once the page count is final). Images are written as plain RGB, as the
supported uploaders expect.

Four print services are supported. In the desktop app, choose the print service
and then a format it offers; services that make PDFs are marked **(PDF)** in the
list, and formats are grouped by cover type (hardcover, softcover, layflat,
spiral) and ordered from small to large. On the command line, use `--provider`
and `--album-format`.

You can also choose the book while you pick the photos: in the live editor, the
**Print album** panel next to the page counter saves the print service, the book,
the panorama setting and whether highlights may share a page in the trip's
`trip_content.json`, and the page counter then uses that book's page limits. The
desktop app starts from that choice when you select the trip, and the command line
uses it when you leave out `--provider`, `--album-format`, `--spreads` or
`--shared-highlights`. Anything you type or choose when exporting wins.

| Service | You get | Cover types |
|---|---|---|
| Fotofabriek **(PDF)** | An interior PDF and a cover PDF in the sizes of its PDF uploader, with the spine width for your page count | Hardcover, softcover, layflat (vlakliggend) |
| CEWE **(PDF)** | An interior PDF and a cover PDF in the sizes of an archived CEWE template, with its spine width | Hardcover, softcover |
| Albelli | Numbered JPG pages at the chosen book size, to upload in Albelli's online editor | Hardcover, softcover, layflat |
| smartphoto | Numbered JPG pages at the chosen book size, to upload in smartphoto's online editor | Hardcover, softcover, spiral |

Every export also contains the JPG pages, the front and back cover artwork and an
`EXPORT-INFO.html` with the page count, spine width and the notes that matter for
ordering.

Albelli's dropdown includes small (10×10 softcover and 13×10 cm hardcover),
medium (20×15, 15×20 and 14×14 cm), large (28×21, 21×28 and 21×21 cm), and XL
(39×29, 27×36 and 30×30 cm) books. Hardcover is offered for every size except
small square, and softcover (up to 60 pages instead of 160) for small square
and the medium and large sizes except medium portrait. Layflat ("platliggend")
is offered for the large and XL sizes and for medium square (up to 60 pages).
smartphoto's choices include M landscape hardcover (19×13.6 cm), softcover or
spiral (18×13 cm); L landscape hardcover (29.2×21 cm), softcover or spiral
(28.3×20.3 cm); L portrait hardcover (22×28.1 cm), softcover or spiral
(21×27.5 cm); L square hardcover (21×21.3 cm), softcover or spiral
(20.5×20.5 cm); XL landscape hardcover (38.95×28.1 cm); and XL square hardcover
(27.6×28.1 cm). These are the book sizes smartphoto prints; its inner pages may
be slightly smaller, so the editor can scale the uploaded JPGs a little. These
JPG workflows match the selected format's page dimensions, but do not make a
provider-ready PDF or wrap-cover file. Upload the numbered JPGs from `pages/`
to the provider's online editor in order, choose the same book format there,
and select the cover and binding in that editor. Always check its preview before
ordering; available options and page limits can vary by product.

Fotofabriek offers hardcover, softcover and layflat (vlakliggend) formats. Hardcover sizes include A4,
A5 and A6 landscape, 29×35 cm portrait and 35×29 cm landscape, plus 15×15,
21×21 and 30×30 cm square. Softcover sizes include A4/A5 portrait and landscape,
A6 landscape, and 15×15, 21×21 and 30×30 cm square. Layflat sizes are A4 and A5 portrait and landscape, 35×29 cm landscape, and
15×15, 21×21 and 30×30 cm square (24–140 pages), with the cover sizes read from
the uploader. Layflat books start on a
left page, so the interior PDF gets a blank first and last page.

The dropdown includes CEWE base templates from its 2020 v0.1.24 generator with
complete size, cover and spine data: Compact landscape (hardcover and
softcover), Medium square (hardcover and softcover), Large portrait and
landscape (hardcover and softcover), XL square hardcover, and XXL portrait and
landscape hardcover.
`cewe-interior.pdf` and `cewe-cover.pdf` use the archived CEWE template
dimensions and page-specific spine widths. The older generator's page tables
limit these exports to 74–178 pages, depending on format; this is lower than
the current catalog's advertised 202-page maximum. There is no 15×15 cm square:
CEWE Fotoshow 8.01.03 has no such photobook, although some CEWE web pages still
list a Compact vierkant. The Kids format is not included because the inspected
generator has no matching template. CEWE direct PDF upload/import is not verified, so confirm that the
current CEWE software accepts these PDFs before ordering. Paper and finish
variants with different CEWE template profiles are not separate dropdown
options; choosing one of those variants may require a different spine width.

The output contains:

* `pages/`: high-resolution JPG page images at 300 DPI. Albelli and smartphoto
  pages match the selected book size; Fotofabriek and CEWE pages match the
  selected template's page size.
* `fotofabriek-interior.pdf` and `fotofabriek-cover.pdf`: Fotofabriek hardcover
  or softcover PDF-uploader files in the selected format. The interior size includes its
  3 mm bleed; the cover includes the uploader's bleed and, for hardcovers, hinge
  dimensions. AlbumMaker adds pages to meet Fotofabriek's 24-page minimum and
  applies the hardcover or softcover spine width for the final even page count
  (up to 200 pages).
  Upload both PDFs for the same product and confirm the uploader preview before
  ordering.
* `cewe-interior.pdf`, `cewe-cover.pdf` and `cewe-cover.jpg`: CEWE-dimensioned
  files for the selected supported format. Their measurements and
  page-specific spine widths come from CEWE's 2020 photobook template
  generator; the export does not claim that CEWE accepts PDFs directly. Confirm
  the current import workflow and product page limit before ordering.
* For Albelli and smartphoto, `pages/` contains the numbered JPGs to upload
  individually in the provider's online editor. The selected format determines
  their page dimensions. No provider-ready PDF or wrap-cover file is generated;
  choose the book cover and binding in the provider's editor.
* `covers/front.jpg`, `covers/back.jpg` and `EXPORT-INFO.html`.

The official vendor
guidance is available from [smartphoto photobooks](https://www.smartphoto.be/nl/fotoboeken) and
[Albelli book sizes](https://www.albelli.nl/fotoboek-formaten). To export a Fotofabriek hardcover
in A4 portrait, for example, use:

```bash
python -m albummaker album -i "/path/to/your/photos" -o print-album-fotofabriek \
  --provider fotofabriek --album-format a4-portrait --template journal
```

Other Fotofabriek format keys include `a4-landscape`, `a5-portrait`,
`a5-landscape`, `a6-landscape`, `15x15-square`, `21x21-square` and
`30x30-square`. Softcover keys end in `-softcover` and layflat keys in `-layflat`. See
[Fotofabriek's PDF-uploader guidance](https://www.fotofabriek.nl/faq/bestellen-via-pdf-uploader/)
for its current requirements.

To generate CEWE-dimensioned PDFs for a supported template:

```bash
python -m albummaker album -i "/path/to/your/photos" -o print-album-cewe \
  --provider cewe --album-format large-portrait-hardcover --template journal
```

Other CEWE format keys are `compact-landscape-hardcover`,
`medium-square-hardcover`, `large-landscape-hardcover`, `xl-square-hardcover`,
`xxl-portrait-hardcover`, `xxl-landscape-hardcover`, and the corresponding
`-softcover` keys where offered.

To select one of the online-editor providers from the command line, use
`--provider albelli --album-format large-landscape` or
`--provider smartphoto --album-format l-hardcover-landscape`. Their other
format keys match the names shown in the desktop app's **Album format** list.

<details>
<summary><b>Desktop App Instructions & Download Guide</b></summary>

The optional desktop app provides a resizable interface for managing a
trip library, choosing the site template, starting the live server,
generating static sites or exporting a selected trip's print album, and watching progress and HTTP requests. A
*Please wait* window stays in front while a server or site is being prepared,
and a big *Your trips are ready!* (or *problem*) window tells you when it is
done. Every control is explained in its **Help** window.

### Download a standalone app

Download the file for your computer from the
[latest release](https://github.com/pajotsetrapper/AlbumMaker/releases/latest):

| Your computer | Download | Then |
|---|---|---|
| Windows 10 or 11 (64-bit) | `AlbumMaker-<version>-windows-x64.zip` | Unzip it, open the `AlbumMaker` folder and run `AlbumMaker.exe`. Keep the folder together. |
| Mac with Apple silicon (M1 or later) | `AlbumMaker-<version>-macos-arm64.zip` | Unzip it and drag `AlbumMaker.app` to your Applications folder. |
| Mac with an Intel processor | `AlbumMaker-<version>-macos-intel.zip` | As above. |

Each download contains the app, its background command runner and
everything it needs, including the map library and fonts; installing Python is not required.
FFmpeg is not included (see [Installing FFmpeg](#installing-ffmpeg)); the app offers to install it.

**The first time you open it:**
- **macOS:** Close warning, open **System Settings → Privacy & Security**, and click **Open Anyway**. Or run: `xattr -dr com.apple.quarantine /Applications/AlbumMaker.app`
- **Windows:** Choose **More info**, then **Run anyway**.
- **Linux:** There is no ready-made download; [run it from source](#run-from-source-gui). If the desktop app doesn't start, install the desktop libraries Qt needs (e.g., `sudo apt install libxcb-cursor0 libxkbcommon-x11-0 libegl1`).

### Run from source (GUI)
```bash
python -m pip install -r requirements.txt
python -m pip install -r requirements-gui.txt
python album_gui.py
```
</details>

---

## Step by step

1. **Get the programs ready (once):** Install Python 3.9 or newer and run `python -m pip install -r requirements.txt`. Install FFmpeg via `python -m albummaker install-ffmpeg` (only needed for videos).
2. **Put a trip in one folder:** Copy photos/videos into one folder. Optionally drop a `.gpx` track file there.
3. **Look at it:** Run `python album_server.py -i "/path/to/your/photos"` and open <http://127.0.0.1:8000/>. Add `--template journal` (or `scrapbook`, `cinema`) for another look.
4. **Tell the story:** Use the in-browser live editor to write titles, descriptions, captions, pick covers, mark favorites, or hide photos.
5. **Make a copy to share:** Stop the server and build a standalone public site with `generate_site.py`.

---

## Good to know

### Installing FFmpeg
AlbumMaker uses FFmpeg, a separate program, to read video dates and locations and to make video previews. It is not included. Without it, photos work normally, but videos have no date (so they end up under *Unsorted*), no location and a plain placeholder instead of a preview. Once FFmpeg is installed, the missing previews are made the next time you start the server or build the site.

* `python -m albummaker install-ffmpeg` installs it with `winget` (Windows) or Homebrew (macOS and Linux). The desktop app offers the same when it starts and cannot find FFmpeg.
* Or install it yourself: `winget install Gyan.FFmpeg` (Windows), `brew install ffmpeg` (macOS), `sudo apt install ffmpeg` (Debian/Ubuntu), `sudo dnf install ffmpeg-free` (Fedora), `sudo pacman -S ffmpeg` (Arch), or download a build from [ffmpeg.org](https://ffmpeg.org/download.html) and put both `ffmpeg` and `ffprobe` in the `ffmpeg` folder inside AlbumMaker's settings folder (see [Where AlbumMaker keeps its files](#where-albummaker-keeps-its-files)).

### HEIC photos and your Python version
HEIC/HEIF photos (iPhone) are read with `pi-heif` on Python 3.9 to 3.14, which `requirements.txt` installs for you. `pi-heif` has no Python 3.15 wheel yet, so on 3.15 `requirements.txt` installs `pillow-heif` instead. Use that only for running from source: its wheels contain the GPL x265 encoder, so never build executables with it.

### Viewing a static site: maps need a web server
Static sites load map tiles straight from OpenStreetMap, which refuses tile requests that carry no `Referer` header. A browser sends none for a page opened directly from disk (`file://`, for example by double-clicking `index.html`, or from a USB drive); the maps then show "Access blocked" tiles or only a rough outline, while photos and everything else still work. To get working maps:

* **Publish the folder** on any web host (GitHub Pages, Netlify, your own server), so it is opened through an `https://` address. Do not make the host send a `Referrer-Policy: no-referrer` header.
* **Or test locally** by running `python -m http.server` inside the site folder and opening `http://localhost:8000/`. OpenStreetMap may still reject `localhost`, so this is only for testing.
* **Or use the live server**, which fetches and caches tiles itself.

OpenStreetMap's policy expects light traffic; a heavily visited site should use a commercial tile provider instead (live server: `--tile-url`).

### Time zones: do you need to set one?
Usually not. A trip's time zone is **Automatic** unless you choose one (in the desktop app, double-click the trip's *Time zone*; on the command line, `--timezone Europe/Paris` or `--tz-offset 2`), and then AlbumMaker works out the time difference from your own files. It never guesses where a trip took place.

**What it changes.** The time shown on a photo is always the time the camera wrote into it, the clock time where you were. A time zone matters only for (1) videos that record their time only in UTC, (2) placing photos that have no location on a GPS track, and (3) which part of a track belongs to which day. A GPX file is in UTC, so to place a photo AlbumMaker needs the camera clock's *UTC offset* (for example +2 hours in Paris in summer).

**How Automatic finds the offset.** For each photo, the first of these that applies:

1. **The file says.** Most phones and newer cameras store the offset in every photo (or the GPS clock time, which gives it away).
2. **Other files from the same day say.** If most of that day's files state the same offset, a file that does not gets it too.
3. **You said.** The trip's time zone, or else the default UTC offset (`--tz-offset`, *Default video UTC offset* in the app).
4. **The rest of the trip says.** The offset most of the trip's files state.
5. Otherwise it is unknown: that photo is not placed on the track, and the log says *their time zone is unknown*.

**Videos** work a little differently. A video with its own local time (an iPhone video) keeps it under Automatic. A video with only a UTC time is converted using the trip's time zone, else the default UTC offset, else the UTC offset the trip's photos state (that day's, or the trip's most common one). Only when no photo states an offset is **this computer's time zone** used, so editing in a different time zone than where you shot can then shift video times.

**Set a zone when** you use a GPS track and your camera does not record a UTC offset (many standalone cameras) and nothing else in the trip does; when your videos have only UTC times and this computer is not in the trip's zone; or when you want all videos in one local time. **Leave it on Automatic** for trips across several time zones: Automatic follows each file, whereas a chosen zone applies to every file that does not say, and with a named zone iPhone videos are shown in that zone instead of the phone's own local time.

**A camera whose clock was simply wrong** (never set, or left on the time at home) is not a time-zone problem: a time zone never changes the time shown on a photo. Correct that camera's clock instead, in the live server's editor: open one of its photos, choose **Info**, type when it was really taken and click **Shift all photos from …**. See *Correcting dates, places and order* under [trip_content.json & Editing](#3-trip_contentjson--editing).

A named zone follows daylight saving; a fixed `--tz-offset` does not, and it applies to every video with a time, iPhone videos included. Changing either is safe: the trip's videos are read again on the next start or build, photos are not affected.

### Where AlbumMaker keeps its files
The desktop app's settings, the downloaded offline assets (`offline-assets`) and your own FFmpeg (`ffmpeg`) live in one per-user folder: `%APPDATA%\AlbumMaker` on Windows, `~/Library/Application Support/AlbumMaker` on macOS, `~/.config/albummaker` on Linux. Set `ALBUMMAKER_CONFIG_DIR` to use another folder. Your photo folders are only read; the one thing written there is `trip_content.json`.

### Version number
`--version` works with every script and with `python -m albummaker`. The version is also shown at the bottom of the desktop app's Help window; please include it when reporting a problem.

---

<details>
<summary><b>Click to expand Full Technical Reference (CLI flags, formats, caching, tests, and customization)</b></summary>

### 1. Install & FFmpeg
* **Python:** 3.9 or newer, then `pip install -r requirements.txt` (Pillow, Jinja2, MarkupSafe, tzdata and `pi-heif`).
* **HEIC support:** see [HEIC photos and your Python version](#heic-photos-and-your-python-version).
* **FFmpeg** (videos only): see [Installing FFmpeg](#installing-ffmpeg).

### 2a. Static Site: `generate_site.py`
```bash
python generate_site.py -i /path/to/photos -o /path/to/output
```
* Key flags: `-i`, `-o`, `-c` (content json), `--library`, `--library-title`, `--template`, `--thumb-size`, `--large-thumb-size`, `--force`, `--tz-offset`, `--timezone`, `--date-range`, `--no-date-check`, `--workers`, `--no-dedupe`, `--no-live-photos`, `--gpx`, `--no-gpx`, `--no-places`, `--route-info`, `--fetch-offline-assets`, `--version`. `python generate_site.py --help` explains each one.
* Only new or changed files are processed on a re-run; `--force` redoes everything.
* `--large-thumb-size` (off by default for static sites) adds a larger thumbnail that the pages use only where the screen can show more pixels (the L and XL sizes, high-resolution screens).

### 2b. Live Server: `album_server.py`
```bash
python album_server.py -i /path/to/photos
```
* Server-only flags: `--port`, `--lan`, `--read-only`, `--editor-link-only`, `--allow-host`, `--tile-cache`, `--tile-url`, `--tile-attribution`, `--memory-cache-mb`, `--index-cache`, `--verbose`.
* Flags shared with `generate_site.py`: `-i`, `-c`, `--library`, `--library-title`, `--template`, `--thumb-size`, `--tz-offset`, `--timezone`, `--date-range`, `--no-date-check`, `--no-dedupe`, `--no-live-photos`, `--gpx`, `--no-gpx`, `--no-places`, `--route-info`, `--fetch-offline-assets`, `--large-thumb-size` (on by default here, 1600; thumbnails are made on demand and kept in memory).
* `--template` on the server defaults to the template last picked on the library page, else `cinema` (see [Templates](#3b-templates---template-name)).
* **Link previews.** When a trip or day link is pasted into WhatsApp, iMessage, Telegram, Slack and the like, the chat shows the cover photo, the trip title and the date range (a day link shows the day's title, date and cover). The pages carry Open Graph and Twitter tags for this, in every template. The picture is a 1200 px version of the cover, kept small because chat apps drop preview pictures that are too big. These apps need absolute links, so the server builds them from the address the visitor used (the `Host` header, with `https` when a proxy or tunnel sends `X-Forwarded-Proto: https`). Reaching the server under a public name therefore needs `--allow-host your.name` and a tunnel or proxy that passes the `Host` header on (most do). Apps remember a link's preview, so a link that was pasted before shows the old one for a while. A static site (`generate_site.py`) does not know where it will be published, so its pages carry the title and dates but no picture.
* The server only listens on this computer unless you add `--lan`; there is no password, so use `--lan` on a trusted network only. Other devices can look but not edit, unless they open the editor link, which the server prints at startup only when it is needed: with `--lan` (for other devices) or `--editor-link-only` (when even this computer must use it).

### 2c. Library (`--library LIST`)
Gather several trips on one page; both scripts take it. `generate_site.py` builds every trip into its own folder under `-o` plus a library page; `album_server.py` serves them all, each trip under its own `/name/`. `LIST` is a text file with one photos folder per line:

```text
# trips.txt: '#' starts a comment
/Volumes/Photos/2024 Japan
~/Pictures/Italy 2025 | italy
/Volumes/NAS/Iceland | iceland | --timezone Atlantic/Reykjavik --no-dedupe
```

* After the folder, `| name` sets the name the trip gets in web addresses and in the output folder (lower case letters, digits, `-` and `_`, up to 64 characters; if you leave it out, it is made from the folder's name).
* After the name, a second `|` can carry options for that trip only (for example `--timezone`, `--date-range`, `--gpx`, `--tz-offset`, `--no-dedupe`, `--no-gpx`).
* Relative paths are relative to the list file. Each trip keeps its own `trip_content.json` in its photos folder.
* `--library-title TITLE` sets the heading of the overview page (default *Trips*).
* The library page shows a card per trip and a map of all trips. On the live server, `--index-cache` takes a folder (one cache file per trip).
* The template choice is remembered in `library_settings.json`, next to the list file (see [Templates](#3b-templates---template-name)).

### 2d. Other ways to run it
```bash
python -m albummaker serve -i /path/to/photos      # = album_server.py
python -m albummaker build -i /path/to/photos -o site   # = generate_site.py
python -m albummaker album -i /path/to/photos -o print-album
python -m albummaker gui                            # the desktop app
python -m albummaker install-ffmpeg                 # winget / Homebrew
python -m albummaker --version
```
`python tools/build_zipapp.py` packs the package into one file, `dist/albummaker.pyz`, that runs the same way (`python dist/albummaker.pyz serve -i ...`). Python and the requirements are still needed.

### 3. `trip_content.json` & Editing
Saved in plain JSON next to your photos (or wherever `-c` points), and never lost: a file that cannot be parsed is reported and never overwritten, and only the field being changed is touched.

```json
{
  "title": "My Trip",
  "subtitle": "Spring in the Alps",
  "cover": "day1/IMG_0001.jpg",
  "days": {
    "2025-05-14": { "title": "Lake Lucerne", "description": "…", "cover": "day1/IMG_0002.jpg",
                    "order": ["day1/IMG_0007.jpg", "day1/IMG_0002.jpg"] }
  },
  "photos": {
    "day1/IMG_0002.jpg": { "caption": "Sunrise over the lake", "favorite": true, "hidden": false },
    "day1/IMG_0007.jpg": { "favorite": true, "layout": "spread" },
    "scans/old.jpg":     { "date": "2025-05-14T18:30:00", "location": [47.0502, 8.3093] }
  },
  "cameras": {
    "Sony ILCE-7M3": { "clock_offset": 3780 }
  }
}
```
Photos are identified by their path relative to the photos folder. The trip `title` and `subtitle` can be edited on the trip's main page of the live server ("Edit title & subtitle"), and so can everything else in this file except the `"template"` key. A `"template"` key, if present, is ignored: the template is chosen when you run the program (see below).

**Correcting dates, places and order.** These corrections are kept in `trip_content.json` too, so your photo files are never changed. `generate_site.py` and the print album use them as well.
- **A camera whose clock was wrong** (`"cameras"`). The camera is moved forward by `clock_offset` seconds (negative: back). Every photo from that camera moves the same amount, so they land on the right day, in the right order and on the right spot of a GPS track. On the trip's main page, **Camera clocks** lists the cameras of the trip (make and model, as shown under *Info*) and takes the correction as `+1:03:00` or `-0:00:40` (`+2d 0:00:00` for days). It's easier to open one of the camera's photos, choose **Info**, type the time it was really taken (a phone photo of the same moment tells you), and click **Shift all photos from …**. Two cameras of the same make and model can't be told apart. Videos aren't moved, because most cameras don't record their name in a video.
- **One file's date** (`"date"`, local clock time). Under **Info**, type the date and time and click **Set for this photo**. This also gives a file in *Unsorted* a day. A date set by hand is never rejected by the date check. **Use the file's date** removes it.
- **One file's location** (`"location"`, `[latitude, longitude]`). Under **Info**, click **Set on the map**, click where the photo was taken, then **Save this location**. This wins over the file's own GPS and the GPX track.
- **The order of a day's photos** (`"order"`). On a day page, drag a thumbnail onto another, or focus it and press Alt+← or Alt+→. Photos added later go right after the listed photo taken just before them. **Back to time order** removes the order. The route on the map always follows the time the photos were taken.

When a camera's time or a file's date is corrected, the UTC offset stored in the file is ignored (it went with the wrong clock). The offset the day's other files state is used instead, as for files that state none.

**New photos without a restart.** With the live server, **Look for new photos** on the trip's main page reads the photos folder again. Added, changed and removed photos, videos and GPX tracks show up without a restart. Files that haven't changed are not read again (also without `--index-cache`, as long as the server runs). If the folder suddenly looks empty (a drive that was unplugged), the trip stays as it was.

### 3b. Templates (`--template NAME`)
Both scripts, the library builds and the desktop app (*Site template*) take a template. All templates show the same content and keep the viewer, maps and in-page editing; only the look changes. The whole site (every trip of a library) uses one template.

| Template | Look |
|---|---|
| `classic` | Dark navy pages, parchment text panels, a card per day. |
| `journal` | A light travel-journal look: full-width cover photo, a floating statistics card, a timeline of numbered steps (one per day, with a photo collage) beside a sticky map that follows your scrolling, and a story page per day with a photo grid whose thumbnail size (S/M/L/XL) visitors can change, as in the classic view. Use `--large-thumb-size 1600` for a crisp cover. |
| `scrapbook` | A warm paper scrapbook: taped polaroid photos scattered on each day's page, rubber-stamp statistics, a push-pin map and lined notebook paper for the day story. Visitors can change the polaroid size (S/M/L/XL) on a day page. |
| `cinema` (default) | Dark and cinematic: a full-screen scene for each day (big photo, outlined day number, film-strip of more photos) that fades in as you scroll, with a mini-map that flies to the day you are reading and opens up to show the whole route. Day pages have a drop-cap story, a glowing route map and a photo gallery in rows that follow each photo's shape; visitors can change the frame size (S/M/L/XL): S is a tight contact sheet, XL shows one big frame per row with subtitle-style captions. Use `--large-thumb-size 1600` for sharp scenes. |

`journal`, `scrapbook` and `cinema` use only system fonts, so they need nothing to be downloaded for typography; `classic` uses the bundled Fraunces and IBM Plex fonts.

```bash
python generate_site.py -i photos -o site --template journal
python album_server.py -i photos --template journal
```
With `--library`, one template applies to the whole library.

**Picking it on the library page.** On the live server with `--library`, the owner (the computer running the server, or a browser that opened the editor link) sees a small *Template* menu in the corner of the library page. Choosing a template switches every page at once and is remembered in `library_settings.json`, stored next to the `--library` list file, so it is still there after a restart. An explicit `--template` on the command line overrides the remembered choice. Visitors and `--read-only` servers do not see the menu. The desktop app's *Site template* setting is used for the static sites it builds; the live server it starts remembers the page's choice instead.

**Adding your own:** put `index.html`, `day.html` and `library.html` in `albummaker/templates/<name>/` (reuse `slideshow.html` with `{% include "slideshow.html" %}`; the existing templates show which element ids the viewer and editor need), optional `<name>.css` / `<name>.js` in `albummaker/static/` (added after the shared `style.css` / `script.js`), and register it in `albummaker/site_templates.py`. The colours of `journal`, `scrapbook` and `cinema` are variables at the top of `journal.css`, `scrapbook.css` and `cinema.css`.

### 4. Offline Assets & Caching
* Run `python album_server.py --fetch-offline-assets` once (needs internet) to download the Leaflet map library and the fonts into AlbumMaker's settings folder. Static sites bundle them when they are present. The desktop app already includes them. The live server downloads them by itself on start if they are missing (from source).
* Map tiles are separate and come from the map provider. With the live server, `--tile-cache DIR` keeps the tiles you view, so those map areas work offline later; `--tile-url` and `--tile-attribution` use another provider.
* `--index-cache PATH` keeps the metadata read from your files (dates, GPS, dimensions, camera, video details) so that metadata is not read again for an unchanged file on the next start. It is saved while indexing, so a start that is stopped part-way keeps most of the work. Confirmed duplicates are remembered too, and so are the points read from GPX files. The print album command takes the same option, but with a folder (the one the live server uses, for example the app's metadata cache folder): `--index-cache FOLDER`. The desktop app passes it, so exporting again, for example after clicking **Use …** on a book that fits, does not read every photo again. The place names are kept in the same folder.

### 5. GPS Tracks & Place Names
* Drop `.gpx` files into the photos folder (or give `--gpx FILE-OR-FOLDER`, repeatable) to place photos that have no location and to draw your route on the maps. `--no-gpx` ignores tracks. `--timezone` and `--tz-offset` matter here and for video times (see [Time zones](#time-zones-do-you-need-to-set-one)).
* **Route info on the maps (optional, off by default):** `--route-info distance,ascent,descent` (or `all`) adds a small label such as "12.4 km · 450 m up · 380 m down" to each day's map, in the site, the live server and the printed album (the back cover map shows the total of the days on it). The distance comes from the GPX track, or from photo to photo without one. Climbing and descent need elevations (`<ele>`) in the GPX file; they are smoothed and rises under 3 m are ignored, so GPS noise does not add up to a mountain. Without elevations only the distance is shown and the log says so. In the desktop app, the options **Show distance on maps**, **Show climbing on maps** and **Show descent on maps** do the same.
* Place names come from a built-in list of about 160,000 towns (GeoNames, CC BY 4.0), looked up offline. `--no-places` leaves them out.

### 6. Dates, duplicates and Live Photos
* A date counts as wrong if it is before 1995, in the future, or more than a year from the rest of your files; such files go to *Unsorted*. `--date-range START END` sets the range yourself and `--no-date-check` trusts every date.
* Exact duplicate files are skipped (`--no-dedupe` keeps them). Only files of the same size are compared. With `--index-cache`, the live server trusts an earlier match until the size or modification time of either file changes; delete the cache file to check again. iPhone Live Photo clips are attached to their photos (`--no-live-photos` lists them as videos).

### Running Tests
```bash
python -m unittest discover -s tests -t .
```
The browser-behaviour tests (viewer, editing, maps) are skipped unless Node.js 18+ is installed and `npm install` has been run once in `tests/js`. The desktop-app tests need `PySide6` (`requirements-gui.txt`).

### Tools for maintainers
* `python tools/build_executable.py` builds the desktop app for the current OS (`requirements-packaging.txt`; use Python 3.9 to 3.14 and never `pillow-heif`). The build also needs npm to install the pinned print-map renderer and Node.js runtime.
* `python tools/build_zipapp.py` builds `dist/albummaker.pyz`.
* `python tools/build_demo.py [TEMPLATE ...]` rebuilds the sample trip from `docs/demo-source` in every template (`docs/demo`, `docs/demo-journal`, `docs/demo-scrapbook`, `docs/demo-cinema`) or only the ones you name.
* `python tools/build_screenshots.py [--offline]` takes the template screenshots on the product page from those sample sites (needs `pip install playwright` and `python -m playwright install chromium`; needs internet for map tiles unless `--offline`).
* `python tools/build_docs.py` writes the step-by-step guides (`docs/guide`, `docs/nl/guide`) from `tools/docs_guides.py`; `tests/test_docs.py` fails when the pages are out of date or the English and Dutch versions differ.
* `python tools/build_places.py` rebuilds the offline town list from GeoNames.
* `python tools/check_version.py vX.Y.Z` checks a release tag against `albummaker.__version__` (used by CI).

### Customization & License
* Templates and styles reside in the `albummaker` folder (shared `static/style.css` and `static/script.js`, per-template CSS and JS in `static/`, Jinja2 pages in `templates/`). See [Templates](#3b-templates---template-name).
* Licensed under the **PolyForm Noncommercial License 1.0.0**.
</details>

---

## License & Support
Licensed under the **PolyForm Noncommercial License 1.0.0** (Free for personal, educational, and noncommercial use). See [LICENSE](./LICENSE) and [THIRD_PARTY_NOTICES.md](./THIRD_PARTY_NOTICES.md).

If AlbumMaker helps preserve your memories, consider supporting development via [Ko-fi](https://ko-fi.com/pietercoppens) or [GitHub Sponsors](https://github.com/sponsors/pajotsetrapper), or leave a ⭐ star on GitHub!
