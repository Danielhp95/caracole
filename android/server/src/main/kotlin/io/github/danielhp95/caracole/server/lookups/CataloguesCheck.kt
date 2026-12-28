package io.github.danielhp95.caracole.server.lookups

import io.github.danielhp95.caracole.core.catalogues.CatalogueSource
import io.github.danielhp95.caracole.core.catalogues.Catalogues
import io.github.danielhp95.caracole.core.catalogues.Limited
import io.github.danielhp95.caracole.core.catalogues.Named
import io.github.danielhp95.caracole.core.catalogues.Names
import io.github.danielhp95.caracole.core.catalogues.date
import io.github.danielhp95.caracole.core.config.PhoneConfig
import io.github.danielhp95.caracole.core.db.Database
import io.github.danielhp95.caracole.core.db.Db
import io.github.danielhp95.caracole.core.index.Stamps
import io.github.danielhp95.caracole.core.json.PyJson
import io.github.danielhp95.caracole.core.sync.SyncEngine
import io.github.danielhp95.caracole.mirror.Http
import io.github.danielhp95.caracole.server.PhoneParts
import io.github.danielhp95.caracole.server.jobs.PhoneKinds
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.longOrNull
import java.time.Duration
import java.time.Instant
import java.time.ZoneId

/**
 * The weekly look for newer site catalogues (docs/superpowers/specs/2026-12-04-catalogues-check.md, the owner's choice
 * of 2026-12-04, the root AGENTS.md's "A weekly look for newer ones"): the one request the phone sends GitHub by
 * itself, the release's listing ([CatalogueSource.list], the download's first request), never the file nor its
 * asset's address: the download still waits for a tap. The app's background work (CataloguesWorker) calls [look].
 *
 * [look] asks nothing, and says why ([Looked]), when the switch is off ([SWITCH]), the catalogues were never downloaded
 * by a tap (kv [Catalogues.IMPORTED]: the Getting started card's to offer), the last look ([LOOKED]) is within
 * [EVERY] (one ahead of the clock passed over), GitHub's time to ask again after (kv [Catalogues.NOT_BEFORE], as the
 * download keeps it: Catalogues.holdBack's rule) is still to come, the network is [metered], or a catalogues job waits
 * or runs. Else it records the look's time, then lists the release: this schema's newest file by its name's stamp
 * (core.catalogues' own choice) is noted ([NEWER], `{"name", "bytes"}`) when it is newer than how fresh the phone's
 * site indexes already are ([fresh]: SiteCatalogues.fresh's, the catalogues imported last or a computer's indexes a
 * sync merged, the newer); otherwise any note is forgotten. An error, a refusal or a listing it can't read is silent:
 * nothing noted, nothing alerted, the note it had kept, the next look a week on; a [Limited] keeps GitHub's time in kv
 * [Catalogues.NOT_BEFORE]. A download that ends (CataloguesRunner) and the switch turned off forget the note; one a sync
 * or an update left behind is read as none ([newer]).
 */
class CataloguesCheck(
    val parts: PhoneParts,
    private val source: (Http) -> CatalogueSource = { CatalogueSource.Api(it) },
    private val fresh: (Db) -> Instant?,
    private val clock: () -> Instant = Instant::now,
    private val metered: () -> Boolean = { false },
) {
    /** What a look came to. */
    enum class Looked { OFF, NEVER_TAPPED, TOO_SOON, LIMITED, METERED, BUSY, NOTED, NOTHING_NEWER, FAILED }

    suspend fun look(): Looked = withContext(Dispatchers.IO) {
        val now = clock()
        val gate = parts.database.read { db ->
            when {
                !on(db) -> Looked.OFF
                db.kvGet(Catalogues.IMPORTED) == null -> Looked.NEVER_TAPPED
                lookedWithin(db, now) -> Looked.TOO_SOON
                limited(db, now) -> Looked.LIMITED
                else -> null
            }
        }
        if (gate != null) return@withContext gate
        if (metered()) return@withContext Looked.METERED
        val busy = parts.queue.snapshot().any { it.spec.kind == PhoneKinds.CATALOGUES.kind && it.active }
        if (busy) return@withContext Looked.BUSY
        val agent = parts.database.write { db ->
            db.kvSet(LOOKED, Stamps.of(now))  // whatever it finds: the next look a week on
            PhoneConfig.read(db).userAgent
        }
        val listed = try {
            source(Http(userAgent = agent)).list()
        } catch (e: CancellationException) {
            throw e
        } catch (e: Limited) {
            quietly { parts.database.write { db -> db.kvSet(Catalogues.NOT_BEFORE, Stamps.of(e.until)) } }
            return@withContext Looked.FAILED
        } catch (e: Exception) {
            return@withContext Looked.FAILED  // silent: an error, a refusal, a listing it can't read
        }
        val mine = listed.filter { it.uploaded }
            .mapNotNull { file -> Names.read(file.name)?.let { file to it } }
            .filter { it.second.schema == Database.SCHEMA_VERSION }
            .maxByOrNull { it.second.at }
        parts.database.write { db ->
            val freshAt = fresh(db)
            if (mine != null && (freshAt == null || mine.second.at.isAfter(freshAt))) {
                db.kvSetJson(NEWER, JsonObject(linkedMapOf("name" to JsonPrimitive(mine.first.name),
                                                           "bytes" to JsonPrimitive(mine.first.bytes))))
                Looked.NOTED
            } else {
                db.kvDelete(NEWER)
                Looked.NOTHING_NEWER
            }
        }
    }

    /** Whether the last look was within [EVERY] of [now] (one recorded ahead of the clock is a clock that was wrong). */
    private fun lookedWithin(db: Db, now: Instant): Boolean {
        val last = Catalogues.notBefore(db, LOOKED) ?: return false
        return !last.isAfter(now) && last.plus(EVERY).isAfter(now)
    }

    /** Whether GitHub's time to ask again after is still to come (Catalogues.holdBack's rule). */
    private fun limited(db: Db, now: Instant): Boolean = try {
        Catalogues.holdBack(Catalogues.notBefore(db, Catalogues.NOT_BEFORE), now)
        false
    } catch (e: Limited) {
        true
    }

    private inline fun quietly(block: () -> Unit) {
        try {
            block()
        } catch (e: CancellationException) {
            throw e
        } catch (e: Exception) {
            // a nicety: the next look keeps to its week
        }
    }

    /** A newer file noted: its [name], its `.gz` size ([bytes]) and the minute its name says it was made ([at]). */
    data class Newer(val name: String, val bytes: Long, val at: Instant) {
        /** It as Settings and the library page's card say it, "1 Dec · 52 MB": [at]'s day and its size. */
        fun words(now: Instant = Instant.now(), zone: ZoneId = ZoneId.systemDefault()): String =
            date(Named(0, at), now, zone) + " · " + CataloguesRunner.size(bytes)
    }

    companion object {
        /** Settings' "Look for newer ones weekly": kv `phone:catalogues-check`, "false" for off, on otherwise. */
        const val SWITCH = "phone:catalogues-check"

        /** kv: the time of the last look, whatever it found. */
        const val LOOKED = "catalogues:looked"

        /** kv: the newer file a look found, `{"name", "bytes"}`. */
        const val NEWER = "catalogues:newer"

        /** kv: the name of the newer file the library page's Not now last put away. */
        const val SAID = "catalogues:newer-said"

        /** At most one look in this long. */
        val EVERY: Duration = Duration.ofDays(7)

        fun on(db: Db): Boolean = db.kvGet(SWITCH) != "false"

        /** The switch kept; off forgets the note. */
        fun set(db: Db, on: Boolean) {
            db.kvSet(SWITCH, if (on) "true" else "false")
            if (!on) db.kvDelete(NEWER)
        }

        /** The newer file noted, none for none or a record that doesn't read; nor one of another schema than this app's
         * (an update since: a tap downloads none of it), nor one no later than what the phone took since the look
         * ([taken]). */
        fun newer(db: Db): Newer? {
            val doc = try {
                db.kvGet(NEWER)?.let(PyJson::loads)
            } catch (e: Exception) {
                null
            } as? JsonObject ?: return null
            val name = (doc["name"] as? JsonPrimitive)?.takeIf { it.isString }?.content ?: return null
            val bytes = (doc["bytes"] as? JsonPrimitive)?.takeIf { !it.isString }?.longOrNull ?: return null
            val named = Names.read(name)?.takeIf { it.schema == Database.SCHEMA_VERSION } ?: return null
            if (taken(db)?.isBefore(named.at) == false) return null
            return Newer(name, bytes, named.at)
        }

        /** How fresh the site indexes the phone took are: the catalogues imported last, or the [computers]', the newer. */
        private fun taken(db: Db): Instant? = listOfNotNull(db.kvGet(Catalogues.IMPORTED)?.let(Names::read)?.at,
                                                            newest(computers(db).flatMap(::stampsOf))).maxOrNull()

        /** Each computer's indexes as a sync merged them last: its kv [SyncEngine.INDEX_KEY] record, `{site: stamp}`. */
        fun computers(db: Db): List<String?> =
            db.query("SELECT value FROM kv WHERE key GLOB ?", SyncEngine.INDEX_KEY + "*") { it.text(0) }

        /** A [computers] record's stamps; none of a record that isn't a JSON object of texts. */
        fun stampsOf(record: String?): List<String> {
            val doc = try {
                record?.let(PyJson::loads)
            } catch (e: Exception) {
                null
            } as? JsonObject ?: return emptyList()
            return doc.values.mapNotNull { (it as? JsonPrimitive)?.takeIf { p -> p.isString }?.content }
        }

        /** The newest of [stamps], none for none; a time Stamps can't read is none. */
        fun newest(stamps: List<String>): Instant? = stamps.mapNotNull { stamp ->
            try {
                Stamps.parse(stamp)?.let(Stamps::instant)
            } catch (e: ArithmeticException) {
                null
            }
        }.maxOrNull()

        /** The newer file for the library page to offer (after.js) until it is answered: none when there is none, a
         * download that ended took it, or Not now put it away ([said]). */
        fun toSay(db: Db): Newer? = newer(db)?.takeIf { db.kvGet(SAID) != it.name }

        /** The file [name] put away on the library page ([SAID]): never offered there again. */
        fun said(db: Db, name: String) = db.kvSet(SAID, name)
    }
}
