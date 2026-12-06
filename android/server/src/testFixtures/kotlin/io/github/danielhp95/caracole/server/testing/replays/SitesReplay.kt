package io.github.danielhp95.caracole.server.testing.replays

import io.github.danielhp95.caracole.core.config.PhoneConfig
import io.github.danielhp95.caracole.core.testing.AreaReplay
import io.github.danielhp95.caracole.core.testing.Corpus
import io.github.danielhp95.caracole.core.testing.Fixtures
import io.github.danielhp95.caracole.core.testing.Misses
import io.github.danielhp95.caracole.core.testing.TestDb
import io.github.danielhp95.caracole.server.page.SitesTab
import io.github.danielhp95.caracole.server.testing.WebJson
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import java.nio.file.Files
import java.time.Instant
import java.time.ZoneId

/**
 * The Sites tab's data (vectors/web/sites_tab.jsonl, tests/test_conformance_sites_tab.py): each world's fixture
 * replayed into a fresh database, then every `sites_data` record's answer made by SitesTab as the computer's
 * ([SitesTab.Side.COMPUTER]: sites.py's words and pace, no lookups, no freshness) at its time in its zone, with
 * config.py's defaults less the providers it turns off, YouTube's route problem and the cards it gives, compared whole.
 */
object SitesReplay : AreaReplay {
    override val area = "sites-tab"

    const val VECTOR = "web/sites_tab.jsonl"
    const val FN = "caracole.sites.sites_data"

    override fun replay(misses: Misses) {
        val lines = Corpus.lines(VECTOR).filter { it["header"] != JsonPrimitive(true) }
        val fixtures = lines.filter { "fixture" in it }.associate { text(it, "world") to it.getValue("fixture").jsonArray }
        for ((world, records) in lines.filter { it["fn"] == JsonPrimitive(FN) }.groupBy { text(it, "world") }) {
            val dir = Files.createTempDirectory("caracole-sites-$world").toFile()
            try {
                TestDb.fresh(dir).use { database ->
                    database.writeBlocking { db ->
                        Fixtures.loadRecords(db, fixtures.getValue(world).map { it.jsonObject }, name = world)
                    }
                    for (record in records) {
                        val off = record.getValue("config").jsonObject.getValue("off").jsonArray.map { it.jsonPrimitive.content }
                        val tab = SitesTab(SitesTab.Side.COMPUTER, ZoneId.of(text(record, "tz")))
                        val cards = record.getValue("cards").jsonArray.map { it.jsonObject }
                        val problem = (record["youtube_problem"] as? JsonPrimitive)?.takeIf { it !is JsonNull }?.content
                        val made = database.read { db ->
                            tab.data(db, without(off), cards, Instant.parse(text(record, "now")), problem)
                        }
                        val difference = WebJson.difference(record.getValue("out"), made)
                        misses.check(difference == null) { "$world at ${text(record, "now")}: $difference" }
                    }
                }
            } finally {
                dir.deleteRecursively()
            }
        }
    }

    /** config.py's defaults with the providers [off] turned off. */
    private fun without(off: List<String>): PhoneConfig = PhoneConfig.DEFAULTS.copy(
        providers = PhoneConfig.DEFAULTS.providers.mapValues { (name, p) -> if (name in off) p.copy(enabled = false) else p })

    private fun text(record: JsonObject, name: String) = record.getValue(name).jsonPrimitive.content
}
