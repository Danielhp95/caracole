package io.github.danielhp95.caracole.viewer.harmony

import io.github.danielhp95.caracole.core.testing.Misses
import io.github.danielhp95.caracole.viewer.testing.replays.HarmonyReplay
import io.github.danielhp95.caracole.viewer.testing.replays.ShapesReplay
import io.github.danielhp95.caracole.viewer.theory.Key
import io.github.danielhp95.caracole.viewer.theory.Theory
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.int
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import org.junit.Test
import kotlin.test.assertEquals

/** viewer.harmony.HarmonyTables answers as viewer/harmony_tables.py: every record of vectors/viewer/harmony_tables.jsonl
 * (HarmonyReplay); here its texts read back on every transposition as viewer.js reads them, and its members' order. */
class HarmonyTablesTest {
    @Test fun everyRecordIsHarmonyTablesPys() {
        val misses = Misses("harmony tables")
        HarmonyReplay.tables(misses)
        misses.assertNone()
    }

    // test_viewer_numerals.py's IN_C: [C][G][Am][F] twice, then [D][G] [D][C] [Bb][F][C] in its bridge.
    private val inC = listOf("C", "G", "Am", "F", "D", "Bb")
    private val inCPlaces = listOf(0 to 0, 1 to 0, 2 to 0, 3 to 0, 0 to 0, 1 to 0, 2 to 0, 3 to 0, 4 to 1, 1 to 1, 4 to 1,
                                   0 to 1, 5 to 1, 3 to 1, 0 to 1)
    private val c = Key(0, "ionian")

    private fun tables(names: List<String>, key: Key?, places: List<Pair<Int, Int>>): JsonObject {
        val chords = names.map { Theory.parseChord(it, strict = false) }
        if (key == null) return HarmonyTables.tables(chords, null, places, emptyMap(), emptyMap())
        val (_, mapped, alts) = ShapesReplay.mappedAndAlts(names, key)
        return HarmonyTables.tables(chords, key, places, mapped, alts)
    }

    /** A text of the tables on the transposition [s], as viewer.js reads it. */
    private fun textOn(text: JsonElement, key: Key, s: Int): String = when (text) {
        is JsonPrimitive -> text.content
        is JsonObject -> text.getValue("by").jsonArray[s].jsonPrimitive.content
        else -> HarmonyTables.fill(text.jsonArray.map { p -> p.jsonPrimitive.let { if (it.isString) it.content else it.int } },
                                   Theory.spelling(Key(Math.floorMod(key.tonic + s, 12), key.mode)), s)
    }

    private fun JsonObject.mode(member: String, mode: String = "ionian"): JsonArray = getValue(member).jsonObject.getValue(mode).jsonArray

    @Test fun theLinesAreHarmonysOnEveryTransposition() {
        val names = listOf("Am", "G", "F", "E7")
        val key = Key(9, "aeolian")
        val data = tables(names, key, (0 until 8).map { it % 4 to 0 })
        assertEquals(listOf("i", "♭VII", "♭VI", "V7"), data.mode("numerals", "aeolian").map { it.jsonArray[0].jsonPrimitive.content })
        val chords = names.map { Theory.parseChord(it)!! }
        val goes = listOf(chords[1], chords[2], chords[3], chords[0])  // Am G F E7, round again
        for ((i, chord) in chords.withIndex()) for (s in 0 until 12) {
            assertEquals(Harmony.explain(HarmonyTables.shifted(chord, s)!!, Key(Math.floorMod(9 + s, 12), "aeolian"),
                                         HarmonyTables.shifted(goes[i], s)),
                         textOn(data.mode("explains", "aeolian")[i], key, s))
        }
    }

    @Test fun tonesCarryEachNotesPitchClass() {
        val names = listOf("G", "G7", "C", "Em", "D7")
        val data = tables(names, Key(7, "ionian"), listOf(0 to 0, 1 to 0, 2 to 0, 0 to 0, 0 to 0, 3 to 0, 4 to 0, 0 to 0))
        val tones = data.getValue("tones").jsonObject
        assertEquals("D F# A C|R 3 5 ♭7|2 6 9 0", tones.getValue("D7").jsonPrimitive.content)
        assertEquals("G B D F|R 3 5 ♭7|7 11 2 5", tones.getValue("G7").jsonPrimitive.content)
        for (chord in names.map { Theory.parseChord(it)!! }) for (s in 0 until 12) {
            val shown = Key(Math.floorMod(7 + s, 12), "ionian")
            val (notes, steps, pcs) = tones.getValue(HarmonyTables.pageName(chord, Theory.spelling(shown), s)).jsonPrimitive.content.split("|")
            val found = Harmony.chordTones(HarmonyTables.shifted(chord, s)!!, shown)
            assertEquals(found.map { it.first }, notes.split(" "))
            assertEquals(found.map { it.second }, steps.split(" "))
            assertEquals(HarmonyTables.shifted(chord, s)!!.pitchClasses, pcs.split(" ").map(String::toInt).toSet())
        }
        for (named in tones.values) {
            val (notes, _, pcs) = named.jsonPrimitive.content.split("|")
            assertEquals(notes.split(" ").map(HarmonyTables::pitchClass), pcs.split(" ").map(String::toInt))
        }
    }

    @Test fun theMembersComeInPythonsOrder() {
        assertEquals(listOf("tones", "numerals", "families", "relations", "explains", "places", "altNumerals", "solo",
                            "altSolo", "keyScale", "pentatonic", "pentatonicName", "progressions", "tuning", "scaleWords",
                            "scales", "colours"), tables(inC, c, inCPlaces).keys.toList())
    }
}
