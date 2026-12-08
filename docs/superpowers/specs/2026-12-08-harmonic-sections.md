# Harmonic sections, progressions and colour: scoping review (2026-12-08)

Question: how can caracole split a song into its harmonic sections, write each one as a key-free progression, and let the library be filtered by progression and by harmonic colour (more than home / away / pull)? Form: a scoping review (the owner's choice). The protocol and the PRISMA-ScR checklist stay with the owner. Four strands ran in parallel: sections, notation and matching, colour, and the existing code. The sources listed are those the agents checked; full-text reading was limited (noted per strand).

## 0. What caracole already has (code, read-only)

- **Roman numerals and relations:**
  - `viewer/harmony.py` `numeral()` :437 and `relation()` :454 (in / secondary / leading / borrowed / outside).
  - Borrowed chords go through `_BORROWS` :277: parallel minor first, then Mixolydian, Lydian, Dorian, Phrygian.
- **Home / away / pull:**
  - `_FAMILIES` (harmony.py:282) gives a chord's family by its scale degree alone: I, iii, vi are home; ii, IV away; V, vii° pull.
  - A chord outside the key gets no family.
- **A section's progression:**
  - `harmony.progressions` :1241 gives each section its cycle folded, a catalogue name (`CATALOGUE` :183, about 30 entries) and its ending (authentic, plagal, half or deceptive).
  - The match is in any key and from any starting chord (`progression_key` :869).
- **Search by progression:**
  - The data: `progressions.py` stores kv `render:progressions:<id>`.
  - Where it's searched: `caracole search --progression`, `/api/search`, the library's `#prog=` and the card's chips.
  - The phone has all of it too (Kotlin).
- **Gaps:**
  1. An auto sheet has no sections: only `[Intro]`, `[Chords]`, `[Instrumental]` and `[Outro]`, and a sung block merges into the `[Instrumental]` before it.
  2. One key per song: no modulation, no key per section.
  3. No filter by colour: relations and families aren't kept in the stored record.
  4. Human sheets' labels are free text: "Verse 2" isn't recognised as the same section as "Verse 1".
- **Bound by:**
  - the conformance corpus (harmony.json, the harmony and progressions vectors, merge.jsonl), so the Kotlin side has to follow;
  - PAGES_VERSION, whenever a sheet's look changes.

## 1. Splitting a song into sections

| Method | Labels | Reported accuracy | CPU / licence |
|---|---|---|---|
| MSAF / spectral clustering (McFee & Ellis 2014) | letters | Harmonix HR.5F .26, PWF .59 | light; MIT |
| CBM, bar-wise self-similarity + DP (Marmoret, TISMIR 2023) | boundaries | RWC-Pop HR.5F .64 | numpy; Zenodo |
| **LinkSeg** (Buisson, ISMIR 2024) | functional, 7 classes | Harmonix HR.5F .57, PFC .77 | 1.5 MB ONNX; **CC-BY 4.0**; uses any beat tracker |
| All-In-One (Kim & Nam 2023) | functional, 8 classes | Harmonix HR.5F .66, PWF .74 | Demucs needed: minutes per song; NATTEN; madmom models CC BY-NC-SA |
| SongFormer (2025) | functional, 8 classes incl. pre-chorus | HR.5F .70 | ~300M-parameter SSL front end; MuQ weights NC: no |
| FORM, repetitions in the chord string (de Haas 2013) | letters | Billboard PWF .43 | trivial; no code |
| Pitchclass2vec (2023) | functional, from chords | Billboard PWF .55 | small; no licence |

**Finding:** no published method combines per-beat chords with audio for functional labels. Mauch et al. 2009 and Pauwels et al. 2013 show that repetition and chords help each other. McGill Billboard (chords and sections, 740 songs) is the dataset to measure against.

**For caracole:**
1. **Bar grid and repeats.** Lay the heard chords on bars from the downbeats already kept in `Heard`. Find repeated runs of bars with a bar-wise self-similarity matrix plus DP, giving letters (A B A B C B). This needs no model and runs in milliseconds.
2. **Names.**
   - Where there are lyrics, a repeated text block is the chorus (`align._repeated` already pairs these).
   - Where there's a human sheet, its labels.
   - Optionally LinkSeg's ONNX model (CC-BY), voting a function per segment.
   - All-In-One and SongFormer cost too much or are non-commercial.

## 2. Writing a progression down and searching it

- **Key:**
  - Keep the two best keys and the margin between them (Temperley's Bayesian profiles, or the HMM key-finders of ISMIR 2006/07).
  - Give a section its own key only when it clearly beats the song's key: a cheap way to catch a modulating bridge.
  - Audio models (OctaveNet 2024, S-KEY 2025) are an option.
  - The neural Roman-numeral models (AugmentedNet, ChordGNN) need notes, not chord symbols, so they don't apply.
- **Layers to store per section:**
  - `core`: triads (mir_eval `triads`).
  - `full`: sevenths.
  - **Interval:** the steps from each chord to the next, which needs no key (Hanna, Robine & Rocher 2009), so a search on it still matches when the key was wrong.
- **The loop:**
  - It's the smallest repeating period of the bars, with one mismatch allowed per cycle.
  - Keep it rotated to the tonic, and keep the raw sequence too.
  - A passing chord (half a beat between neighbours a step apart) is dropped only in a layer that can be switched off.
- **Queries:**
  - **Exact:** an n-gram index of 2–6 chords per (song, section label).
  - **Pattern:** a small pattern language, e.g. `2m 5 1`, `.` any chord, `*` any run, `[4|2m]` a choice. No ready-made chord-regex engine exists.
  - **"Similar to song X"** in two steps:
    1. TF-IDF over n-grams, so that I–V–vi–IV weighs little (Chander & Quinn, Billboard vs Yale-Geerdes loops).
    2. Rerank by Smith-Waterman alignment with a small cost table in the spirit of Tonal Pitch Space. Alignment beat TPSD in most comparisons; HarmTrace was better still, but it is Haskell and barely maintained.
- **Hooktheory's Trends API** is the only external progression → songs service. It needs a login and offers no data dump, so: no; the index stays local.

## 3. Colour beyond home / away / pull

Each rule is written in Roman numerals against the key, and each loop is matched in every rotation. "Feel" means how a colour is often heard: theorists' descriptions, not measurements (see the notes).

| Colour | Rule | Often heard as | Source |
|---|---|---|---|
| Mixolydian ♭VII | ♭VII major in a major key (I–♭VII, ♭VII–I) | bluesy, open, rock instead of a pull home | Open Music Theory (OMT) §7.12; Biamonte 2010 |
| Double plagal | ♭VII–IV–I | anthemic arrival without a dominant | OMT §7.12–13; Biamonte 2010 |
| Chain of fourths ("Hey Joe") | ♭VI–♭III–♭VII–IV–I | a long rolling approach home | OMT §7.13 |
| Aeolian shuttle | i–♭VII(–♭VI–♭VII) | brooding, no tension and release | OMT §7.12 |
| Aeolian cadence | ♭VI–♭VII–I | heroic, triumphant | OMT §7.12 |
| Dorian shuttle | i–IV (major IV in minor) | cool, funky minor, not sad | OMT §7.12 |
| Lydian shuttle | I–II (major II, not heading to V) | floating, dreamy | OMT §7.12; Spicer 2017 |
| Lament | bass 1–♭7–♭6–5 | mournful descent | OMT §7.10 |
| Andalusian | i–♭VII–♭VI–V | Spanish, dramatic | Manuel 2002, JAMS 55(2) |
| Minor iv | iv in major, IV–iv–I | bittersweet sigh | OMT; Moore 1992 |
| Borrowed chord (general) | ♭III, ♭VI, ♭VII, iv, ii°, v in major | darker shading in a happy key | Moore 1992; Everett 2004 |
| Picardy third | minor song, section ends on major I | sudden brightening | Maimon et al. 2021 (preprint) |
| Doo-wop | I–vi–IV–V | 1950s sweetness | OMT §7.9 |
| Axis | I–V–vi–IV, any rotation | hovers between major and relative minor | Richards 2017, MTO 23(3) |
| Hopscotch | IV–V–vi–I | lifting, post-2010 pop | OMT §7.9 |
| Royal Road (王道進行) | IV–V–iii–vi | yearning, bittersweet (J-pop) | Ramage 2023, MTS 45(2) |
| Circle of fifths | 4 or more roots falling a fifth | rolling, inevitable | OMT §7.10 |
| Chromatic mediant | to a major triad a third away, outside the key (I→♭VI, I→III) | cinematic lift | Capuzzo 2004; Li 2026 (MTO 32.1) |
| Neo-Riemannian P/L/R, hexatonic | neighbouring triads sharing two notes | eerie glide | Capuzzo 2004 |
| Secondary dominant | major or dominant-7 chord resolving down a fifth to a diatonic chord (II7→V) | extra push | standard theory |
| Tritone substitution | ♭II7→I | slinky jazz slide | Biamonte 2008, MTO 14(2) |
| Backdoor ii–V | iv7–♭VII7–I | warm, soft homecoming | Coker 1997 (not checked) |
| ii–V chains, Coltrane changes | ii–V pairs to new keys; key centres a third apart | restless; kaleidoscopic | Demsey 1991 |
| Colour chords | sus2/4, add9, maj7, m9, 9/11/13 | sus open; maj7 tender; m9 mellow | Lahdelma & Eerola 2016 (measured) |
| Deceptive cadence | V→vi or V→♭VI | surprise, poignancy | OMT §7.9 |
| Rock retrogression | IV→I, V→IV more than V→I | laid back, rock rather than classical | de Clercq & Temperley 2011 |
| Pedal point | the same bass ("/X") under 3 or more chords | hypnotic, building | Capuzzo 2004; detectable only when the bass is written |

**Notes:**
1. **♭VII is ambiguous.** Moore reads it as a mode, Temperley 2011 as overstated. So: one label, "♭VII colour", with a sub-label: Mixolydian when V is missing, borrowed when V is there.
2. **Axis loops leave the tonic unclear.** Label them by the loop's name, not by I or vi. Labels that depend on the key need the key's confidence.
3. **Overlaps.** The Andalusian and the lament overlap. Take the longest match, and require it to repeat or to fall at a section boundary.
4. **Evidence.** Experiments back single chords and stability (Lahdelma & Eerola; McDermott 2010; Arthur 2018; Huron 2006), not the loops. Write "often heard as".
5. **Out of reach.** The melody–harmony split (Temperley 2007) needs the melody. A line cliché has no verified source: leave it out.
6. **Next read for more labels:** Doll, *Hearing Harmony* (2017), with its appendix of harmonic schemas. Not checked.

## 4. Second pass: blind spots

A reviewer read the proposal against the code and ran its rules on small chord lists. A second search covered what the first skipped. Finding 1 was re-checked by hand and holds.

1. **The key reading fails the songs colours are for.**
   - Checked: a 12-bar blues in C is read as F major (F7 "borrowed from F Mixolydian", G7 "from F Lydian"). A Dm7–G vamp is read as C major.
   - Cause: `theory.estimate_key` (:416) tries only major and minor, and `keys.py` is a second estimator.
   - Fix: find the tonic first, then its mode among all seven. Run a blues pass first: dominant 7ths on two of I, IV and V make I7 and IV7 home (Open Music Theory 6.8). Use one estimator in place of both.
2. **A last-chorus lift reads as borrowed chords.**
   - C G Am F ×2, then the same a semitone up, is read as B♭ minor.
   - About 60% of the key changes in 1960–90 No. 1 hits were this lift; almost none since 2010 (Dalla Riva 2025, a data blog).
   - Fix: before any key work, find transposed copies of a loop (`progression_key` is key-free). Mark them "lift +1" or "+2". Call it a modulation only when the new tonic holds a whole section.
3. **One misheard chord becomes a colour.**
   - 37–46% of chord-recognition errors fall on chords outside the key (arXiv 1911.04973).
   - Experts agree on only 73% of major/minor labels (Koops et al. 2019).
   - BTC has no slash chords and no 9ths (btc.py:43).
   - Fix: take colours from the folded loop only, played at least twice, and mark them "heard" when they come from audio. No bass-line or extension colours on auto sheets.
4. **Human sheets have no bars.**
   - Because of this, a song's human loop and its auto loop differ.
   - iReal charts carry their own marks, endings and repeats (ireal.py:30).
   - Fix: take loops from the chord string for every source, and use bars only to cut auto sheets into sections. Use iReal's own marks. Fill "same as verse 1" by its label.
5. **The phone must agree to the byte.**
   - The e2e test expects one auto version with one digest (phases 12–13).
   - Fix: whole-number scoring with fixed tie-breaks, in a corpus area of its own. LinkSeg on the computer only, or not at all.
6. **Bars assume four beats.**
   - See merge.py:25 and :445.
   - Fix: use bars only where the downbeat period is regular, and fall back to the chord string otherwise. Count N.C. as a symbol.
7. **Labels aren't just "Verse 2".**
   - Musicals label by character ("ODYSSEUS"). LaCuerda writes Estribillo and Coro. J-pop has A-melo, B-melo and sabi (RWC's labels), and K-pop has the drop (Osborn 2023).
   - Fix: a canonical set plus a multilingual synonym table. Keep unknown labels, and group sections that play the same loop.
8. **Jazz floods the filters** (an inference).
   - Fix: read iReal charts against their local ii–V key areas, or give them named schemas only. Add AABA, ABAC and 12-bar as song-form tags.
9. **Nobody knows how often a chip matches.**
   - The local database has 2 songs, so this can't be measured here.
   - Fix: a dry run over the live library first. Ship a chip only between about 2% and 25% of songs.
10. **No way to tell it works.**
    - No annotated corpus of modes or borrowed chords exists (ISMIR 2021 LBD).
    - Fix: a gold set from the library itself: human and auto versions of the same song, iReal against UG, and the owner's own list labelled by hand. Set targets before building.
11. **"Similar to this song" fits neither offline nor the phone.**
    - Fix: compute it in the page's JavaScript from the progression keys the cards already carry. Leave alignment out of the first version. Chord embeddings (Bunks et al. 2023) can come later.
12. **Naming by lyrics needs lyrics.**
    - The phone's chords-only sheets have none, and `align._repeated` pairs single lines, not blocks.
    - Lyric self-similarity reaches about 60–67% boundary F (Fell et al. 2018 and its follow-up).
    - Fix: lyrics only vote. LLMs don't help: GPT-4o corrected chord recognition by only 1–3% (Chang et al., ISMIR 2025).

## 5. How it fits caracole (revised after the second pass, nothing decided)

1. **Measure before building.**
   - A dry run over the library: what share of songs each colour would match.
   - A gold set from the library itself, with targets for key accuracy and colour precision.
2. **One key reader that knows modes, blues and lifts**, replacing both estimators:
   - the tonic first, then its mode;
   - a blues pass;
   - lifts found first;
   - a key per section only when it holds the whole section;
   - the two best keys and their margin kept, with "key uncertain" when the margin is small.
3. **Sections from each source's own evidence:**
   - sheet labels, normalised in every language the library has;
   - iReal's own marks;
   - for auto sheets, repeats scored in whole numbers, on regular bars or on the chord string;
   - lyrics vote where they exist.

   Auto sheets then write [Verse] and [Chorus]. That is a design change: PAGES_VERSION, the corpus and the phone.
4. **Colours from the folded loop only**, played at least twice.
   - Marked "heard" when they come from audio.
   - Jazz read against its local ii–V areas.
   - A chip ships only if it matches about 2–25% of songs.
5. **A lean record:**
   - colour ids per loop;
   - the key-free steps layer;
   - the loop turned to the tonic.

   "Similar to this song" is worked out in the page's JavaScript.
6. **The catalogue grows** with:
   - the colours;
   - blues forms;
   - song forms (AABA, ABAC, 12-bar);
   - lifts.

   Each entry keeps its source and an "often heard as" line.

## Search record

- **Sections:** 15 searches, 9 sources opened in full. Results are mostly 8-fold cross-validation on Harmonix, so they can't be compared directly with each other.
- **Notation:** 20 searches, about 150 results screened, about 40 used. Only the Hooktheory docs were read in full; the rest from abstracts.
- **Colour:** 16 searches. Open Music Theory ch. 7 was read in full; other works from their abstracts and catalogue records. Pressbooks answered 403.
- **Dropped:** anything unverifiable, including Wikipedia-only claims (Pachelbel, line cliché) and a blog's study that turned out to be Ramage's.
