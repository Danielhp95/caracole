# The Guitar Pro page's bar: the tempo's words, text size and theme

2026-12-10. A small change. The owner's picks on the canvas: **1C** and **2C**. The pictures are in
`.superpowers/design/gp-bar/mocks/` (`t-c-phone.png`, `t-c-desk.png`, `s-c-phone.png`, `s-b-desk.png` for the
laptop's panel, `s-a-light-phone.png` for it at work); `mock.py` beside them holds the throwaway patch each was
made with, its CSS the look to copy.

## Why

The owner, of the page alphaTab draws a Guitar Pro file or a text tab on (web/guitar_page.py, guitar.js,
guitar.css): "show the text (tempo) next to the sliding bar", and "choose text size and colorscheme (light, dark,
auto) on the settings, as per the chords sheet". Today the slider has "100%" beside it and no word, and More
holds the file and Back to the start alone.

## Goals

- The tempo's slider says what it is and what it comes to: "Tempo", and "96 bpm · 100%".
- More opens Settings, in the chord sheet's form: the tab's size and the theme, then the file.

## Non-goals and anti-goals

- View stays in the bar, as it is (2C, not 2B). Play, Tracks and the header don't change.
- No new tool in the bar; the bar's height never changes.
- Nothing is loaded that isn't today; the page's policy changes only by its own scripts' and stylesheet's hashes.
- Not a second look: the Settings' parts are the chord sheet's own (its heading, its Text line, its segmented
  control), in the page's tokens.

## Approaches

- **The page's own controls, kept in its address (picked).** The page is served in a sandbox with no storage,
  as a sheet is under caracole serve, where a sheet keeps its choices in its address. The Guitar Pro page does
  the same.
- **Share the sheet's kept choice (`caracole-viewer-theme` in localStorage).** The sandbox refuses storage: it
  can't.
- **Take the sandbox off to have storage.** It would give the page caracole serve's origin, with alphaTab's
  bundle running in it: the invariant says no.

## 1C. The tempo

- Under 1200 px, Tempo's panel is two lines: "Tempo" at the left and "96 bpm · 100%" at the right (the bpm in
  the text's colour, the % muted), over the slider at the panel's full width.
- From 1200 px, in the bar: "Tempo" (muted), the slider, then "96 bpm · 100%". The chips keep to their box, as
  now.
- The bpm is the tempo of the bar the cursor is in, times the slider's %, rounded to a whole number: it follows
  a file that changes tempo, as it plays and when the cursor is moved. Before anything is played, the file's
  first tempo.
- Where nothing gives a tempo (a text tab that states none, whose song's sheet states none either: its tempo is
  the converter's own): the % alone, no bpm. A text tab played at its song's tempo (a sheet of the song states one,
  `data-tempo`) says that bpm: it is the tempo played.
- The slider (50 to 125 %, by 5) and the Tempo tool's "100%" over its word are as today. The slider's name for
  a screen reader stays "Tempo"; its value is said as "96 bpm, 100%".

## 2C. Settings, in More

More opens a panel headed "Settings" with a ×, in place of its menu:

- **Text**: at the left a stepper, A−, the size, A+; at the right Auto, Light, Dark.
- **File**: Download (a text tab's "Text"), and Back to the start, as today.

Under 1200 px it is a sheet at the foot, over the bar's top edge, as the chord sheet's Settings; from 1200 px a
panel 400 px wide over the bar's right end. No backdrop: the score stays in view and changes as you press. It
closes by ×, Escape, a press outside it, or More again; the focus goes back to More. One of Tempo's panel,
View's menu and Settings is open at a time, as now.

**The size** is the tab's, in % of the size the page draws it at today (which stays 0.8 of alphaTab's own under
600 px, 1 from there): 75, 100, 125, 150, 175 and 200 %. A press draws the score again at that size and keeps
the bar that was in view in view; A− and A+ are inert at their ends (`aria-disabled`, said). It changes nothing
but the score: the page's own words keep their size.

**The theme** is the sheet's: `html[data-theme]` "light" or "dark", none for Auto (the system's). The page's
colours and the score's follow at once (the score is drawn again with the tokens' colours, as it is today when
the system's scheme changes).

**Kept in the address**, as a sheet's are under caracole serve: `#theme=light` or `#theme=dark` (none for Auto),
`#size=125` (none at 100), written in place with no history step, read as the page opens, so a reload and Back
keep them. A value it doesn't know is ignored. The theme is applied before the body is drawn.

**Between a song's sheet and its tab**: the sheet's link to the Guitar Pro page carries the sheet's theme
(`caracoleScreen.carry`), and the page's Sheet icon carries its own back (`#theme=`). A tab opened from the
library's card starts at Auto and 100 %: nothing there knows a choice, as for a sheet.

## The phone, the tests, the documents

- `server/guitar/GuitarPage.kt` follows guitar_page.py to the byte; the corpus is regenerated
  (tests/test_conformance_guitar.py). The page isn't written into the library: `PAGES_VERSION` stays.
- tests/test_web_guitar.py (the markup, the policy) and tests/test_web_guitar_browser.py (the words beside the
  slider and their bpm as the slider moves; Settings opening and closing; a size's redraw; each theme's colours
  on the page and in the score's header; the address written and read back; no policy violation).
- docs/usage.md and src/caracole/web/AGENTS.md in the same commits.

## Left to the builder

- The markup (a `<dialog>` shown non-modally, or the `<details>` there is) and where the theme is read early.
- The dark and light palettes under `html[data-theme]` for this page's stylesheet.
- How alphaTab gives the tempo at the cursor, and how the place in view is kept across a redraw.

## Calls caracole made, for the owner to check

1. The bpm follows the bar being played, not only the file's first tempo.
2. A text tab with no tempo of its own or of its song's sheet shows the % alone.
3. Sizes are 75 to 200 % by 25; 100 % is today's size on that screen.
4. The choices live in the page's address: they hold on a reload and between a song's sheet and tab, and a tab
   opened from the library starts at Auto and 100 %.
5. Settings has no backdrop, so the tab is seen changing.
