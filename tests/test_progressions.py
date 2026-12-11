"""progressions.py: each song's progressions, read as its sheet is rendered, and a progression typed or named."""

from __future__ import annotations

from caracole.autochords import ChordSegment, build_sheet
from caracole.db import kv_get_json, kv_set_json
from caracole.library import keep_file, song_dir
from caracole.overrides import Overrides
from caracole.progressions import (
    KV,
    catalogue,
    label,
    colours_table,
    library_colours,
    library_parts,
    library_progressions,
    read_progression,
    sheet_progressions,
    songs_with,
    songs_with_colour,
)
from caracole.render import render_all
from caracole.viewer.colours import CHIPS
from caracole.songs import _PER_SONG_KV, delete_song_kv
from caracole.versions import upsert_version

from conftest import add_song
from helpers.rendered import fake_chordpro, rendered_song

POP = "I V vi IV"
POP_MINOR = "i ♭VI ♭III ♭VII"  # the same four chords read in the relative minor
ANDALUSIAN = "V i ♭VII ♭VI"  # i ♭VII ♭VI V, turned to start where its numerals sort first

# In C: a verse that plays vi IV I V twice, a chorus I V vi IV, an outro of one chord.
CHO = (
    "{title: Synthetic Song}\n{artist: Placeholder Band}\n{key: C major}\n"
    "{comment: Verse}\n"
    "[Am]Words to [F]sing, [C]only for the [G]test\n"
    "[Am]more [F]words, [C]still a [G]test\n"
    "{comment: Chorus}\n"
    "[C]la la [G]la, [Am]la la [F]la\n"
    "{comment: Outro}\n"
    "[C]end\n"
)


def test_a_sheets_sections_are_read_as_numerals_in_the_key_of_its_viewer():
    found = sheet_progressions(CHO, None)
    assert found["key"] == "C major"
    verse, chorus, outro = found["sections"]
    assert verse == {"section": "Verse", "at": 0, "part": "Verse", "numerals": ["vi", "IV", "I", "V"], "repeats": 2, "key": POP,
                     "name": "the pop progression", "ending": "half", "contains": [], "kind": "verse",
                     "steps": "2m 8M 7M 7M", "tonic": ["I", "V", "vi", "IV"], "colours": ["axis"]}
    assert (chorus["section"], chorus["numerals"], chorus["key"]) == ("Chorus", ["I", "V", "vi", "IV"], POP)
    assert (outro["numerals"], outro["key"]) == (["I"], "I")


def test_a_filled_section_is_recorded_with_its_kind():
    found = sheet_progressions(CHO + "{comment: Verse 2}\nwords alone\n", None)
    filled = found["sections"][-1]
    assert (filled["section"], filled["kind"], filled["filled"], filled["numerals"]) == ("Verse 2", "verse", True, ["vi", "IV", "I", "V"])
    assert filled["repeats"] == 2 and filled["key"] == POP
    assert all("filled" not in s for s in found["sections"][:-1]) and "form" not in found
    # a chordless section of no kind, or none earlier of its kind, is left out as before
    assert len(sheet_progressions(CHO + "{comment: ODYSSEUS}\nwords\n{comment: Bridge}\nwords\n", None)["sections"]) == 3
    assert "kind" not in sheet_progressions("{title: X}\n{comment: ODYSSEUS}\n[C]a [G]b\n", None)["sections"][0]


def test_a_charts_letters_and_endings_give_its_form_and_a_blues_the_12_bar():
    a = "[C]a [Am]b [Dm]c [G]d\n"
    chart = ("{title: X}\n{comment: A}\n" + a + "{comment: Ending 1}\n[C]a [G]b\n{comment: Ending 2}\n[C]a [C]a\n"
             "{comment: B}\n[E7]a [A7]b [D7]c [G7]d\n{comment: A}\n" + a)
    found = sheet_progressions(chart, None)
    assert found["form"] == "AABA" and [s["kind"] for s in found["sections"]] == ["A", "ending", "ending", "B", "A"]
    blues = sheet_progressions("{title: X}\n[C7]a [C7]a [C7]a [C7]a [F7]b [F7]b [C7]a [C7]a [G7]c [F7]b [C7]a [G7]c\n",
                               None)
    assert blues["form"] == "12-bar"


LIFTED = ("{title: X}\n{comment: Chorus}\n[C]a [G]b [Am]c [F]d [C]a [G]b [Am]c [F]d\n"
          "[Db]a [Ab]b [Bbm]c [Gb]d [Db]a [Ab]b [Bbm]c [Gb]d\n")


def test_a_lifted_chorus_reads_as_the_same_numerals_a_semitone_up():
    found = sheet_progressions(LIFTED, None)
    first, lifted = found["sections"]
    assert found["key"] == "C major" and "uncertain" not in found
    assert first["numerals"] == lifted["numerals"] == ["I", "V", "vi", "IV"]
    assert lifted["lift"] == 1 and "lift" not in first


# --- each section's part: its place among the page's sections, and that place's name (sections.part_names) ------
AXIS = ("{title: T}\n{key: C}\n{comment: Verse}\n[Am]a [F]b [C]c [G]d\n[Am]a [F]b [C]c [G]d\n"
        "{comment: Chorus}\n[C]a [G]b [Am]c [F]d\n[C]a [G]b [Am]c [F]d\n{comment: Chorus}\n[C]a [F]b [C]c [F]d\n"
        "{comment: Chorus}\n[C]a [G]b [Am]c [F]d\n[C]a [G]b [Am]c [F]d\n")
# Three lines of notes with no heading before the Verse: what page.preamble_section folds, no part of the song.
NOTES = "Tabbed by someone\nTuning: standard\nThanks to all\n\n"
NOTES_THEN_AXIS = AXIS.replace("{comment: Verse}\n", NOTES + "{comment: Verse}\n", 1)
# The notes, then a riff's tab and chords in their section: what follows the notes there stays a part, the first.
NOTES_THEN_RIFF = AXIS.replace("{comment: Verse}\n", NOTES + "{start_of_tab}\ne|--0--|\n{end_of_tab}\n"
                               "[C]a [G]b\n{comment: Verse}\n", 1)
# A Verse, then a Chorus whose second half is the same loop a semitone up (keyread.find_lifts).
LIFTED_AFTER_VERSE = LIFTED.replace("{comment: Chorus}\n", "{comment: Verse}\n[Am]a [F]b [C]c [G]d [Am]a [F]b [C]c [G]d\n"
                                    "{comment: Chorus}\n", 1)


def test_each_section_keeps_its_part_and_that_parts_name():
    found = sheet_progressions(AXIS, "C major", "chords")["sections"]
    assert [(s["at"], s["part"]) for s in found] == [(0, "Verse"), (1, "Chorus 1"), (2, "Chorus 2"), (3, "Chorus 3")]
    assert list(found[0])[:3] == ["section", "at", "part"]


def test_notes_before_the_song_are_no_part_and_the_parts_count_after_them():
    from caracole.viewer.page import part_names_of, section_places
    from caracole.viewer.sheet import parse_sheet

    # The notes take the whole first section of the sheet: it is no part, and the Verse, its second, is the first.
    sheet = parse_sheet(NOTES_THEN_AXIS)
    assert section_places(sheet) == [None, 0, 1, 2, 3]
    assert part_names_of(sheet) == ["Verse", "Chorus 1", "Chorus 2", "Chorus 3"]
    found = sheet_progressions(NOTES_THEN_AXIS, "C major", "chords")["sections"]
    assert [(s["at"], s["part"]) for s in found] == [(0, "Verse"), (1, "Chorus 1"), (2, "Chorus 2"), (3, "Chorus 3")]
    # A riff after the notes, in their section: that section is the first part, unnamed, and the rest count on.
    sheet = parse_sheet(NOTES_THEN_RIFF)
    assert section_places(sheet) == [0, 1, 2, 3, 4]
    assert part_names_of(sheet)[:2] == ["Section 1", "Verse"]
    found = sheet_progressions(NOTES_THEN_RIFF, "C major", "chords")["sections"]
    assert [(s["section"], s["at"], s["part"]) for s in found[:2]] == [(None, 0, "Section 1"), ("Verse", 1, "Verse")]
    # A sheet with no notes: each section is its own place.
    assert section_places(parse_sheet(AXIS)) == [0, 1, 2, 3]


def test_a_lifted_sections_halves_share_its_part_and_a_filled_one_has_its_own():
    found = sheet_progressions(LIFTED_AFTER_VERSE, None)["sections"]
    assert [s["at"] for s in found if s["section"] == "Chorus"] == [1, 1] and found[2].get("lift") == 1
    assert {s["part"] for s in found if s["section"] == "Chorus"} == {"Chorus"}
    filled = sheet_progressions(CHO + "{comment: Verse 2}\nwords alone\n", None)["sections"][-1]
    assert filled["filled"] is True and filled["at"] == 3 and filled["part"] == "Verse 2"


# --- the library's data: each progression's parts and colours, each song's parts by colour -------------------------


def test_each_progression_says_the_parts_that_play_it_and_their_colours(conn, cfg):
    song = add_song(conn)
    kv_set_json(conn, f"{KV}{song.id}", sheet_progressions(AXIS, "C major", "chords"))
    items = {p["key"]: p for p in library_progressions(conn)[song.id]}
    assert list(items) == [POP, "I IV"]
    assert items[POP]["parts"] == [[0, "Verse"], [1, "Chorus 1"], [3, "Chorus 3"]]
    assert items[POP]["colours"] == ["axis"]
    assert items["I IV"]["parts"] == [[2, "Chorus 2"]] and "colours" not in items["I IV"]
    assert list(items[POP]) == ["key", "plays", "steps", "parts", "colours"]


def test_a_progression_played_within_a_section_or_by_its_name_says_those_parts(conn, cfg):
    within = add_song(conn, "Placeholder Band", "Within")
    kv_set_json(conn, f"{KV}{within.id}", sheet_progressions(WITHIN, None))
    items = {p["key"]: p for p in library_progressions(conn)[within.id]}
    # the verse plays the pop progression within it: its part, and no colour, as it plays it in part alone
    assert items[POP]["parts"] == [[0, "Verse"]] and "colours" not in items[POP]
    assert items[verse_key(WITHIN)]["parts"] == [[0, "Verse"]]
    # the chorus is the Creep progression whole: its own key's item and its name's
    assert items[catalogue_key("the Creep progression")]["parts"] == [[1, "Chorus"]]
    # A section that is a named progression whole by a key of its own (a sus chord's), coloured: its name's key's
    # parts and colours are its too, each part once, in the song's order.
    sus = add_song(conn, "Another Band", "Sus")
    kv_set_json(conn, f"{KV}{sus.id}", {"key": "C major", "sections": [
        {"section": "Verse", "at": 0, "part": "Verse", "key": "I V VI IV", "numerals": ["I", "V", "VI", "IV"],
         "name": "the pop progression", "colours": ["colour-chords"]},
        {"section": "Chorus", "at": 1, "part": "Chorus", "key": POP, "numerals": ["I", "V", "vi", "IV"],
         "name": "the pop progression", "colours": ["axis"]},
        {"section": "Chorus", "at": 1, "part": "Chorus", "key": POP, "numerals": ["I", "V", "vi", "IV"],
         "name": "the pop progression", "colours": ["axis"], "lift": 1}]})
    items = {p["key"]: p for p in library_progressions(conn)[sus.id]}
    assert items["I V VI IV"]["parts"] == [[0, "Verse"]] and items["I V VI IV"]["colours"] == ["colour-chords"]
    assert items[POP]["parts"] == [[0, "Verse"], [1, "Chorus"]]
    assert items[POP]["colours"] == ["axis", "colour-chords"]  # CHIPS' order


def test_each_song_says_where_each_colour_is_and_how_many_parts_it_has(conn, cfg):
    song = add_song(conn)
    kv_set_json(conn, f"{KV}{song.id}", sheet_progressions(AXIS, "C major", "chords"))
    assert library_parts(conn)[song.id] == {
        "colourParts": {"axis": [[0, "Verse", POP], [1, "Chorus 1", POP], [3, "Chorus 3", POP]]},
        "partCount": 4}
    # A lifted part is listed once, its first half's key; a colour no chip is none; a sub-label is its base id's; the
    # chips in CHIPS' order; a part with no colour counted; a part held on one chord is no progression: neither counted
    # nor any colour's (its colour's key would be no item of the song's progressions).
    other = add_song(conn, "Another Band", "Lifted")
    kv_set_json(conn, f"{KV}{other.id}", {"key": "C major", "sections": [
        {"section": "Intro", "at": 0, "part": "Intro", "key": "I", "numerals": ["I"], "colours": ["circle"]},
        {"section": "Chorus", "at": 1, "part": "Chorus", "key": POP, "numerals": ["I", "V", "vi", "IV"],
         "colours": ["axis", "flat-seven/borrowed"]},
        {"section": "Chorus", "at": 1, "part": "Chorus", "key": "I ii", "numerals": ["I", "ii"],
         "colours": ["colour-chords", "axis"], "lift": 1},
        {"section": "Bridge", "at": 2, "part": "Bridge", "key": "I IV", "numerals": ["I", "IV"],
         "colours": ["colour-chords"]}]})
    found = library_parts(conn)[other.id]
    assert found == {"colourParts": {"axis": [[1, "Chorus", POP]],
                                     "colour-chords": [[1, "Chorus", "I ii"], [2, "Bridge", "I IV"]]},
                     "partCount": 2}
    assert list(found["colourParts"]) == ["axis", "colour-chords"] == [c for c in CHIPS if c in found["colourParts"]]
    # A song with parts and no chip colour: its count alone.
    plain = add_song(conn, "Plain Band", "Plain")
    kv_set_json(conn, f"{KV}{plain.id}", {"key": "C major", "sections": [
        {"section": "Verse", "at": 0, "part": "Verse", "key": "I IV", "numerals": ["I", "IV"]}]})
    assert library_parts(conn)[plain.id] == {"colourParts": {}, "partCount": 1}
    # A song whose parts are all on one chord has no part with a progression: none.
    held = add_song(conn, "Held Band", "Held")
    kv_set_json(conn, f"{KV}{held.id}", {"key": "C major", "sections": [
        {"section": "Verse", "at": 0, "part": "Verse", "key": "I", "numerals": ["I"], "colours": ["axis"]}]})
    assert held.id not in library_parts(conn)


def test_every_part_with_a_progression_plays_it_when_a_one_chord_outro_ends_the_song(conn, cfg):
    # A verse and a chorus on the pop progression, then an outro on one chord (CHO): the outro is no part with a
    # progression, so the count is the pop progression's parts, and the page can say "Every part".
    song = add_song(conn)
    kv_set_json(conn, f"{KV}{song.id}", sheet_progressions(CHO, None))
    assert [(s["at"], s["key"]) for s in kv_get_json(conn, f"{KV}{song.id}")["sections"]][-1] == (2, "I")
    pop = next(p for p in library_progressions(conn)[song.id] if p["key"] == POP)
    assert pop["parts"] == [[0, "Verse"], [1, "Chorus"]]
    assert library_parts(conn)[song.id]["partCount"] == len(pop["parts"]) == 2


def test_a_record_with_no_parts_gives_none(conn, cfg):  # Review Focus 1
    # Records of an older caracole (no "at") and of odd types ("at": "1", -1, True, 1.5; "part": 3, or none): no part
    # of them is named, and the song is in library_parts only for its sections that are well formed.
    old = add_song(conn)
    old_record = sheet_progressions(AXIS, "C major", "chords")
    kv_set_json(conn, f"{KV}{old.id}", {**old_record, "sections": [
        {k: v for k, v in s.items() if k not in ("at", "part")} for s in old_record["sections"]]})
    odd = add_song(conn, "Odd Band", "Odd")
    oddities = [{"at": "1", "part": "Verse"}, {"at": -1, "part": "Verse"}, {"at": True, "part": "Verse"},
                {"at": 1.5, "part": "Verse"}, {"at": 1, "part": 3}, {"at": 1}, {"at": None, "part": None}]
    kv_set_json(conn, f"{KV}{odd.id}", {"key": "C major", "sections": [
        {"section": "Verse", "key": POP, "numerals": ["I", "V", "vi", "IV"], "colours": ["axis"], **o}
        for o in oddities]})
    for song in (old, odd):
        assert all(p["parts"] == [] for p in library_progressions(conn)[song.id])
        assert song.id not in library_parts(conn)
    # Its colours are still said where a section plays it whole.
    assert library_progressions(conn)[old.id][0]["colours"] == ["axis"]
    # One well-formed section among odd ones: that one alone.
    kv_set_json(conn, f"{KV}{odd.id}", {"key": "C major", "sections": [
        {"section": "Verse", "key": POP, "numerals": ["I", "V", "vi", "IV"], "colours": ["axis"], **o}
        for o in [*oddities, {"at": 2, "part": "Verse 2"}]]})
    assert library_progressions(conn)[odd.id][0]["parts"] == [[2, "Verse 2"]]
    assert library_parts(conn)[odd.id] == {"colourParts": {"axis": [[2, "Verse 2", POP]]}, "partCount": 1}
    # A record that is no record, or one whose sections are none: nothing.
    for nothing in ([], "x", {"sections": "x"}, {"sections": [1, {"at": 0, "part": "Verse"}]}):
        kv_set_json(conn, f"{KV}{odd.id}", nothing)
        assert odd.id not in library_parts(conn)


def test_a_bridge_wholly_in_another_key_is_read_in_its_own_and_says_so():
    verse = "{comment: Verse}\n[C]a [Am]b [F]c [G]d [C]a [Am]b [F]c [G]d\n"
    bridge = "{comment: Bridge}\n[Eb]a [Cm]b [Ab]c [Bb]d [Eb]a [Cm]b [Ab]c [Bb]d [Eb]e\n"
    found = sheet_progressions("{title: X}\n" + verse + bridge + verse, None)
    first, middle, last = found["sections"]
    assert found["key"] == "C major"
    assert middle["in"] == "Eb major" and middle["numerals"][:4] == ["I", "vi", "IV", "V"]
    assert "in" not in first and "in" not in last
    # a key the tab names on another tonic: the reading's section keys don't apply
    assert all("in" not in s for s in sheet_progressions("{title: X}\n" + verse + bridge + verse, "G")["sections"])


def test_a_blues_and_a_key_in_doubt_say_so_at_the_top_and_only_then():
    blues = sheet_progressions("{title: X}\n[C7]a [C7]a [C7]a [C7]a [F7]b [F7]b [C7]a [C7]a [G7]c [F7]b [C7]a [G7]c\n",
                               None)
    assert blues["key"] == "C major" and blues["blues"] is True and "uncertain" not in blues
    vamp = sheet_progressions("{title: X}\n[C]a [F]b [C]a [F]b [C]a [F]b\n", None)
    assert vamp["uncertain"] is True and "blues" not in vamp
    assert "uncertain" not in sheet_progressions("{title: X}\n[C]a [F]b [C]a [F]b [C]a [F]b\n", "C")
    assert not {"uncertain", "blues", "provider"} & set(sheet_progressions(CHO, None))


def test_the_sheets_provider_is_kept_in_the_record():
    assert sheet_progressions(CHO, None, provider="ireal")["provider"] == "ireal"


def test_the_key_given_wins_over_the_sheets_own_and_a_sheet_with_no_key_has_one_estimated():
    assert sheet_progressions(CHO, "Am")["key"] == "A minor"
    assert sheet_progressions(CHO, "Am")["sections"][0]["numerals"] == ["i", "♭VI", "♭III", "♭VII"]
    # a letter alone over chords that start on Am but cadence to C and end there is C major (keyread.read_flat
    # gives where the chords start half the song's weight at most)
    assert sheet_progressions(CHO.replace("{key: C major}", "{key: C}"), None)["key"] == "C major"
    estimated = sheet_progressions(CHO.replace("{key: C major}\n", ""), None)
    assert estimated["key"] in ("C major", "A minor")


def test_a_sheet_with_no_headings_no_chords_it_can_read_or_only_a_chord_legend():
    plain = "{title: X}\n[G]one [D]two\n[Em]three [C]four\n"
    (only,) = sheet_progressions(plain, "G")["sections"]
    assert (only["section"], only["key"]) == (None, POP)
    # N.C. is left out; a chord legend's line (its fingerings) is no chord played
    legend = "{title: X}\nCadd9 (x32033)\n{comment: Verse}\n[N.C.]hey [G]one [N.C.]two [D]three\n"
    (verse,) = sheet_progressions(legend, "G")["sections"]
    assert verse["numerals"] == ["I", "V"]
    assert sheet_progressions("{title: X}\nwords alone\n", None) is None
    assert sheet_progressions("{title: X}\n{comment: Intro}\n[N.C.]hey\n", "G") is None


def test_a_progression_typed_as_numerals_in_any_rotation_or_spelling():
    for typed in ("vi IV I V", "vi–IV–I–V", "I V vi IV", "vi, IV, I, V", "  IV I V vi "):
        wanted = read_progression(typed)
        assert wanted is not None, typed
        assert wanted.key == POP and wanted.name == "the pop progression"
        assert wanted.keys == frozenset({POP, POP_MINOR})  # its name's other reading too
        assert wanted.label == "I–V–vi–IV"
    flat = read_progression("I bVII IV")
    assert flat.key == "I ♭VII IV" and flat.name == "the double-plagal progression"
    unnamed = read_progression("I ii iii")
    assert (unnamed.keys, unnamed.name, unnamed.label) == (frozenset({"I ii iii"}), None, "I–ii–iii")
    assert read_progression("I iii IV").name == "the puff progression"
    assert read_progression("Imaj7 vi7 ii7 V7").key == "I vi ii V"
    # A progression whose name is its numerals is said by its name, not turned to start where its key does.
    two_five = read_progression("ii V I")
    assert (two_five.key, two_five.name, two_five.label) == ("I ii V", "ii–V–I", "ii–V–I")
    # Numerals are named as a section's are, by their roots and thirds: III7 is the V7/vi it sounds as.
    ragtime = read_progression("III7 VI7 II7 V7")
    assert (ragtime.name, ragtime.label) == ("the ragtime progression", "II–V–III–VI")
    assert catalogue_key("the ragtime progression") in ragtime.keys  # its rows' keys, as a sheet's sections have them
    assert read_progression("I III IV iv").name == "the Creep progression"
    assert read_progression("i bIII bVII IV").name is None  # Wonderwall's verse
    # A progression that goes somewhere is named from its first chord alone, as a section's is: iii–vi–IV–V is no
    # royal road, I–vi–ii–V no circle of fifths, a major key's IV–V–vi–V no Aeolian shuttle, an I–V–IV vamp no blues.
    for typed in ("iii vi IV V", "I vi ii V", "IV V vi V", "I V IV I V IV I V"):
        found = read_progression(typed)
        assert (found.name, found.keys) == (None, frozenset({found.key})), typed
    assert read_progression("IV V iii vi").name == "the royal road"
    # Numerals in a minor key's own way, against its natural minor scale: VII is its ♭VII.
    shuttle = read_progression("i VII VI VII")
    assert (shuttle.key, shuttle.name) == ("i ♭VII ♭VI ♭VII", "the Aeolian shuttle")
    assert read_progression("i bVII bVI v").name == "the lament"


def test_a_progression_named_from_the_catalogue():
    andalusian = read_progression("andalusian")
    # In a minor key, and read in the relative major (vi–V–IV–V/vi)
    assert andalusian.name == "the Andalusian cadence" and andalusian.keys == {ANDALUSIAN, "IV V/vi vi V"}
    assert andalusian.label == "the Andalusian cadence"
    assert read_progression("Andalusian Cadence").keys == andalusian.keys
    assert read_progression("the pop progression").keys == {POP, POP_MINOR}
    blues = read_progression("blues")  # the 12-bar and the 8-bar blues, in each of their forms
    assert (len(blues.keys), blues.name, blues.label) == (5, "the 12-bar blues", "the 12-bar blues or the 8-bar blues")
    assert read_progression("extended plagal").name == "the extended plagal progression"
    assert read_progression("lament").name == "the lament"
    assert read_progression("the Creep progression").name == "the Creep progression"
    assert read_progression("backdoor").name == "the backdoor progression"
    assert read_progression("royal road").name == "the royal road"
    assert read_progression("the royal road").name == "the royal road"
    assert read_progression("minor ii V i").name == "the minor ii–V–i"
    assert read_progression("12 bar").name == "the 12-bar blues"
    assert read_progression("pop progression").name == "the pop progression"


def test_words_that_are_no_progression():
    for text in ("", "hello world", "I", "I I I", "V", "vi IV hello", "pop", "progression", "the cadence",
                 "Wonderwall", "via",
                 # A title's words: a name's other words must come to five letters, a generic word beside them or
                 # not, and "minor" alone is a key's word
                 "The Road", "the bar", "a road", "minor", "Minor", "the minor",
                 # A song's title, which a progression is named after: the song, unless "progression" says otherwise
                 "creep", "Creep"):
        assert read_progression(text) is None, text


def test_the_catalogue_by_key_and_a_keys_label():
    names = catalogue()
    assert names[POP] == names[POP_MINOR] == "the pop progression"
    assert names[ANDALUSIAN] == "the Andalusian cadence"
    assert label("I V vi IV") == "I–V–vi–IV"


def test_rendering_a_sheet_records_its_progressions_for_the_library(conn, cfg):
    song = rendered_song(conn, cfg)  # G D Em C, in G
    record = kv_get_json(conn, f"{KV}{song.id}")
    assert record["key"] == "G major"
    assert [s["key"] for s in record["sections"]] == [POP]
    assert library_progressions(conn) == {song.id: [{"key": POP, "plays": "I–V–vi–IV", "steps": "2m 8M 7M 7M",
                                                     "parts": [[0, "Verse"]]}]}


def test_a_record_an_older_caracole_wrote_gains_the_new_members_at_the_next_render_its_sheet_unchanged(conn, cfg):
    song = rendered_song(conn, cfg)  # [Verse] G D Em C
    old = kv_get_json(conn, f"{KV}{song.id}")
    assert old["sections"][0]["kind"] == "verse"
    kv_set_json(conn, f"{KV}{song.id}", {**old, "sections": [{k: v for k, v in s.items() if k != "kind"}
                                                             for s in old["sections"]]})
    render_all(conn, cfg, Overrides(), runner=fake_chordpro)  # every pass records the sheet again, bytes or not
    assert kv_get_json(conn, f"{KV}{song.id}") == old


def test_an_auto_sheet_is_read_when_there_is_no_human_one_and_a_song_with_no_sheet_has_none(conn, cfg):
    auto = rendered_song(conn, cfg, "Placeholder Band", "Synthetic Song", auto=True)  # C G, read as C: it starts there
    record = kv_get_json(conn, f"{KV}{auto.id}")
    assert record["key"] == "C major" and [s["numerals"] for s in record["sections"]] == [["I", "V"]]
    bare = add_song(conn, "Nobody", "Nothing Kept")
    kv_set_json(conn, f"{KV}{bare.id}", {"key": "C major", "sections": []})  # from a sheet it kept once
    render_all(conn, cfg, Overrides(), runner=fake_chordpro)
    assert kv_get_json(conn, f"{KV}{bare.id}") is None


def test_a_song_that_keeps_both_sheets_is_found_by_its_human_sheet_never_the_auto_one(conn, cfg):
    song = rendered_song(conn, cfg)  # the human sheet: G D Em C, in G
    # The auto sheet stays until a complete human sheet arrives: C G, heard in F
    text = build_sheet([ChordSegment(0.0, 4.0, "C"), ChordSegment(4.0, 8.0, "G")], title=song.title,
                       artist=song.artist, synced="[00:00.00]made up words\n[00:04.00]for the test\n")
    vid = upsert_version(conn, provider="auto", tab_id=f"auto-{song.id}", song_id=song.id, slot="sheet",
                         kind="auto", rating=0, votes=0, version=1, label=None, url="", raw={"key": "F"},
                         now="2026-10-18T03:00:00Z")
    keep_file(conn, cfg.library_dir, song=song, version_id=vid, name="sheet (auto).txt",
              data=text.encode("utf-8"), rank=1)
    assert render_all(conn, cfg, Overrides(), runner=fake_chordpro).failed == 0
    assert (song_dir(cfg.library_dir, song) / "sheet (auto).html").exists()  # both sheets were rendered
    record = kv_get_json(conn, f"{KV}{song.id}")
    assert record["key"] == "G major"
    assert [s["numerals"] for s in record["sections"]] == [["I", "V", "vi", "IV"]]


def test_a_songs_progressions_go_with_it(conn, cfg):
    song = rendered_song(conn, cfg)
    assert KV in _PER_SONG_KV
    delete_song_kv(conn, song.id)
    assert kv_get_json(conn, f"{KV}{song.id}") is None


def test_only_a_section_of_two_chords_or_more_is_a_progression_for_the_library(conn, cfg):
    song = add_song(conn)
    kv_set_json(conn, f"{KV}{song.id}", sheet_progressions(CHO, None))
    # The verse and the chorus play one cycle: once in the library's data, as the first section plays it.
    assert library_progressions(conn) == {song.id: [{"key": POP, "plays": "vi–IV–I–V", "steps": "2m 8M 7M 7M",
                                                     "parts": [[0, "Verse"], [1, "Chorus"]], "colours": ["axis"]}]}


def test_songs_with_a_progression_and_the_sections_that_play_it(conn, cfg):
    pop = add_song(conn, "Placeholder Band", "Synthetic Song")
    kv_set_json(conn, f"{KV}{pop.id}", sheet_progressions(CHO, None))
    minor = add_song(conn, "Another Band", "In A Minor")
    kv_set_json(conn, f"{KV}{minor.id}", sheet_progressions(CHO, "Am"))
    other = add_song(conn, "Third Band", "Blues")
    kv_set_json(conn, f"{KV}{other.id}", sheet_progressions("{title: X}\n{comment: A}\n[C]a [F]b [G]c\n", "C"))
    kv_set_json(conn, f"{KV}999", {"key": "C major", "sections": [{"key": POP}]})  # no such song: left out
    found = songs_with(conn, read_progression("vi IV I V"))
    assert [(p.song.title, p.sections, p.key) for p in found] == [
        ("In A Minor", ["Verse", "Chorus"], "A minor"), ("Synthetic Song", ["Verse", "Chorus"], "C major")]
    assert [p.song.title for p in songs_with(conn, read_progression("I IV V"))] == ["Blues"]
    assert songs_with(conn, read_progression("ii V I")) == []


# In C, a verse that plays the pop progression within a longer section, twice, and a chorus on none.
WITHIN = ("{title: Within}\n{key: C}\n{comment: Verse}\n[Dm]a [C]b [G]c [Am]d [F]e\n[Bb]f [C]g [G]h [Am]i [F]j\n"
          "{comment: Chorus}\n[C]k [E]l [F]m [Fm]n\n")


def test_a_sections_record_names_the_progressions_it_plays_within_it():
    verse, chorus = sheet_progressions(WITHIN, None)["sections"]
    assert verse["name"] is None and verse["key"] != POP
    assert verse["contains"] == [{"name": "the pop progression", "key": POP, "numerals": ["I", "V", "vi", "IV"]}]
    assert (chorus["name"], chorus["contains"]) == ("the Creep progression", [])


def test_songs_that_play_a_named_progression_within_a_section_are_found_by_it(conn, cfg):
    within = add_song(conn, "Placeholder Band", "Within")
    kv_set_json(conn, f"{KV}{within.id}", sheet_progressions(WITHIN, None))
    whole = add_song(conn, "Another Band", "Whole")
    kv_set_json(conn, f"{KV}{whole.id}", sheet_progressions(CHO, None))
    for typed in ("pop progression", "vi IV I V", "i bVI bIII bVII"):
        found = songs_with(conn, read_progression(typed))
        assert [(p.song.title, p.sections) for p in found] == [("Whole", ["Verse", "Chorus"]), ("Within", ["Verse"])], typed
    # The library page finds it by the name's key as well as by the verse's own.
    plays = library_progressions(conn)[within.id]
    # A progression played within a section carries no steps of its own: the section's are the section's.
    assert {"key": POP, "plays": "I–V–vi–IV", "steps": "", "parts": [[0, "Verse"]]} in plays
    assert plays[0]["key"] == verse_key(WITHIN)
    assert plays[0]["steps"] == sheet_progressions(WITHIN, None)["sections"][0]["steps"] != ""
    assert {"key": catalogue_key("the Creep progression"), "plays": "I–V/vi–IV–iv", "steps": "0m 7M 4M 1M",
            "parts": [[1, "Chorus"]]} in plays


def verse_key(cho: str) -> str:
    return sheet_progressions(cho, None)["sections"][0]["key"]


def catalogue_key(name: str) -> str:
    return next(k for k, n in catalogue().items() if n == name)


def test_a_record_a_device_or_an_older_caracole_left_odd_is_read_as_none(conn, cfg):
    song = add_song(conn)
    for odd in ([], "x", {"sections": "x"}, {"sections": [1, {"key": 2}, {"numerals": ["I"]}]}):
        kv_set_json(conn, f"{KV}{song.id}", odd)
        assert library_progressions(conn) == {} and songs_with(conn, read_progression(POP)) == []
    # What it contains, odd, is none of it.
    for contains in ("x", [1, {"name": 2}, {"name": "the pop progression", "key": 3}], None):
        kv_set_json(conn, f"{KV}{song.id}", {"sections": [{"key": "I iii", "numerals": ["I", "iii"],
                                                            "contains": contains}]})
        assert library_progressions(conn) == {song.id: [{"key": "I iii", "plays": "I–iii", "steps": "", "parts": []}]}
        assert songs_with(conn, read_progression(POP)) == []


# --- the lean record: steps, the loop turned to its tonic, colours, heard (the plan's Task 17) ----------------------


def steps_of(chords: str, key: str = "C") -> list[str]:
    """Each section's steps, a section a line of chords under its own heading."""
    sheet = "{title: X}\n" + "".join(f"{{comment: S{n}}}\n{line}\n" for n, line in enumerate(chords.split("|")))
    return [s.get("steps") for s in sheet_progressions(sheet, key, "tab")["sections"]]


def test_a_section_keeps_its_steps_and_its_loop_turned_to_the_tonic():
    verse, chorus, outro = sheet_progressions(CHO, None)["sections"]
    assert verse["steps"] == "2m 8M 7M 7M" and verse["tonic"] == ["I", "V", "vi", "IV"]
    # the same loop in every key and rotation: the chorus starts on the tonic already, so it keeps no tonic
    assert chorus["steps"] == verse["steps"] and "tonic" not in chorus
    # a section on one chord: its one step, to itself
    assert outro["steps"] == "0M" and "tonic" not in outro
    assert steps_of("[Am]a [Am]b") == ["0m"]


def test_steps_are_read_from_the_folded_cycle_each_chords_root_and_written_third():
    # a chord held, and a last chord that is the first again, fold away; the cycle once
    assert steps_of("[C]a [C]b [G]c [C]d [G]e [C]f") == steps_of("[C]a [G]b") == ["5M 7M"]
    # a slash chord's root is the chord's, never its bass
    assert steps_of("[C]a [C/E]b [F]c [G/B]d") == steps_of("[C]a [F]b [G]c")
    # the third as written: "?" for a sus or a power chord, never the key's
    assert steps_of("[C]a [Gsus4]b [Am]c [F5]d") == ["2m 8? 7M 7?"]
    # the smallest turn by code point: "10" sorts before "2", as text, not as numbers
    assert steps_of("[C]a [Bb]b") == ["10M 2M"]


def test_the_loop_turned_to_its_tonic_only_where_a_chord_stands_on_the_tonic():
    sections = sheet_progressions("{title: X}\n{comment: A}\n[Dm]a [G]b\n{comment: B}\n[F]a [G]b [C/E]c [Am]d\n",
                                  "C", "tab")["sections"]
    assert "tonic" not in sections[0]  # no chord on C
    assert sections[1]["numerals"] == ["IV", "V", "I/3", "vi"] and sections[1]["tonic"] == ["I/3", "vi", "IV", "V"]


def test_a_filled_section_carries_the_steps_of_the_section_it_plays():
    found = sheet_progressions(CHO + "{comment: Verse 2}\nwords alone\n", None)
    verse, filled = found["sections"][0], found["sections"][-1]
    assert filled["filled"] is True
    assert (filled["steps"], filled["tonic"], filled["colours"]) == (verse["steps"], verse["tonic"], verse["colours"])


def test_a_sections_colours_are_kept_where_it_has_any_and_an_auto_sheet_is_heard():
    found = sheet_progressions(CHO, None)
    assert [s.get("colours") for s in found["sections"]] == [["axis"], ["axis"], None]
    assert "heard" not in found
    heard = sheet_progressions(CHO, None, auto=True)
    assert heard["heard"] is True and [s.get("colours") for s in heard["sections"]] == [["axis"], ["axis"], None]
    # an auto sheet gets no colour that needs the chords' extensions; a human one does
    sus = "{title: X}\n{comment: Verse}\n[Csus4]a [C]b [Fmaj7]c [G]d [Csus4]a [C]b [Fmaj7]c [G]d\n"
    assert sheet_progressions(sus, "C", "tab")["sections"][0]["colours"] == ["colour-chords"]
    assert "colours" not in sheet_progressions(sus, "C", "tab", auto=True)["sections"][0]
    # an iReal Pro chart gets the named schemas alone
    assert "colours" not in sheet_progressions(CHO, None, provider="ireal")["sections"][0]


def test_a_record_an_older_caracole_left_has_no_colours_and_no_steps(conn, cfg):  # Review Focus 4
    kv_set_json(conn, f"{KV}1", {"key": "C major", "sections": [{"key": "I V", "numerals": ["I", "V"], "colours": 7,
                                                                 "steps": None}]})
    assert library_progressions(conn)[1] == [{"key": "I V", "plays": "I–V", "steps": "", "parts": []}]
    assert songs_with_colour(conn, "axis") == []
    assert library_colours(conn) == {}


def test_a_loop_first_met_inside_a_longer_section_takes_the_steps_of_a_later_section_that_plays_it_whole(conn, cfg):
    # The verse plays the pop progression within a longer loop (no steps of its own for it); the chorus plays it whole:
    # its item keeps the verse's plays, as the first section that plays it, and the chorus's steps, so that similar
    # songs see it.
    kv_set_json(conn, f"{KV}1", {"key": "C major", "sections": [
        {"key": "I V vi IV ii", "numerals": ["I", "V", "vi", "IV", "ii"], "steps": "2m 5m 7M 7M 7M",
         "contains": [{"name": "the pop progression", "key": POP, "numerals": ["I", "V", "vi", "IV"]}]},
        {"key": POP, "numerals": ["vi", "IV", "I", "V"], "steps": "2m 8M 7M 7M"}]})
    assert library_progressions(conn)[1] == [
        {"key": "I V vi IV ii", "plays": "I–V–vi–IV–ii", "steps": "2m 5m 7M 7M 7M", "parts": []},
        {"key": POP, "plays": "I–V–vi–IV", "steps": "2m 8M 7M 7M", "parts": []}]


def test_songs_with_a_colour_a_base_id_finding_its_sub_labels_a_sub_label_exactly(conn, cfg):
    def recorded(title: str, record: dict) -> None:
        song = add_song(conn, "Placeholder Band", title)
        kv_set_json(conn, f"{KV}{song.id}", record)

    def section(name, colours, key="I ♭VII"):
        return {"section": name, "key": key, "numerals": key.split(), "colours": colours}

    recorded("Mixolydian", {"key": "D major", "sections": [section("Verse", ["flat-seven/mixolydian"]),
                                                           section(None, ["flat-seven/mixolydian", "axis"])]})
    recorded("Borrowed", {"key": "C major", "uncertain": True, "sections": [section("Chorus", ["flat-seven/borrowed"])]})
    recorded("Odd", {"key": "C major", "sections": [section("Verse", "flat-seven"), section("Bridge", [7]),
                                                    {"section": "Outro", "numerals": ["I"], "colours": ["flat-seven"]}]})
    found = songs_with_colour(conn, "flat-seven")
    assert [(p.song.title, p.sections, p.key, p.uncertain) for p in found] == [
        ("Borrowed", ["Chorus"], "C major", True), ("Mixolydian", ["Verse", "untitled section"], "D major", False),
        ("Odd", ["Outro"], "C major", False)]
    assert [p.song.title for p in songs_with_colour(conn, "flat-seven/borrowed")] == ["Borrowed"]
    assert [p.song.title for p in songs_with_colour(conn, "flat")] == []
    assert [p.song.title for p in songs_with_colour(conn, "axis")] == ["Mixolydian"]


def test_a_cards_colours_are_its_chips_alone_and_the_pages_table_names_them(conn, cfg):
    from caracole.viewer.colours import CHIPS, COLOURS

    assert "axis" in CHIPS and "flat-seven" not in CHIPS  # the shipped chips, and a struck colour
    song = add_song(conn)
    kv_set_json(conn, f"{KV}{song.id}", {"key": "C major", "sections": [
        {"key": "I V", "numerals": ["I", "V"], "colours": ["flat-seven/borrowed", "colour-chords", "axis"]},
        {"key": "I", "numerals": ["I"], "colours": ["axis", "deceptive"]}]})
    other = add_song(conn, "Another Band", "None Kept")
    kv_set_json(conn, f"{KV}{other.id}", {"key": "C major", "sections": [
        {"key": "I V", "numerals": ["I", "V"], "colours": ["flat-seven/mixolydian"]}]})
    assert library_colours(conn) == {song.id: [c for c in CHIPS if c in ("axis", "colour-chords")]}
    table = colours_table()
    assert list(table) == list(CHIPS)
    rule = next(r for r in COLOURS if r.id == "axis")
    assert table["axis"] == {"name": rule.name, "heard_as": rule.heard_as}
