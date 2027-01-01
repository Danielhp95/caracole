# A tuner on the sheet

The owner, 2026-12-31: "I want to add a tuner to the sheet bar, sitting left of instrument. This will be a chromatic
tuner. Do a deep research for simple yet good tuners that we could draw from. I don't want to reinvent the wheel. Drive
this yourself as I won't be near the computer". And, later that day: "After you are done, do a bug-hunt.Then a check
that the aesthetics and design fits with the rest of the app".

So the decisions below were taken while they were away, each with its reason and its other way. It is out since 1.10.0
(2027-01-01); the plan is `docs/superpowers/plans/2026-12-31-tuner.md`; the research and the scripts that judged the
hearing (`tuner-eval/`) are in `.superpowers/` (not in git).

## Decisions you may want otherwise

1. **The button opens a page of its own, and ‹ brings you back to the sheet where it was**: same place, same key, same
   instrument. *Why*: caracole serves every sheet in a sandbox, since a sheet holds text from other sites, and both
   Chromium and Firefox refuse the microphone to a sandboxed page (tried in both). *Instead*: loosen the sheets'
   sandbox (`allow-same-origin`), and the tuner could open over the song; a script that ever slipped into a sheet would
   then act as caracole's own page, on a server with no sign-in. That trade is yours to make, so it isn't made here.
2. **In tune is within 3 cents**, said once the note has held it for 0.3 s, and unsaid past 5. The marker and the cents
   keep moving inside it, so you can still aim for 0. *Why*: real guitar strings read steady to 1 to 4 cents over two
   seconds, so 3 can be reached; two strings 5 cents off in opposite directions beat about twice a second at the high E.
   *Instead*: 5, as thetwom's Tuner has by default.
3. **Chromatic alone**: no strings to pick, no presets. The sheet's own tuning is one line at the top, in the words the
   sheet's head has ("Tuning E A D G B E", "Tuning Drop D"), for the instrument you chose there.
4. **No settings. A is 440 Hz, always**: the owner's own word, the same day, when it had been built with a setting for
   it (415 to 466): "ALWAYS make it 440hz", "don't even allow for other frequencies". So nothing sets another, not the
   page, its address or the browser's storage. What else tuners offer (temperaments, transposing, needle styles, a tone
   to match, history) is left out too.
5. **On the sheets, a kept version's page and the songbooks; not on a harmonica tab's page**, whose bar has no room for
   it on a phone without cutting the harp's name, and whose player can't tune their instrument. Nor on the Guitar Pro
   page: its bar is another one; a later step if you miss it.
6. **On a narrow phone the bar's buttons are 44 px wide in place of 48**, so that every word and the whole key stay:
   see The bar.
7. **The Android app now asks for the microphone**, the first time you press Tuner and never before. F-Droid shows the
   new permission at the update, so the release that brings it says why.

## What you see and do

Since 2027-01-01 the scale goes up and down, between the notes above and below, in tune is orange, the tuning is in the
top bar and the number of cents is gone: [the seven updates](2027-01-01-seven-updates-design.md). The rest here stands.

```
 phone                                      the same, in tune

 ‹  Tuner                                   ‹  Tuner
 ───────────────────────────────            ───────────────────────────────
 Tuning E A D G B E                         Tuning E A D G B E


              A₂                                         A₂            (green)


 | low · · ┃ · [   ] · · · high |           | low · · · [ ┃ ] · · · high |

            Too low                                  ✓ In tune
              −12                                        −1
```

- Press **Tuner**: the page opens and asks for the microphone; say yes, and it listens at once. Play a note: its name
  large, its octave small, and where it stands between its neighbours on one fixed scale, flat on the left.
- A black key has both names in music; it is shown with a sharp, and with a flat where the sheet's own tuning names one
  (E♭ A♭ D♭ G♭ B♭ E♭).
- The words say the same as the marker: "Too low", "Too high", "✓ In tune", and the cents under them. So nothing hangs
  on telling green from grey.
- The note stays, dimmed, for 3 seconds after it has died away, so you can look up from the peg. With nothing heard:
  the bar's tuning fork, pale, in the note's place, and "Play a note".
- The screen stays on while it listens. After 2 minutes with no note it stops listening, and says so, with **Listen**;
  since 1.11.0 coming back to it (from the home screen's widget, say) starts it again too.
- It listens only while you look at it: another tab, another app or a locked phone closes the microphone, and coming
  back opens it. Nothing is recorded, kept or sent anywhere.

When it can't listen it says why, and what to do, as caracole's other pages say a message (2026-12-28-buttons-to-be-
seen.md: "a glyph, one line, and a button that leads on"): the fork in a square, a heading, a line, and **Listen**, as
wide as they are, to try again. The page takes their stylesheet for it, so that the two stay one look.

| What happened | What it says |
|---|---|
| Waiting for your answer | **Allow the microphone.** The tuner hears your instrument through it. Nothing is recorded or sent. |
| You, or the browser, said no | **Microphone not allowed.** Allow it in the browser's settings for this page or, in the app, in Android's settings for caracole. |
| No microphone | **No microphone found.** Connect one, then press Listen. |
| It won't open | **Microphone didn't open.** Another app may be using it. |
| It is open, but gives nothing for 3 seconds (muted, or its switch off) | No sound from the microphone (in the place of "Play a note") |
| It is unplugged, or taken away | **Microphone went away.** Connect it again, then press Listen. |
| Opened over plain http from another device | **No microphone here.** Browsers give it only to a page at a safe address. On a phone, use the caracole app. On the computer caracole runs on, open 127.0.0.1:8737/tuner. |
| The browser waits for a press | **Ready to listen.** Press Listen to start. |
| No note for 2 minutes | **Stopped listening.** There was no note for 2 minutes. |

## The bar

A sheet's bar on a phone: ‹, − key +, Tuner, Instruments, Settings, and Play on a song with its recording. One tool more
took the key from 107 px to 63 on a phone 360 px wide, and to 19 with Play; "mixolydian" needs 58. So:

- Every button of the bar is 44 px wide on a phone narrower than 412 px with Play, the least a finger needs, in place of
  48; its height stays.
- The key's own text may reach 12 px into the empty side of − and +, which stay as wide to a finger as they were.
- Every tool keeps its word from 360 px up, Play or not. Under that, with Play, Instruments is its icon alone, as it was.
- From 360 px up nothing is narrower than 44 px, and the key shows whole: "mixolydian" and "Am (+2)" at every width from
  320 px; only "C#m (+2)" with Play loses its end, 8 px at 360 px (11 before the tuner) and 3 at 412.
- In the app a pinch draws the text alone larger, up to 250 %, while the buttons stay: with the tuner among them the
  words ran into each other at 130 % on a song with its recording, and at 200 % the key had no width left. So a word
  under an icon grows one and a half times at most, and not at all with Play on a phone.
- On a computer the toolbar's tools are icons alone when its row is narrower than 44 rem (37.5 before): five tools with
  their words need it.

## Approaches

**A. Loosen the sheets' sandbox**, the tuner a card over the song. The nicest to use; gives up a line of defence on
every sheet, for a page opened now and then. **B. A page of its own** (taken): the sheets stay as they are, the
microphone is asked for by one page that holds nothing but caracole's own words, and the phone and the computer serve
the same page, as they do the Guitar Pro page. **C. An outer page that holds the microphone and frames the sheet**: both
gains, at the price of every sheet's address, printing and Back. Also refused: a tuner in Kotlin with a bridge into the
page (two tuners, and the app has no such bridge by design); and a popup (phones have none).

For the hearing: **our own 200 lines over McLeod's method** (taken), which is what the good small tuners use (pitchy,
Tartini). No library fits as it is: the best-known web tuner, cwilso/PitchDetect, got 60 % of low E readings wrong in
noise; qiuxiang/tuner and the npm pitchfinder carry GPL code, which caracole (MIT) can't; pitchy is sound but reads
nothing into a note dying away, where the trouble is. The method is published; no code is copied.

## How it hears

`tuner_pitch.js`, numbers in and numbers out, no page and no audio, so that it is tested by itself.

1. The microphone as it is: no echo cancelling, noise suppression or automatic gain, each of which bends a held note.
2. **A high-pass at 30 Hz, before anything else** (two of the browser's own filters). Room rumble below 20 Hz is as loud
   as a guitar on many microphones. On the recordings below it left 5 to 27 % of the guitar readings usable; filtered,
   22 to 84 %. No tuner the research read says so.
3. Every 50 ms, the last 8192 samples (171 ms; twice as many at 96 kHz): McLeod's NSDF, and the first hill whose top is
   within 90 % of the highest's. 5.3 periods of a five-string bass's low B.
4. The period is measured again 2, 4, 8… periods on, which takes the error at a whistle's 2,400 Hz from 4 cents to 0.03.
5. **The note ringing is remembered.** As a string dies away its octave outlasts it, and a plain reading jumps there. So
   a reading stays with the note ringing while the sound still repeats at it, until the string is struck again (the
   level jumps by half).
6. A note starts at a clarity of 0.85 and a level of 0.0015 (about 55 dB before a phone), and goes on down to 0.75 and
   0.0005. Three readings must agree before a new note shows: 0.15 to 0.35 s after the string is struck.
7. **A note that comes with no strike must be louder**: 0.004, and a quarter of the loudest of the last 3 s. A slurred or
   a sung note is; a hum that was always there, or what is left of a string, isn't. Without this rule a faint mains hum
   took the page over as each string died away. As the microphone opens its first window fills, so the level rises with
   nothing struck: for half a second nothing counts as a strike, and a hum already there shows nothing.
8. **Strings that ring on under the next are told from it.** You pluck a string, then the next, and the first still
   rings. Two a fourth apart repeat together two octaves under the upper one, and the page showed that low note, which
   nobody played (the hunt's find: 13 of 60 pairs of guitar strings, for over half a second). So where the note isn't
   read clearly, the last three notes shown are each taken out of the sound (each sample less the one a period later:
   a string goes with all its partials, another stays), and what is left is the note, if with that one taken out instead
   the older string is there.
9. What shows is the median of three readings, then a One Euro filter: still while the pitch is, quick once it moves.

Measured on real strings (University of Iowa's recordings, free for any use: 66 notes of a double bass, a guitar's six
strings and a flute, E1 to B5), as the shipped file reads them, of the time a note is shown:

| | octave number wrong | another note | never shown as itself |
|---|---|---|---|
| a quiet room | 0.2 % | 0 % | 0 of 66 |
| a phone's microphone, no bass, some noise | 2.2 % | 0 % | 4 of 66, three of them shown an octave high |
| a loud room (noise 12 dB under the note) | 1.8 % | 0 % | 18 of 66 |
| a quiet room with mains hum 19 dB under the note | 0.7 % | 6.6 % | 0 of 66 |

An octave wrong is the small number alone: the name and the cents are right. The 6.6 % are a double bass's strings beside
the hum's own 50 Hz; a hum 10 dB under the note spoils most readings. Silence, hiss, room noise, rumble and a steady hum
by themselves show nothing. Somebody talking shows their pitch now and then, never "in tune". Made tones from B0 to C8:
within 0.03 cents clean, and 1 cent with noise 30 dB under; a headset's microphone (16 kHz) is good up to C6. One reading
takes about 1 ms on the laptop, and up to 6 while strings ring together.

Strings over one another, the same recordings (guitar, bass, ukulele and violin tunings):

- one struck while another rings, 252 pairs: each shows its own name within half a second, and no other note shows for
  as long as that;
- over 8 s of listening, a note nobody played shows for about 4 % of the time at most in any second; cents are within
  about half a cent of the same string's alone in 95 readings of 100, never "in tune" falsely;
- every string in turn, each left to ring: a note nobody played 1.3 % of the time in a quiet room, 2.9 % through a
  phone's microphone without its bass, where a low G shows an octave high.

What it can't do:

- three strings or more that all ring on loudly (longer than a guitar's do) may show a low note nobody played: damp
  them;
- a string struck an octave over one still ringing often keeps the lower one's name until that fades: their partials are
  the same;
- a loud hum (19 dB under the note) may show as the string dies away.

Not tried: an instrument in a room, a phone's own microphone. Those are yours to try; the figures to change are named at
the top of each part of the file.

## How it is built

- `GET /tuner` (tuner_routes.py, tuner_page.py): one page, the same bytes for everyone but for the library's name in its
  title. It is caracole's own page, in no sandbox, at caracole's own origin; its policy runs its own scripts and
  stylesheet by their hashes and loads nothing (`default-src 'none'`). It writes nothing and asks caracole nothing.
- `tuner_pitch.js` (the hearing), `tuner.js` (the microphone, the states, the page), `tuner.css`, `tuner.html` (the
  markup, its blanks filled by either side).
- The sheet's link carries the rest in its fragment, which reaches no server: `#from=` the sheet's address with its
  choices, `tuning=`, and the theme. The page reads them as text, and follows `from` only to its own origin.
- The phone's server answers the same page (`TunerPage`, `TunerRoutes`), held to Python's by the corpus
  (vectors/web/tuner.jsonl), its files copied at build time.
- The app: `RECORD_AUDIO` and `MODIFY_AUDIO_SETTINGS` in the manifest, both of which the WebView needs; a microphone no
  requirement to install. `onPermissionRequest` grants the microphone alone, to the app's own origin alone, while the
  page shown is `/tuner`; Android's own question comes first, the first time. Seen on the emulator (Android 16, its
  WebView): the page listens with no press, keeps the screen on by its own request, and closes the microphone as the app
  goes out of sight; Android's switch for every microphone, turned off, shows "No sound from the microphone", and Android
  itself offers to turn it on.
- The theme's two palettes leave guitar.css for a file of their own, `theme.css`, which both pages take. The tuner's
  stylesheet is the one caracole serve's own pages share (`pages.PAGE_STYLE`), then that, then `tuner.css`.
- `PAGES_VERSION` goes up by one: the bar of every sheet changes.

## Left out, and why

Guitar strings to pick and alternate tunings (asked for: chromatic). A tone to match, a sound or a shake at "in tune"
(tuners' users complain of the microphone hearing them). Hertz, temperaments, transposing instruments, history,
sensitivity. A tuner on the library page. A worker or a worklet: one reading is far shorter than the time between two.
