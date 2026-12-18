package io.github.danielhp95.caracole.viewer.harp

import io.github.danielhp95.caracole.viewer.testing.replays.ShapesReplay
import io.github.danielhp95.caracole.viewer.theory.Key
import io.github.danielhp95.caracole.viewer.theory.Theory
import kotlinx.serialization.json.int
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import org.junit.Test
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith
import kotlin.test.assertNull
import kotlin.test.assertTrue

/** viewer.harp.Harp answers as viewer/harp.py: every record of vectors/viewer/harp_play.jsonl, harp_choices.jsonl and
 * harp_tables.jsonl (ShapesReplay); here positions round the circle both ways, that a list handed out is a copy, a
 * hole's note at Python's index from the end, and the hole tables against holeNote. */
class HarpTest {
    @Test fun everyPlayRecordIsHarpPys() = ShapesReplay.harpPlay()
    @Test fun everyChoicesRecordIsHarpPys() = ShapesReplay.harpChoices()
    @Test fun everyTablesRecordIsHarpPys() = ShapesReplay.harpTables()

    private val C = 0

    private fun ch(name: String) = Theory.parseChord(name)!!
    private fun chords(text: String) = text.split(" ").map(::ch)

    @Test fun positionsAreNumberedRoundTheCircleOfFifths() {
        assertEquals(listOf("ionian", "mixolydian", "dorian", "aeolian", "phrygian", "locrian", null, null, null, null,
                            null, "lydian"), Harp.POSITIONS.map(Harp::positionMode))
        assertEquals(0, Harp.harpFor(7, 2))  // a song in G: a C harp in the 2nd
        for (tonic in 0 until 12) for (harp in 0 until 12) assertEquals(harp, Harp.harpFor(tonic, Harp.positionOf(tonic, harp)))
        assertEquals(listOf("1st", "2nd", "3rd", "4th", "11th", "12th"), listOf(1, 2, 3, 4, 11, 12).map(Harp::ordinal))
    }

    @Test fun theRankingIsOneRuleAndAListHandedOutIsACopy() {
        val choice = HarpChoice(3, 7, "dorian", 2.5, 3, 2, 1)
        assertEquals(listOf(0.0), Harp.ranking(Key(7, "ionian"), 0, choice))
        assertEquals(listOf(-2.5, 1.0, 1.0), Harp.ranking(Key(9, "aeolian"), 1, choice))
        val first = Harp.choices(Key(7, "ionian"), chords("G C D")) as MutableList<HarpChoice>
        first.clear()
        assertTrue(Harp.choices(Key(7, "ionian"), chords("G C D")).isNotEmpty())
        assertFailsWith<UnsupportedOperationException> { (Harp.layout(C).blow as MutableList<Int>).add(1) }
    }

    @Test fun aHolesNoteBlownDrawnBentAndOverblown() {
        assertEquals(Harp.BLOW.map { 60 + it }, (1..10).map { Harp.holeNote(C, it, "blow") })
        assertEquals(Harp.DRAW.map { 60 + it }, (1..10).map { Harp.holeNote(C, it, "draw") })
        assertEquals(70, Harp.holeNote(C, 3, "draw", 1))
        assertEquals(68, Harp.holeNote(C, 3, "draw", 3))
        assertNull(Harp.holeNote(C, 3, "draw", 4))
        assertEquals(94, Harp.holeNote(C, 10, "blow", 2))
        assertNull(Harp.holeNote(C, 5, "draw", 1))
        assertNull(Harp.holeNote(C, 3, "blow", 1))
        assertEquals(82, Harp.holeNote(C, 6, "blow", over = true))
        assertEquals(85, Harp.holeNote(C, 7, "draw", over = true))
        assertNull(Harp.holeNote(C, 11, "blow"))
        assertNull(Harp.holeNote(C, 0, "draw"))
        assertEquals(90, Harp.holeNote(2, 8, "blow"))
        assertEquals(69, Harp.holeNote(C, 3, "draw", -1))  // Python's index from the end: bends[-2]
        assertFailsWith<IndexOutOfBoundsException> { Harp.holeNote(C, 1, "draw", -1) }
    }

    @Test fun theHoleTablesHoldEveryNoteAHolePlays() {
        for ((key, table) in Harp.holeTables().withIndex()) {
            val t = table.jsonObject
            for (hole in 1..10) for (breath in listOf("blow", "draw")) {
                val listed = t.getValue(breath).jsonArray[hole - 1].jsonArray.map { it.jsonPrimitive.int }
                for (bend in 0 until 4) assertEquals(Harp.holeNote(key, hole, breath, bend), listed.getOrNull(bend))
                val over = t.getValue("over").jsonArray[hole - 1].jsonArray
                assertEquals(Harp.holeNote(key, hole, breath, over = true),
                             if (over[0].jsonPrimitive.content == breath) over[1].jsonPrimitive.int else null)
            }
        }
    }
}
