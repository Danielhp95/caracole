# Seven updates: the tuner's look, its widget, YouTube in a search, the sheets' foot, the Filter

The owner, 2027-01-01, with a screenshot of F-Droid's "Tuner" (de.moekadu.tuner):

> Do the following updates: The tuner works well. I would like to make the look different: when we are on the note. Make
> the colour of the note be the signature orange
>
> [...] make caracole broadcast a widget for the tuner itself so that I can access it directly.
>
> When searching for a song. If online, search for the top 3 YouTube videos based on the title. Double YouTube limits for
> this. The idea behind this is to not need to exit caracole when wanting to find a song.
>
> Remove from the bottom of the sheets "Chord shapes from , © 2016 David Rubert, MIT licence. / chords-db licence /
> Private page: the lyrics and chords are other people's work."
>
> On the filter, allow for filtering for type of thing. Like tab, chords, lyrics
>
> On the filter, make each key (musical key) be 15℅ smaller
>
> also, for the tuner, instead of going left to right, make it go up and down like the "tuner" app in fdroid, screenshot

Each part below says what was taken from those words, and what was decided where they leave it open.

## 1. The tuner goes up and down, and is orange on the note

The same day, once it did:

> Move the "Tuning ...." to the top bar. Remove the "+/- X cents" line, i will literally never use it. Do a polishing pass
> to make the aesthetic of the tuner look high quality

> Give me 5 differnet visual companion views for it, I want to make it look pretty

Five were drawn (A to E), and of them:

> I like A and E. Give me 5 versions of combination of those ideas. From A I like that I can see the trajectory of the
> tuning as I move up or down. From E I like the equalizer style aesthetics

Five mixes were drawn (F to J), and the first, F, "Line and bars", was picked: "Do A for the tuner". It was first built as
the A of the five before them, the line with no bars ("why is it not showing the equalizer style visuals that I said I
wanted?"); this is the mix. Of its picture:

> For the tuner, we are missing having the note that we are closest too in the centre of the screen, for the half tone
> above and below, we have the note in the visualizer, but not on the one we want. I want to change that

```
 ‹  Tuner        Tuning E A D G B E

             F#₄                     the note, large: orange once in tune
        [ ↓ Too high ]               the way to take the string, in a pill

 G4   - - ─────────────────────  ▬   the note above
                                 ▬
                           ▬▬▬▬▬▬▬
                  ___● ▬▬▬▬▬▬▬▬▬▬▬   the sound now, its last seconds behind it, the bars out for it
 F#₄  - - ─────────────────▬▬▬▬▬▬▬   the note, its name large, on its line
                                 ▬
                                 ▬
 F4   - - ─────────────────────  ▬   the note below
```

- **High is up, low is down**, on a line for the note and one for each of its neighbours, named at the left: the note
  large (40 px), its neighbours small (15 px), so that the one to reach is read in the chart itself. The dot stays at one
  place from left to right and moves up and down alone; what it did in the last seconds trails off to its left. F-Droid's
  Tuner is GPL: its look is taken from the screenshot, none of its code.
- **An equalizer's bars** come in from the right edge of the screen, one every 5 cents: short at rest, a little longer on
  the three notes' lines. Those near the sound reach out for it, the one at its height to the dot itself, and brighten; as
  it moves they swell and sink as it passes. They rise as a string is struck and sink back as it dies away. In the mix's
  picture the names stood beside them, at the right; the bars would cover the middle one there, so all three are at the left.
- **On the note**, everything that was green is the accent: the note, its words, the dot, its line, its bars and a light
  round them, its name. The words still say it ("In tune", with a tick), so nothing hangs on a colour.

### The look

- **The top bar** holds the way back, drawn as the page's other marks are, the name, and the sheet's tuning at the right.
  With no tuning given (the widget's tuner) the bar ends at the name. A long one goes on to a second line there.
- **The note** is the largest thing on the page, in its middle, with its sharp or flat drawn over its octave's number.
- **The words** stand under it in a pill: an arrow for the way to take the string, or a tick. While a note is close enough
  but not yet held, the words it had stay, dimmed: they never go and come back.
- **The chart** has no box. It goes from the names to the right edge of the screen, each line fading in from the left, and
  takes what height the screen has: about a semitone and a third over the note and under it.
- **How far off is the dot's height alone.** No number says it, anywhere.
- **With no note**, the bar's tuning fork stands in its place, "Play a note" under it, the lines at rest.
- Kept as they were: what it hears, in tune within 3 cents, the 3 seconds a note stays dimmed, the messages where it can't
  listen. **A stays 440 Hz with no way to change it**: the screenshot's 440 Hz, EDO 12 and ♯/♭ controls, its gear and its
  upper box of every note are left out.
- On a phone lying on its side the note and its words stand left of the chart. On a computer it is one column, 40 rem wide.
- With less motion asked for (the system's setting), the dot moves alone: no trail, and the bars stay at rest.

## 2. A widget for the tuner

An Android widget is drawn by the home screen and can't hear the microphone, so it is a button: the bar's tuning fork
over "Tuner", one cell, in the app's colours, light and dark. A press opens the app at the tuner, from anywhere; Back
returns to where you were, ‹ to the library. Nothing else of the app changes: the microphone is still asked for the first
time, and given to that page alone.

## 3. A song's search shows YouTube's top three

The look is A of the pictures shown on 2027-01-01, the rows under what the sites found, picked in the owner's words: "Do
A for both phone and desktop for the youtube design". B had them over the results.

- **For every search for a song**, once you are in the sites' results: a sheet found or not (until now only where the
  sites had none, and one video). None for a query that is an artist's name (the answer's `lead`), which names no song.
- **On YouTube**, under the results: three rows, each the video's picture, its title, its channel and its length. They
  come a few seconds after the results ("On YouTube", "looking", over grey rows of their height meanwhile), below them, so nothing moves under your finger.
- **A press picks that video**: the request form opens under the rows with it, the artist and the title read from that
  very video; **Request** makes the sheet from it, as now. Pressed again, it is let go. Where the sites have nothing, the
  form is open already and the first video picked, as now. The title in the form is a link to the video on YouTube.
- **The limits doubled**: 20 searches an hour (10), and 100 runs of yt-dlp a night, or a day on the phone (50), as each
  search on the phone counts among the day's runs and would take them from the sheets it makes by itself. So a night may
  take the audio of up to 50 songs (25).
- **"If online" is any network**: the phone searched YouTube on Wi-Fi alone until 2027-01-01; a search goes on mobile data too
  (about a quarter of a megabyte). What it *downloads* by itself still waits for Wi-Fi.
- The rest of the exception stays as AGENTS.md has it: one run of yt-dlp a search (`ytsearch3:`), metadata alone, a
  query once in 30 days, the pauses, one at a time, a block's cooldown, and only where caracole can make a sheet from a
  video. Three pictures a search from i.ytimg.com, each kept.

## 4. The sheets' foot

The three lines go, from a sheet's page, a kept version's, a songbook's and a harmonica tab's ("Private page" alone there).
The PDF's link stays; with no link there is no foot. chords-db's licence asks that its notice go with every copy of its
shapes, and each sheet's file holds some: so the notice is in the file, in a comment no reader sees. docs/usage.md
credits chords-db as before. `PAGES_VERSION` 24: both sides ask before redrawing the library.

## 5. The Filter: a type

Its second group was "Matches: Chords, Guitar, Ukulele, Harmonica, Score". It is **Type: Chords, Tab, Lyrics, Ukulele,
Harmonica, Score**: "Guitar" already meant a text tab or a Guitar Pro file, so it gets that name, and Lyrics is new (a
song with its lyrics kept). Any of those on, as before; none of the sites' rows say whether there are lyrics, so Lyrics
keeps your own songs alone. An address saved with `inst=guitar` still works.

## 6. The Filter's keys

Each key's button is 85 % of what it was, in height, width and words. On a touch screen its 44 px target stays, the
part round the button taking the finger's press.

## 7. Redrawing the sheets, several at once

"Redrawing sheets takes a bit of time. can it be paralellized?" Yes, on both sides, and each page is byte for byte what
it was:

- **The chord tables of a page are worked out once a chord**, not once a place it stands in: most of a page's time went
  there.
- **On the computer**, up to six processes build the pages while caracole's own puts each song's files and records in
  place, one song after another (page_workers.py, render.py; a redraw of fewer than 16 songs takes none). The owner's
  154 songs: 24 s before, 2.4 s now.
- **On the phone**, up to four threads work the next songs out while the job puts one in place (PhoneRender's `Ahead`,
  `Made`). A lookup still goes first between two songs, and a song it changed is drawn as it is then. On the same
  songs, the phone's code took 4 s on the laptop, and takes 1.7 s.

## Released

1.11.0 (versionCode 29), 2027-01-01, on the owner's word: "Deploy to fdroid after you are done".

## Not asked, not done

No shortcut on the app's icon and no quick-settings tile. No player inside
the page: a video plays on YouTube (the pages load nothing from the network).
