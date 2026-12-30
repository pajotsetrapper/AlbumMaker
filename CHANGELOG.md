# Changelog

All notable changes to AlbumMaker (formerly TripServer) are documented in this file.

## [Unreleased]

### New
- **Fix a camera whose clock was wrong:** If a camera's clock was off (a forgotten time zone, a clock that was never set), its photos ended up on the wrong day, in the wrong order or in the wrong place on a GPS track. Open one of its photos, choose **Info**, type the time it was really taken and click **Shift all photos from …**: every photo from that camera moves by the same amount. **Camera clocks** on the trip page lists the trip's cameras and their corrections.
- **Set a photo's date or location by hand:** Under **Info** in the viewer, give a photo another date and time (it moves to that day, and a photo from *Unsorted* gets a day), or click **Set on the map** to say where it was taken.
- **Choose the order of a day's photos:** Drag a thumbnail onto another, or press Alt+← / Alt+→ on it. The order is used on the site and in the print album. **Back to time order** undoes it. The route on the map still follows the time the photos were taken.
- **New photos without a restart:** **Look for new photos** on the trip page reads the photos folder again. Added, changed and removed files (and GPX tracks) show up in the running live server, and photos it already read are not read again.

### Fixed
- **A photo hidden during a site build is no longer published:** Photos you hid in the live server while `generate_site` was still scanning used to end up in the site, marked HIDDEN. They are now left out, and any copies already made for them are deleted.
- **Very large photos are no longer left out:** Photos over about 179 megapixels (200 MP phone modes, stitched panoramas) were skipped as "failed to index". They now appear, up to 1 gigapixel.
- **Photos that were cut short still appear:** A JPEG that was only partly copied (an interrupted card copy or AirDrop) is shown as far as it goes, as browsers do, instead of being left out.
- **A damaged GPS-track cache no longer stops the live server:** A cache file that was cut short (for example after a power cut) is now ignored and rebuilt, instead of stopping the trip from loading on every start.
- **Trips across the date line stay on the map:** On a GPS track crossing ±180° (Fiji, the Pacific), photos taken between two track points were placed on the other side of the world. They now stay on the route.
- **Day routes on trips in another time zone:** With `--timezone` set to a zone other than the trip's own (photos taken in Tokyo, `--timezone Europe/Paris`), each day's route was cut hours off from the photos' days. The route now follows the time zone the photos record.
- **Correct dates for moved videos:** When a video was moved into the trip's time zone, the Details panel kept showing its old date.
- **A trip cover from Unsorted is used:** A cover photo picked from the Unsorted page was ignored on the trip page, link previews and the library card.
- **Duplicate detection misses fewer copies:** Two different files that look alike at the start and end (scans, for example) could hide a later exact copy of the first one.
- **Captions update right away in all templates:** After you edited a caption, the Journal, Scrapbook and Cinema templates kept showing the old one on the thumbnail until you reloaded the page.
- **Saving no longer hangs when the server can't be reached:** A save that gets no answer now gives up after 15 seconds with the usual "Could not reach the server" message, instead of silently blocking later edits of that photo.
- **Videos keep their own keys:** With a video's controls in focus, the arrow keys and Space now control the video instead of also changing slides.
- **Pinch zoom returns to normal:** Zooming back out almost to 100% now snaps to exactly 100%, so swiping and autoplay work again.
- **Print album text:**
  - Emoji in captions and stories printed as empty boxes on macOS and Linux. They now print in colour.
  - Japanese, Chinese, Thai and similar text now prints with a fallback font. Characters no installed font can draw are listed in `EXPORT-INFO.html`.
- **Print album stories run on at full width:** When a day's story continued onto extra pages, those pages kept the narrow width of the first page (next to its map).
- **Long titles on print album covers:** Titles and subtitles that don't fit now end with "…" instead of running off the cover.
- **One bad photo no longer stops the album:** A photo with a damaged colour profile is printed as standard sRGB, with a note in the export report, instead of stopping the whole export.
- **The print map renderer recovers:** If the map renderer crashed or hung, every later map failed or the export froze. It is now restarted, and one renderer is shared by the whole export.
- **The desktop app:**
  - **Decimal comma:** The Video UTC offset field now accepts a decimal comma (`-5,5`), as typed in Belgian, Dutch or German settings.
  - **Album export:** A missing folder of another trip no longer blocks exporting this trip's album.
  - **Output folders:** A relative "Save site to" folder is now refused instead of ending up in the app's settings folder.
  - **Settings:** An unknown value in the settings file now only resets that one setting instead of the whole file. A settings file from a newer version is backed up before it is saved again.
- **Server left running:** When the desktop app was closed, force-quit or crashed, the live server could keep running and block the port. The server now stops by itself when the app goes away. On Windows this also stops a few hundred MB from being left in the temporary folder on every Stop.

### Improved
- **Readable print album text in small books:** Text sizes now have a minimum in points (captions 7 pt, story text 9 pt). Before, captions could be as small as 3–4 pt in small books.
- **Less memory while exporting a print album:** The number of pages drawn at the same time is now limited by the memory they need, not only by the number of processor cores.
- **Faster live server restarts with unreadable files:** With `--index-cache`, files that could not be read are remembered and not tried again on every start. They are tried again after a day, or when the file changes.
- **Video metadata cache on Windows:** It is no longer thrown away at every daylight saving time change.
- **Cinema homepage loads faster:** The full-size background picture of each day is now only loaded when you scroll near it, not all at once when the page opens.
- **Accessibility:**
  - Better text contrast in the Cinema template and for warnings in all templates.
  - Messages are announced reliably by screen readers.
  - Tab no longer leaves the slideshow.
  - Cinema text is visible without JavaScript and when printing.
- **Safer map library loading:** The Leaflet script from the internet is checked against its known fingerprint (Subresource Integrity).
- **Desktop app:** The default map tile and metadata caches on Windows now go to the local (not roaming) profile.
- **Output file names:** Names are cut to a length that every disk accepts (also Linux and NAS disks with non-Latin names), and Windows reserved names such as `CON` are made safe.

### Good to know
- **`generate_site` won't overwrite an unrelated website:** If the output folder already holds an `index.html` that AlbumMaker didn't make, the build stops instead of overwriting it. Sites made by AlbumMaker, including old ones, are rebuilt as before.
- **Map tiles for visitors (`--tile-cache`):** Visitors (not editors) can only make the live server download new map tiles near your trips. Tiles already in the cache are served to everyone as before. This stops anyone with the link from using your computer to download maps of the whole world.
- **`--tz-offset` is checked:** It must be between -14 and 14 hours.
- **Only one desktop app at a time:** Starting AlbumMaker a second time now shows a message instead of opening a second window, which could overwrite the first one's settings.
- **New live server option `--stop-on-stdin-eof`:** For programs that start the server. The desktop app uses it.
- **Print albums may lay out slightly differently:** Because of the minimum text sizes, captions and stories in small books take more room, which can change the page count.
- **Corrections are kept in `trip_content.json`:** Your photo files are never changed. `generate_site` and the print album use them too, and a correction typed into the file by hand shows on the next page load.

## [3.4.2] - 2026-12-22

### Improved
- **Faster restarts of the live server:** Looking for duplicate files now only opens files that have the same size as another file. With `--index-cache`, a confirmed duplicate is also remembered, so the two files are not read in full again until the size or modification time of either one changes. The size check also speeds up first starts and static site builds.
- **GPS tracks are only read once:** With `--index-cache`, the points of each GPX file are remembered, so the live server parses a file again only when its size or modification time changes.
- **Stopping a first index no longer loses it:** The index cache is now saved about every five seconds while files are being read, so the next start carries on from there.

## [3.4.1] - 2026-12-19

### Fixed
- **No empty map page in print albums:** When none of the photos in an album had GPS data (and no GPS track was added), the first page still showed an empty map with the text "No location data for this map". That page is no longer made.

### Improved
- **Trip list sorted by date in the desktop app:** Once the live server or a static site build has read your trips, the list of trip folders is put in date order, newest first, like the trip page on the site. The order is saved, so the list looks the same the next time you start the app. Trips that have not been read yet, or have no dated photos, are listed last. Time zones and the selection stay with their trips.

## [3.4.0] - 2026-12-18

Exporting a print album is (much) faster and easier to follow, and a Spread photo no longer has to cost you a blank page. The export report is now a web page you can check before you order, and the desktop app always keeps its Export button in view.

### New
- **Real progress while exporting a print album:** The "Creating your print album" window now shows what is happening (reading, planning, drawing page 17 of 42, covers, PDF) and a progress bar that fills as the pages are drawn, instead of "Starting…" with an endless bar.
- **Fewer blank pages before double pages:** A **Spread** photo has to start on a left page. When that would leave a blank lined page in front of it, one or two other photos from the same day can now swap places with it instead. This is on by default; switch it off with **Reorder photos to avoid blank pages** (in the editor's **Print album** panel and in the desktop app) or with `--no-reorder-for-spreads` to keep the pages in time order. The export report names the photos that moved. When lined pages are added at the end of a book to reach its page count, it now also suggests how many more photos to add.
- **A web page instead of a text note after each export:** `EXPORT-INFO.html` replaces `EXPORT-INFO.txt`. It shows a summary (pages, photos, book, print service, spine width), the low-resolution photos in a table with links to their pages, the ordering instructions for your print service, the time each step took and the slowest pages, and a thumbnail of every interior page, so you can check the book before you order it.

### Improved
- **A repeated export no longer reads every photo again:** The first export of a trip remembers each photo's date, location and size, and the place names, in the metadata cache folder the live server already uses (the same file when the trip has the same name). The next export, for example after clicking **Use …** to switch to a book that fits, takes them from there and only reads photos that changed. Use `--index-cache FOLDER` on the command line.
- **Faster print album export:** Pages are drawn on all processor cores (before: at most four), including the title and story pages. Wrapped story text is remembered and the time-zone list is only searched in full when needed. The pages themselves are unchanged. More cores also means more memory use.
- **Faster search for a book that fits:** When an album is too long for the chosen book, the other books are now planned side by side on all processor cores. The books suggested are the same as before.
- **Faster page planning:** The layout planner skips arrangements that give the same result or cannot win. In our tests, planning 300 photos took 0.85 s instead of 2.8 s, and 800 photos 2.8 s instead of 8.3 s. The layouts are unchanged.
- **The Export button is always in view in the desktop app:** With **Export a print album** chosen, the button sat at the bottom of a page that scrolled, so you had to maximise the window or scroll down to find **Export print album**. The Run step is now pinned below the page and stays visible at any window size. The print album options also take less room: the two checkboxes share a row, the note under them is gone (its advice is in the status line and the tooltips), and the trip list asks for less height. When the chosen workflow needs more room, the window grows by itself as far as your screen allows, so you can set up an export without scrolling.
- **No blank line at the fold of a double page:** On a double page, the bleed at the centre fold now continues the photo from the facing page instead of being paper-coloured, so a print service that joins the two pages (layflat books) or trims tightly no longer leaves a visible strip between them.
- **Activity stays closed until you want it:** The Activity box in the desktop app no longer opens by itself when a task starts. **Show activity** now sits directly under the Run button, and the window that appears when something goes wrong still has its own **Show activity** button.

### Good to know
- **Existing trips with Spread photos may lay out differently:** Because reordering is on by default, a trip that used to get a blank lined page before a Spread photo can now get a different page order. Turn off **Reorder photos to avoid blank pages** to keep every page in time order, as before. (Photos on the same page are always arranged to fit it best, so their left-to-right order on a page is not always the order they were taken.)

### Fixed
- **The Support link on the guide pages is no longer hidden by ad blockers:** The link used a class name that ad blockers match, and regenerating the pages brought the old name back. It now uses a neutral name.

## [3.3.1] - 2026-12-13

Choosing and ordering a photo book is easier. You pick the book while you pick the photos, AlbumMaker tells you early whether the album will fit, and when it does not, it finds a book that does. You also decide which photos are the stars of the book: a highlighted photo no longer has to be alone on its page. Your maps can show how far you travelled, and there are now step-by-step guides in English and Dutch.

### New
- **Choose your book while you pick your photos:** The new **Print album** panel in the editor, next to the page counter, lets you choose the print service, the book (size and cover) and how often panoramas may run across two pages. Every trip remembers its own choice. The desktop app starts from it when you select the trip, and so does the command line when you leave out `--provider`, `--album-format` or `--spreads`. Whatever you choose when exporting still wins.
- **Page counter:** A line next to the Favorites filter tells you how many favourites the trip has and about how many pages they make, for example "42 favourites → about 8–43 pages". It warns when you have too few favourites for any book (blank lined pages are then added) or too many for any print service. Once you have chosen a book it uses that book's limits, for example "34 favourites → about 7–35 pages · this book takes 24–140".
- **Albums that are too long fit themselves:** If your album has more pages than the book takes, AlbumMaker plans it again with as few panorama double pages as needed, and says so in the log. Use `--no-auto-fit` to turn this off.
- **Finds a book that fits:** If the album still does not fit, the message tells you how many pages are too many and about how many favourites to remove. It also lists other books your album does fit in, with exact page counts. The desktop app asks first, because this takes a few minutes; while it searches, the status line shows which book is being checked, and you can stop at any time. After three minutes it asks whether to keep searching, and if you stop it still shows how to reduce the page count. Each book found gets a **Use …** button: one click selects that book and exports again.
- **Highlighted photos can share their page:** A photo marked **Full page** or **Spread** stays the highlight of its page or double page, but when there is room, one or two smaller photos can sit beside, above or below it. The highlight stays clearly the biggest photo, and on a double page it still crosses the fold. A highlight that fills its page stays alone. This is on by default; switch it off with **Let other photos share the page of a highlighted photo** (in the editor's **Print album** panel and in the desktop app) or with `--no-shared-highlights`.
- **Keep ordinary:** A third button next to **Full page** and **Spread** (key `N` in the viewer, with its own filter button next to **★ Favorites**) marks a photo that should never get a page or double page of its own and never runs across the fold. It can still end up alone on a page when the pages around it leave no other photo to share it (for example next to a double page, which must start on a left page); the export note lists those photos and says so, and letting other photos share the page of a highlighted photo often avoids it.
- **Distance and climbing on the maps (optional):** Day maps can show the distance covered, the metres climbed and the metres descended, for example "12.4 km · 450 m up · 380 m down". It is off by default. Turn it on with **Show distance on maps**, **Show climbing on maps** and **Show descent on maps** in the desktop app, or with `--route-info distance,ascent,descent` (or `all`). It works in the site, the live server and the printed album, where the back cover map shows the total of its days. Climbing and descent need elevations in your GPX track; without them only the distance is shown.
- **Choose the print design in the desktop app:** Pick Classic, Journal, Scrapbook or Cinema for the printed album, next to the panorama setting. The default, *Same as site template*, works as before, and your choice is remembered.
- **Step-by-step guides in English and Dutch:** Ten guides on the product site cover installing the app, adding photo folders, the live server and your story, exploring a trip, choosing photos, making a print-ready book, sharing, backups, troubleshooting and the command line. The whole product site is now also available in Dutch (Nederlands), and the Help window links to the guides.

### Improved
- **Export the album while the server is running:** With **Export a print album** chosen, the button of a running live server now reads **Stop server and export album**: one click stops the server (your edits are already saved) and starts the export. The finished window has a **Start live server again** button.
- **Clearer help for the print buttons:** **Full page** and **Spread** now explain what they do when you hover over them, and the Help window, README and guides describe highlights, the new button and the new setting.
- **Trip cover hint:** **Set trip cover** says that the trip cover is also the front cover of the print album. Until you choose one, a hint next to the page counter says the first photo is used.
- **Spiral (ring) books:** The export note, the Help window and the finished dialog now say that a ring-bound smartphoto book has no spine and that the rings cover part of the bound edge.
- **Plainer front cover:** The thin coloured line at the bottom of the front cover is gone.

### Good to know
- **Existing trips may lay out differently:** Because sharing is on by default, a trip with photos marked **Full page** or **Spread** can get a different page layout. Turn off **Let other photos share the page of a highlighted photo** to print those photos alone, as before.

### Fixed
- **Very tall or very wide photos:** An export could stop with the error "Width and height must be >= 0" when the album held an extreme panorama or a very narrow strip photo. Such photos now print as a thin strip and the export completes.
- **Clear error messages in the desktop app:** When a print album export fails, the problem window now shows the real reason instead of "Something went wrong".
- **The desktop app now uses the book you chose in the browser:** After you picked a print service and book in the editor, **Export a print album** could still use the earlier choices from the app window. The app now uses the trip's saved choice unless you changed it in the app afterwards.

## [3.3.0] - 2026-12-12 

Printed photo books. AlbumMaker can now turn a trip's favourite photos, captions, day stories and route maps into a photo book, ready to order from Fotofabriek, CEWE, Albelli or smartphoto.

### Added
- **Print albums:** In the desktop app, select one trip, choose **Export a print album**, pick a print service and book format, and choose an empty folder. On the command line, run `python -m albummaker album -i PHOTOS -o FOLDER`. The book holds your visible favourite photos, your captions, the day titles and stories, a route map for each day, a front cover, a back cover and the spine. It follows the look of the site template you chose (Classic, Journal, Scrapbook or Cinema). Hidden photos and videos are left out, and your photos and `trip_content.json` are never changed.
- **Four print services:** Fotofabriek and CEWE get print-ready PDFs (marked **(PDF)** in the desktop app); Albelli and smartphoto get numbered JPG pages at the size of the book you pick, to upload in their online editors.
  - **Fotofabriek:** an interior PDF and a cover PDF in the sizes of its PDF uploader, with the spine width worked out from your page count. 26 formats: hardcover and softcover in A4, A5, A6, 15×15, 21×21, 30×30, 29×35 and 35×29 cm, and layflat ("vlakliggend") books in 8 sizes. A layflat book starts on a left page, so its interior PDF gets a blank first and last page.
  - **CEWE:** an interior PDF and a cover PDF in the sizes of CEWE's 2020 template, from Compact to XXL, in hardcover and softcover (11 formats). CEWE does not confirm that it accepts these PDFs directly, so check its current workflow before ordering.
  - **Albelli:** 22 formats from small to XL, in hardcover, softcover and layflat ("platliggend"), with Albelli's page limits (hardcover up to 160 pages, softcover up to 60).
  - **smartphoto:** 14 formats in M, L and XL, in hardcover, softcover and spiral binding, in landscape, portrait and square.
  - Each service's formats are grouped by cover type and listed from small to large, and choosing a service selects its most common format.
- **Tidy pages:** Photos are arranged side by side or stacked so every page has straight edges and no blank corners, and no photo is ever cropped or stretched. Captions sit in their own strip under the photo. Text keeps clear of the page edge and the spine, and pages are planned as facing pairs, as in a real book. Pages are added where a service needs them (for example, lined notes pages to reach its minimum page count).
- **Day stories and maps:** A day with a story gets its own page: the route map beside the text, a map in a band under long text, or no map when the day has no GPS data. Maps are flat, follow your GPX track (or the photo positions), ignore GPS jitter, draw flights as arcs and merge overlapping photo markers. Maps need an internet connection while exporting.
- **Panoramas across two pages:** A wide panorama can run across both pages of a double page. The new setting **Panoramas across two pages** (Never, Few, Some, Many; `--spreads` on the command line) sets how often that happens.
- **Full page and Spread photos:** While editing, every favourite has **Full page** and **Spread** buttons (keys `P` and `D` in the viewer). Full page prints the photo alone on a page; Spread prints it alone across two facing pages. Small filter buttons next to **★ Favorites** show how many photos carry each and list only those. Static sites never show them.
- **Favourite from the day page:** While editing, every thumbnail on a day page has a ★ button that marks or unmarks the photo as a favourite without opening it. It works in all four templates.
- **A back cover and a spine:** The back cover shows your last favourite through a light veil, a map of the whole trip and a QR code to the AlbumMaker website. On the cover PDFs, the spine reads the year and title of the trip (when it is at least 4 mm wide).
- **Soft-photo warning:** Every export checks how sharp each photo will print. Photos below 200 DPI are listed when the export finishes and in `EXPORT-INFO.txt`; `--min-dpi` changes the limit.
- **`EXPORT-INFO.txt`:** Every export includes a note with the page count, spine width, the pages that were added and the things to check before ordering.
- **Redo only the cover:** `--cover-only` creates just the cover files for the same album, sized for the page count of the full export, without redrawing the interior.
- **Help and website:** The desktop app's Help window and the product page explain the print workflow, the services and what each one gives you.

### Good to know
- Print albums use VersaTiles map data. The packaged desktop app includes everything it needs. When running from source, install the print dependencies with `python -m pip install -r requirements.txt` and `npm ci`.
- The route maps are drawn from online map data, so a print album with GPS data needs internet. The export checks this first and stops with a clear message if Node.js or the map service is not available. Maps credit OpenStreetMap contributors and ESA WorldCover (CC BY 4.0), as the map service requires.
- Layflat books start on a left page, so their interior PDF has a blank first and last page: it has two more pages than the page images in the `pages` folder.
- Very long words and web addresses in captions are broken to fit their cell, and caption text that does not fit under a photo moves to a notes page with its paragraphs intact.
- Only **favourite** photos are printed. If you have no visible favourites, the export stops and tells you.
- Always check the print service's own preview (crop, bleed, page count and spine) before you order.

## [3.2.2] - 2026-11-27 

Fixes fixes fixes :-)

### Changed
- **Download instructions match the releases:** The README and product page listed a Linux x64 download that releases no longer contain (only Windows and macOS are built). They now say that on Linux AlbumMaker runs from source.
- **Calmer loading spinner and no keyboard hints on phones:** The viewer's loading spinner turns slowly when the system asks for reduced motion, and the list of keyboard shortcuts is no longer shown on touch screens, which have no keyboard.
- **Sample sites rebuilt:** The four sample trips on the product page (`docs/demo*`) were rebuilt with `tools/build_demo.py`, so they include the fixes above.

### Fixed
- **Slow server start-up where the computer's name lookup is slow:** Starting the live server looked up the computer's host name through reverse DNS, which on some networks and machines (for example CI runners) took many seconds or never finished, so the server seemed to hang right after indexing and never printed its address. The lookup was never needed and is no longer done, so the server starts at once.
- **Typing this computer's time zone in the desktop app:** This computer's zone is listed as e.g. `Brussels · UTC+01:00 · Europe · this computer`, so typing its plain label matched nothing and the edit was silently dropped. A typed label now also matches without that suffix, and a city on its own (such as `brussels`) is accepted when only one zone has it.
- **Cinema homepage blank without the map:** When Leaflet could not load (a site without the offline files opened with no internet, or a blocked CDN), every day on the Cinema homepage stayed invisible, because the scenes were only faded in by code that ran after the map was created. The scenes are now set up separately from the map, and the empty map corner is hidden.
- **Photos with very large EXIF were left out:** A TIFF, HEIC or multi-image JPEG whose EXIF was over 64 KB (Lightroom and Photoshop TIFF exports often carry 100 KB of XMP) failed to convert, because a JPEG cannot hold that much EXIF, so the photo was missing from the site. The display copy now leaves out the bulky blocks (XMP, IPTC, Photoshop data, ICC profile, maker note) and keeps the camera, time and GPS; if it still does not fit, it is written without EXIF.
- **Desktop app started from `albummaker.pyz`:** `python albummaker.pyz gui` started every task (server, build, offline files, FFmpeg) as `python -m albummaker`, which fails next to the `.pyz`. The app now tells it runs from a zipapp by where its own code was loaded from.
- **Non-Latin folder names on Windows:** A build, server or FFmpeg setup started from the desktop app on Windows wrote its output in the ANSI code page, so a trip folder such as `Москва 2024` or `東京` stopped it with `UnicodeEncodeError`, and names like `Café` showed garbled in the activity log. Output to a pipe or log file is now written as UTF-8, and a character that cannot be shown is escaped instead of raising.
- **Restarting the server right after stopping it:** The desktop app's Stop button set a 3-second "kill if still running" timer that checked whichever task was running when it fired, so starting the server again within those 3 seconds killed the new server, logged "did not stop in time" and reported that the server could not start. The timer now only acts on the task it was set for.
- **Closing the desktop app while a task runs:** The running task was stopped as if it had failed by itself, so a "could not be created" or "stopped unexpectedly" pop-up flashed up while the window closed, and an offline-files download that finished during the wait could start a server as the app quit. Closing now stops the task as the Stop button does.
- **Hand-edited settings could stop the app from starting:** A `"template"` value that was not text (in the desktop app's settings or a library's `library_settings.json`) crashed the desktop app or the live server at startup, and a trip folder written as `~user/...` for a user that does not exist on this computer crashed the desktop app's window. The desktop app now treats such a settings file like any damaged one (moved aside, defaults used), the server reports the bad template and uses the default, and an unknown `~user` is kept as written.
- **Videos that record only a UTC time landed on the wrong day:** Under Automatic, a video from an Android phone, GoPro or drone was converted with the time zone of the computer doing the build, so a video shot at 08:00 in Tokyo and built in New York showed up the evening before. Such videos now take the UTC offset the trip's own photos state (that day's, else the trip's most common one); this computer's zone is only used when no photo states one. `--timezone` and `--tz-offset` still take precedence.
- **A folder that could not be read lost its photos from the site:** When a subfolder could not be listed during a build (no permission, a network drive dropping out), it was skipped silently and the cleanup then deleted its photos' thumbnails and copies. The build now says which folder it could not read and keeps what the last build made of it.
- **Duller colours in thumbnails and converted photos:** Thumbnails, and the display copies of HEIC, TIFF and multi-image JPEG photos, were saved without the photo's colour profile, so browsers showed wide-gamut photos (iPhone photos are Display P3) as if they were sRGB, visibly duller than the original. An RGB colour profile is now kept.
- **Two photos with the same accented name could share one file:** `a/Café.jpg` and `b/Café.jpg` whose "é" is spelled differently (one copied from an older Mac disk or over SMB, as "e" plus a combining accent) were given names macOS and Windows treat as the same file, so one photo showed the other's picture. Output names are now compared the way those disks compare them, and new names use the composed spelling.
- **Transparent images had black thumbnails:** The transparent parts of a PNG or WebP (a logo, a screenshot with rounded corners) came out black in thumbnails and converted copies. They are now shown on white.
- **Text typed in the day and trip editors was easy to lose:** Esc threw away changed text without asking, also when it was only meant to cancel an input method's composition (Japanese, Chinese ...); the arrow keys went to another day while Save or Cancel had the focus; Enter confirming a composition saved half-typed text; leaving the page with changed text gave no warning; and a double click on Save sent the edit twice, flashing a "changed elsewhere" error. Esc now asks before discarding changed text, keys that belong to an input method are left alone, the arrows do nothing while the editor is open, the browser asks before leaving with unsaved text, and Save works once at a time.
- **Esc on an enlarged Cinema map left the trip:** On a Cinema trip homepage in a library, pressing Esc to close the enlarged map went back to the list of trips instead. Esc now closes the map first, and only a second Esc leaves the page.
- **Pinch-zooming could change the day or the photo:** On a phone, pinch-zooming the thumbnails on a day page could jump to the next day, and pinching back out in the viewer could skip a photo or two, because the finger lifted last was taken for a swipe. Only a one-finger gesture now counts as a swipe, and a day page the browser has zoomed in on can be panned without changing day.
- **The photo viewer for keyboard and screen-reader users:** Opening the viewer left the focus on the page behind it, so screen readers did not announce it and Tab walked through the hidden page; the previous/next arrows could not be reached by keyboard or named by a screen reader; the closed details panel's buttons could still be tabbed to while off screen; and a new photo's caption was not announced. The viewer now takes the focus when it opens (and gives it back when it closes), keeps Tab inside, has labelled previous/next buttons, hides the closed details panel completely, announces captions, and uses a photo's caption as its text alternative.
- **Quick repeated edits in the viewer:** Pressing S (or Hide) twice before the first save had answered sent the same value twice, so the second press did not undo the first, and two quick caption edits could be refused as "changed elsewhere". A photo's saves now go out one after another, each starting from what the previous one saved.
- **Author instructions on the Classic template's published pages:** A day without a description showed visitors "No description yet — add one … in trip_content.json and re-run the generator." Like the other templates, Classic now shows that note only to someone who can edit, and points to the Edit button.
- **Long day descriptions in non-Latin scripts could not be saved:** The live server refused edits over 64 KB as "Request too large", but a day description may be 20,000 characters and is sent twice (the new text and the text it replaces), so editing an 11,000-character Chinese or Japanese description failed although it was within the limit. The size limit is now worked out from the field limits.
- **`--tile-cache` with a `{s}` tile address showed no maps:** A `--tile-url` such as `https://{s}.tiles.example.com/{z}/{x}/{y}.png` was downloaded with a literal `{s}` in the host name, so with `--tile-cache` every tile failed and the maps stayed blank. `{s}` is now filled in with a, b or c (as Leaflet does) and `{r}` is left empty.
- **An edit after trip_content.json disappeared wiped the trip's text:** If the file vanished while the live server ran (deleted, or briefly removed by a sync client or an editor), the server kept showing the last version, but the next edit wrote a new file holding only that edit, losing the title, day descriptions and captions. The edit now starts from the version the server still has.
- **Tracebacks in the server log for ordinary browsing:** A video paused for longer than 30 seconds, or (on Windows) a cancelled video or image download, printed a full error traceback in the live server's output. Every way a browser can go away mid-reply is now treated as normal.
- **Unusual `Range` headers on the live server:** A `Range` header with thousands of digits made the server answer with an error and print a traceback, and a reversed range such as `bytes=500-100` was refused (416) instead of being ignored as the HTTP standard asks. Both now get the whole file.
- **`--port` accepted numbers that are not ports:** `--port 70000` stopped the live server with a traceback, and `--port 0` started it on a random port while printing addresses and an editor link for port 0. `--port` now has to be between 1 and 65535.
- **The private editor link could end up in logs:** With `--verbose`, or for any request that was slow or failed, the live server logged the full address including the editor link's secret `?key=`, so the key could land in a terminal, log file or service log. The key is now blanked out in every logged line.
- **Picking a template could overwrite a damaged `library_settings.json`:** When the file could not be read (a typo while editing it by hand), picking a template on the live library page replaced it with just the template, losing everything else in it. The pick is now refused with a message saying which file to fix, and the file is left as it is.
- **Stale cover photos on the live library page:** When a trip's cover photo was changed on disk (rotated or edited) while the server ran, the library page kept pointing browsers at the old version of its image until `trip_content.json` changed or the server restarted. A trip's card is now made again when its cover photo's file changes.
- **Two library trips could share one `trip_content.json`:** When two lines of a library's trip list pointed `-c` at the same file, the live server served both trips with separate locks on the same file, so edits made at the same time could overwrite each other and the trips' days were mixed in it. The second trip is now left out, with a message naming the trip already using the file.
- **FFmpeg setup could hang in the desktop app:** A task started from the desktop app had an input that was never closed, so if `winget` or Homebrew stopped to ask something, the app showed "FFmpeg setup running" until you pressed Stop. Tasks now get no input (a question is answered with "nothing" at once), and `winget` is run with `--disable-interactivity`.
- **Changing the port while the server starts:** The desktop app recognised a started server by comparing its output with the Port setting as it was at that moment, and used the setting for the network address in the ready window, so changing the port during start-up left the app waiting and could show a wrong address. It now uses the port the server was started on.
- **Garbled characters in the activity log:** A non-Latin character whose bytes arrived in two pieces of a task's output was shown as two replacement marks (�) in the desktop app's activity log. Output is now decoded across pieces.
- **Settings could be lost in a power cut:** The desktop app's settings file and a library's `library_settings.json` were replaced without first making sure the new version was on disk, so a power cut right after a save could leave an empty file and the list of trips was lost. Both are now written to disk before they replace the old file, as `trip_content.json` already was.
- **Videos built on a laptop that changed time zone:** Without `--timezone` or `--tz-offset`, a video that records only a UTC time is converted with this computer's zone, but the remembered result did not note which zone that was. After travelling, earlier videos kept the old conversion while new ones got the new zone. The remembered times now note the zone, and videos are read again when it changes (once, after this update, for all videos).
- **Garbled video details on Windows:** ffprobe's output was decoded with the Windows ANSI code page, so non-Latin text in a video's metadata (a title, a place) came out garbled. It is now read as UTF-8 on every system.
- **Edited videos could get their export time as their date:** When a video's streams carried a different `creation_time` from the file as a whole (common after editing or re-saving), the stream's time won, which is often when the video was exported. The file's own time now wins.
- **A new photo that failed half-way left files behind:** When a new photo's conversion succeeded but its thumbnail then failed, the converted copy stayed in the output folder, recorded nowhere and never cleaned up. What the build had already made for that photo is now removed.
- **iPhone zoomed in when editing a caption:** Tapping the viewer's caption box (or the library's template menu) made Safari on iPhone zoom the page, because their text was smaller than 16 px, which broke the full-screen viewer until you pinched back out. On touch screens they now use 16 px text.
- **The slideshow could stop on a video:** While playing, a video holds the slide until it ends, but a video the browser refuses to start by itself (blocked autoplay, iPhone Low Power Mode) never ends, so the slideshow stopped there. A video that has not started after a few seconds now gets the usual time of a photo.
- **The editor's view of a page could be cached for visitors:** The live server sent the editor's pages (which show hidden photos) under the same address and cache rules as a visitor's, so a cache in front of it (a tunnel or CDN) could keep one and later show it to a visitor. Editor pages are now marked never to be stored, pages say they differ per browser, and every response tells browsers not to guess the file type.
- **Adding a trip could freeze the desktop app:** Adding trip folders checked every trip already in the list on disk, so a sleeping network drive froze the window for seconds. Folders are now compared by how they are written.
- **Too many open connections could exhaust the live server:** Each connection gets its own thread and an idle one stays open for 30 seconds, so with `--lan` a device on the network could open thousands of idle connections and use up the computer's threads or memory. The server now keeps at most 256 connections open and closes new ones beyond that.
- **A GET request with a body confused the live server:** The body of a GET (which browsers never send, but other clients can) was left unread, so on a kept-alive connection it was taken for the next request. Such a connection is now closed after its reply.

### Development
- **Map tests follow the 250 km long-hop limit:** The `splitLongHops` browser tests still used hops (Bangkok to Phuket, Los Angeles to Las Vegas) that the 3.2.0 change from 1000 km to 250 km turned into jumps, so two of them failed.
- **CI runs every test suite before a release:** The test job now installs Node.js and the `tests/js` packages, so the browser tests run instead of being skipped; installs FFmpeg on one leg, so the video tests run; adds an Intel macOS leg (that build is released) and a Python 3.9 leg (the oldest version the README supports); and checks that `CHANGELOG.md` has a section for the tagged version before anything is built.
- **Release tag check:** `tools/check_version.py` accepted a mistyped tag such as `vv3.2.1`; only one leading `v` is now allowed.

## [3.2.1] - 2026-11-25

Maintenance release, focussing on GUI performance improvements

### Added
- **Optional GUI startup timing log:** Setting an environment variable `ALBUMMAKER_PROFILE_STARTUP=1` writes an `albummaker-startup-timing.txt` profile alongside the settings file.
- **Time zone documentation:** Added a *"Time zones: do I need to set one?"* section to the desktop app Help window and `README` explaining how Automatic UTC offset detection works and when to set a manual zone.

### Changed
- **Faster place-name lookups and warm starts:** Cached `Gazetteer.nearest` results per position in `<index-cache>.places.json` (invalidated when the town list changes), precomputed town reach bounds with early distance rejection, memoized exact-coordinate lookups, and sliced relative paths instead of `Path.relative_to` (reducing warm start on a 20,000-photo trip from ~14 s to ~1.6 s).
- **Faster desktop GUI launch:**
  - Switched the trip table's Time zone column to plain text with on-demand searchable dropdown editors (`QStyledItemDelegate`), cached timezone choices, and disabled table repainting during initial row population.
  - Moved trip folder existence checks and FFmpeg detection to background threads so sleeping network drives or tool lookups do not block the window from appearing.
  - Deferred importing download-only modules (`urllib`, `hashlib`, `tarfile`, `base64`) and Pillow during startup, checked the per-user offline-assets folder first, decoded the app icon once, built the version tooltip on first hover, and blocked signals while loading settings to prevent redundant status refreshes and file saves.
  - Used `QFontDatabase`'s system `FixedFont` for the activity log to avoid slow Windows font-substitution searches.
- **Easier time-zone dropdown:** The list now shows only real places (about 420 zones, plus UTC) instead of ~500 entries: old aliases, `Etc/GMT+N` (whose signs are inverted), `Factory`, `localtime` and POSIX-style names such as `EST5EDT` are left out, though a zone already set on a trip, or typed in full, is still accepted. Labels show the UTC offset, like `Brussels · UTC+01:00 · Europe` (offsets are today's and change with daylight saving time); the IANA name is shown when hovering. Automatic comes first, then a group with this computer's zone (where it can be told: from `TZ`, `/etc/localtime`, or the optional `tzlocal` package), the five most recently used zones and UTC, then every other zone from A to Z, with separators between the groups. Recently used zones are saved in the settings file as `recent_time_zones`.

- **Editor link visibility:** Displayed the private editor link in the server console and GUI ready window only when `--lan` or `--editor-link-only` is active, and renamed the GUI setting to *"Only browsers with the editor link can edit (not this computer)"*.

## [3.2.0] - 2026-11-22 

### Added
- **Edit the trip title and subtitle from the main page:** The live server's main trip page (in every template) now has an "Edit title & subtitle" button next to "Preview as visitor", like the day pages. They are saved as the top-level `title` and `subtitle` in that trip's `trip_content.json` (via the new `/api/trip` endpoint), the rest of the file is left untouched, and a save is refused if the text was changed elsewhere since the page was loaded. The subtitle may be left empty.
- **Social link previews:** Added shared Open Graph and Twitter card metadata (`templates/social_meta.html`) for trip and day pages, including 1200 px cover preview thumbnails and live-server URL generation from `Host` and `X-Forwarded-Proto` headers.
- **GUI progress, completion, and error modals:** Added a blocking "Please wait" progress modal (with progress bar, current step, elapsed timer, keep-open note, and `Cancel` option) during server startup and static builds, followed by completion dialogs ("Your trips are ready!" / "Your site is ready!") or a red error dialog with a "Show activity" action on failure.
- **Taskbar/Dock attention alerts:** Flashed the taskbar or Dock icon when background server startup or build tasks complete or fail while the window is unfocused.
- **Optional Ken Burns slideshow effect:** Added a toggle button and `K` shortcut in the viewer (`tripKenBurns`) with subtle scale and pan animations across templates, pausing on pause, stopping on manual zoom, skipping videos, and respecting `prefers-reduced-motion`.
- **Thumbnail and card size controls:** Added `S`/`M`/`L`/`XL` thumbnail size controls to Journal, Scrapbook, and Cinema day pages (reusing `tripThumbSize`), as well as `S`/`M`/`L`/`XL` card size controls to Journal, Scrapbook, and Cinema library pages (reusing `tripLibrarySize`).
- **Long-hop line splitting:** Added `splitLongHops` in `script.js` to split route and map lines between distant points instead of drawing straight lines across continents.

### Changed
- **Default template set to `cinema`:** Updated default template configuration and fallbacks to `cinema` for new installations while preserving existing `classic` library and GUI settings.
- **Long-hop threshold lowered:** Lowered the distance threshold for long hops from 1000 km to 250 km.
- **Fluid template widths and Cinema polish:** Expanded container widths up to 94% of the viewport with upper caps in Journal, Scrapbook, and Cinema, replayed Cinema day entrance animations on revisit, fixed library intro visibility/height, and redesigned Journal `L` and `S` layouts and favourites-only grid behavior.
- **Server ready window:** It now shows the private editing link (when editing is on) next to the site address, and uses this computer's network address instead of 127.0.0.1 when other devices may connect.
- **Template menu always visible:** The Template menu on the live library page is now shown to every visitor (it was hidden from anyone without the editor link, such as a phone on your network). It stays greyed out, with a short note, unless the browser may edit.
- **Product page:** The demo buttons now lead to a picker with a live sample of every template (Cinema, Journal, Scrapbook and Classic) instead of only the Classic one. Cinema is shown first as the default, and the page now covers link previews, the Ken Burns slideshow, thumbnail sizes, GPS route cleanup and the desktop progress window.
- **Dark GUI theme by default:** The desktop app now starts in the dark theme for new installs; saved settings keep their theme.
- **GUI controls and demo site:** Updated run button labels (`Cancel` while preparing, `Stop server` when ready), status copy, help text, tests, `README`, and demo outputs.

### Fixed
- **Asset cache versioning:** Fixed `render.py` cache version calculation when using non-`classic` default templates so updated `cinema` CSS and JS assets refresh properly in browsers.
- **GPX jump splitting:** Split GPX recordings at stray jumps or signal gaps (hops of at least 1.5 km exceeding 1000 km/h or 25x surrounding hops), dropping isolated stray points, preventing unlocated photos from being placed on jumps, and reporting cut jumps during builds.

## [3.1.0] - 2026-11-20

### Added
- **Site template system and additional templates:** Added `albummaker/site_templates.py`, `--template` CLI support, library-level template selection, per-trip template selection/persistence, and the `journal`, `scrapbook`, and `cinema` templates alongside `classic`.
- **Bundled offline assets in desktop builds:** Downloaded Leaflet and fonts at build time (verified with SHA-512), recorded third-party notices, and copied assets into the offline-assets folder on first start.
- **Support and sponsorship links:** Added a Support window in the desktop app, GitHub Sponsors configuration, and support sections in the docs and product page.

### Changed
- **Offline asset download resilience:** Downloaded packages in chunks with periodic progress output, per-step and per-attempt timeouts, and retries.
- **Documentation and demo trip:** Added the Lake Lucerne demo trip and GPX track, updated `README` and product page documentation, and aligned help tests with UI labels.

## [3.0.0] - 2026-11-11

### Added
- **Trip libraries (`--library`):** Added multi-trip library support for static site generation (cards newest first, library map, per-trip fallback on error) and live serving under `/<name>/` with a library root `/`.
- **GPX track import and offline place names:** Added streaming GPX track matching and route/distance rendering (with DTD rejection), plus bundled offline place names (`--no-gpx`, `--no-places`).
- **In-page editing and deep links:** Added in-page editing for captions, favorites, hiding, covers, and day text saved to `trip_content.json`, along with photo deep links, Back support, slideshow autoplay, and date sanity checks.
- **Offline assets, `tripsite` package, and zipapp:** Split shared logic into `tripsite/`, added `tools/build_zipapp.py`, added local Leaflet/fonts and map tile caching with outline fallback, and added `--large-thumb-size`.
- **Desktop GUI and FFmpeg setup:** Added the desktop GUI with per-trip searchable IANA time zones, configurable library overview title, and `albummaker install-ffmpeg` / GUI FFmpeg installation helpers.
- **Multi-platform packaging and release workflow:** Added native builds and release workflows for Windows, macOS, and Linux, plus fallback image formats (HEIC, TIFF, MPO) and keyboard day navigation.

### Changed
- **License and FFmpeg bundling:** Switched to PolyForm Noncommercial 1.0.0, replaced `pillow-heif` with `pi-heif` (while still accepting `pillow-heif` if installed), and stopped bundling FFmpeg inside executables.
- **Renamed project to AlbumMaker:** Migrated package, launchers, per-user storage paths, and documentation from TripServer to AlbumMaker.

### Fixed
- **Build, server, and viewer hardening:** Fixed duplicate/hidden photo and Live Photo clip handling, atomic file writes, byte-capped memory caches, concurrent render limits, editor authentication/cookie handling, optimistic edit conflict checks (`409`), trip cover matching, and path normalization across platforms.