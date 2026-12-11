# Text tabs for textab.js's tests

Made-up tabs, written for these tests: invented notes in the *shapes* of real text tabs a library keeps (their line
layout, names, bars, marks, repeats, rhythm lines), never a real song's notes or words. The repository is public.
test_web_textab.py reads each; the real file that showed each shape is named, nothing of it copied.

| File | Its shape | Shape seen in |
|---|---|---|
| `ug-bars.txt` | `[Intro]`, a chord line, six named lines with an inner bar line | Ultimate Guitar's tab of Ren, Pink Heineken |
| `ug-nobars.txt` | six named lines of one long bar, no inner bar line | Ultimate Guitar's tab of Jorge Rivera-Herrans, Just a Man |
| `ug-dense.txt` | two blocks with a run of frets and no dashes between (`22222-33333`, `(353)`, a `33` that is 3, 3), one run on the D string between two on the A string | Ultimate Guitar's tab of Jorge Rivera-Herrans, Warrior of the Mind |
| `ug-repeat.txt` | eight short bars, slides and vibrato, `[x2]` after the last bar of one line, marks on an indented line under the staff | Ultimate Guitar's tab of Ren, Patience |
| `ug-names.txt` | names with no bar after them (`E-----`), two-digit frets, ` x3` after a line, a second block of five lines | Ultimate Guitar's tab of Glass Animals, Gooey |
| `ug-dropd.txt` | `[Intro]`, six lines named `E B G D A D` (drop D), power chords on the two low strings | Ultimate Guitar's tab of Jorge Rivera-Herrans, Thunder Bringer |
| `nothing.txt` | a title, credits and a capo note, and no staff | gametabs.net's tab of Undertale, His Theme |
| `gt-rhythm.txt` | a rhythm line (`E E E E E. E. E`) over six lines named with `||`, two bars; three blank lines; a second system of unnamed `||` lines with repeat marks (`*`) and an `S` | gametabs.net's tab of Undertale, His Theme |
| `gt-rest.txt` | a `^` line, a rhythm line whose `H` stands over no fret, a double bar inside the staff, `*` marks, a grace note `0g3`, `--` after the last bar | gametabs.net's tab of Cowboy Bebop, Waltz for Zizi |
| `gt-tie.txt` | a rhythm line of `S`, `E` and `E.` over unnamed lines that start in the first column, a bar line and a closing `||`, `L` ties on the two low strings | gametabs.net's tab of Undertale, Megalovania |
| `indented.txt` | a barred block with a palm-mute line under it, then a block whose every line is indented by one space where its opening bar would be, `x2` after its last line, a palm-mute line under it | the library's text tab of Final Fantasy VII, Still More Fighting |
| `gt-ten.txt` | `H` and `Q` over right-aligned two-digit frets (`9` over `10`) | gametabs.net's tab of Final Fantasy VII, Still More Fighting |

The `measure-*.alphatex` files are made-up scores, every note invented, for helpers/textab_measure.py and
test_web_textab_measure.py: each written as ASCII tab in several spacings, converted, and its rhythm scored.

| File | Its shape |
|---|---|
| `measure-riff.alphatex` | 4/4, eight bars: eighths, sixteenths, a dotted eighth, quarters and halves, chords, muted notes, rests inside a bar, a whole-note chord |
| `measure-ballad.alphatex` | 4/4, eight bars of an arpeggio: eighths, a dotted quarter, sixteenths, a dotted eighth, chords held a half, rests at a bar's end |
| `measure-waltz.alphatex` | 3/4 (its tab says "Time signature: 3/4"), six bars: quarters, chords, eighths, a dotted half |
| `measure-entries.alphatex` | 4/4, eight bars: riffs entering after a rest (a quarter, an eighth, a half) beside bars of even quarters, a chord held from beat 2 |
| `measure-triplets.alphatex` | 4/4 in drop D, four bars: triplet eighths beside quarters, straight eighths and sixteenths, power chords |
