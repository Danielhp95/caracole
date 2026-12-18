package io.github.danielhp95.caracole.viewer.winds

import io.github.danielhp95.caracole.viewer.testing.replays.ShapesReplay
import kotlinx.serialization.json.int
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import org.junit.Test
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith

/** viewer.winds.Winds answers as viewer/winds.py: every record of vectors/viewer/winds.jsonl (ShapesReplay); here
 * that a fingering handed out can't change the ones kept, Python's errors from solfege, and its fingering data. */
class WindsTest {
    @Test fun everyRecordIsWindsPys() = ShapesReplay.winds()

    private val names = listOf("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")
    private fun midi(name: String) = names.indexOf(name.dropLast(1)) + 12 * (name.last() - '0' + 1)

    @Test fun aFingeringHandedOutCantChangeTheOnesKept() {
        val states = Winds.fingerings(Winds.FLUTE, midi("C5"))[0].states
        assertFailsWith<UnsupportedOperationException> { (states as MutableList<String>)[0] = "?" }
        val recorder = Winds.fingerings(Winds.RECORDER, midi("C5"))[0].states
        assertFailsWith<UnsupportedOperationException> { (recorder as MutableList<String>)[0] = "?" }
    }

    @Test fun solfegeNamesANoteAsSpanishSpeakingPlayersReadIt() {
        for ((name, said) in listOf("C" to "Do", "G" to "Sol", "Bb" to "Sib", "F#" to "Fa#", "Ebb" to "Mibb")) {
            assertEquals(said, Winds.solfege(name))
        }
        assertFailsWith<NoSuchElementException> { Winds.solfege("H") }
        assertFailsWith<IndexOutOfBoundsException> { Winds.solfege("") }
    }

    @Test fun theFingeringDataIsEachNoteFromC4Up() {
        val data = Winds.fingeringData()
        assertEquals(60, data.getValue("low").jsonPrimitive.int)
        val flute = data.getValue("flute").jsonObject
        assertEquals(Winds.FLUTE.high - 60 + 1, flute.getValue("notes").jsonArray.size)
        assertEquals(listOf("holes", "baroque", "german"), data.getValue("recorder").jsonObject.keys.toList())
        assertEquals(listOf("low", "flute", "recorder", "solfege", "whistle"), data.keys.toList())
    }
}
