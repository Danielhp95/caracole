package io.github.danielhp95.caracole.core.fuzz

import io.github.danielhp95.caracole.core.testing.Misses
import io.github.danielhp95.caracole.core.testing.replays.MatchReplay
import org.junit.Test

/** core.fuzz's distances as rapidfuzz 3.14.5 answers them (vectors/fuzz/osa.jsonl, osa_extract.jsonl and
 * token_set.jsonl). */
class FuzzDistanceTest {
    @Test fun osaAndTokenSetAreRapidfuzzsOnEveryRecord() {
        val misses = Misses("fuzz: OSA and token_set")
        MatchReplay.fuzzDistances(misses)
        misses.assertNone()
    }
}
