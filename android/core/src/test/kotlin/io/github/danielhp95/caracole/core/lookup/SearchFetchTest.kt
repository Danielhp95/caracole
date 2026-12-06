package io.github.danielhp95.caracole.core.lookup

import io.github.danielhp95.caracole.core.testing.Misses
import io.github.danielhp95.caracole.core.testing.replays.SearchFetchReplay
import kotlinx.serialization.json.jsonPrimitive
import org.junit.Test
import kotlin.test.assertEquals

/** A search row's Fetch on the phone (SearchFetchReplay; vectors/search-fetch/lookups.jsonl): each whole lookup that
 * starts from a search's answer does what the computer's did, but those the phone has no site for, passed over by name
 * and said so in their records. */
class SearchFetchTest {
    private val records = SearchFetchReplay.records()

    @Test
    fun everyRowsFetchDoesWhatTheComputersDid() {
        val misses = Misses(SearchFetchReplay.area)
        val replayed = SearchFetchReplay.replayed(misses)
        misses.assertNone()
        assertEquals(records.map { it.getValue("case").jsonPrimitive.content }
                         .filter { it !in SearchFetchReplay.COMPUTER_ONLY }, replayed)
    }

    @Test
    fun theRecordsPassedOverAreTheComputersAloneBothSidesSay() {
        val said = records.filter { "computer_only" in it }.map { it.getValue("case").jsonPrimitive.content }.toSet()
        assertEquals(SearchFetchReplay.COMPUTER_ONLY, said)
    }
}
