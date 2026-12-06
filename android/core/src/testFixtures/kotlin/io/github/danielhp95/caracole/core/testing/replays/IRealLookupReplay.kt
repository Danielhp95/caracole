package io.github.danielhp95.caracole.core.testing.replays

import io.github.danielhp95.caracole.core.config.PhoneConfig
import io.github.danielhp95.caracole.core.db.Db
import io.github.danielhp95.caracole.core.health.EventLog
import io.github.danielhp95.caracole.core.index.Reads
import io.github.danielhp95.caracole.core.library.LibraryStore
import io.github.danielhp95.caracole.core.library.Overrides
import io.github.danielhp95.caracole.core.library.Songs
import io.github.danielhp95.caracole.core.lookup.LookupWords
import io.github.danielhp95.caracole.core.lookup.StageContext
import io.github.danielhp95.caracole.core.lookup.sites.IRealStage
import io.github.danielhp95.caracole.core.sites.IRealFetch
import io.github.danielhp95.caracole.core.sites.IRealStats
import io.github.danielhp95.caracole.core.testing.AreaReplay
import io.github.danielhp95.caracole.core.testing.Corpus
import io.github.danielhp95.caracole.core.testing.Misses
import io.github.danielhp95.caracole.core.testing.ScenarioWorld
import io.github.danielhp95.caracole.core.testing.Scenarios
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import kotlinx.serialization.json.long
import java.time.Instant

/**
 * iReal Pro's forum at a lookup (vectors/lookup/ireal.jsonl, written by tests/test_conformance_ireal_lookup.py, whose
 * docstring says what each record holds): ireal_fetch.py's pass for the song alone ([IRealFetch.irealSheets]) and
 * get.py's iReal Pro part of the sheet stage ([IRealStage], through lane lookup's InteractiveAsk over the record's
 * client, HarpTabsReplay's [HarpTabsReplay.asking]), each a scenario record; every request with caracole's own user
 * agent (`agent`), and the thread pages the phone noted for its next push (kv `phone:read:ireal:<path>`) the record's
 * `noted`, checked, then left out of the kv compared.
 */
object IRealLookupReplay : AreaReplay {
    override val area = "ireal-lookup"

    const val LOOKUP = "lookup/ireal.jsonl"

    override fun replay(misses: Misses) {
        for (r in Corpus.lines(LOOKUP).filter { it["header"] != JsonPrimitive(true) }) {
            when (val fn = text(r.getValue("fn"))) {
                "caracole.ireal_fetch.ireal_sheets" -> scenario(misses, r) { w ->
                    stats(IRealFetch.irealSheets(w.db, w.clients.getValue("ireal"), LibraryStore(w.library),
                                                 PhoneConfig.read(w.db).rank, w.now, Overrides.read(w.db), only(r)))
                }
                "caracole.get._Lookup._ireal" -> scenario(misses, r) { w ->
                    val song = Songs.byId(w.db, only(r).single())!!
                    val ctx = StageContext(w.db, song, Overrides.read(w.db), PhoneConfig.read(w.db),
                                           LibraryStore(w.library), HarpTabsReplay.asking(w), w.now)
                    val end = IRealStage.run(ctx)
                    if (end == LookupWords.NOTHING_TO_ASK) JsonNull
                    else JsonArray(listOf(JsonPrimitive(end.state), JsonPrimitive(end.detail)))
                }
                else -> throw AssertionError("no iReal Pro lookup record of $fn")
            }
        }
    }

    fun stats(s: IRealStats): JsonObject = JsonObject(linkedMapOf(
        "tried" to JsonPrimitive(s.tried), "errors" to JsonPrimitive(s.errors),
        "budget_exhausted" to JsonPrimitive(s.budgetExhausted),
        "failures" to JsonArray(s.failures.map { (song, e) ->
            JsonArray(listOf(JsonPrimitive(song.id), JsonPrimitive(e::class.simpleName), JsonPrimitive(e.message)))
        }),
        "sitemaps" to JsonPrimitive(s.sitemaps), "kept" to JsonPrimitive(s.kept), "missing" to JsonPrimitive(s.missing),
        "shared" to JsonPrimitive(s.shared.size),
    ))

    private fun scenario(misses: Misses, record: JsonObject, pass: (ScenarioWorld) -> Any?) {
        val now = Instant.parse(text(record.getValue("now")))
        Scenarios.replay(record, misses, eventLog = { db, run -> EventLog(db, run) { now } }) { world ->
            try {
                pass(world)
            } finally {
                checked(misses, record, world)
            }
        }
    }

    private fun checked(misses: Misses, r: JsonObject, world: ScenarioWorld) {
        val agent = text(r.getValue("agent"))
        for (request in world.transport.requests) {
            val sent = request.headers.filter { it.first.equals("User-Agent", ignoreCase = true) }.map { it.second }
            misses.check(sent == listOf(agent)) { "${r["case"]}: ${request.url} sent as $sent, Python's agent $agent" }
        }
        noted(misses, world.db, r)
    }

    private fun noted(misses: Misses, db: Db, r: JsonObject) {
        val notes = db.query("SELECT key, value FROM kv WHERE key >= ? AND key < ? ORDER BY key", Reads.READ,
                             Reads.READ.dropLast(1) + ";") { it.text(0)!! to it.text(1)!! }
        val done = (r["out"] ?: r.getValue("after")).jsonObject
        val want = (done["noted"] as? JsonObject ?: JsonObject(emptyMap())).map { (k, v) -> k to text(v) }
        misses.check(notes == want) { "${r["case"]}: the phone noted $notes, Python's stores $want" }
        for ((key, _) in notes) db.kvDelete(key)
    }

    private fun only(r: JsonObject): Set<Long> =
        r.getValue("kw").jsonObject.getValue("only").jsonArray.map { it.jsonPrimitive.long }.toSet()

    private fun text(e: JsonElement): String = e.jsonPrimitive.content
}
