package io.github.danielhp95.caracole.server.tuner

import io.github.danielhp95.caracole.core.testing.InlineHashes
import io.github.danielhp95.caracole.core.testing.Misses
import io.github.danielhp95.caracole.server.http.LibraryName
import io.github.danielhp95.caracole.server.routes.TunerRoutes
import io.github.danielhp95.caracole.server.testing.TestApp
import io.github.danielhp95.caracole.server.testing.header
import io.github.danielhp95.caracole.server.testing.replays.TunerReplay
import io.github.danielhp95.caracole.server.testing.text
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import kotlin.test.assertEquals
import kotlin.test.assertTrue

/** The tuner on the phone (TunerRoutes, TunerPage): caracole serve's page and answers (TunerReplay over
 * vectors/web/tuner.jsonl), whose policy runs its own scripts, and the library named as a sync last named it. */
class TunerPageTest {
    @get:Rule val tmp = TemporaryFolder()

    @Test fun everyRecordOfTheTunerVectorAnswersAsCaracoleServeDid() {
        val misses = Misses("web/tuner")
        TunerReplay.replay(misses)
        misses.assertNone()
        assertTrue(misses.checked > 30, "${misses.checked} answers checked")
    }

    @Test fun itsPolicyRunsItsOwnScriptsAndNamesTheLibraryAsItIsNow() {
        var name = ""
        TestApp(tmp.root, modules = { listOf(TunerRoutes { LibraryName.phone(name) }) }).use { test ->
            val first = test.get("/tuner")
            assertEquals(emptyList(), InlineHashes.unallowed(first.text, first.header("Content-Security-Policy")!!))
            assertTrue("sandbox" !in first.header("Content-Security-Policy")!!, "a sandboxed page is given no microphone")
            assertTrue("<title>Phone · Tuner · caracole</title>" in first.text)
            name = "Tabs"
            assertTrue("<title>Phone · Tuner · caracole · Tabs</title>" in test.get("/tuner").text)
        }
    }
}
