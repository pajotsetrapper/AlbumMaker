"""The step-by-step guides of the product site (docs/guide and docs/nl/guide).

Edit the text here, then run `python tools/build_docs.py` to write the pages.
Every guide has an English ("en") and a Dutch ("nl") version with the same steps:
tests/test_docs.py checks that the two stay in step.

A guide:
  slug      file name (docs/guide/<slug>.html)
  group     which block of the guides page it belongs to
  <lang>:   title, summary (one line on the guides page), time, lead, needs [text],
            steps [(heading, html)], see (html), trouble [(question, html)], more (html, optional)

The AlbumMaker desktop app is English only, so button and menu names stay in English in
both languages (they are written in <b>bold</b>).
"""

RELEASES = "https://github.com/pajotsetrapper/AlbumMaker/releases/latest"
README = "https://github.com/pajotsetrapper/AlbumMaker/blob/main/README.md"

GROUPS = {
    "en": {"start": "Get started", "explore": "Tell and explore", "print": "Print a photo book",
           "share": "Share and look after", "help": "When you need help"},
    "nl": {"start": "Aan de slag", "explore": "Vertellen en bekijken", "print": "Een fotoboek laten drukken",
           "share": "Delen en bewaren", "help": "Hulp nodig?"},
}

GUIDES = [
    # ------------------------------------------------------------------ 1
    {
        "slug": "install", "group": "start",
        "en": {
            "title": "Install AlbumMaker",
            "summary": "Download the desktop app and open it for the first time.",
            "time": "5 minutes",
            "lead": "Download the desktop app, open it once and check that it works. You do not need Python or the command line.",
            "needs": ["A Windows 10 or 11 (64-bit) computer, or a Mac", "An internet connection for the download"],
            "steps": [
                ("Download the app",
                 f"""<p>Open the <a href="{RELEASES}">latest release page</a> and download the file that fits your computer:</p>
<table>
<tr><th>Your computer</th><th>File</th></tr>
<tr><td>Windows 10 or 11 (64-bit)</td><td><code>AlbumMaker-&lt;version&gt;-windows-x64.zip</code></td></tr>
<tr><td>Mac with Apple silicon (M1 or later)</td><td><code>AlbumMaker-&lt;version&gt;-macos-arm64.zip</code></td></tr>
<tr><td>Mac with an Intel processor</td><td><code>AlbumMaker-&lt;version&gt;-macos-intel.zip</code></td></tr>
</table>
<p>Each download holds the app and everything it needs, including the map library and fonts.</p>"""),
                ("Unpack it",
                 """<p><b>Windows:</b> unzip the file, open the <code>AlbumMaker</code> folder and run <code>AlbumMaker.exe</code>. Keep the folder together; the app needs the files next to it.</p>
<p><b>Mac:</b> unzip the file and drag <code>AlbumMaker.app</code> to your Applications folder.</p>"""),
                ("Open it for the first time",
                 """<p>The app is not signed with a paid developer certificate, so your computer asks you to confirm it once.</p>
<ul><li><b>Windows:</b> choose <b>More info</b>, then <b>Run anyway</b>.</li>
<li><b>Mac:</b> close the warning, open <b>System Settings → Privacy &amp; Security</b> and click <b>Open Anyway</b>.</li></ul>"""),
                ("Add video support (optional)",
                 """<p>Photos work straight away. To read dates and locations from videos, and to make video previews, AlbumMaker needs FFmpeg, a free program that is installed separately. If it cannot find FFmpeg, the app offers to install it when it starts: choose <b>Install FFmpeg</b> and follow the progress in the activity log. You can do this later from the main window.</p>"""),
                ("Check that it works",
                 """<p>The main window shows three steps: <b>Step 1 · Choose your trip folders</b>, <b>Step 2 · Choose what to do</b> and <b>Step 3 · Run</b>. At the top right the status reads <b>Ready</b>, and the version number is under the app name. Mention that number if you ever report a problem.</p>"""),
            ],
            "see": "<p>The AlbumMaker window with an empty trip list and the status <b>Ready</b>.</p>",
            "trouble": [
                ("My computer will not open the app",
                 """<p>That is the first-launch confirmation from step 3. On a Mac you can also run this in Terminal: <code>xattr -dr com.apple.quarantine /Applications/AlbumMaker.app</code></p>"""),
                ("I use Linux",
                 f"""<p>There is no ready-made download for Linux. Run AlbumMaker from source: install Python, then <code>python -m pip install -r requirements.txt</code> and <code>python -m pip install -r requirements-gui.txt</code>, and start the app with <code>python album_gui.py</code>. If the window does not open, install the libraries Qt needs, for example <code>sudo apt install libxcb-cursor0 libxkbcommon-x11-0 libegl1</code>. The <a href="{README}">README</a> has the details.</p>"""),
                ("Where does AlbumMaker keep its settings?",
                 """<p>In one folder per user: <code>%APPDATA%\\AlbumMaker</code> on Windows, <code>~/Library/Application Support/AlbumMaker</code> on a Mac and <code>~/.config/albummaker</code> on Linux. Your photo folders are only read; the one file written there is <code>trip_content.json</code>.</p>"""),
            ],
            "next": ["add-trips"],
        },
        "nl": {
            "title": "AlbumMaker installeren",
            "summary": "Download de desktop-app en open ze voor het eerst.",
            "time": "5 minuten",
            "lead": "Download de desktop-app, open ze één keer en controleer of alles werkt. Je hebt geen Python of opdrachtprompt nodig.",
            "needs": ["Een Windows 10- of 11-computer (64-bit) of een Mac", "Een internetverbinding voor de download"],
            "steps": [
                ("Download de app",
                 f"""<p>Open de <a href="{RELEASES}">pagina met de laatste release</a> en download het bestand dat bij je computer past:</p>
<table>
<tr><th>Je computer</th><th>Bestand</th></tr>
<tr><td>Windows 10 of 11 (64-bit)</td><td><code>AlbumMaker-&lt;versie&gt;-windows-x64.zip</code></td></tr>
<tr><td>Mac met Apple silicon (M1 of nieuwer)</td><td><code>AlbumMaker-&lt;versie&gt;-macos-arm64.zip</code></td></tr>
<tr><td>Mac met Intel-processor</td><td><code>AlbumMaker-&lt;versie&gt;-macos-intel.zip</code></td></tr>
</table>
<p>Elke download bevat de app en alles wat ze nodig heeft, ook de kaartbibliotheek en de lettertypes.</p>"""),
                ("Pak het uit",
                 """<p><b>Windows:</b> pak het zipbestand uit, open de map <code>AlbumMaker</code> en start <code>AlbumMaker.exe</code>. Hou de map bij elkaar; de app heeft de bestanden ernaast nodig.</p>
<p><b>Mac:</b> pak het zipbestand uit en sleep <code>AlbumMaker.app</code> naar je map Programma's (Applications).</p>"""),
                ("Open de app voor het eerst",
                 """<p>De app is niet ondertekend met een betaald ontwikkelaarscertificaat, dus je computer vraagt je om één keer te bevestigen.</p>
<ul><li><b>Windows:</b> kies <b>More info</b> (Meer info) en dan <b>Run anyway</b> (Toch uitvoeren).</li>
<li><b>Mac:</b> sluit de waarschuwing, open <b>Systeeminstellingen → Privacy en beveiliging</b> en klik op <b>Open Anyway</b> (Toch openen).</li></ul>"""),
                ("Video's ondersteunen (optioneel)",
                 """<p>Foto's werken meteen. Om datums en locaties uit video's te lezen en om videovoorbeelden te maken, heeft AlbumMaker FFmpeg nodig, een gratis programma dat apart wordt geïnstalleerd. Vindt de app FFmpeg niet, dan biedt ze bij het opstarten aan om het te installeren: kies <b>Install FFmpeg</b> en volg de voortgang in het activiteitenlogboek. Je kan dit ook later doen vanuit het hoofdvenster.</p>"""),
                ("Controleer of het werkt",
                 """<p>Het hoofdvenster toont drie stappen: <b>Step 1 · Choose your trip folders</b>, <b>Step 2 · Choose what to do</b> en <b>Step 3 · Run</b>. Rechtsboven staat de status <b>Ready</b> en onder de naam van de app staat het versienummer. Geef dat nummer door als je ooit een probleem meldt.</p>"""),
            ],
            "see": "<p>Het AlbumMaker-venster met een lege reislijst en de status <b>Ready</b>.</p>",
            "trouble": [
                ("Mijn computer wil de app niet openen",
                 """<p>Dat is de bevestiging bij het eerste gebruik uit stap 3. Op een Mac kan je ook dit uitvoeren in Terminal: <code>xattr -dr com.apple.quarantine /Applications/AlbumMaker.app</code></p>"""),
                ("Ik gebruik Linux",
                 f"""<p>Voor Linux is er geen kant-en-klare download. Draai AlbumMaker vanuit de broncode: installeer Python, dan <code>python -m pip install -r requirements.txt</code> en <code>python -m pip install -r requirements-gui.txt</code>, en start de app met <code>python album_gui.py</code>. Opent het venster niet, installeer dan de bibliotheken die Qt nodig heeft, bijvoorbeeld <code>sudo apt install libxcb-cursor0 libxkbcommon-x11-0 libegl1</code>. De <a href="{README}">README</a> (in het Engels) heeft de details.</p>"""),
                ("Waar bewaart AlbumMaker zijn instellingen?",
                 """<p>In één map per gebruiker: <code>%APPDATA%\\AlbumMaker</code> op Windows, <code>~/Library/Application Support/AlbumMaker</code> op een Mac en <code>~/.config/albummaker</code> op Linux. Je fotomappen worden alleen gelezen; het enige bestand dat er wordt geschreven is <code>trip_content.json</code>.</p>"""),
            ],
            "next": ["add-trips"],
        },
    },
    # ------------------------------------------------------------------ 2
    {
        "slug": "add-trips", "group": "start",
        "en": {
            "title": "Add your photo folders",
            "summary": "How AlbumMaker reads a folder, and how to add one or more trips.",
            "time": "5 minutes",
            "lead": "AlbumMaker works from folders: one folder is one trip. It reads the dates and places already stored in your photos and sorts them by day.",
            "needs": ["A folder with the photos and videos of one trip (subfolders are fine)",
                      "Optional: a <code>.gpx</code> track file from a watch or phone app, placed in the same folder"],
            "steps": [
                ("Put each trip in its own folder",
                 """<p>Copy or keep the photos and videos of one trip together in a folder. Subfolders are searched too. JPEG, PNG, WebP, BMP, TIFF and HEIC photos (iPhone) work, and so do MP4, MOV, M4V, AVI, MKV and 3GP videos (videos need FFmpeg, see <a href="install.html">Install AlbumMaker</a>).</p>
<p>If you recorded a route with a watch or phone app, drop the <code>.gpx</code> file in the same folder. AlbumMaker finds it by itself and uses it to put photos without a location on the map and to draw your route.</p>"""),
                ("Add the folder",
                 """<p>In <b>Step 1 · Choose your trip folders</b>, click <b>Add folders</b> and pick the folder. Hold Ctrl (Windows) or Command (Mac), or Shift, to pick several at once. A folder that is already in the list is skipped. Each row in the list is one trip.</p>"""),
                ("Set a time zone only if you need one",
                 """<p>The <b>Time zone</b> column says <b>Automatic</b>, and for most trips that is right: AlbumMaker works out the time difference from your own files. Double-click the cell to choose a zone such as <code>Europe/Paris</code> only when:</p>
<ul><li>you use a GPS track and your camera does not record a UTC offset (many standalone cameras), or</li>
<li>your videos only store a UTC time and this computer is not in the trip's time zone.</li></ul>
<p>Leave it on Automatic for trips that cross several time zones.</p>"""),
                ("Add more trips if you like",
                 """<p>Every extra folder becomes another row. In the live server they appear together on one overview page, with a card per trip and a map of all trips.</p>"""),
                ("Remove a trip from the list",
                 """<p>Select the row and click <b>Remove</b>. This only takes the folder out of the list; it never deletes photos or anything you generated.</p>"""),
            ],
            "see": "<p>A row per trip in the list, with the folder name and <b>Automatic</b> in the time zone column. The counter below the list says how many folders you added.</p>",
            "more": """<h3>What AlbumMaker does with your files</h3>
<ul><li>It reads dates, locations and camera details from the files. You only type titles and stories if you want them.</li>
<li>Files without a usable date go to an <b>Unsorted</b> page. Dates that look wrong are checked and treated the same way.</li>
<li>Exact duplicate files are skipped, and the video clip of a Live Photo is attached to its photo.</li>
<li>Your originals are only read. The one file AlbumMaker writes in your photo folder is <code>trip_content.json</code>, with your titles, stories, captions and choices.</li></ul>""",
            "trouble": [
                ("A row says “Folder not found”",
                 "<p>The folder was moved, renamed or is on a drive that is not connected. Remove the row and add the folder again.</p>"),
                ("Many photos end up under “Unsorted”",
                 "<p>Their files have no capture date, or a date that looks wrong. Videos have no date at all without FFmpeg. Install FFmpeg, or see <a href=\"troubleshooting.html\">Troubleshooting</a>. In the live server you can also give a photo its date by hand (see <a href=\"fix-dates.html\">Fix dates, places and order</a>).</p>"),
                ("HEIC photos from my iPhone do not appear (running from source)",
                 f"<p>On Python 3.15 an extra package is needed; the <a href=\"{README}\">README</a> explains it. The downloadable app already handles HEIC.</p>"),
            ],
            "next": ["live-server-story"],
        },
        "nl": {
            "title": "Je fotomappen toevoegen",
            "summary": "Hoe AlbumMaker een map leest en hoe je een of meer reizen toevoegt.",
            "time": "5 minuten",
            "lead": "AlbumMaker werkt met mappen: één map is één reis. Het leest de datums en plaatsen die al in je foto's staan en sorteert ze per dag.",
            "needs": ["Een map met de foto's en video's van één reis (submappen mogen)",
                      "Optioneel: een <code>.gpx</code>-bestand van een horloge of telefoon-app, in dezelfde map"],
            "steps": [
                ("Zet elke reis in een eigen map",
                 """<p>Kopieer of bewaar de foto's en video's van één reis samen in een map. Submappen worden ook doorzocht. JPEG-, PNG-, WebP-, BMP-, TIFF- en HEIC-foto's (iPhone) werken, net als MP4-, MOV-, M4V-, AVI-, MKV- en 3GP-video's (video's hebben FFmpeg nodig, zie <a href="install.html">AlbumMaker installeren</a>).</p>
<p>Heb je een route opgenomen met een horloge of telefoon-app, zet dan het <code>.gpx</code>-bestand in dezelfde map. AlbumMaker vindt het vanzelf en gebruikt het om foto's zonder locatie op de kaart te zetten en je route te tekenen.</p>"""),
                ("Voeg de map toe",
                 """<p>Klik bij <b>Step 1 · Choose your trip folders</b> op <b>Add folders</b> en kies de map. Houd Ctrl (Windows) of Command (Mac), of Shift ingedrukt om er meerdere tegelijk te kiezen. Een map die al in de lijst staat, wordt overgeslagen. Elke rij in de lijst is één reis.</p>"""),
                ("Stel alleen een tijdzone in als het nodig is",
                 """<p>De kolom <b>Time zone</b> zegt <b>Automatic</b>, en voor de meeste reizen is dat goed: AlbumMaker leidt het tijdsverschil af uit je eigen bestanden. Dubbelklik op de cel om een zone zoals <code>Europe/Paris</code> te kiezen, alleen als:</p>
<ul><li>je een GPS-track gebruikt en je camera geen UTC-verschil opslaat (veel losse camera's), of</li>
<li>je video's enkel een UTC-tijd bewaren en deze computer niet in de tijdzone van de reis staat.</li></ul>
<p>Laat het op Automatic staan voor reizen die door meerdere tijdzones gaan.</p>"""),
                ("Voeg zo nodig meer reizen toe",
                 """<p>Elke extra map wordt een extra rij. In de live server verschijnen ze samen op één overzichtspagina, met een kaart per reis en een kaart van alle reizen.</p>"""),
                ("Haal een reis uit de lijst",
                 """<p>Selecteer de rij en klik op <b>Remove</b>. Dat haalt de map alleen uit de lijst; er worden nooit foto's of gegenereerde bestanden verwijderd.</p>"""),
            ],
            "see": "<p>Een rij per reis in de lijst, met de mapnaam en <b>Automatic</b> in de tijdzonekolom. De teller onder de lijst toont hoeveel mappen je toevoegde.</p>",
            "more": """<h3>Wat AlbumMaker met je bestanden doet</h3>
<ul><li>Het leest datums, locaties en cameragegevens uit de bestanden. Titels en verhalen typ je alleen als je dat wilt.</li>
<li>Bestanden zonder bruikbare datum komen op een pagina <b>Unsorted</b>. Datums die er verkeerd uitzien worden gecontroleerd en op dezelfde manier behandeld.</li>
<li>Exacte dubbels worden overgeslagen en het videofragment van een Live Photo wordt aan de foto gekoppeld.</li>
<li>Je originelen worden alleen gelezen. Het enige bestand dat AlbumMaker in je fotomap schrijft is <code>trip_content.json</code>, met je titels, verhalen, bijschriften en keuzes.</li></ul>""",
            "trouble": [
                ("Een rij zegt “Folder not found”",
                 "<p>De map is verplaatst, hernoemd of staat op een schijf die niet is aangesloten. Verwijder de rij en voeg de map opnieuw toe.</p>"),
                ("Veel foto's belanden onder “Unsorted”",
                 "<p>Hun bestanden hebben geen opnamedatum, of een datum die er verkeerd uitziet. Video's hebben zonder FFmpeg helemaal geen datum. Installeer FFmpeg, of lees <a href=\"troubleshooting.html\">Problemen oplossen</a>. In de live server kan je een foto ook zelf een datum geven (zie <a href=\"fix-dates.html\">Datums, plaatsen en volgorde corrigeren</a>).</p>"),
                ("HEIC-foto's van mijn iPhone verschijnen niet (draaien vanuit de broncode)",
                 f"<p>Op Python 3.15 is een extra pakket nodig; de <a href=\"{README}\">README</a> (Engels) legt het uit. De downloadbare app ondersteunt HEIC al.</p>"),
            ],
            "next": ["live-server-story"],
        },
    },
    # ------------------------------------------------------------------ 3
    {
        "slug": "live-server-story", "group": "explore",
        "en": {
            "title": "Start the live server and write your story",
            "summary": "Open your trip in the browser, then add titles, stories, captions and covers.",
            "time": "15 minutes",
            "lead": "The live server turns your folders into a website on your own computer. You edit it right in the page, and everything is saved as you type.",
            "needs": ["One or more trips in the list (see <a href=\"add-trips.html\">Add your photo folders</a>)"],
            "steps": [
                ("Start the server",
                 """<p>In <b>Step 2</b> choose <b>Live server</b>, then click <b>Start live server</b> in <b>Step 3</b>. A <b>Please wait</b> window shows what is happening; the first time can take a while for large trips. Keep AlbumMaker open.</p>"""),
                ("Open your trips",
                 """<p>When the <b>Your trips are ready!</b> window appears, click <b>Open trip site</b>. The site opens in your browser, by default at <code>http://127.0.0.1:8000/</code>. You see a card per trip and a map of all trips. Click a trip to open its homepage: an overview map and a card per day.</p>"""),
                ("Pick a look",
                 """<p>At the bottom of the trip list page, the <b>Template</b> menu switches between Cinema, Journal, Scrapbook and Classic. All four show the same content. The choice is remembered.</p>"""),
                ("Give the trip a title and subtitle",
                 """<p>On the trip's homepage press <b>Edit title &amp; subtitle</b>, type, and save. A new trip starts with the folder's name as its title.</p>"""),
                ("Write the story of a day",
                 """<p>Open a day and press <b>Edit title &amp; description</b>. A day without a title suggests the towns you visited. Write a few paragraphs; separate paragraphs with a blank line. <b>Preview as visitor</b> shows the page the way others will see it, without the editing controls.</p>"""),
                ("Add captions",
                 """<p>Click a photo to open the slideshow, type in the caption box under the photo, and press Enter or click away. Captions also appear under the photos in a printed album, so keep them short.</p>"""),
                ("Choose covers",
                 """<p>In the slideshow, <b>Set as cover</b> makes the photo the card of that day on the trip homepage, and <b>Set trip cover</b> makes it the cover of the whole trip. The trip cover is also the front cover of a printed album.</p>"""),
                ("Hide what is private",
                 """<p><b>Hide</b> keeps a photo from visitors and from any static site; you still see it, dimmed, and <b>Unhide</b> brings it back. Your files are never changed or deleted.</p>"""),
                ("Fix dates, places and order",
                 """<p>A photo on the wrong day, in the wrong place or in the wrong order? Under <b>Info</b> in the slideshow you can correct its date or location, or the clock of the camera that took it, and on a day page you can drag the photos into the order you like. See <a href="fix-dates.html">Fix dates, places and order</a>.</p>"""),
                ("Stop the server when you are done",
                 """<p>Click <b>Stop server</b> (or close AlbumMaker). Nothing needs saving: every change was written to <code>trip_content.json</code> in the trip's photo folder the moment you made it.</p>"""),
            ],
            "see": "<p>A trip homepage with your title, a card per day and an overview map. On a day page you see <b>Edit title &amp; description</b> and <b>Preview as visitor</b> above the story, and a ★ on every photo.</p>",
            "more": """<h3>Show it on other devices at home</h3>
<p>In <b>Options → Live server</b>, switch on <b>Allow other devices on my network to connect</b>. Phones and computers on your Wi-Fi can then open the address shown in the <b>Your trips are ready!</b> window. There is no password, so use this only on a network you trust. Other devices can look but not edit, unless they open the private editing link that the window offers.</p>""",
            "trouble": [
                ("I cannot edit",
                 "<p>Editing is off if <b>Disable all in-page editing</b> is on, or if <b>Only browsers with the editor link can edit</b> is on and you opened the normal address. Open <b>Open editing link (private)</b> from the window, or check these two settings in <b>Options → Live server</b>.</p>"),
                ("The server will not start because the port is in use",
                 "<p>Another program uses port 8000. Choose another number under <b>Port</b> in <b>Options → Live server</b>.</p>"),
                ("The map background is empty",
                 "<p>Map tiles come from the internet the first time you view an area. Once seen, they are kept in the tile cache and work offline.</p>"),
                ("I added photos but they do not show",
                 "<p>Click <b>Look for new photos</b> on the trip's main page. The server reads the folder again; photos it already knows are not read again. Restarting the server works too.</p>"),
            ],
            "next": ["explore", "choose-photos"],
        },
        "nl": {
            "title": "De live server starten en je verhaal schrijven",
            "summary": "Open je reis in de browser en voeg titels, verhalen, bijschriften en omslagen toe.",
            "time": "15 minuten",
            "lead": "De live server maakt van je mappen een website op je eigen computer. Je bewerkt ze rechtstreeks in de pagina en alles wordt bewaard terwijl je typt.",
            "needs": ["Een of meer reizen in de lijst (zie <a href=\"add-trips.html\">Je fotomappen toevoegen</a>)"],
            "steps": [
                ("Start de server",
                 """<p>Kies bij <b>Step 2</b> voor <b>Live server</b> en klik bij <b>Step 3</b> op <b>Start live server</b>. Een venster <b>Please wait</b> toont wat er gebeurt; de eerste keer kan het bij grote reizen even duren. Laat AlbumMaker open staan.</p>"""),
                ("Open je reizen",
                 """<p>Zodra het venster <b>Your trips are ready!</b> verschijnt, klik je op <b>Open trip site</b>. De site opent in je browser, standaard op <code>http://127.0.0.1:8000/</code>. Je ziet een kaart per reis en een kaart van alle reizen. Klik op een reis om de startpagina te openen: een overzichtskaart en een kaart per dag.</p>"""),
                ("Kies een look",
                 """<p>Onderaan de pagina met de reislijst wisselt het menu <b>Template</b> tussen Cinema, Journal, Scrapbook en Classic. Alle vier tonen dezelfde inhoud. Je keuze wordt onthouden.</p>"""),
                ("Geef de reis een titel en een ondertitel",
                 """<p>Druk op de startpagina van de reis op <b>Edit title &amp; subtitle</b>, typ en bewaar. Een nieuwe reis start met de naam van de map als titel.</p>"""),
                ("Schrijf het verhaal van een dag",
                 """<p>Open een dag en druk op <b>Edit title &amp; description</b>. Een dag zonder titel stelt de plaatsen voor die je bezocht. Schrijf een paar alinea's; scheid alinea's met een lege regel. <b>Preview as visitor</b> toont de pagina zoals anderen ze zullen zien, zonder de bewerkknoppen.</p>"""),
                ("Voeg bijschriften toe",
                 """<p>Klik op een foto om de slideshow te openen, typ in het bijschriftvak onder de foto en druk op Enter of klik ergens anders. Bijschriften staan ook onder de foto's in een gedrukt album, dus hou ze kort.</p>"""),
                ("Kies omslagen",
                 """<p>In de slideshow maakt <b>Set as cover</b> van de foto de kaart van die dag op de startpagina van de reis, en <b>Set trip cover</b> maakt er het omslag van de hele reis van. Het reisomslag is ook de voorkant van een gedrukt album.</p>"""),
                ("Verberg wat privé is",
                 """<p><b>Hide</b> houdt een foto weg van bezoekers en van elke statische site; jij ziet ze nog wel, gedimd, en <b>Unhide</b> haalt ze terug. Je bestanden worden nooit gewijzigd of verwijderd.</p>"""),
                ("Datums, plaatsen en volgorde corrigeren",
                 """<p>Een foto op de verkeerde dag, op de verkeerde plaats of in de verkeerde volgorde? Onder <b>Info</b> in de slideshow corrigeer je haar datum of plaats, of de klok van de camera die ze nam, en op een dagpagina sleep je de foto's in de volgorde die je wil. Zie <a href="fix-dates.html">Datums, plaatsen en volgorde corrigeren</a>.</p>"""),
                ("Stop de server als je klaar bent",
                 """<p>Klik op <b>Stop server</b> (of sluit AlbumMaker). Er hoeft niets bewaard te worden: elke wijziging werd meteen weggeschreven naar <code>trip_content.json</code> in de fotomap van de reis.</p>"""),
            ],
            "see": "<p>Een startpagina van de reis met je titel, een kaart per dag en een overzichtskaart. Op een dagpagina zie je <b>Edit title &amp; description</b> en <b>Preview as visitor</b> boven het verhaal, en een ★ op elke foto.</p>",
            "more": """<h3>Toon het op andere toestellen thuis</h3>
<p>Zet in <b>Options → Live server</b> de optie <b>Allow other devices on my network to connect</b> aan. Telefoons en computers op je wifi kunnen dan het adres openen dat in het venster <b>Your trips are ready!</b> staat. Er is geen wachtwoord, dus gebruik dit alleen op een netwerk dat je vertrouwt. Andere toestellen kunnen kijken maar niet bewerken, tenzij ze de privé-bewerkingslink openen die het venster aanbiedt.</p>""",
            "trouble": [
                ("Ik kan niet bewerken",
                 "<p>Bewerken staat uit als <b>Disable all in-page editing</b> aan staat, of als <b>Only browsers with the editor link can edit</b> aan staat en je het gewone adres opende. Open <b>Open editing link (private)</b> in het venster, of controleer deze twee opties in <b>Options → Live server</b>.</p>"),
                ("De server start niet omdat de poort in gebruik is",
                 "<p>Een ander programma gebruikt poort 8000. Kies een ander nummer bij <b>Port</b> in <b>Options → Live server</b>.</p>"),
                ("De kaartachtergrond is leeg",
                 "<p>Kaarttegels komen van het internet de eerste keer dat je een gebied bekijkt. Eens gezien, worden ze in de tegelcache bewaard en werken ze offline.</p>"),
                ("Ik heb foto's toegevoegd maar ze verschijnen niet",
                 "<p>Klik op <b>Look for new photos</b> op de hoofdpagina van de reis. De server leest de map opnieuw; foto's die hij al kent, leest hij niet nog eens. De server opnieuw starten kan ook.</p>"),
            ],
            "next": ["explore", "choose-photos"],
        },
    },
    # ------------------------------------------------------------------ 4
    {
        "slug": "explore", "group": "explore",
        "en": {
            "title": "Explore your trip",
            "summary": "Galleries, the slideshow, the details panel, maps and keyboard shortcuts.",
            "time": "10 minutes",
            "lead": "Everything you see in the browser works the same on the live server and on a shared static site. Here is how to get around.",
            "needs": ["A running live server, or a static site (see <a href=\"live-server-story.html\">Start the live server</a>)"],
            "steps": [
                ("Move from trip to day",
                 """<p>The trip list shows a card per trip and a map of all trips. Click a card or a point on the map to open a trip. A trip's homepage has an overview map and a card per day; click a card to open the day. Files without a usable date are on the <b>Unsorted</b> page.</p>"""),
                ("Read a day page",
                 """<p>A day page has the story, a route map and the photos. Press <kbd>←</kbd> or <kbd>→</kbd> to go to the previous or next day, and <kbd>Esc</kbd> to go back to the trip homepage.</p><p>The map can also show the distance, the metres climbed and the metres descended. That is off by default; turn on <b>Show distance on maps</b>, <b>Show climbing on maps</b> or <b>Show descent on maps</b> in the desktop app's options. Climbing and descent need a GPX track with elevations.</p>"""),
                ("Change the size of cards and thumbnails",
                 """<p>The <b>Card size</b> and <b>Thumbnail size</b> buttons (<b>S</b>, <b>M</b>, <b>L</b>, <b>XL</b>) make them smaller or bigger. Your browser remembers the choice.</p>"""),
                ("Open the slideshow",
                 """<p>Click a photo to open it full-screen. Use <kbd>←</kbd> and <kbd>→</kbd> to step through the photos. <b>Play</b> (or <kbd>Space</kbd>) advances by itself, and the speed button next to it sets the time per photo. Zoom with <kbd>+</kbd>, <kbd>-</kbd> and <kbd>0</kbd>. <kbd>F</kbd> switches to true full-screen.</p>"""),
                ("Add a slow pan and zoom",
                 """<p>The <b>Ken Burns</b> button (or <kbd>K</kbd>) gives each photo a slow pan and zoom while the slideshow plays. It is off by default, skips videos and stops when you zoom by hand.</p>"""),
                ("Open the details panel",
                 """<p>Press <kbd>I</kbd> in the slideshow to see camera settings, the place, a small map of where the photo was taken and a link to download the original file. Photos with a Live Photo clip have a <b>Live</b> button (<kbd>L</kbd>) that plays the clip. While you edit, the panel also has a <b>Correct</b> section for the date and the location (see <a href="fix-dates.html">Fix dates, places and order</a>).</p>"""),
                ("Look at favourites only",
                 """<p>Once photos are marked with ★, the <b>★ Favorites</b> button above the thumbnails shows only those, and the slideshow then steps through favourites only.</p>"""),
                ("Link to one photo",
                 """<p>Opening a photo adds <code>#p=…</code> to the address. Copy the address to share a link that opens that very photo. The browser's Back button closes the viewer.</p>"""),
                ("Try another look",
                 """<p>On the live server, the <b>Template</b> menu at the bottom of the trip list switches between <b>Cinema</b>, <b>Journal</b>, <b>Scrapbook</b> and <b>Classic</b>. On the product page you can open the same sample trip in each look.</p>"""),
            ],
            "see": "<p>A slideshow with the photo large in the middle, the caption below it and the buttons for play, speed, details and close. Press <kbd>I</kbd> and the details panel slides in.</p>",
            "more": """<h3>Keyboard shortcuts</h3>
<table>
<tr><th>Where</th><th>Key</th><th>What it does</th></tr>
<tr><td>Day page</td><td><kbd>←</kbd> <kbd>→</kbd></td><td>Previous / next day</td></tr>
<tr><td>Day page</td><td><kbd>Esc</kbd></td><td>Back to the trip homepage (closes anything open first)</td></tr>
<tr><td>Slideshow</td><td><kbd>←</kbd> <kbd>→</kbd></td><td>Previous / next photo</td></tr>
<tr><td>Slideshow</td><td><kbd>Space</kbd></td><td>Play / pause</td></tr>
<tr><td>Slideshow</td><td><kbd>+</kbd> <kbd>-</kbd> <kbd>0</kbd></td><td>Zoom in / out / reset</td></tr>
<tr><td>Slideshow</td><td><kbd>I</kbd></td><td>Details panel</td></tr>
<tr><td>Slideshow</td><td><kbd>F</kbd></td><td>True full-screen</td></tr>
<tr><td>Slideshow</td><td><kbd>K</kbd></td><td>Ken Burns on / off</td></tr>
<tr><td>Slideshow</td><td><kbd>L</kbd></td><td>Play a Live Photo's clip</td></tr>
<tr><td>Slideshow, editing</td><td><kbd>S</kbd> <kbd>P</kbd> <kbd>D</kbd> <kbd>N</kbd></td><td>Favourite / full page / spread / keep ordinary</td></tr>
<tr><td>Day page, editing</td><td><kbd>Alt</kbd>+<kbd>←</kbd> <kbd>Alt</kbd>+<kbd>→</kbd></td><td>Move the selected photo one place earlier / later</td></tr>
<tr><td>Slideshow</td><td><kbd>Esc</kbd></td><td>Close the details panel, then the viewer</td></tr>
</table>
<p>Shortcuts are off while you type in a caption or title box.</p>""",
            "trouble": [
                ("A video shows a grey placeholder",
                 "<p>Video previews need FFmpeg. Install it (see <a href=\"install.html\">Install AlbumMaker</a>); the previews are made the next time you start the server.</p>"),
                ("The maps show “Access blocked” or only an outline",
                 "<p>That happens when a static site is opened straight from disk. See <a href=\"share-site.html\">Share your trip</a>.</p>"),
            ],
            "next": ["fix-dates", "choose-photos"],
        },
        "nl": {
            "title": "Je reis verkennen",
            "summary": "Galerijen, de slideshow, het infopaneel, kaarten en sneltoetsen.",
            "time": "10 minuten",
            "lead": "Alles wat je in de browser ziet werkt hetzelfde op de live server en op een gedeelde statische site. Zo vind je je weg.",
            "needs": ["Een draaiende live server, of een statische site (zie <a href=\"live-server-story.html\">De live server starten</a>)"],
            "steps": [
                ("Ga van reis naar dag",
                 """<p>De reislijst toont een kaart per reis en een kaart van alle reizen. Klik op een kaart of een punt op de kaart om een reis te openen. De startpagina van een reis heeft een overzichtskaart en een kaart per dag; klik op een kaart om de dag te openen. Bestanden zonder bruikbare datum staan op de pagina <b>Unsorted</b>.</p>"""),
                ("Lees een dagpagina",
                 """<p>Een dagpagina heeft het verhaal, een routekaart en de foto's. Druk op <kbd>←</kbd> of <kbd>→</kbd> voor de vorige of volgende dag en op <kbd>Esc</kbd> om terug te gaan naar de startpagina van de reis.</p><p>De kaart kan ook de afstand, de gestegen meters en de gedaalde meters tonen. Dat staat standaard uit; zet <b>Show distance on maps</b>, <b>Show climbing on maps</b> of <b>Show descent on maps</b> aan in de opties van de desktop-app. Stijgen en dalen hebben een GPX-track met hoogtegegevens nodig.</p>"""),
                ("Wijzig de grootte van kaarten en miniaturen",
                 """<p>De knoppen <b>Card size</b> en <b>Thumbnail size</b> (<b>S</b>, <b>M</b>, <b>L</b>, <b>XL</b>) maken ze kleiner of groter. Je browser onthoudt de keuze.</p>"""),
                ("Open de slideshow",
                 """<p>Klik op een foto om ze schermvullend te openen. Met <kbd>←</kbd> en <kbd>→</kbd> blader je door de foto's. <b>Play</b> (of <kbd>Space</kbd>) gaat vanzelf verder en de snelheidsknop ernaast bepaalt de tijd per foto. Zoom met <kbd>+</kbd>, <kbd>-</kbd> en <kbd>0</kbd>. <kbd>F</kbd> schakelt naar echt volledig scherm.</p>"""),
                ("Voeg een trage pan en zoom toe",
                 """<p>De knop <b>Ken Burns</b> (of <kbd>K</kbd>) geeft elke foto een trage pan en zoom terwijl de slideshow speelt. Standaard staat het uit, video's worden overgeslagen en het stopt als je zelf zoomt.</p>"""),
                ("Open het infopaneel",
                 """<p>Druk in de slideshow op <kbd>I</kbd> voor camera-instellingen, de plaats, een kleine kaart van waar de foto genomen is en een link om het origineel te downloaden. Foto's met een Live Photo-fragment hebben een knop <b>Live</b> (<kbd>L</kbd>) die het fragment afspeelt. Terwijl je bewerkt, heeft het paneel ook een deel <b>Correct</b> voor de datum en de plaats (zie <a href="fix-dates.html">Datums, plaatsen en volgorde corrigeren</a>).</p>"""),
                ("Bekijk enkel de favorieten",
                 """<p>Zodra foto's een ★ hebben, toont de knop <b>★ Favorites</b> boven de miniaturen alleen die foto's, en de slideshow loopt dan enkel door de favorieten.</p>"""),
                ("Link naar één foto",
                 """<p>Een foto openen voegt <code>#p=…</code> toe aan het adres. Kopieer het adres om een link te delen die precies die foto opent. De Terug-knop van de browser sluit de viewer.</p>"""),
                ("Probeer een andere look",
                 """<p>Op de live server wisselt het menu <b>Template</b> onderaan de reislijst tussen <b>Cinema</b>, <b>Journal</b>, <b>Scrapbook</b> en <b>Classic</b>. Op de productpagina kan je dezelfde voorbeeldreis in elke look openen.</p>"""),
            ],
            "see": "<p>Een slideshow met de foto groot in het midden, het bijschrift eronder en de knoppen voor afspelen, snelheid, details en sluiten. Druk op <kbd>I</kbd> en het infopaneel schuift in beeld.</p>",
            "more": """<h3>Sneltoetsen</h3>
<table>
<tr><th>Waar</th><th>Toets</th><th>Wat het doet</th></tr>
<tr><td>Dagpagina</td><td><kbd>←</kbd> <kbd>→</kbd></td><td>Vorige / volgende dag</td></tr>
<tr><td>Dagpagina</td><td><kbd>Esc</kbd></td><td>Terug naar de startpagina van de reis (sluit eerst wat open staat)</td></tr>
<tr><td>Slideshow</td><td><kbd>←</kbd> <kbd>→</kbd></td><td>Vorige / volgende foto</td></tr>
<tr><td>Slideshow</td><td><kbd>Space</kbd></td><td>Afspelen / pauzeren</td></tr>
<tr><td>Slideshow</td><td><kbd>+</kbd> <kbd>-</kbd> <kbd>0</kbd></td><td>In- / uitzoomen / terugzetten</td></tr>
<tr><td>Slideshow</td><td><kbd>I</kbd></td><td>Infopaneel</td></tr>
<tr><td>Slideshow</td><td><kbd>F</kbd></td><td>Echt volledig scherm</td></tr>
<tr><td>Slideshow</td><td><kbd>K</kbd></td><td>Ken Burns aan / uit</td></tr>
<tr><td>Slideshow</td><td><kbd>L</kbd></td><td>Live Photo-fragment afspelen</td></tr>
<tr><td>Slideshow, bewerken</td><td><kbd>S</kbd> <kbd>P</kbd> <kbd>D</kbd> <kbd>N</kbd></td><td>Favoriet / volledige pagina / dubbele pagina / gewoon houden</td></tr>
<tr><td>Dagpagina, bewerken</td><td><kbd>Alt</kbd>+<kbd>←</kbd> <kbd>Alt</kbd>+<kbd>→</kbd></td><td>Verplaats de geselecteerde foto één plaats naar voren / achteren</td></tr>
<tr><td>Slideshow</td><td><kbd>Esc</kbd></td><td>Sluit het infopaneel, daarna de viewer</td></tr>
</table>
<p>Sneltoetsen staan uit terwijl je in een bijschrift- of titelvak typt.</p>""",
            "trouble": [
                ("Een video toont een grijze plaatshouder",
                 "<p>Videovoorbeelden hebben FFmpeg nodig. Installeer het (zie <a href=\"install.html\">AlbumMaker installeren</a>); de voorbeelden worden gemaakt zodra je de server opnieuw start.</p>"),
                ("De kaarten tonen “Access blocked” of enkel een omtrek",
                 "<p>Dat gebeurt als een statische site rechtstreeks vanaf schijf wordt geopend. Zie <a href=\"share-site.html\">Je reis delen</a>.</p>"),
            ],
            "next": ["fix-dates", "choose-photos"],
        },
    },
    # ------------------------------------------------------------------ 4b
    {
        "slug": "fix-dates", "group": "explore",
        "en": {
            "title": "Fix dates, places and order",
            "summary": "Correct a camera whose clock was wrong, move a photo to the right day or place, and choose the order of a day.",
            "time": "10 minutes",
            "lead": "Photos land on a day, in an order and on a map by the time and place stored in them. When that is wrong, you correct it in the page. Your photo files are never changed: the corrections are kept in <code>trip_content.json</code>.",
            "needs": ["The live server running with editing allowed (see <a href=\"live-server-story.html\">Start the live server</a>)"],
            "steps": [
                ("Fix a camera whose clock was wrong",
                 """<p>A camera that was never set to local time puts its photos on the wrong day, between the wrong phone photos, or in the wrong place on a GPS track. Open one of its photos, press <kbd>I</kbd> (or <b>Info</b>) and look under <b>Correct</b>. In <b>Taken on (local time)</b>, type when the photo was really taken; a phone photo of the same moment tells you. Then click <b>Shift all photos from …</b>: every photo from that camera moves by the same amount, and the page reloads with the photo on its right day.</p>"""),
                ("Check or change the camera clocks",
                 """<p>On the trip's homepage, <b>Camera clocks</b> lists the cameras of the trip with their correction. Type how much a clock was behind (<code>+1:03:00</code>) or ahead (<code>-0:00:40</code>), or <code>+2d 0:00:00</code> for days. Empty the box to remove a correction, then click <b>Save</b>.</p>"""),
                ("Give one photo another date",
                 """<p>Under <b>Correct</b>, type the date and time and click <b>Set for this photo</b>. Only that photo moves. This is also how a file on the <b>Unsorted</b> page gets a day. <b>Use the file’s date</b> undoes it.</p>"""),
                ("Put a photo on the map",
                 """<p>Under <b>Correct</b>, click <b>Set on the map</b>, then click the small map where the photo was taken; scroll to zoom. Click <b>Save this location</b>. It wins over the photo’s own GPS and the GPX track. <b>Remove location set by hand</b> undoes it.</p>"""),
                ("Choose the order of a day’s photos",
                 """<p>On a day page, drag a thumbnail onto another; the gold line shows where it goes. With the keyboard, press <kbd>Tab</kbd> until the thumbnail is selected and press <kbd>Alt</kbd>+<kbd>←</kbd> or <kbd>Alt</kbd>+<kbd>→</kbd>. The order is used for visitors, on a static site and in the print album. <b>Back to time order</b> next to <b>★ Favorites</b> undoes it. The route on the map keeps following the time the photos were taken.</p>"""),
                ("Add photos while the server runs",
                 """<p>Copied more photos or a GPX track into the folder? Click <b>Look for new photos</b> on the trip’s homepage. New, changed and removed files show up without a restart, and photos the server already knows are not read again.</p>"""),
            ],
            "see": "<p>Under <b>Info</b>, a <b>Correct</b> section with a date box and buttons for the date and the location. On the trip's homepage, <b>Look for new photos</b> and <b>Camera clocks</b> next to <b>Edit title &amp; subtitle</b>.</p>",
            "more": """<h3>Good to know</h3>
<ul><li>A camera is known by its make and model, as <b>Info</b> shows it. Two cameras of the same model (yours and a friend’s) are shifted together; give the photos of the other one their date one by one.</li>
<li>Videos are not shifted with their camera: most cameras do not record their name in a video. Give a video its date with <b>Set for this photo</b>.</li>
<li>Typed times are local clock time where the photo was taken. The time zone stored in a corrected photo is ignored, and the one the other photos of that day state is used.</li>
<li>Everything is kept in <code>trip_content.json</code>, so it is in your backup and used by <code>generate_site</code> and the print album.</li></ul>""",
            "trouble": [
                ("There is no Shift all photos button",
                 "<p>The photo has no camera name: a video, a scan, or a copy exported by an editing app. Use <b>Set for this photo</b> instead.</p>"),
                ("Other photos moved too",
                 "<p>They have the same camera make and model. Open <b>Camera clocks</b> to check the correction, and give the photos that should not move their own date with <b>Set for this photo</b>.</p>"),
                ("I do not see the Correct section or the buttons",
                 "<p>They only show while you are editing on the live server. A static site or <b>Preview as visitor</b> does not have them.</p>"),
            ],
            "next": ["choose-photos"],
        },
        "nl": {
            "title": "Datums, plaatsen en volgorde corrigeren",
            "summary": "Corrigeer een camera waarvan de klok verkeerd stond, zet een foto op de juiste dag of plaats, en kies de volgorde van een dag.",
            "time": "10 minuten",
            "lead": "Foto's komen op een dag, in een volgorde en op de kaart terecht volgens het tijdstip en de plaats die erin bewaard zijn. Klopt dat niet, dan corrigeer je het in de pagina. Je fotobestanden worden nooit gewijzigd: de correcties staan in <code>trip_content.json</code>.",
            "needs": ["De live server draait en bewerken is toegestaan (zie <a href=\"live-server-story.html\">De live server starten</a>)"],
            "steps": [
                ("Corrigeer een camera waarvan de klok verkeerd stond",
                 """<p>Een camera die nooit op de lokale tijd gezet werd, zet haar foto's op de verkeerde dag, tussen de verkeerde gsm-foto's, of op de verkeerde plaats van een GPS-track. Open een van haar foto's, druk op <kbd>I</kbd> (of <b>Info</b>) en kijk onder <b>Correct</b>. Typ in <b>Taken on (local time)</b> wanneer de foto echt genomen is; een gsm-foto van hetzelfde moment vertelt het je. Klik dan op <b>Shift all photos from …</b>: elke foto van die camera schuift evenveel op, en de pagina laadt opnieuw met de foto op de juiste dag.</p>"""),
                ("Bekijk of wijzig de cameraklokken",
                 """<p>Op de startpagina van de reis toont <b>Camera clocks</b> de camera's van de reis met hun correctie. Typ hoeveel een klok achterliep (<code>+1:03:00</code>) of voorliep (<code>-0:00:40</code>), of <code>+2d 0:00:00</code> voor dagen. Maak het vak leeg om een correctie te verwijderen en klik op <b>Save</b>.</p>"""),
                ("Geef één foto een andere datum",
                 """<p>Typ onder <b>Correct</b> de datum en het uur en klik op <b>Set for this photo</b>. Alleen die foto verhuist. Zo krijgt ook een bestand op de pagina <b>Unsorted</b> een dag. <b>Use the file’s date</b> maakt het ongedaan.</p>"""),
                ("Zet een foto op de kaart",
                 """<p>Klik onder <b>Correct</b> op <b>Set on the map</b> en klik dan op het kaartje waar de foto genomen is; scrol om te zoomen. Klik op <b>Save this location</b>. Dat gaat voor op de eigen GPS van de foto en op de GPX-track. <b>Remove location set by hand</b> maakt het ongedaan.</p>"""),
                ("Kies de volgorde van de foto's van een dag",
                 """<p>Sleep op een dagpagina een miniatuur op een andere; de gouden lijn toont waar ze komt. Met het toetsenbord druk je op <kbd>Tab</kbd> tot de miniatuur geselecteerd is en druk je op <kbd>Alt</kbd>+<kbd>←</kbd> of <kbd>Alt</kbd>+<kbd>→</kbd>. De volgorde geldt voor bezoekers, op een statische site en in het fotoboek. <b>Back to time order</b> naast <b>★ Favorites</b> maakt het ongedaan. De route op de kaart blijft het tijdstip van de foto's volgen.</p>"""),
                ("Voeg foto's toe terwijl de server draait",
                 """<p>Meer foto's of een GPX-track in de map gezet? Klik op <b>Look for new photos</b> op de startpagina van de reis. Nieuwe, gewijzigde en verwijderde bestanden verschijnen zonder herstart, en foto's die de server al kent, leest hij niet opnieuw.</p>"""),
            ],
            "see": "<p>Onder <b>Info</b> een deel <b>Correct</b> met een datumvak en knoppen voor de datum en de plaats. Op de startpagina van de reis <b>Look for new photos</b> en <b>Camera clocks</b> naast <b>Edit title &amp; subtitle</b>.</p>",
            "more": """<h3>Goed om te weten</h3>
<ul><li>Een camera wordt herkend aan merk en model, zoals <b>Info</b> ze toont. Twee camera's van hetzelfde model (de jouwe en die van een vriend) schuiven samen op; geef de foto's van de andere dan één voor één hun datum.</li>
<li>Video's schuiven niet mee met hun camera: de meeste camera's zetten hun naam niet in een video. Geef een video zijn datum met <b>Set for this photo</b>.</li>
<li>Getypte tijden zijn de lokale kloktijd waar de foto genomen is. De tijdzone die in een gecorrigeerde foto staat, wordt genegeerd; die van de andere foto's van die dag wordt gebruikt.</li>
<li>Alles staat in <code>trip_content.json</code>, dus het zit in je back-up en <code>generate_site</code> en het fotoboek gebruiken het ook.</li></ul>""",
            "trouble": [
                ("Er is geen knop Shift all photos",
                 "<p>De foto heeft geen cameranaam: een video, een scan, of een kopie uit een fotobewerkingsprogramma. Gebruik dan <b>Set for this photo</b>.</p>"),
                ("Er zijn ook andere foto's verschoven",
                 "<p>Ze hebben hetzelfde cameramerk en -model. Controleer de correctie in <b>Camera clocks</b>, en geef de foto's die niet mogen verschuiven hun eigen datum met <b>Set for this photo</b>.</p>"),
                ("Ik zie het deel Correct of de knoppen niet",
                 "<p>Ze verschijnen alleen terwijl je bewerkt op de live server. Een statische site of <b>Preview as visitor</b> heeft ze niet.</p>"),
            ],
            "next": ["choose-photos"],
        },
    },
    # ------------------------------------------------------------------ 5
    {
        "slug": "choose-photos", "group": "print",
        "en": {
            "title": "Choose photos for your book",
            "summary": "Mark favourites, pick a book, and decide which photos get a page or a double page.",
            "time": "20 minutes",
            "lead": "A printed album is made from your favourite photos. In the editor you pick them, choose the book, and give special photos a page of their own or a double page, with a counter that shows how the book is taking shape.",
            "needs": ["The live server running with editing allowed (see <a href=\"live-server-story.html\">Start the live server</a>)"],
            "steps": [
                ("Mark your favourites",
                 """<p>On a day page, click the ☆ on a thumbnail, or press <kbd>S</kbd> in the slideshow. The star turns solid. Only visible favourite photos go in the album; hidden photos and videos are left out. The <b>★ Favorites</b> button shows only your favourites.</p>"""),
                ("Watch the page counter",
                 """<p>Next to the favourites filter, a line shows how many favourites the whole trip has and about how many pages they make, for example <em>42 favourites → about 8–43 pages</em>. It is a range because the exact layout is decided at export. It turns amber when you have too few photos for any book (blank lined pages would be added) or too many for any print service.</p>"""),
                ("Choose the book",
                 """<p>The <b>Print album</b> panel next to the counter has four choices:</p>
<ul><li><b>Print album:</b> the print service. Fotofabriek and CEWE are marked <b>(PDF)</b>: they get print-ready PDFs. Albelli and smartphoto get page images for their online editor.</li>
<li><b>Book:</b> the size and cover, grouped as hardcover, softcover, layflat or spiral and ordered from small to large.</li>
<li><b>Panoramas across two pages:</b> how readily a wide panorama runs across both pages of a double page (Never, Few, Some, Many).</li>
<li><b>Let other photos share the page of a highlighted photo:</b> on by default. A photo you mark <b>Full page</b> or <b>Spread</b> stays the highlight, but other photos may fill the space it leaves. Turn it off to print such photos alone.</li>
<li><b>Reorder photos to avoid blank pages:</b> on by default. A <b>Spread</b> photo must start on a left page. When that would leave a blank page, up to two other photos from the same day may swap places with it. Turn it off to keep the photos in the order of the day pages: time order, or the order you chose (see <a href="fix-dates.html">Fix dates, places and order</a>).</li></ul>
<p>The choice is saved with the trip. Once a book is chosen the counter uses its own limits, for example <em>34 favourites → about 7–35 pages · this book takes 24–140</em>, and warns precisely.</p>"""),
                ("Highlight special photos, and keep others ordinary",
                 """<p>Under the star of every favourite are three small buttons. <b>Full page</b> (<kbd>P</kbd>) makes the photo the highlight of a page. <b>Spread</b> (<kbd>D</kbd>) makes it the highlight of two facing pages; the fold runs through the photo, so choose it for wide panoramas. Photos are never cropped.</p>
<p>A highlight keeps most of its size and stays clearly the biggest photo. If it leaves room, and <b>Let other photos share the page of a highlighted photo</b> is on, one or two smaller photos fill the space, so the highlight need not be centred. If it fills its page, it stays alone. <b>Keep ordinary</b> (<kbd>N</kbd>) is the opposite: the photo never gets a page or a double page of its own, and it never runs across the fold, unless the pages around it leave no other photo to share it. The export note lists such photos; <b>Let other photos share the page of a highlighted photo</b> often avoids it.</p>
<p>A photo has only one of the three, and clicking the active button clears it. They only work on visible favourites, and the buttons next to <b>★ Favorites</b> count and show the marked photos. When you export, the export note says which highlights share a page.</p>"""),
                ("Let the rest arrange itself",
                 """<p>All other favourites are arranged automatically: side by side or stacked so that every page has straight edges, with captions in a strip under each photo. Wide panoramas can run across two pages by themselves, depending on your panorama setting.</p>"""),
                ("Add stories and captions",
                 """<p>A day with a story gets its own page, with the route map beside the text. Captions go under the photos; a caption that does not fit moves to a notes page, so shorter captions give a cleaner book.</p>"""),
                ("Choose the cover",
                 """<p>Open a photo and press <b>Set trip cover</b>. That photo is the front cover of the book. Until you choose one, a hint next to the counter says that the first photo is used.</p>"""),
            ],
            "see": "<p>A line of text next to the favourites filter, such as “34 favourites → about 7–35 pages”, a <b>Print album</b> panel with three drop-down menus and a checkbox, and gold <b>Full page</b> / <b>Spread</b> / <b>Keep ordinary</b> icons on the photos you marked.</p>",
            "more": """<h3>Tips</h3>
<ul><li>Photos with a low resolution print soft. The export warns about photos below 200 DPI; a big photo on a full page needs more pixels than a small one in a collage.</li>
<li>Days with GPS data get route maps in the book. Maps are drawn from online map data when you export, so you need internet then.</li>
<li>A double page always starts on a left page. If the pages before it would put it on a right page, AlbumMaker rearranges earlier photos and, only if needed, adds one blank lined page. The export tells you.</li></ul>""",
            "trouble": [
                ("The Full page, Spread and Keep ordinary buttons are greyed out",
                 "<p>They only work on a photo that is a visible favourite. Mark it with ★ first; hidden photos and videos cannot have a layout.</p>"),
                ("The counter says I have too few photos",
                 "<p>That is a hint, not an error. Books have a minimum number of pages, and the export fills the gap with blank lined pages for notes. Add favourites if you would rather have photos there.</p>"),
                ("I do not see the Print album panel or the counter",
                 "<p>They only show while you are editing, on a day page of the live server. A static site or the visitor preview does not have them.</p>"),
                ("The export says the album needs more pages than the book takes",
                 "<p>See <a href=\"troubleshooting.html\">Troubleshooting</a>: AlbumMaker first tries fewer panorama double pages by itself, then lists books that really fit.</p>"),
            ],
            "next": ["make-book"],
        },
        "nl": {
            "title": "Foto's kiezen voor je boek",
            "summary": "Markeer favorieten, kies een boek en bepaal welke foto's een pagina of dubbele pagina krijgen.",
            "time": "20 minuten",
            "lead": "Een gedrukt album wordt gemaakt van je favoriete foto's. In de editor kies je ze, kies je het boek en geef je bijzondere foto's een eigen pagina of een dubbele pagina, met een teller die toont hoe het boek vorm krijgt.",
            "needs": ["De live server draait met bewerken toegestaan (zie <a href=\"live-server-story.html\">De live server starten</a>)"],
            "steps": [
                ("Markeer je favorieten",
                 """<p>Klik op een dagpagina op de ☆ op een miniatuur, of druk in de slideshow op <kbd>S</kbd>. De ster wordt gevuld. Enkel zichtbare favoriete foto's komen in het album; verborgen foto's en video's blijven eruit. De knop <b>★ Favorites</b> toont alleen je favorieten.</p>"""),
                ("Hou de paginateller in het oog",
                 """<p>Naast de favorietenfilter toont een regel hoeveel favorieten de hele reis heeft en ongeveer hoeveel pagina's ze vullen, bijvoorbeeld <em>42 favourites → about 8–43 pages</em>. Het is een bereik, omdat de exacte indeling pas bij het exporteren wordt bepaald. De regel wordt oranje als je te weinig foto's hebt voor eender welk boek (er zouden lege gelijnde pagina's bijkomen) of te veel voor eender welke drukdienst.</p>"""),
                ("Kies het boek",
                 """<p>Het paneel <b>Print album</b> naast de teller heeft vier keuzes:</p>
<ul><li><b>Print album:</b> de drukdienst. Fotofabriek en CEWE zijn gemarkeerd met <b>(PDF)</b>: zij krijgen drukklare pdf's. Albelli en smartphoto krijgen pagina-afbeeldingen voor hun online editor.</li>
<li><b>Book:</b> het formaat en de kaft, gegroepeerd als hardcover, softcover, vlakliggend (layflat) of spiraal en gesorteerd van klein naar groot.</li>
<li><b>Panoramas across two pages:</b> hoe vlot een breed panorama over beide pagina's van een dubbele pagina loopt (Never, Few, Some, Many).</li>
<li><b>Let other photos share the page of a highlighted photo:</b> standaard aan. Een foto die je markeert als <b>Full page</b> of <b>Spread</b> blijft de blikvanger, maar andere foto's mogen de ruimte opvullen die ze overlaat. Zet het uit om zulke foto's alleen af te drukken.</li>
<li><b>Reorder photos to avoid blank pages:</b> standaard aan. Een <b>Spread</b>-foto moet op een linkerpagina beginnen. Zou dat een lege pagina geven, dan mogen tot twee andere foto's van dezelfde dag ermee van plaats wisselen. Zet het uit om de foto's in de volgorde van de dagpagina's te houden: tijdsvolgorde, of de volgorde die je koos (zie <a href="fix-dates.html">Datums, plaatsen en volgorde corrigeren</a>).</li></ul>
<p>De keuze wordt bij de reis bewaard. Zodra een boek gekozen is, gebruikt de teller de eigen grenzen ervan, bijvoorbeeld <em>34 favourites → about 7–35 pages · this book takes 24–140</em>, en waarschuwt hij precies.</p>"""),
                ("Licht bijzondere foto's uit en hou andere gewoon",
                 """<p>Onder de ster van elke favoriet staan drie kleine knoppen. <b>Full page</b> (<kbd>P</kbd>) maakt van de foto de blikvanger van een pagina. <b>Spread</b> (<kbd>D</kbd>) maakt ze de blikvanger van twee tegenover elkaar liggende pagina's; de vouw loopt dan door de foto, dus kies dit voor brede panorama's. Foto's worden nooit bijgesneden.</p>
<p>Een blikvanger behoudt het grootste deel van haar formaat en blijft duidelijk de grootste foto. Laat ze ruimte over, en staat <b>Let other photos share the page of a highlighted photo</b> aan, dan vullen een of twee kleinere foto's die ruimte op, zodat de blikvanger niet gecentreerd hoeft te staan. Vult ze haar pagina, dan blijft ze alleen. <b>Keep ordinary</b> (<kbd>N</kbd>) is het omgekeerde: de foto krijgt nooit een eigen pagina of dubbele pagina en loopt nooit over de vouw, tenzij de pagina's eromheen geen andere foto overlaten om de pagina mee te delen. De exportnotitie toont zulke foto's; <b>Let other photos share the page of a highlighted photo</b> helpt vaak.</p>
<p>Een foto heeft maar één van de drie en klikken op de actieve knop wist ze. Ze werken alleen bij zichtbare favorieten, en de knoppen naast <b>★ Favorites</b> tellen en tonen de gemarkeerde foto's. Bij het exporteren meldt de exportnota welke blikvangers een pagina delen.</p>"""),
                ("Laat de rest zichzelf schikken",
                 """<p>Alle andere favorieten worden automatisch geschikt: naast elkaar of gestapeld zodat elke pagina rechte randen heeft, met bijschriften in een strook onder elke foto. Brede panorama's kunnen vanzelf over twee pagina's lopen, afhankelijk van je panoramainstelling.</p>"""),
                ("Voeg verhalen en bijschriften toe",
                 """<p>Een dag met een verhaal krijgt een eigen pagina, met de routekaart naast de tekst. Bijschriften komen onder de foto's; een bijschrift dat niet past verhuist naar een notitiepagina, dus kortere bijschriften geven een properder boek.</p>"""),
                ("Kies het omslag",
                 """<p>Open een foto en druk op <b>Set trip cover</b>. Die foto wordt de voorkant van het boek. Zolang je er geen koos, zegt een hint naast de teller dat de eerste foto wordt gebruikt.</p>"""),
            ],
            "see": "<p>Een regel tekst naast de favorietenfilter, zoals “34 favourites → about 7–35 pages”, een paneel <b>Print album</b> met drie keuzelijsten en een selectievakje, en gouden pictogrammen <b>Full page</b> / <b>Spread</b> / <b>Keep ordinary</b> op de foto's die je markeerde.</p>",
            "more": """<h3>Tips</h3>
<ul><li>Foto's met een lage resolutie drukken zacht af. De export waarschuwt voor foto's onder 200 DPI; een grote foto op een volledige pagina heeft meer pixels nodig dan een kleine in een collage.</li>
<li>Dagen met GPS-gegevens krijgen routekaarten in het boek. De kaarten worden bij het exporteren getekend uit online kaartgegevens, dus dan heb je internet nodig.</li>
<li>Een dubbele pagina begint altijd op een linkerpagina. Zou ze door de pagina's ervoor op een rechterpagina vallen, dan schikt AlbumMaker eerdere foto's anders en voegt enkel indien nodig één lege gelijnde pagina toe. De export meldt het.</li></ul>""",
            "trouble": [
                ("De knoppen Full page, Spread en Keep ordinary zijn grijs",
                 "<p>Ze werken alleen bij een foto die een zichtbare favoriet is. Markeer ze eerst met ★; verborgen foto's en video's kunnen geen indeling krijgen.</p>"),
                ("De teller zegt dat ik te weinig foto's heb",
                 "<p>Dat is een hint, geen fout. Boeken hebben een minimaal aantal pagina's en de export vult het verschil aan met lege gelijnde pagina's voor notities. Voeg favorieten toe als je daar liever foto's hebt.</p>"),
                ("Ik zie het paneel Print album of de teller niet",
                 "<p>Ze verschijnen alleen terwijl je bewerkt, op een dagpagina van de live server. Een statische site of de bezoekersvoorvertoning heeft ze niet.</p>"),
                ("De export zegt dat het album meer pagina's nodig heeft dan het boek aankan",
                 "<p>Zie <a href=\"troubleshooting.html\">Problemen oplossen</a>: AlbumMaker probeert eerst zelf met minder panorama's over twee pagina's en toont daarna boeken waar het album echt in past.</p>"),
            ],
            "next": ["make-book"],
        },
    },
    # ------------------------------------------------------------------ 6
    {
        "slug": "make-book", "group": "print",
        "en": {
            "title": "Make a print-ready photo book",
            "summary": "Export the album, read the export note and upload it to your print service.",
            "time": "15 minutes plus export time",
            "lead": "The export turns your favourites, captions, stories, maps and covers into files for Fotofabriek, CEWE, Albelli or smartphoto. It can take several minutes.",
            "needs": ["Favourites chosen (see <a href=\"choose-photos.html\">Choose photos for your book</a>)",
                      "A new or empty folder to save the album in",
                      "An internet connection, for the route maps of days with GPS data"],
            "steps": [
                ("Finish your edits",
                 """<p>Stop the live server so that everything is saved and no other task is running. Only one task runs at a time. With <b>Export a print album</b> chosen, the button of a running server reads <b>Stop server and export album</b>: it stops the server and starts the export in one click, and the finished window has a <b>Start live server again</b> button.</p>"""),
                ("Select one trip",
                 """<p>In <b>Step 1</b> select exactly one trip row. If you chose a print service and book in the editor, they are filled in when you select the trip.</p>"""),
                ("Choose Export a print album",
                 """<p>In <b>Step 2</b> choose <b>Export a print album</b>. Check the <b>Print service</b>, the <b>Album format</b> and <b>Panoramas across two pages</b>; you can still change them for this export. Choose the look of the pages with <b>Print design</b> (Classic, Journal, Scrapbook or Cinema); <b>Same as site template</b> follows the <b>Site template</b> in <b>Options → General</b>.</p>"""),
                ("Choose where to save",
                 """<p>Next to <b>Save album to</b>, click <b>Browse…</b> and choose a new or empty folder. It cannot be inside your photo folder.</p>"""),
                ("Start the export",
                 """<p>Click <b>Export print album</b>. A <b>Please wait</b> window shows progress, and <b>Cancel</b> stops it. If the export fails, the partly written folder is removed so that you can use it again.</p>"""),
                ("Open the result",
                 """<p>When <b>Your print album is ready!</b> appears, click <b>Show album folder</b>. It contains:</p>
<ul><li><code>pages/</code>: numbered high-resolution JPG pages</li>
<li><code>covers/</code>: <code>front.jpg</code> and <code>back.jpg</code></li>
<li>for Fotofabriek and CEWE: an interior PDF and a cover PDF (with the spine width worked out from your page count)</li>
<li><code>EXPORT-INFO.html</code>: a note about this export</li></ul>"""),
                ("Read EXPORT-INFO.html",
                 """<p>It lists the page count, the spine width, lined notes pages added to meet the service's page rules, photos that would print soft (below 200 DPI), and what to check before ordering. Read it before you upload anything.</p>"""),
                ("Upload and order",
                 """<ul><li><b>Fotofabriek (PDF):</b> in its PDF uploader, upload <code>fotofabriek-interior.pdf</code> and <code>fotofabriek-cover.pdf</code> for the same product, paper and page count.</li>
<li><b>CEWE (PDF):</b> upload the interior and cover PDFs. The sizes come from an archived 2020 CEWE template and CEWE has not confirmed that it accepts the PDFs directly, so check its current workflow first.</li>
<li><b>Albelli and smartphoto:</b> upload the numbered JPGs from <code>pages/</code>, in order, to the online editor, choose the same book size there (and for smartphoto the same cover type), and pick the cover and binding in the editor.</li></ul>"""),
                ("Check the preview",
                 """<p>Always check the print service's own preview (crop, bleed, page count and spine) before you order. You are expected to verify the result yourself: AlbumMaker prepares the files but cannot guarantee how the book prints, and accepts no liability for printing, ordering or delivery.</p>"""),
            ],
            "see": "<p>A window saying <b>Your print album is ready!</b> and a folder with <code>pages</code>, <code>covers</code>, <code>EXPORT-INFO.html</code> and, for Fotofabriek and CEWE, two PDF files.</p>",
            "more": """<h3>Good to know</h3>
<ul><li><b>Layflat books</b> (<em>vlakliggend</em>) start on a left page, so the Fotofabriek interior PDF has one extra blank page at the start and one at the end: two more than the pages in <code>pages/</code>.</li>
<li><b>Spiral (ring) books</b> have no spine, so no spine text is made. The rings cover part of the bound edge; check in the preview that nothing important sits close to it.</li>
<li><b>Redo only the cover</b> (command line): <code>--cover-only</code> makes just the cover for the same album, for example when the page count is final.</li></ul>""",
            "trouble": [
                ("“No visible favourite photos found”",
                 "<p>Mark photos with ★ in the live server first. Hidden photos and videos do not count.</p>"),
                ("“Output folder is not empty”",
                 "<p>Choose a new or empty folder. The folder cannot be inside your photo folder either.</p>"),
                ("The export says maps need internet",
                 "<p>Route maps are drawn from online map data while exporting; your photos are not uploaded. Check your connection and run the export again.</p>"),
                ("The export lists photos that print soft",
                 "<p>They have too few pixels for the size they print at. Use a smaller place for them (a collage cell instead of a full page), or accept the softer print.</p>"),
            ],
            "next": ["troubleshooting"],
        },
        "nl": {
            "title": "Een drukklaar fotoboek maken",
            "summary": "Exporteer het album, lees de exportnota en upload het naar je drukdienst.",
            "time": "15 minuten plus exporttijd",
            "lead": "De export maakt van je favorieten, bijschriften, verhalen, kaarten en omslagen bestanden voor Fotofabriek, CEWE, Albelli of smartphoto. Het kan enkele minuten duren.",
            "needs": ["Gekozen favorieten (zie <a href=\"choose-photos.html\">Foto's kiezen voor je boek</a>)",
                      "Een nieuwe of lege map om het album in te bewaren",
                      "Een internetverbinding, voor de routekaarten van dagen met GPS-gegevens"],
            "steps": [
                ("Rond je bewerkingen af",
                 """<p>Stop de live server zodat alles bewaard is en er geen andere taak draait. Er draait telkens maar één taak. Met <b>Export a print album</b> gekozen heet de knop van een draaiende server <b>Stop server and export album</b>: ze stopt de server en start de export in één klik, en het klaar-venster heeft een knop <b>Start live server again</b>.</p>"""),
                ("Selecteer één reis",
                 """<p>Selecteer bij <b>Step 1</b> precies één reisrij. Koos je in de editor een drukdienst en een boek, dan worden ze ingevuld zodra je de reis selecteert.</p>"""),
                ("Kies Export a print album",
                 """<p>Kies bij <b>Step 2</b> voor <b>Export a print album</b>. Controleer de <b>Print service</b>, het <b>Album format</b> en <b>Panoramas across two pages</b>; je kan ze voor deze export nog wijzigen. Kies de look van de pagina's met <b>Print design</b> (Classic, Journal, Scrapbook of Cinema); <b>Same as site template</b> volgt de <b>Site template</b> in <b>Options → General</b>.</p>"""),
                ("Kies waar je bewaart",
                 """<p>Klik naast <b>Save album to</b> op <b>Browse…</b> en kies een nieuwe of lege map. Ze mag niet in je fotomap liggen.</p>"""),
                ("Start de export",
                 """<p>Klik op <b>Export print album</b>. Een venster <b>Please wait</b> toont de voortgang en <b>Cancel</b> stopt ze. Mislukt de export, dan wordt de half geschreven map verwijderd zodat je ze opnieuw kan gebruiken.</p>"""),
                ("Open het resultaat",
                 """<p>Verschijnt <b>Your print album is ready!</b>, klik dan op <b>Show album folder</b>. De map bevat:</p>
<ul><li><code>pages/</code>: genummerde jpg-pagina's in hoge resolutie</li>
<li><code>covers/</code>: <code>front.jpg</code> en <code>back.jpg</code></li>
<li>voor Fotofabriek en CEWE: een pdf voor de binnenkant en een pdf voor het omslag (met de rugbreedte berekend uit je paginaaantal)</li>
<li><code>EXPORT-INFO.html</code>: een nota over deze export</li></ul>"""),
                ("Lees EXPORT-INFO.html",
                 """<p>Daarin staan het aantal pagina's, de rugbreedte, gelijnde notitiepagina's die zijn toegevoegd om aan de paginaregels van de dienst te voldoen, foto's die zacht zouden drukken (onder 200 DPI) en wat je moet controleren voor je bestelt. Lees het voor je iets uploadt.</p>"""),
                ("Upload en bestel",
                 """<ul><li><b>Fotofabriek (PDF):</b> upload in hun pdf-uploader <code>fotofabriek-interior.pdf</code> en <code>fotofabriek-cover.pdf</code> voor hetzelfde product, papier en paginaaantal.</li>
<li><b>CEWE (PDF):</b> upload de pdf's voor binnenwerk en omslag. De maten komen uit een gearchiveerd CEWE-sjabloon van 2020 en CEWE heeft niet bevestigd dat het de pdf's rechtstreeks aanvaardt, dus controleer eerst hun huidige werkwijze.</li>
<li><b>Albelli en smartphoto:</b> upload de genummerde jpg's uit <code>pages/</code> in volgorde naar de online editor, kies daar hetzelfde boekformaat (en bij smartphoto hetzelfde kafttype) en kies kaft en binding in de editor.</li></ul>"""),
                ("Controleer het voorbeeld",
                 """<p>Controleer altijd het eigen voorbeeld van de drukdienst (uitsnede, afloop, paginaaantal en rug) voor je bestelt. Je moet het resultaat zelf controleren: AlbumMaker bereidt de bestanden voor maar kan niet garanderen hoe het boek afdrukt, en aanvaardt geen aansprakelijkheid voor het drukken, bestellen of leveren.</p>"""),
            ],
            "see": "<p>Een venster met <b>Your print album is ready!</b> en een map met <code>pages</code>, <code>covers</code>, <code>EXPORT-INFO.html</code> en, voor Fotofabriek en CEWE, twee pdf-bestanden.</p>",
            "more": """<h3>Goed om te weten</h3>
<ul><li><b>Vlakliggende boeken</b> (<em>layflat</em>) beginnen op een linkerpagina, dus de binnen-pdf van Fotofabriek heeft één extra lege pagina vooraan en één achteraan: twee meer dan de pagina's in <code>pages/</code>.</li>
<li><b>Spiraalboeken</b> (ringen) hebben geen rug, dus er komt geen rugtekst. De ringen bedekken een stuk van de gebonden rand; controleer in het voorbeeld dat niets belangrijks dicht bij die rand staat.</li>
<li><b>Enkel het omslag opnieuw maken</b> (opdrachtregel): <code>--cover-only</code> maakt alleen het omslag voor hetzelfde album, bijvoorbeeld als het paginaaantal vaststaat.</li></ul>""",
            "trouble": [
                ("“No visible favourite photos found”",
                 "<p>Markeer eerst foto's met ★ in de live server. Verborgen foto's en video's tellen niet mee.</p>"),
                ("“Output folder is not empty”",
                 "<p>Kies een nieuwe of lege map. Ze mag ook niet in je fotomap liggen.</p>"),
                ("De export zegt dat kaarten internet nodig hebben",
                 "<p>Routekaarten worden bij het exporteren getekend uit online kaartgegevens; je foto's worden niet geüpload. Controleer je verbinding en voer de export opnieuw uit.</p>"),
                ("De export noemt foto's die zacht afdrukken",
                 "<p>Ze hebben te weinig pixels voor het formaat waarop ze gedrukt worden. Geef ze een kleinere plaats (een collagevak in plaats van een volledige pagina) of aanvaard de zachtere afdruk.</p>"),
            ],
            "next": ["troubleshooting"],
        },
    },
    # ------------------------------------------------------------------ 7
    {
        "slug": "share-site", "group": "share",
        "en": {
            "title": "Share your trip",
            "summary": "Show it on your home network, or publish a standalone copy.",
            "time": "10 minutes",
            "lead": "There are two ways to let others see a trip: let devices on your home Wi-Fi open your live server, or make a standalone copy of the site that you can publish anywhere.",
            "needs": ["A trip you have edited (see <a href=\"live-server-story.html\">Start the live server</a>)"],
            "steps": [
                ("Show it at home",
                 """<p>In <b>Options → Live server</b> switch on <b>Allow other devices on my network to connect</b> and start the live server. Others on your Wi-Fi can open the address in the <b>Your trips are ready!</b> window. There is no password, so use this only on a network you trust. They can look but not edit.</p>"""),
                ("Make a standalone copy",
                 """<p>In <b>Step 2</b> choose <b>Static site</b>, click <b>Browse…</b> next to <b>Save site to</b> and choose a folder, then click <b>Create static site</b>. The look follows the <b>Site template</b> in <b>Options → General</b>.</p>"""),
                ("Know what is in the copy",
                 """<p>The folder holds the pages, thumbnails and copies of your visible photos and videos. Hidden photos are left out entirely. The copies are your untouched originals, so the information inside them, including GPS positions, is part of the site. Think before you publish a trip with private locations.</p>"""),
                ("Publish the folder",
                 """<p>Copy the folder to any web host, such as GitHub Pages or Netlify, so that it opens through an <code>https://</code> address. Maps need this: browsers that open a page straight from disk send no referer, and OpenStreetMap then refuses the map tiles. Do not make the host send a <code>Referrer-Policy: no-referrer</code> header.</p>"""),
                ("Update the copy later",
                 """<p>Run <b>Create static site</b> again after you change something. Only new or changed files are processed. <b>Regenerate all static site media</b> in <b>Options → Static site</b> redoes everything.</p>"""),
            ],
            "see": "<p>A folder with an <code>index.html</code> and your trip's pages. Once it is online, the link opens your trip, and pasting it into a chat shows the title and dates.</p>",
            "trouble": [
                ("The maps show “Access blocked” when I double-click index.html",
                 "<p>That is the referer rule above. Publish the folder, or use the live server, which fetches and caches the tiles itself.</p>"),
                ("A link preview has no picture",
                 "<p>A static site cannot know where it will be published, so it has no preview picture. The live server adds the cover photo when it is reachable under the address you share.</p>"),
            ],
            "next": ["backup"],
        },
        "nl": {
            "title": "Je reis delen",
            "summary": "Toon ze op je thuisnetwerk of publiceer een zelfstandige kopie.",
            "time": "10 minuten",
            "lead": "Er zijn twee manieren om anderen een reis te laten zien: laat toestellen op je thuiswifi je live server openen, of maak een zelfstandige kopie van de site die je overal kan publiceren.",
            "needs": ["Een reis die je bewerkt hebt (zie <a href=\"live-server-story.html\">De live server starten</a>)"],
            "steps": [
                ("Toon ze thuis",
                 """<p>Zet in <b>Options → Live server</b> de optie <b>Allow other devices on my network to connect</b> aan en start de live server. Anderen op je wifi kunnen het adres uit het venster <b>Your trips are ready!</b> openen. Er is geen wachtwoord, dus gebruik dit alleen op een netwerk dat je vertrouwt. Ze kunnen kijken maar niet bewerken.</p>"""),
                ("Maak een zelfstandige kopie",
                 """<p>Kies bij <b>Step 2</b> voor <b>Static site</b>, klik naast <b>Save site to</b> op <b>Browse…</b> en kies een map, en klik dan op <b>Create static site</b>. De look volgt de <b>Site template</b> in <b>Options → General</b>.</p>"""),
                ("Weet wat er in de kopie zit",
                 """<p>De map bevat de pagina's, miniaturen en kopieën van je zichtbare foto's en video's. Verborgen foto's blijven er helemaal uit. De kopieën zijn je ongewijzigde originelen, dus de informatie erin, ook GPS-posities, maakt deel uit van de site. Denk na voor je een reis met privélocaties publiceert.</p>"""),
                ("Publiceer de map",
                 """<p>Kopieer de map naar een webhost, zoals GitHub Pages of Netlify, zodat ze opent via een <code>https://</code>-adres. Voor kaarten is dat nodig: browsers die een pagina rechtstreeks vanaf schijf openen sturen geen referer mee en OpenStreetMap weigert dan de kaarttegels. Laat de host geen <code>Referrer-Policy: no-referrer</code>-header sturen.</p>"""),
                ("Werk de kopie later bij",
                 """<p>Voer <b>Create static site</b> opnieuw uit na elke wijziging. Enkel nieuwe of gewijzigde bestanden worden verwerkt. <b>Regenerate all static site media</b> in <b>Options → Static site</b> doet alles opnieuw.</p>"""),
            ],
            "see": "<p>Een map met een <code>index.html</code> en de pagina's van je reis. Eens online opent de link je reis en toont ze, geplakt in een chat, de titel en de datums.</p>",
            "trouble": [
                ("De kaarten tonen “Access blocked” als ik dubbelklik op index.html",
                 "<p>Dat is de refererregel hierboven. Publiceer de map, of gebruik de live server, die de tegels zelf ophaalt en bewaart.</p>"),
                ("Een linkvoorbeeld heeft geen afbeelding",
                 "<p>Een statische site weet niet waar ze gepubliceerd zal worden, dus ze heeft geen voorbeeldafbeelding. De live server voegt de coverfoto toe als hij bereikbaar is onder het adres dat je deelt.</p>"),
            ],
            "next": ["backup"],
        },
    },
    # ------------------------------------------------------------------ 8
    {
        "slug": "backup", "group": "share",
        "en": {
            "title": "Back up and move your trips",
            "summary": "What to keep safe, and how to move a trip to a new computer.",
            "time": "5 minutes",
            "lead": "Everything you wrote lives in one small file next to your photos. Keep that file and the photos safe and you can rebuild everything else.",
            "needs": [],
            "steps": [
                ("Back up the photo folder with its trip_content.json",
                 """<p>In each trip's photo folder, <code>trip_content.json</code> holds your titles, stories, captions, favourites, hidden photos, covers, print choices, and the dates, places, camera clocks and photo order you corrected. It is plain text. Copy the whole photo folder, including this file, to your backup. Your originals are never changed by AlbumMaker.</p>"""),
                ("Know what you can rebuild",
                 """<p>Thumbnails, the metadata cache, the map tile cache and the downloaded offline assets are created again when needed. Static sites and print albums can be generated again from the folder.</p>"""),
                ("Keep the app settings if you like",
                 """<p>The app's settings (trip list, time zones, options) are in one folder: <code>%APPDATA%\\AlbumMaker</code> on Windows, <code>~/Library/Application Support/AlbumMaker</code> on a Mac or <code>~/.config/albummaker</code> on Linux. If you skip this, add your folders again on the new computer.</p>"""),
                ("Move to a new computer",
                 """<p>Install AlbumMaker, copy the photo folders (with <code>trip_content.json</code>), then add the folders in <b>Step 1</b>. Your titles, captions and favourites are there again. Set a trip's time zone again if you had chosen one.</p>"""),
                ("Do not rename photos inside the folder",
                 """<p>A photo's captions and choices are tied to its path inside the trip folder. If you rename or move photos within the folder, those photos lose their caption, favourite mark, and the date and place you gave them. Renaming the folder itself is fine.</p>"""),
            ],
            "see": "<p>A <code>trip_content.json</code> file in every photo folder you edited.</p>",
            "trouble": [
                ("AlbumMaker says it cannot read trip_content.json",
                 "<p>The file has a mistake, for example from a hand edit. AlbumMaker reports it and never overwrites it. Fix the line the message points to, or restore your backup copy.</p>"),
                ("My captions are missing after I reorganised the folder",
                 "<p>Photos are identified by their path inside the folder. Put the photos back at their old paths, or edit the keys in <code>trip_content.json</code> to the new paths.</p>"),
            ],
            "next": ["troubleshooting"],
        },
        "nl": {
            "title": "Je reizen bewaren en verhuizen",
            "summary": "Wat je veilig moet bewaren en hoe je een reis naar een nieuwe computer verhuist.",
            "time": "5 minuten",
            "lead": "Alles wat je schreef staat in één klein bestand naast je foto's. Bewaar dat bestand en de foto's veilig en je kan al de rest opnieuw opbouwen.",
            "needs": [],
            "steps": [
                ("Maak een back-up van de fotomap met trip_content.json",
                 """<p>In de fotomap van elke reis bevat <code>trip_content.json</code> je titels, verhalen, bijschriften, favorieten, verborgen foto's, omslagen, drukkeuzes, en de datums, plaatsen, cameraklokken en fotovolgorde die je corrigeerde. Het is gewone tekst. Kopieer de hele fotomap, met dit bestand erbij, naar je back-up. AlbumMaker wijzigt je originelen nooit.</p>"""),
                ("Weet wat je opnieuw kan opbouwen",
                 """<p>Miniaturen, de metadatacache, de kaarttegelcache en de gedownloade offline-onderdelen worden opnieuw gemaakt wanneer dat nodig is. Statische sites en drukalbums kan je opnieuw genereren uit de map.</p>"""),
                ("Bewaar desgewenst de app-instellingen",
                 """<p>De instellingen van de app (reislijst, tijdzones, opties) staan in één map: <code>%APPDATA%\\AlbumMaker</code> op Windows, <code>~/Library/Application Support/AlbumMaker</code> op een Mac of <code>~/.config/albummaker</code> op Linux. Sla je dit over, voeg je mappen dan opnieuw toe op de nieuwe computer.</p>"""),
                ("Verhuis naar een nieuwe computer",
                 """<p>Installeer AlbumMaker, kopieer de fotomappen (met <code>trip_content.json</code>) en voeg de mappen toe bij <b>Step 1</b>. Je titels, bijschriften en favorieten zijn er weer. Stel de tijdzone van een reis opnieuw in als je er een koos.</p>"""),
                ("Hernoem geen foto's binnen de map",
                 """<p>De bijschriften en keuzes bij een foto hangen vast aan haar pad binnen de reismap. Hernoem of verplaats je foto's binnen de map, dan verliezen die foto's hun bijschrift, favorietmarkering en de datum en plaats die je ze gaf. De map zelf hernoemen mag wel.</p>"""),
            ],
            "see": "<p>Een bestand <code>trip_content.json</code> in elke fotomap die je bewerkte.</p>",
            "trouble": [
                ("AlbumMaker zegt dat het trip_content.json niet kan lezen",
                 "<p>Het bestand bevat een fout, bijvoorbeeld door een bewerking met de hand. AlbumMaker meldt het en overschrijft het nooit. Herstel de regel waar de melding naar verwijst, of zet je back-up terug.</p>"),
                ("Mijn bijschriften ontbreken nadat ik de map herorganiseerde",
                 "<p>Foto's worden herkend aan hun pad binnen de map. Zet de foto's terug op hun oude pad, of pas de sleutels in <code>trip_content.json</code> aan naar de nieuwe paden.</p>"),
            ],
            "next": ["troubleshooting"],
        },
    },
    # ------------------------------------------------------------------ 9
    {
        "slug": "troubleshooting", "group": "help",
        "en": {
            "title": "Troubleshooting",
            "summary": "Common messages and what to do about them.",
            "time": "",
            "lead": "Find your situation in the list. If it is not there, the last section tells you what to send when you report a problem.",
            "needs": [],
            "steps": [
                ("The app will not open the first time",
                 """<p>That is the first-launch confirmation. Windows: <b>More info</b>, then <b>Run anyway</b>. Mac: <b>System Settings → Privacy &amp; Security → Open Anyway</b>. See <a href="install.html">Install AlbumMaker</a>.</p>"""),
                ("Photos appear on the “Unsorted” page",
                 """<p>They have no capture date, or a date that looks wrong. Videos have no date without FFmpeg. In <b>Options → General</b> you can set a date range your photos should fall in, or switch on <b>Trust all captured dates</b>. In the live server, <b>Set for this photo</b> under <b>Info</b> gives one file its date (see <a href="fix-dates.html">Fix dates, places and order</a>).</p>"""),
                ("One camera's photos are on the wrong day or out of order",
                 """<p>That camera's clock was wrong, often still on the time at home. Open one of its photos, press <kbd>I</kbd>, type when it was really taken under <b>Correct</b> and click <b>Shift all photos from …</b>. See <a href="fix-dates.html">Fix dates, places and order</a>.</p>"""),
                ("Videos have no preview or date",
                 """<p>Install FFmpeg with <b>Install FFmpeg</b> in the main window, or yourself (<code>winget install Gyan.FFmpeg</code> on Windows, <code>brew install ffmpeg</code> on a Mac), restart AlbumMaker and start the server again.</p>"""),
                ("The route is missing for a day",
                 """<p>Photos from a camera without a UTC offset cannot be placed on a GPS track. Set the trip's time zone in <b>Step 1</b> to the zone you were in. Check that <b>Ignore GPS tracks</b> is off. If only one camera's photos are off the route, its clock was wrong: see <a href="fix-dates.html">Fix dates, places and order</a>.</p>"""),
                ("The map background is empty or says “Access blocked”",
                 """<p>On the live server, wait for the tiles to load and check your internet. For a static site opened from disk, publish the folder or use the live server. See <a href="share-site.html">Share your trip</a>.</p>"""),
                ("I cannot edit in the browser",
                 """<p>Check <b>Disable all in-page editing</b> and <b>Only browsers with the editor link can edit</b> in <b>Options → Live server</b>. On another device, open the private editing link from the <b>Your trips are ready!</b> window.</p>"""),
                ("“Address already in use” or the server will not start",
                 """<p>Choose another <b>Port</b> in <b>Options → Live server</b>, or stop the other program that uses it.</p>"""),
                ("“No visible favourite photos found”",
                 """<p>Mark photos with ★ in the live server, and make sure they are not hidden. See <a href="choose-photos.html">Choose photos for your book</a>.</p>"""),
                ("“Output folder is not empty” or “cannot be inside the photos folder”",
                 """<p>Choose a new or empty folder outside your photo folder for the album or site.</p>"""),
                ("Maps for the print album fail",
                 """<p>The route maps need internet access while exporting. Check your connection, then export again. The downloadable app already includes what it needs to draw them.</p>"""),
                ("The album needs more pages than the book takes",
                 """<p>Every book has a page limit. AlbumMaker first plans your album again with fewer panorama double pages, as few fewer as will do, and the log says so. If that is not enough, the message says how many pages are too many and about how many favourites to remove. It also lists other books your album really fits in: it plans your photos for the likeliest formats (same service, same cover and a similar size first, bigger pages included) and shows the exact page counts. In the app, a window first asks whether you want AlbumMaker to search; this can take a few minutes, the window shows which book is being checked and you can stop at any time. After 3 minutes it asks whether to keep searching; if you stop, you still get the ways to reduce the page count. Afterwards the problem window has a <b>Use …</b> button for each of the first three: it selects that book and exports again. Otherwise, remove a few favourites, or mark fewer photos as <b>Full page</b> or <b>Spread</b>.</p>"""),
                ("Photos print soft",
                 """<p>The export lists photos below 200 DPI in <code>EXPORT-INFO.html</code> and in the activity log. Use a smaller layout slot for them, or a smaller book.</p>"""),
                ("Report a problem",
                 f"""<p>Open <b>Help</b> in the app and note the version number at the bottom. Click <b>Show activity</b> to see the activity log with the error. Then <a href="https://github.com/pajotsetrapper/AlbumMaker/issues">open an issue on GitHub</a> with the version, what you did and the lines from the log. Please leave out photos or locations you want to keep private.</p>"""),
            ],
            "see": "", "trouble": [], "next": ["command-line"],
        },
        "nl": {
            "title": "Problemen oplossen",
            "summary": "Veelvoorkomende meldingen en wat je eraan kan doen.",
            "time": "",
            "lead": "Zoek je situatie in de lijst. Staat ze er niet bij, dan zegt het laatste deel wat je meestuurt als je een probleem meldt.",
            "needs": [],
            "steps": [
                ("De app wil de eerste keer niet openen",
                 """<p>Dat is de bevestiging bij het eerste gebruik. Windows: <b>More info</b>, dan <b>Run anyway</b>. Mac: <b>Systeeminstellingen → Privacy en beveiliging → Open Anyway</b>. Zie <a href="install.html">AlbumMaker installeren</a>.</p>"""),
                ("Foto's staan op de pagina “Unsorted”",
                 """<p>Ze hebben geen opnamedatum, of een datum die er verkeerd uitziet. Video's hebben zonder FFmpeg geen datum. In <b>Options → General</b> kan je een datumbereik instellen waarin je foto's moeten vallen, of <b>Trust all captured dates</b> aanzetten. In de live server geeft <b>Set for this photo</b> onder <b>Info</b> één bestand zijn datum (zie <a href="fix-dates.html">Datums, plaatsen en volgorde corrigeren</a>).</p>"""),
                ("De foto's van één camera staan op de verkeerde dag of in de verkeerde volgorde",
                 """<p>De klok van die camera stond verkeerd, vaak nog op de tijd van thuis. Open een van haar foto's, druk op <kbd>I</kbd>, typ onder <b>Correct</b> wanneer ze echt genomen is en klik op <b>Shift all photos from …</b>. Zie <a href="fix-dates.html">Datums, plaatsen en volgorde corrigeren</a>.</p>"""),
                ("Video's hebben geen voorbeeld of datum",
                 """<p>Installeer FFmpeg met <b>Install FFmpeg</b> in het hoofdvenster, of zelf (<code>winget install Gyan.FFmpeg</code> op Windows, <code>brew install ffmpeg</code> op een Mac), start AlbumMaker opnieuw en start de server opnieuw.</p>"""),
                ("De route ontbreekt voor een dag",
                 """<p>Foto's van een camera zonder UTC-verschil kunnen niet op een GPS-track geplaatst worden. Stel bij <b>Step 1</b> de tijdzone van de reis in op de zone waarin je was. Controleer dat <b>Ignore GPS tracks</b> uit staat. Liggen alleen de foto's van één camera naast de route, dan stond haar klok verkeerd: zie <a href="fix-dates.html">Datums, plaatsen en volgorde corrigeren</a>.</p>"""),
                ("De kaartachtergrond is leeg of zegt “Access blocked”",
                 """<p>Wacht op de live server tot de tegels geladen zijn en controleer je internet. Publiceer voor een statische site die vanaf schijf geopend wordt de map, of gebruik de live server. Zie <a href="share-site.html">Je reis delen</a>.</p>"""),
                ("Ik kan niet bewerken in de browser",
                 """<p>Controleer <b>Disable all in-page editing</b> en <b>Only browsers with the editor link can edit</b> in <b>Options → Live server</b>. Open op een ander toestel de privé-bewerkingslink uit het venster <b>Your trips are ready!</b>.</p>"""),
                ("“Address already in use” of de server start niet",
                 """<p>Kies een andere <b>Port</b> in <b>Options → Live server</b>, of stop het andere programma dat hem gebruikt.</p>"""),
                ("“No visible favourite photos found”",
                 """<p>Markeer foto's met ★ in de live server en zorg dat ze niet verborgen zijn. Zie <a href="choose-photos.html">Foto's kiezen voor je boek</a>.</p>"""),
                ("“Output folder is not empty” of “cannot be inside the photos folder”",
                 """<p>Kies voor het album of de site een nieuwe of lege map buiten je fotomap.</p>"""),
                ("De kaarten voor het drukalbum mislukken",
                 """<p>De routekaarten hebben internettoegang nodig tijdens het exporteren. Controleer je verbinding en exporteer opnieuw. De downloadbare app bevat al wat nodig is om ze te tekenen.</p>"""),
                ("Het album heeft meer pagina's nodig dan het boek aankan",
                 """<p>Elk boek heeft een maximaal aantal pagina's. AlbumMaker plant je album eerst opnieuw met minder panorama's over twee pagina's, zo weinig minder als volstaat, en het logboek meldt dat. Is dat niet genoeg, dan zegt de melding hoeveel pagina's te veel zijn en ongeveer hoeveel favorieten je kan schrappen. Ze toont ook andere boeken waar je album echt in past: ze plant je foto's voor de meest waarschijnlijke formaten (eerst dezelfde dienst, dezelfde kaft en een gelijkaardig formaat, grotere pagina's inbegrepen) en toont het exacte aantal pagina's. In de app vraagt een venster eerst of AlbumMaker mag zoeken; dat kan enkele minuten duren, het venster toont welk boek wordt gecontroleerd en je kan altijd stoppen. Na 3 minuten vraagt het of het mag blijven zoeken; stop je, dan krijg je nog steeds de manieren om het aantal pagina's te verminderen. Daarna heeft het probleemvenster een knop <b>Use …</b> voor elk van de eerste drie: die kiest dat boek en exporteert opnieuw. Anders schrap je enkele favorieten, of markeer je minder foto's als <b>Full page</b> of <b>Spread</b>.</p>"""),
                ("Foto's drukken zacht af",
                 """<p>De export vermeldt foto's onder 200 DPI in <code>EXPORT-INFO.html</code> en in het activiteitenlogboek. Geef ze een kleiner vak in de indeling, of kies een kleiner boek.</p>"""),
                ("Een probleem melden",
                 f"""<p>Open <b>Help</b> in de app en noteer het versienummer onderaan. Klik op <b>Show activity</b> om het activiteitenlogboek met de fout te zien. <a href="https://github.com/pajotsetrapper/AlbumMaker/issues">Open dan een issue op GitHub</a> met de versie, wat je deed en de regels uit het logboek. Laat foto's of locaties die je privé wilt houden weg.</p>"""),
            ],
            "see": "", "trouble": [], "next": ["command-line"],
        },
    },
    # ------------------------------------------------------------------ 10
    {
        "slug": "command-line", "group": "help",
        "en": {
            "title": "Command-line cheat sheet",
            "summary": "The same things from a terminal, for people who do not use the app.",
            "time": "",
            "lead": "Everything the app does is also available as a command. These are the commands and options you will use most; <code>--help</code> on any command lists the rest.",
            "needs": ["AlbumMaker installed from source (see the <a href=\"" + README + "\">README</a>) or the zipapp"],
            "steps": [
                ("The commands",
                 """<table>
<tr><th>Command</th><th>What it does</th></tr>
<tr><td><code>python -m albummaker serve -i PHOTOS</code></td><td>Live server on <code>http://127.0.0.1:8000/</code> (same as <code>album_server.py</code>)</td></tr>
<tr><td><code>python -m albummaker build -i PHOTOS -o SITE</code></td><td>Static site in a folder (same as <code>generate_site.py</code>)</td></tr>
<tr><td><code>python -m albummaker album -i PHOTOS -o ALBUM</code></td><td>Print album export</td></tr>
<tr><td><code>python -m albummaker gui</code></td><td>The desktop app</td></tr>
<tr><td><code>python -m albummaker install-ffmpeg</code></td><td>Install FFmpeg with winget or Homebrew</td></tr>
<tr><td><code>python -m albummaker --version</code></td><td>Show the version</td></tr>
</table>"""),
                ("Handy options",
                 """<table>
<tr><th>Option</th><th>For</th><th>What it does</th></tr>
<tr><td><code>--template NAME</code></td><td>all</td><td><code>cinema</code>, <code>journal</code>, <code>scrapbook</code> or <code>classic</code></td></tr>
<tr><td><code>-c FILE</code></td><td>all</td><td>Use another <code>trip_content.json</code></td></tr>
<tr><td><code>--timezone ZONE</code></td><td>all</td><td>Time zone for the trip, such as <code>Europe/Paris</code></td></tr>
<tr><td><code>--gpx FILE</code> / <code>--no-gpx</code></td><td>all</td><td>Add a track, or ignore tracks</td></tr>
<tr><td><code>--library LIST</code></td><td>serve, build</td><td>Several trips on one page (see below)</td></tr>
<tr><td><code>--port N</code></td><td>serve</td><td>Another port than 8000</td></tr>
<tr><td><code>--lan</code></td><td>serve</td><td>Let other devices on the network connect (no password)</td></tr>
<tr><td><code>--read-only</code></td><td>serve</td><td>Switch editing off</td></tr>
<tr><td><code>--editor-link-only</code></td><td>serve</td><td>Only the private editor link can edit</td></tr>
<tr><td><code>--provider NAME</code></td><td>album</td><td><code>fotofabriek</code>, <code>cewe</code>, <code>albelli</code> or <code>smartphoto</code></td></tr>
<tr><td><code>--album-format KEY</code></td><td>album</td><td>The book size; <code>--help</code> lists the keys</td></tr>
<tr><td><code>--route-info distance,ascent,descent</code></td><td>site, live, album</td><td>Show the distance covered, the metres climbed and/or the metres descended on each day's map (or <code>all</code>). Off by default. Climbing and descent need elevations in the GPX track.</td></tr>
<tr><td><code>--shared-highlights</code> / <code>--no-shared-highlights</code></td><td>album</td><td>Let other photos share the page of a Full page or Spread photo when there is room (default: the trip's saved choice, else on), or print such photos alone</td></tr>
<tr><td><code>--reorder-for-spreads</code> / <code>--no-reorder-for-spreads</code></td><td>album</td><td>Let up to two photos from the same day swap places with a Spread photo to avoid a blank page (default: the trip's saved choice, else on), or keep the pages in time order</td></tr>
<tr><td><code>--index-cache FOLDER</code></td><td>album</td><td>Remember the photos' metadata and place names in this folder (the live server's folder), so the next export does not read every photo again</td></tr>
<tr><td><code>--spreads LEVEL</code></td><td>album</td><td><code>off</code>, <code>few</code>, <code>some</code> or <code>many</code> panoramas across two pages</td></tr>
<tr><td><code>--no-auto-fit</code></td><td>album</td><td>Do not reduce panorama double pages to fit the book's page limit; fail instead</td></tr>
<tr><td><code>--cover-only</code></td><td>album</td><td>Redo just the cover files</td></tr>
<tr><td><code>--min-dpi N</code></td><td>album</td><td>Limit for the soft-photo warning (default 200)</td></tr>
</table>
<p>When you leave out <code>--provider</code>, <code>--album-format</code> or <code>--spreads</code>, <code>album</code> uses the choice saved for the trip in the editor's <b>Print album</b> panel, and otherwise its defaults.</p>"""),
                ("Several trips on one page",
                 """<p>Write a text file with one photo folder per line, then pass it with <code>--library</code>:</p>
<pre># trips.txt: '#' starts a comment
/Volumes/Photos/2024 Japan
~/Pictures/Italy 2025 | italy
/Volumes/NAS/Iceland | iceland | --timezone Atlantic/Reykjavik</pre>
<p>After the folder, <code>| name</code> sets the name in web addresses, and a second <code>|</code> can carry options for that trip only. <code>python -m albummaker serve --library trips.txt</code> serves them all.</p>"""),
            ],
            "see": "", "trouble": [], "next": [],
        },
        "nl": {
            "title": "Spiekbriefje voor de opdrachtregel",
            "summary": "Dezelfde dingen vanuit een terminal, voor wie de app niet gebruikt.",
            "time": "",
            "lead": "Alles wat de app doet kan ook als opdracht. Dit zijn de opdrachten en opties die je het vaakst gebruikt; <code>--help</code> bij elke opdracht toont de rest.",
            "needs": ["AlbumMaker geïnstalleerd vanuit de broncode (zie de <a href=\"" + README + "\">README</a>, Engels) of de zipapp"],
            "steps": [
                ("De opdrachten",
                 """<table>
<tr><th>Opdracht</th><th>Wat ze doet</th></tr>
<tr><td><code>python -m albummaker serve -i FOTOS</code></td><td>Live server op <code>http://127.0.0.1:8000/</code> (zoals <code>album_server.py</code>)</td></tr>
<tr><td><code>python -m albummaker build -i FOTOS -o SITE</code></td><td>Statische site in een map (zoals <code>generate_site.py</code>)</td></tr>
<tr><td><code>python -m albummaker album -i FOTOS -o ALBUM</code></td><td>Export van een drukalbum</td></tr>
<tr><td><code>python -m albummaker gui</code></td><td>De desktop-app</td></tr>
<tr><td><code>python -m albummaker install-ffmpeg</code></td><td>FFmpeg installeren met winget of Homebrew</td></tr>
<tr><td><code>python -m albummaker --version</code></td><td>Toon de versie</td></tr>
</table>"""),
                ("Handige opties",
                 """<table>
<tr><th>Optie</th><th>Voor</th><th>Wat ze doet</th></tr>
<tr><td><code>--template NAAM</code></td><td>alle</td><td><code>cinema</code>, <code>journal</code>, <code>scrapbook</code> of <code>classic</code></td></tr>
<tr><td><code>-c BESTAND</code></td><td>alle</td><td>Gebruik een ander <code>trip_content.json</code></td></tr>
<tr><td><code>--timezone ZONE</code></td><td>alle</td><td>Tijdzone van de reis, zoals <code>Europe/Paris</code></td></tr>
<tr><td><code>--gpx BESTAND</code> / <code>--no-gpx</code></td><td>alle</td><td>Voeg een track toe, of negeer tracks</td></tr>
<tr><td><code>--library LIJST</code></td><td>serve, build</td><td>Meerdere reizen op één pagina (zie onder)</td></tr>
<tr><td><code>--port N</code></td><td>serve</td><td>Een andere poort dan 8000</td></tr>
<tr><td><code>--lan</code></td><td>serve</td><td>Laat andere toestellen op het netwerk verbinden (geen wachtwoord)</td></tr>
<tr><td><code>--read-only</code></td><td>serve</td><td>Zet bewerken uit</td></tr>
<tr><td><code>--editor-link-only</code></td><td>serve</td><td>Enkel de privé-bewerkingslink mag bewerken</td></tr>
<tr><td><code>--provider NAAM</code></td><td>album</td><td><code>fotofabriek</code>, <code>cewe</code>, <code>albelli</code> of <code>smartphoto</code></td></tr>
<tr><td><code>--album-format SLEUTEL</code></td><td>album</td><td>Het boekformaat; <code>--help</code> toont de sleutels</td></tr>
<tr><td><code>--route-info distance,ascent,descent</code></td><td>site, live, album</td><td>Toon de afgelegde afstand, de gestegen meters en/of de gedaalde meters op de kaart van elke dag (of <code>all</code>). Standaard uit. Stijgen en dalen hebben hoogtegegevens in de GPX-track nodig.</td></tr>
<tr><td><code>--shared-highlights</code> / <code>--no-shared-highlights</code></td><td>album</td><td>Laat andere foto's de pagina van een Full page- of Spread-foto delen als er ruimte is (standaard: de bewaarde keuze van de reis, anders aan), of druk zulke foto's alleen af</td></tr>
<tr><td><code>--reorder-for-spreads</code> / <code>--no-reorder-for-spreads</code></td><td>album</td><td>Laat tot twee foto's van dezelfde dag van plaats wisselen met een Spread-foto om een lege pagina te vermijden (standaard: de bewaarde keuze van de reis, anders aan), of houd de pagina's in tijdsvolgorde</td></tr>
<tr><td><code>--index-cache FOLDER</code></td><td>album</td><td>Onthoud de metadata en plaatsnamen van de foto's in deze map (de map van de liveserver), zodat de volgende export niet elke foto opnieuw leest</td></tr>
<tr><td><code>--spreads NIVEAU</code></td><td>album</td><td><code>off</code>, <code>few</code>, <code>some</code> of <code>many</code> panorama's over twee pagina's</td></tr>
<tr><td><code>--no-auto-fit</code></td><td>album</td><td>Beperk panorama's over twee pagina's niet om binnen het maximum van het boek te blijven; faal in plaats daarvan</td></tr>
<tr><td><code>--cover-only</code></td><td>album</td><td>Maak enkel de omslagbestanden opnieuw</td></tr>
<tr><td><code>--min-dpi N</code></td><td>album</td><td>Grens voor de waarschuwing voor zachte foto's (standaard 200)</td></tr>
</table>
<p>Laat je <code>--provider</code>, <code>--album-format</code> of <code>--spreads</code> weg, dan gebruikt <code>album</code> de keuze die voor de reis bewaard is in het paneel <b>Print album</b> van de editor, en anders de standaardwaarden.</p>"""),
                ("Meerdere reizen op één pagina",
                 """<p>Schrijf een tekstbestand met één fotomap per regel en geef het mee met <code>--library</code>:</p>
<pre># trips.txt: '#' start een commentaar
/Volumes/Photos/2024 Japan
~/Pictures/Italy 2025 | italy
/Volumes/NAS/Iceland | iceland | --timezone Atlantic/Reykjavik</pre>
<p>Na de map bepaalt <code>| naam</code> de naam in webadressen, en een tweede <code>|</code> kan opties voor alleen die reis bevatten. <code>python -m albummaker serve --library trips.txt</code> serveert ze allemaal.</p>"""),
            ],
            "see": "", "trouble": [], "next": [],
        },
    },
]
