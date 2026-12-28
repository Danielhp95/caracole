package io.github.danielhp95.caracole.server.files

import io.github.danielhp95.caracole.core.testing.Misses
import io.github.danielhp95.caracole.server.testing.replays.RecordingReplay
import org.junit.Test
import kotlin.test.assertTrue

/** What a sheet's page is told of its song's recording: every scene of vectors/web/recording.jsonl (RecordingReplay). */
class RecordingsTest {
    @Test fun everyPageIsFilledAsTheComputerFillsIt() {
        val misses = Misses("recording")
        RecordingReplay.replay(misses)
        misses.assertNone()
        assertTrue(misses.checked > 25, "only ${misses.checked} pages filled")
    }
}
