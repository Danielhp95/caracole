# Clean design before 1.0 (2026-12-03)

The owner: "I want to clean up the design of the app before the 1.0.0 release. I want to also move away the 'choose
instrument' from settings on the music sheet, and move it to the 'shapes' section"; and, of the research that
followed, "What I want from that is to create mockups … to improve the UX of the app, to make sure that I make things
as nice as possible before the v1 release".

A scoping review of the whole app came first (128 sources, 137 pictures of the pages, the native screens read from
source; 29 rated problems, "rows" below). Then mockups, five options a question with today's screen beside them, in
four rounds and two earlier sittings. The owner's picks, in their words or clicked on the page: the bar "choose 1",
the key "choose 2, but also add a (+- N) next to the key", the two menus "choose B", "B, C with the scale on top like
the guitar, A", "I approve the dot notes", round 1 clicked (B, B, A) with "Make sure the menu headers are visible on
the sheet's settings", "C, D, today", "D, A, B + C", round 4 clicked (E, B, E, B), "ok" to the nine names, the wide
screen clicked (A, C, A), and "I don't want the 'Text' menu on the phone, I want that instead to be in the settings
menu", placed "First, and … in the same line too". Binding. Nothing is built yet.

The review and the mockups are on the owner's machine, outside the repository (`.superpowers/research_notes/Clean
design before 1.0/`, its `mockups/` the pictures; `.superpowers/brainstorm/`): this file says each decision whole.

## One design, on the phone and on the computer

The owner: "are these changes also going to be present in desktop too? I want there to be a cohesive experience".
They are. Sections 1 to 4 and 6 change pages the computer and the phone both show, and the phone's copies are held to
the computer's (AGENTS.md). But the review and every mockup of the four rounds were 360 to 390 px wide. From 1200 px
the sheet's instruments are a rail at the left, its tools sit under the head and its settings are a rail at the
right; what each decision becomes there:

- **The tools under the head** (1.1, section 2): the same words. Instruments where it says Shapes, the key button's
  two lines, the harp button's "G harp" over "1st position", and no Text (9.14).
- **The rail** (1.2, 1.3, 1.6) is the Instruments sheet on a wide screen, and its panes are the phone's: the piano's
  grid under its scale, the shape in use solid and the rest faint. Its head holds the phone's two menus, in the same
  words and order, where three tabs are today; a long pair wraps to two lines (the owner's pick).
- **The head, the chord card, the settings** (1.5, 1.4, 1.7): as on the phone; the settings are the right rail.
- **The Guitar Pro page** (section 3): one bar at the foot with everything in it, where the player floats today:
  Play, the tempo's slider and its %, the track chips with their speakers, View, More (the owner's pick). The
  phone's five tools are that bar with the slider and the chips behind Tempo and Tracks.
- **The library** (4.1, 4.2): the tabs fit and need no fade, and the card's foot is one row already; its marks grow
  to 22 px.
- **The phone alone**: 4.5 and section 5. The computer has its Sync tab and caracole.toml.
- **Getting started and the message at the foot** (4.4, 4.6): the computer's page gets both (the owner's pick).

## 1. The sheet viewer (viewer/: page.py, viewer.js, overlay.js, viewer.css, instruments.js; `:viewer` in step)

### 1.1 The bar

- The second tool says **Instruments** (it said Shapes).
- The key button's first line is the key, with the move from the sheet's own key in brackets beside it: "Bb (+2)".
  Its second line is the mode ("mixolydian"). While the capo differs from the sheet's, the capo's words take the
  second line.
- **Text leaves the bar** (the owner, after the rounds): its two controls, the text size and the theme, go into
  Settings (1.7). The bar has four tools: the key, Instruments, Scroll, More. Instruments is a longer word than
  Shapes and Text's room more than pays for it: the key button is 195 px at 360 px wide in the drawing, where it is
  174 today.

### 1.2 The Instruments sheet

- Two menus on one line, as plain text: "Sheet for: Guitar ▾" and "Showing: Harmonica ▾". Where a pair does not fit
  (Guitar and Harmonica need about 259 px), the second drops under the first.
- **Sheet for** is the instrument the sheet is drawn for. **Showing** is the instrument whose pane is open. Looking at
  an instrument never changes the sheet: the owner shows a friend a harmonica's part while the sheet stays a
  guitar's.
- The Harmonica tab goes: harmonica is an entry under Showing. Harmony is the last entry under Showing.
- The settings panel loses its instrument menu.
- From the review, for the builder: the whole phrase is the target, not the ▾ alone, and the instrument's name may
  take the accent colour the pages use for text that acts.

### 1.3 The piano pane (row 3)

- A grid of all the song's chords on small keyboards, with the key's scale on top as the guitar's pane has it (its
  title, "Am scale", and the same choice of scale).
- The scale's notes are dots, as on the neck: 11 px and dark on the white keys, 9 px and light on the black ones, the
  tonic in the accent colour with a thin ring. The scale's keyboard is a little taller to hold them (48 px in the
  drawing). Filling the keys with the accent colour was tried and dropped as not legible.

### 1.4 The chord card on piano, flute, whistle and handpan (row 1)

- The card grows to fit its pictures: the chord and all eight alternatives show. No fixed height, nothing cut.

### 1.5 The head (row 14)

- The back arrow shares the title's row. The artist shares the version's line, which loses its box: "Traditional ·
  Chords ★ 4.80 (120) ⌄".
- The three facts take one line: "Tuning E A D G B E · Capo none · Key Am". Where the key came from ("from the tab")
  is said in the key's list.
- The strip of shapes stays. In the drawing the first verse starts at 29% of the screen, against 46% today; with no
  title bar (5.1) it starts higher still.

### 1.6 A chord's shapes on the neck (row 12)

- The shape in use is drawn solid, the others faint. In the line beside the chord's name each fret word carries a dot
  of its shape's colour, every time, not only when two words are alike.

### 1.7 The settings panel (row 5)

- Today's column. The panel's heading and its three buttons stay fixed while the rows scroll; no row is cut by the
  panel's edge.
- The small headings (Text, Key, Show, Screen) are larger and darker (12.5 px, the text's colour), and the one whose
  rows are in view stays pinned under the panel's heading.
- Sound's one remaining row, Strum volume, moves under Show, and the Sound heading goes.
- The panel gains a first section, **Text**, of one line, from the bar's Text box (1.1): the text size (A−, 18 px,
  A+) at the left and the theme (Auto, Light, Dark) at the right. The owner: "First, and make sure that the theme
  (light, dark, auto) is in the same line too". The heading names the line, so the two controls show no labels of
  their own; their names stay for a screen reader. Each button is 44 px wide; at 360 px the stepper is 146 px and
  the theme 140, with 40 px between them.

## 2. The harmonica tab's page (viewer/harptab_page.py, harptab.js, harptab.css; row 18)

- The harp button says "G harp" over "1st position". "With the record" stays in the line under the title, where it
  is already.
- The bar's second tool says Instruments, as the sheet's. Notes and Scroll stay. Text goes, as on a sheet (9.14).
- While there: the first line's play button no longer wraps to a row of its own.

## 3. The Guitar Pro page (web/guitar_page.py, guitar.js, guitar.css; the phone's GuitarPage.kt in step; row 10)

- The foot is the sheet's bar in form, five tools, an icon and a word each: **Play** (the round accent button; Pause
  while it plays), **Tempo** (the button shows the value, "100%", and opens the slider), **Tracks**, **View** (tab or
  score), **More**. Nothing floats over the score, and the score scrolls above the bar.
- The row of track chips under the head goes: Tracks opens them.
- On a wide screen the same bar shows what those two buttons open: the tempo's slider with its %, and the track
  chips with their speakers ("One design", above).
- The head's second line is "Traditional · Guitar Pro 1", with no "·" left hanging and no library name.
- Pressing Play no longer scrolls the page.

## 4. The library page (src/caracole/library_assets/; the phone's LibraryPage.kt in step)

### 4.1 The tabs (row 17)

- The row keeps the mark and the tabs' full words and still scrolls. It ends in a fade at its trailing edge, and the
  tab in use is brought into view when the page opens and when the tab changes.

### 4.2 The foot of a song's card (rows 15, 16)

- One row: the three actions at the left (Fetch again, Add to a songbook, Remove), the seven site marks at the right,
  each mark 22 px with letters large enough to read (10 px in the drawing), faint for a site without the song. The
  second row goes.

### 4.3 A line's buttons and their badges (rows 8, 11): unchanged

- The owner looked at five other forms and kept today's.

### 4.4 Getting started (row 4)

- On a first start with nothing set up the library opens, with a card at the top of the list. Its head: "Getting
  started", and at the right "0 of 3 · Hide". Three rows, each with an open circle that fills when done:
  - "Download the site catalogues", under it "Search six sites offline", and " · {size}" once a download has begun:
    the size is GitHub's to say, and nothing is asked of GitHub before the tap (AGENTS.md);
  - "Look up your first song", under it "Type its name in the box above";
  - "Sync with a computer", under it "Optional".
- The card goes when its steps are done or Hide is pressed. Under it the list says "No songs yet".
- On the computer's page the card has two steps: "Look up your first song" and "Sync with your phone".

### 4.5 Sync and More (the phone's page; rows 7, 8)

- With no title bar (5.1), Sync and More sit at the end of the tab row, 44 px each. Accepted with it: the tabs fade
  sooner (at 360 px wide Library and Songbooks show whole), and Sync and Settings are reached from the library alone.

### 4.6 A message at the foot (row 9)

- A share's or a sync's outcome, while the app is in front, is a message at the foot with one action: "Filed in
  Greensleeves" and **Open**, which opens the song. It leaves by itself after a few seconds. It takes the place of
  the toast and of the line under the bar.
- It is the page's own, one piece for the phone and the computer, where it says the same of what the computer did.

## 5. The native side (android/app)

### 5.1 No title bar (MainActivity.kt, activity_main.xml, BarTitle.kt)

- The copper bar and the line under it go. Every page starts under the status bar, whose area takes the page's
  colour, so a sheet says its song's name once.
- Pull to sync, pinch to size and its "135%" pill, and Back stay as they are.
- With the bar gone, the phone's page shows the library's name nowhere: it stays in the page's title (the Recents
  screen, a screen reader). The computer's page still shows it beside the mark.

### 5.2 Settings (SettingsActivity.kt, activity_settings.xml; rows 4, 7, 13, 28, 29)

- Cards by subject, as the Share tab has them: **the computer** (its address, Sync, Sync on Wi-Fi), **offline** (the
  site catalogues, chords from audio, YouTube audio, and storage, which says what it measures), **text size**, **your
  library** (Export, Import a file, Backups).
- Each hint is cut to a few words. The closing paragraph about the app goes, and its stale claims with it.
- The pages' background and pill buttons. With a blank address the message no longer says "in Settings".

### 5.3 Backups (BackupsActivity.kt, activity_backups.xml; rows 7, 23, 29)

- A card for each kind: **By hand**, with Back up now in its head; **Daily**, "While the phone is idle"; **Before a
  sync**. Each backup is a line: its date, its size, and ⋯ for Restore and Save a copy.
- The paragraph becomes one line: "Three of each kind are kept. How backups work ›".
- "Save a copy" where it said "Export…", so that Settings' Export is the only one. The restore's dialog stays.

### 5.4 A first start (MainActivity.kt, CatalogueOffer.kt; row 4)

- Settings no longer opens by itself. The opening screen stays; then the library with its card (4.4). No tour.

### 5.5 Notifications (Notifications.kt, AndroidAlerts.kt, SyncService.kt, YouTubeWorker.kt; row 24)

The title says what happened, without the app's name, which Android prints above each. Every one has a text. Each
carries a button for what comes next; a tap elsewhere opens the app as today.

| When | Title | Text | Buttons |
|---|---|---|---|
| work in progress | "Looking up Greensleeves" | "Its lyrics · step 2 of 4", the progress bar | none (see below) |
| the YouTube pass | "Finding audio on YouTube" | "Shenandoah · song 1 of 3" | |
| a shared file filed | "Filed in Greensleeves" | "greensleeves.gp" | Open the song |
| a sync left changes on both sides | "2 songs changed on both sides" | the songs' names | Choose, Not now |
| a site blocked a lookup | "Ultimate Guitar blocked caracole" | "Nothing is asked of it until 28 Nov, 13:00" | Open Sites |

The other alerts (yt-dlp out of date, a job that failed) take the same form. When each is sent is unchanged
(AGENTS.md, Blocks: one alert a streak). The owner chose a button on each, Stop among them; the plan found that
neither the phone's queue nor the computer's can stop a job that is running ("We never stop a command halfway"), so
work in progress carries no button until there is a way to stop it. "Not now" is section 6's word where the drawing
said "Later".

### 5.6 A share's answer (ShareActivity.kt; row 9)

- Two together: the message at the foot (4.6) when the app is in front, and the notification "Filed in Greensleeves"
  when it is not, which is the usual case after a share from another app.

## 6. One vocabulary (rows 6, 23)

| Today | From now |
|---|---|
| "Library", "the logbook", "the book" | **library**, everywhere |
| "Journal", and "requests" in the tray | **Journal** |
| a tab called Share whose sheet and icon say sync | **Sync** for the exchange with a computer; **Export** and **Import a file** for files; "share" for Android's share sheet alone |
| "site catalogues" and "site indexes" | **site catalogues** in everything a person reads (code and these documents keep "index") |
| "the scribe" in one refusal | **caracole** |
| nine date forms, some in UTC or EST | **3 Dec, 14:05** in the device's own time; the year only when it is not this one |
| a chevron, the browser's triangle, "› Output" for "this opens" | the **chevron** |
| "Library", "Open Library", "Back to the library" | **Library** |
| "Not now", "Keep them", Android's "Cancel" | **Not now** to put something off, **Cancel** to back out |

And with them: no button ends in "…", and no notification's title carries the app's name.

## 7. Repairs the review found, not drawn

- The share page's "Settings › Import indexes" names a row that does not exist (row 2): it names what does, in the
  words of section 6.
- The cosmetic rows, each when its file is open for another reason: 19 (layers over lyric lines), 20 (two filled
  buttons on one screen), 21 (the card's tips over neighbouring controls), 22 (two ways for one thing), 25 (gestures
  with no cue), 26 (layout shifts in search), 27 (lines of description before the first drawing on flute, whistle and
  handpan).

## 8. Left as it is

- A line's play buttons and source badges (4.3) and the strip of shapes (1.5): the owner's choice.
- On the sheet: the bottom bar with its labelled tools, sheets that leave the song usable, Back closing each layer,
  the theme following the system. The review's advice. (The review would also have left the Text tool; the owner
  moved it.)
- The bar's words stay at their size (row 11): Instruments has to fit.

## 9. For the plan to settle

Taken here as defaults; each is the owner's to overrule.

1. **Showing starts on the sheet's instrument**, so that a sheet for piano opens on the piano's pane (row 3).
2. **The key button's second line at rest** is the mode in a word ("minor"), where it says "key" today.
3. **The Guitar Pro head** keeps ‹, the title and the Sheet icon; its ⋯ goes, since More is in the bar. **Stop** has
   no place among the five tools, and Pause stops where it is: Stop goes under More, as "Back to the start".
4. **More on the library page** held Library and Settings. Library is where you are, so one entry is left: the ⋮
   opens Settings itself, named "Settings" for a screen reader.
5. **The message at the foot**: a sync that left changes on both sides says so there with **Choose**. A share's
   outcome reaches the page from the app, which filed the file.
6. **Settings and Backups** are native screens and need a head: the pages' form, the arrow and the screen's name on
   the page's background, no copper strip.
7. **"Couldn't start · {why}"**, which the line under the bar showed, is said on the opening screen.
8. **The catalogue offer card** is replaced by the card's first row (4.4), which asks before a download on a metered
   network as Settings does.
9. **Stop** on work in progress needs a way to stop the phone's running job: there is none, so it is left out (5.5).
10. **The search box with no songs** says "Search or add a song", as drawn.
11. **The card's foot** (4.2) is 298 px of 302 at 360 px wide in the drawing: check 320 px, and keep each mark's
    target 44 px tall.
12. **The page under the status bar**: the page, not the status icons, takes the top inset, in both themes.
13. **"Server" and "computer"**: the computer's Sync tab says "Sync with a server" and "another server or a phone",
    where the phone says "computer". One word for it on both: "computer".
14. **Text leaves the tools at every width.** The owner said the phone. Settings is one panel at both widths, so on a
    laptop an Aa button beside it would be a second way to one thing: drawn without it. And the harmonica tab's
    page has no Settings: **More** takes Text's place there and opens a small panel with that one line (1.7).

## 10. Stages

Each a branch of its own off main.

0. **Speed on a wide screen** (section 11). First and alone: one function of viewer.js, which stage 2 changes too.
1. **Words** (section 6, the first repair of section 7). Alone and first: it touches strings in every folder.
2. **The sheet viewer and the harmonica tab's page** (sections 1 and 2).
3. **The Guitar Pro page** (section 3).
4. **The library page** (4.1, 4.2, and the page's side of 4.4 and 4.6, which the computer shows too).
5. **The native side** (4.5, section 5, and the phone's side of 4.4 and 4.6). After stage 4: the same files.

Stages 2, 3 and 4 touch different folders and can run side by side once stage 1 is merged.

Before release, from the review: watch someone who has not used the app try it on a phone; and check on a device what
no picture showed (the tab row with its two buttons, text at 200%, a screen 600 dp wide, TalkBack on the main paths,
the native screens as drawn).

## 11. Speed on a wide screen (found after the rounds)

The owner: "Investigate why opening the shapes (soon to be 'instruments') on laptop feels slow."

**What was measured.** The press itself, in Firefox (the owner's browser) and in Chromium, headless, on the owner's
laptop, a window 1920 × 1080, on the library's own songs:

| A press, in Firefox | Today | With the fix |
|---|---|---|
| the rail shown, the longest song (146 lines) | 618 ms | 27 ms |
| the rail hidden, the same song | 453 ms | 18 ms |
| the key up or down, the same song | 615 to 845 ms | 21 ms |
| the rail shown, a middle-sized song that reads in three columns | 97 ms | 81 ms |

In Chromium the longest song takes 83 to 118 ms today and 11 to 24 with the fix; a middle-sized song 31 to 58 ms
either way. Drawing the necks themselves is 6 to 14 ms of it.

**The cause.** Every render ends in viewer.js's `layout()`: the rail shown or hidden, the key's − and +, the capo, a
setting, the window resized. `layout()` decides how many columns show the song whole, and it asked by laying the
song out in two, three, four and five real columns in turn and measuring each: 60 to 80 ms a count in Firefox for a
long song, to learn that a song ten windows tall fits none of them. It was 87 to 98% of each press.

**The fix.** `layout()` lets the song's height rule a count out before laying it out, by two tests that keep to the
safe side:

- From the one column as it stands: where the song's lines, each on one row at the columns' smaller size, are
  together taller than five windows, no count is tried, and the page never leaves one column.
- Else the song is measured once, in one column at the columns' size, and a count of n is passed over where that
  height is more than n windows.
- A count neither rules out is laid out and measured as before.

**What does not change.** The layout: the same count, the same boxes and the same chord widths as main on 133 songs
(the library's 109 and 24 short ones) in 1,862 states in Chromium and 450 in Firefox: four window sizes, the rail
shown and hidden, larger text; one, two, three and four columns among them. The viewer's 2,121 tests pass with it,
and two new ones watch every state the page passes through while it is drawn again.

The fix, its tests and the scripts that measured it are on the owner's machine in
`.superpowers/perf/2026-12-03-wide-screen-render/`; the plan's Task 1 carries the code.

## Rules and done

AGENTS.md's: pages load nothing from the network; no innerHTML; the phone agrees with the computer to the byte
(library_assets, the viewer and the Guitar Pro page: regenerate the corpus, the Kotlin side passes); each folder's
AGENTS.md, docs/usage.md and the screenshots in step (docs/screenshots/make.py retakes the ones that show these
parts); tests first; one heavy job at a time. Gates: the whole suite, the corpus regenerated and clean, gradle test,
the app's classes these screens touch through device-test.sh, release-check.sh for the app's packaging, stop-all.sh
--gradle.
