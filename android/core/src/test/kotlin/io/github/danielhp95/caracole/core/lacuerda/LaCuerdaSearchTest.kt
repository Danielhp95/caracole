package io.github.danielhp95.caracole.core.lacuerda

import io.github.danielhp95.caracole.core.testing.Misses
import io.github.danielhp95.caracole.core.testing.replays.LaCuerdaReplay
import org.junit.Test
import kotlin.test.assertEquals

/** lacuerda_search.py's gate, the page it says a query wants, and its search against Python's answers (vectors/lookup/
 * lacuerda_gate.jsonl and lacuerda_search.jsonl). */
class LaCuerdaSearchTest {
    @Test fun everyGateAnswersAsPythonDid() = Misses("lookup/lacuerda_gate.jsonl").also { LaCuerdaReplay.gate(it) }.assertNone()

    /** The one request, whatever the cache holds, its answer stored, errors that store nothing. */
    @Test fun everySearchScenarioReplays() = Misses("lookup/lacuerda_search.jsonl").also { LaCuerdaReplay.search(it) }.assertNone()

    @Test fun aQuerysKeyIsItsWordsInAlphabeticalOrder() {
        assertEquals("corazon-tiza", LaCuerdaSearch.queryKey("Tiza, corazón de"))
        assertEquals("", LaCuerdaSearch.queryKey("sol y luz"))
    }
}
