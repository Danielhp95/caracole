package io.github.danielhp95.caracole.core.lookup

import io.github.danielhp95.caracole.core.testing.Misses
import io.github.danielhp95.caracole.core.testing.replays.IRealLookupReplay
import org.junit.Test

/** iReal Pro's forum at a lookup on the phone: IRealLookupReplay (vectors/lookup/ireal.jsonl) on the JVM, the pass
 * for the song and the sheet stage's iReal Pro part each answering as Python's did. */
class IRealLookupTest {
    @Test fun theLookupsRecordsAreAnsweredAsPythonAnsweredThem() {
        val misses = Misses(IRealLookupReplay.area)
        IRealLookupReplay.replay(misses)
        misses.assertNone()
    }
}
