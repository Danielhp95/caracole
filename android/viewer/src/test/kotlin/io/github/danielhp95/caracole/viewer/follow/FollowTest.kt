package io.github.danielhp95.caracole.viewer.follow

import io.github.danielhp95.caracole.core.testing.Misses
import io.github.danielhp95.caracole.viewer.testing.replays.FollowReplay
import org.junit.Test
import kotlin.test.assertTrue

/** viewer.follow answers as web/follow.py does: every record of vectors/viewer/follow.jsonl (FollowReplay). */
class FollowTest {
    @Test fun everyPageFollowsItsRecordingAsPythonSays() {
        val misses = Misses("follow")
        FollowReplay.replay(misses)
        misses.assertNone()
        assertTrue(misses.checked > 100, "only ${misses.checked} answers checked")
    }
}
