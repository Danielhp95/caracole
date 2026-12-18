package io.github.danielhp95.caracole.viewer.version

import io.github.danielhp95.caracole.core.testing.Misses
import io.github.danielhp95.caracole.viewer.testing.replays.VersionReplay
import io.github.danielhp95.caracole.viewer.theory.Theory
import org.junit.Test
import kotlin.test.assertEquals
import kotlin.test.assertTrue

/** viewer.version answers as viewer/version.py and render.own_version do: every record of
 * vectors/viewer/version.jsonl (VersionReplay); here an index or a number past an Int dropped, and its frozen data. */
class VersionsTest {
    @Test fun everyRecordIsVersionPys() {
        val misses = Misses("version")
        VersionReplay.versions(misses)
        misses.assertNone()
        assertTrue(misses.checked > 300, "only ${misses.checked} answers checked")
    }

    private fun q(text: String): Version = Versions.fromQuery(text)

    @Test fun anIndexOrANumberPastAnIntIsDroppedAsOneTheViewerCantRead() {
        assertEquals(Version(at = mapOf(1 to 2)), q("at=99999999999.1,1.2,2.99999999999"))
        assertEquals(Version(), q("alt=dorian.99999999999.2.m.,dorian.1.99999999999.m.,dorian.1.2.m.99999999999"))
    }

    @Test fun theModesAreNamedAsTheViewersSettingsNameThem() {
        assertEquals(Theory.MODES.toSet(), Versions.MODE_NAMES.keys)
        assertEquals("Minor", Versions.MODE_NAMES["aeolian"])
        assertEquals(11, Versions.CAPO_MAX)
    }
}
