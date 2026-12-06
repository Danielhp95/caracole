package io.github.danielhp95.caracole.core.testing.replays

import io.github.danielhp95.caracole.core.testing.AreaReplay
import io.github.danielhp95.caracole.core.testing.Corpus
import io.github.danielhp95.caracole.core.testing.Misses
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.jsonPrimitive

/**
 * What a search row offers, its Fetch asks for (vectors/search-fetch/lookups.jsonl, written by
 * tests/test_conformance_search_fetch.py, whose docstring says what each record holds): whole lookups that each start
 * from a search's answer, a record an origin of rows (Ultimate Guitar's index, an artist's listed tabs, its directory,
 * LaCuerda's index and search, harptabs.com's artist pages, gametabs.net's sitemaps and game pages, gtptabs.com),
 * its lookup the fields the library page posts for that row's Fetch (`posted`, `kw.request`). Each is replayed as
 * [LookupScenariosReplay] replays get.jsonl's ([LookupScenariosReplay.LOOK_UP], the same world and comparisons), iReal
 * Pro's forum's two among them; SearchFetchRowsTest asks every record's query of the phone's `/api/search`.
 */
object SearchFetchReplay : AreaReplay {
    override val area = "search-fetch"

    const val LOOKUPS = "search-fetch/lookups.jsonl"

    /** The records whose lookup the phone passes over, by case: none since its lookup has iReal Pro's stage (spec
     * 2026-12-06-ireal-pro-on-the-phone.md); a lookup a record holds that the phone can't make goes here, with why. */
    val COMPUTER_ONLY: Set<String> = emptySet()

    fun records(): List<JsonObject> = Corpus.lines(LOOKUPS).filter { it["header"] != JsonPrimitive(true) }

    /** Every record but the computer's alone; the cases replayed, in order. */
    fun replayed(misses: Misses): List<String> {
        val cases = records().map { it.getValue("case").jsonPrimitive.content }
        return LookupScenariosReplay.replay(LOOKUPS, misses, LookupScenariosReplay.LOOK_UP,
                                            only = cases.filter { it !in COMPUTER_ONLY }.toSet())
    }

    override fun replay(misses: Misses) {
        replayed(misses)
    }
}
