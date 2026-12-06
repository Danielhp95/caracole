package io.github.danielhp95.caracole.server.routes.search

import io.github.danielhp95.caracole.core.testing.Fixtures
import io.github.danielhp95.caracole.core.testing.replays.SearchFetchReplay
import io.github.danielhp95.caracole.server.testing.SearchApp
import io.github.danielhp95.caracole.server.testing.WebJson
import io.github.danielhp95.caracole.server.testing.json
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.net.URLEncoder
import kotlin.test.assertEquals
import kotlin.test.fail

/**
 * The rows a search shows on the phone are the computer's (vectors/search-fetch/lookups.jsonl): each record's world
 * (its fixture) searched for its query by the phone's `/api/search`, the members the library page makes its lines of
 * (the record's `search`, tests/helpers/search_rows.py `MEMBERS`) as caracole serve answered them. So the line whose
 * Fetch the record's lookup starts from is on the phone's page too, its Fetch posting the same fields (rows.js is
 * the same script on both), whose lookup SearchFetchTest replays. iReal Pro's records are the computer's alone
 * ([SearchFetchReplay.COMPUTER_ONLY]).
 */
class SearchFetchRowsTest {
    @get:Rule val tmp = TemporaryFolder()

    @Test
    fun eachRecordsQueryShowsTheComputersRowsOnThePhone() {
        val failures = ArrayList<String>()
        var asked = 0
        for (record in SearchFetchReplay.records()) {
            val case = record.getValue("case").jsonPrimitive.content
            if (case in SearchFetchReplay.COMPUTER_ONLY) continue
            val expected = record.getValue("search").jsonObject
            SearchApp(tmp.newFolder(), null).use { search ->
                search.app.database.writeBlocking { db ->
                    Fixtures.loadRecords(db, record.getValue("fixture").jsonArray.map { it.jsonObject }, null, case)
                }
                val q = record.getValue("query").jsonPrimitive.content
                val answer = search.app.get("/api/search?q=${URLEncoder.encode(q, Charsets.UTF_8)}&box=t")
                assertEquals(200, answer.status, case)
                val got = answer.json.jsonObject
                val members = JsonObject(expected.keys.associateWith { got[it] ?: JsonNull })
                WebJson.difference(expected, members)?.let { failures += "$case: $it" }
                asked++
            }
        }
        if (failures.isNotEmpty()) fail(failures.joinToString("\n"))
        assertEquals(SearchFetchReplay.records().size - SearchFetchReplay.COMPUTER_ONLY.size, asked)
    }
}
