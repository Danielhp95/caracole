package io.github.danielhp95.caracole.viewer.autochords

import io.github.danielhp95.caracole.core.json.PyJson
import io.github.danielhp95.caracole.viewer.testing.replays.AutochordsReplay
import org.junit.Test
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith

/** viewer.autochords' sheet half is sheet.py's: every record of vectors/autochords-sheet/sheet.jsonl (make_sheet and
 * raw_of, read_heard and heard_record, relay_due and relay, relays_here, made_by_another, Timed.note); here how
 * Heard reads a JSON element's -0 and what it refuses. */
class SheetHalfTest {
    @Test fun everyRecordIsSheetPys() = AutochordsReplay.sheet()

    @Test fun anIntsMinusZeroIsTheIntZeroAFloatsStaysMinusZero() {
        // json.loads reads `-0` as the int 0 and float(0) is 0.0; `-0.0` is the float -0.0: on any reader's element
        val doc = kotlinx.serialization.json.Json.parseToJsonElement(
            "{\"contract\": 1, \"duration\": -0, \"chords\": [], \"beats\": [-0, -0.0], \"downbeats\": []}")
        val heard = Heard.of(doc)
        assertEquals("0.0", PyJson.floatText(heard.duration!!))
        assertEquals(listOf("0.0", "-0.0"), heard.beats.map(PyJson::floatText))
    }

    @Test fun heardIsReadStrictly() {
        val good = "\"duration\": 1.0, \"chords\": [], \"beats\": [], \"downbeats\": []"
        for (bad in listOf("{\"contract\": true, $good}", "{\"contract\": 2, $good}", "{\"contract\": \"1\", $good}",
                           "{\"contract\": 1, \"duration\": 1" + "0".repeat(400) + ", \"chords\": [], \"beats\": [], \"downbeats\": []}",
                           "{\"contract\": 1, \"duration\": 1.0, \"chords\": [], \"beats\": [true], \"downbeats\": []}",
                           "[1]")) {
            assertFailsWith<IllegalArgumentException>(bad) { Heard.read(bad) }
        }
        assertEquals(1.0, Heard.read("{\"contract\": 1.0, $good}").duration)
    }
}
