package io.github.danielhp95.caracole

import io.github.danielhp95.caracole.ChordModelsRow.Last
import io.github.danielhp95.caracole.ChordModelsRow.Line
import io.github.danielhp95.caracole.server.jobs.Job
import io.github.danielhp95.caracole.server.lookups.ModelsRunner
import org.junit.Test
import kotlin.test.assertEquals

/** Settings' "Chords from audio" row (the chords-on-the-phone design's §8.3): its state and what it offers, from the
 * models' size, ModelsRunner.ready, what keeps the phone from chords, and the newest models job. */
class ChordModelsRowTest {
    private val size = 54_000_000L
    private val missing = "The chord models aren't on the phone."

    @Test fun `each state offers Download, Remove or neither`() {
        val android = "chords from audio need Android 13 or later"
        val cases = listOf(
            ChordModelsRow.of(size, missing, null, null) to Triple(Line.NOT_DOWNLOADED, true, false),
            // a job over that installed nothing more (a Remove since): as none
            ChordModelsRow.of(size, missing, null, Last(Job.DONE, "Chord models ready · 54 MB")) to Triple(Line.NOT_DOWNLOADED, true, false),
            ChordModelsRow.of(size, missing, null, Last(Job.RUNNING, "", 21_000_000, size)) to Triple(Line.DOWNLOADING, false, false),
            ChordModelsRow.of(size, missing, null, Last(Job.QUEUED, "")) to Triple(Line.DOWNLOADING, false, false),
            ChordModelsRow.of(size, null, null, null) to Triple(Line.READY, false, true),
            ChordModelsRow.of(size, missing, android, null) to Triple(Line.CANT, false, false),
            ChordModelsRow.of(null, ModelsRunner.NOT_CARRIED, "auto-chords isn't on the phone", null) to Triple(Line.CANT, false, false),
            ChordModelsRow.of(size, missing, null, Last(Job.DONE, "54 MB to download: waiting for your go-ahead in Settings (a metered network)"))
                to Triple(Line.WAITING, true, false),
            ChordModelsRow.of(size, missing, null, Last(Job.FAILED, "Not downloaded: No room for the chord models.")) to Triple(Line.CANT, true, false),
        )
        for ((i, case) in cases.withIndex()) {
            val (row, want) = case
            assertEquals(want, Triple(row.line, row.download, row.remove), "case $i")
        }
    }

    /** A download that runs offers Stop while its runner says it may stop now (Job.stoppable); one stopped is "Not
     * downloaded" again with Download, never a failure's words. */
    @Test fun `a running download offers Stop and a stopped one Download again`() {
        val stoppable = ChordModelsRow.of(size, missing, null, Last(Job.RUNNING, "", 21_000_000, size, stoppable = true))
        assertEquals(Triple(Line.DOWNLOADING, true, false), Triple(stoppable.line, stoppable.stop, stoppable.download))
        val checking = ChordModelsRow.of(size, missing, null, Last(Job.RUNNING, "", size, size, stoppable = false))
        assertEquals(false, checking.stop)
        val stopped = ChordModelsRow.of(size, missing, null,
                                        Last(Job.DONE, io.github.danielhp95.caracole.server.jobs.PhoneKinds.STOPPED))
        assertEquals(Triple(Line.NOT_DOWNLOADED, true, false), Triple(stopped.line, stopped.download, stopped.stop))
    }
}
