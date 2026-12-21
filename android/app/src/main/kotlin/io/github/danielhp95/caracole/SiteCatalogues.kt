package io.github.danielhp95.caracole

import io.github.danielhp95.caracole.core.catalogues.Catalogues
import io.github.danielhp95.caracole.core.catalogues.Named
import io.github.danielhp95.caracole.core.catalogues.Names
import io.github.danielhp95.caracole.core.catalogues.date
import io.github.danielhp95.caracole.core.db.Database
import io.github.danielhp95.caracole.core.db.Db
import io.github.danielhp95.caracole.core.index.ListedIndexes
import io.github.danielhp95.caracole.core.index.Stamps
import io.github.danielhp95.caracole.core.index.TabCounts
import io.github.danielhp95.caracole.core.json.PyJson
import io.github.danielhp95.caracole.server.Phone
import io.github.danielhp95.caracole.server.jobs.Job
import io.github.danielhp95.caracole.server.jobs.PhoneKinds
import io.github.danielhp95.caracole.server.jobs.QueueFull
import io.github.danielhp95.caracole.server.lookups.CataloguesCheck
import io.github.danielhp95.caracole.server.lookups.CataloguesRunner
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.longOrNull
import java.time.Duration
import java.time.Instant
import java.time.ZoneId

/**
 * What the app says and decides of the site catalogues (CataloguesRunner's job, Settings' row and the library's
 * Getting started card, both through CataloguesFlow), apart from Android, so that a JVM test holds it: the date
 * Settings shows ([fresh], [day], [age]), the question a metered network leaves ([asking], [question]) and a newer
 * file the weekly look noted ([newerWords], [newerOnPage]). Its words are the app's strings.xml; the ones it makes here
 * are the job's ([size]), core.catalogues' ([day]) and the library page's message ([newerOnPage], as SyncMessage's).
 */
object SiteCatalogues {
    /** kv: the computer's indexes' stamps as the phone merged them last, a record a computer (SyncEngine.INDEX_KEY). */
    const val COMPUTERS = "sync:index:"

    /** Where the indexes Settings dates came from: the site catalogues imported, a computer's by a sync, or the
     * indexes the phone holds however they came (a `.caracole` file's, an index import). */
    enum class Source { CATALOGUES, COMPUTER, INDEXES }

    data class Fresh(val source: Source, val at: Instant)

    /**
     * How fresh the phone's site indexes are, as Settings says it: the catalogues imported last ([imported], kv
     * `catalogues:imported`, the file's name, which names its minute: core.catalogues' Names), or the computer's
     * indexes as a sync merged them ([computers], each kv [COMPUTERS] record, `{site: stamp}`), the newer of the two
     * (the catalogues on a tie). When neither was ever taken but the phone holds tabs ([holdsTabs], asked last), the
     * newest of its sitemap and listing records ([listed], core.index's ListedIndexes), whoever merged them. Never the phone's own
     * reads (a lookup's UG artist page, an artist's Songs on harptabs.com), which say nothing of how old the rest is.
     * None for none.
     */
    fun fresh(imported: String?, computers: List<String?>, listed: () -> List<String> = { emptyList() },
              holdsTabs: () -> Boolean = { false }): Fresh? {
        val catalogues = imported?.let(Names::read)?.let { Fresh(Source.CATALOGUES, it.at) }
        val computer = newest(computers.flatMap(::stampsOf))?.let { Fresh(Source.COMPUTER, it) }
        listOfNotNull(catalogues, computer).maxByOrNull { it.at }?.let { return it }  // the first of the newest: the catalogues
        val indexes = newest(listed()) ?: return null
        return if (holdsTabs()) Fresh(Source.INDEXES, indexes) else null
    }

    /** [fresh] as the phone's database [db] has it: kv `catalogues:imported`, each kv [COMPUTERS] record, then the
     * newest of its sitemap and listing records (ListedIndexes) and whether a site's index holds a tab (TabCounts). */
    fun read(db: Db): Fresh? = fresh(db.kvGet(Catalogues.IMPORTED),
                                     db.query("SELECT value FROM kv WHERE key >= ? AND key < ?", COMPUTERS,
                                              COMPUTERS.dropLast(1) + ";") { it.text(0) },
                                     listed = { listOfNotNull(ListedIndexes.newest(db)) },
                                     holdsTabs = { TabCounts.of(db).values.any { it > 0 } })

    /** A kv [COMPUTERS] record's stamps; none of a record that isn't a JSON object of texts. */
    private fun stampsOf(text: String?): List<String> {
        val doc = try {
            text?.let(PyJson::loads)
        } catch (e: Exception) {
            null
        } as? JsonObject ?: return emptyList()
        return doc.values.mapNotNull { (it as? JsonPrimitive)?.takeIf { p -> p.isString }?.content }
    }

    /** The newest of [stamps], none for none; a time Stamps can't read is none. */
    private fun newest(stamps: List<String>): Instant? = stamps.mapNotNull { stamp ->
        try {
            Stamps.parse(stamp)?.let(Stamps::instant)
        } catch (e: ArithmeticException) {
            null
        }
    }.maxOrNull()

    /** [at]'s day as the pages say one, "3 Nov", its year only when it isn't this one, in the phone's time
     * (core.catalogues' date, core.web.Dates). */
    fun day(at: Instant, now: Instant = Instant.now(), zone: ZoneId = ZoneId.systemDefault()): String =
        date(Named(0, at), now, zone)

    /** How old a time is, as Settings says it: today, then days to 13, weeks to 8, months (of 30 days) to 11, years. */
    enum class Unit { TODAY, DAYS, WEEKS, MONTHS, YEARS }

    data class Age(val unit: Unit, val count: Int)

    /** How old [at] is at [now], in whole days (a time after [now], a laptop's clock ahead, is today's). */
    fun age(at: Instant, now: Instant): Age {
        val days = Duration.between(at, now).toDays()
        return when {
            days < 1 -> Age(Unit.TODAY, 0)
            days < 14 -> Age(Unit.DAYS, days.toInt())
            days < 60 -> Age(Unit.WEEKS, (days / 7).toInt())
            days < 365 -> Age(Unit.MONTHS, minOf(days / 30, 11L).toInt())  // 360 to 364 days: 11, not 12
            else -> Age(Unit.YEARS, (days / 365).toInt())
        }
    }

    /** The file a metered network left waiting for the owner's go-ahead (kv `catalogues:asking`). */
    data class Asking(val name: String, val bytes: Long)

    /** kv `catalogues:asking`'s text read: `{"name": text, "bytes": number}`, none else. */
    fun asking(text: String?): Asking? {
        val doc = try {
            text?.let(PyJson::loads)
        } catch (e: Exception) {
            null
        } as? JsonObject ?: return null
        val name = (doc["name"] as? JsonPrimitive)?.takeIf { it.isString }?.content ?: return null
        val bytes = (doc["bytes"] as? JsonPrimitive)?.takeIf { !it.isString }?.longOrNull ?: return null
        return Asking(name, bytes)
    }

    /**
     * The question to ask after the newest catalogues job, [job] by its key ([keyOf]), ended [state] with its line's
     * [tone]: the file waiting, when the job stopped for a metered network (done, its line a wait: the kind's
     * otherwise) and [asking] names it, whoever queued it (Settings' Download, the Getting started card's, the Journal's Try
     * again), until it is [answered] (Settings.cataloguesAnswered, the last job's key answered), and only while the
     * network is [metered] now: on Wi-Fi again, nothing is asked, and the next tap downloads; none else.
     */
    fun question(state: String, tone: String, asking: Asking?, job: String, answered: String?, metered: Boolean,
                 line: String? = null): Asking? =
        if (state == Job.DONE && tone == WAITING && line != PhoneKinds.STOPPED && job != answered && metered) asking
        else null

    /**
     * The size Settings' Download says before a tap ("Download · 52 MB"), from what the phone knows already, never a
     * request of its own: the weekly look's [newer] file, else the file a metered stop left waiting ([asking], kv
     * `catalogues:asking`) or the last run chose from the release's listing ([listed], kv `catalogues:listed`), the
     * newer of the two by its name, each only of the app's [schema] (an update since may have moved it: a tap
     * downloads none of another), but not the one [imported] already (a tap finds it up to date); none before any of
     * those.
     */
    fun sizeBefore(imported: String?, newer: CataloguesCheck.Newer?, asking: Asking?, listed: Asking?,
                   schema: Int = Database.SCHEMA_VERSION): Long? =
        newer?.bytes ?: listOfNotNull(asking, listed)
            .mapNotNull { record -> Names.read(record.name)?.takeIf { it.schema == schema }?.let { record to it.at } }
            .filter { (record, _) -> record.name != imported }
            .maxByOrNull { (_, at) -> at }?.first?.bytes

    /** [sizeBefore] as the phone's database [db] holds its records. */
    fun sizeBefore(db: Db): Long? = sizeBefore(db.kvGet(Catalogues.IMPORTED), CataloguesCheck.newer(db),
                                               asking(db.kvGet(CataloguesRunner.ASKING)),
                                               asking(db.kvGet(CataloguesRunner.LISTED)))

    /** A job's key for its question: its id and the second it was queued, as the Journal's history keeps them. */
    fun keyOf(id: Int, queuedAt: Instant): String = "$id@${queuedAt.epochSecond}"

    /** Whether a job in [state] is over: done, failed, cancelled, or cut short by the app's end. */
    fun over(state: String): Boolean = state in OVER

    /** The catalogues' job queued ([meteredOk]: the owner's go-ahead on a metered network), as BackupsActivity queues
     * a backup; the job waiting or running answers a second tap (CataloguesRunner.spec); null when the queue is full. */
    fun queue(phone: Phone, meteredOk: Boolean): Job? = try {
        phone.queue.submit(phone.catalogues.spec(meteredOk)).first
    } catch (_: QueueFull) {
        null
    }

    /** The newest of [jobs] that is a catalogues job, none for none. */
    fun newestOf(jobs: List<Job>): Job? = jobs.filter { it.spec.kind == PhoneKinds.CATALOGUES.kind }.maxByOrNull { it.id }

    /** A newer file the weekly look noted (CataloguesCheck), as Settings and the library page say it: "1 Dec · 52 MB",
     * its name's day and its `.gz` size. */
    fun newerWords(newer: CataloguesCheck.Newer, now: Instant = Instant.now(), zone: ZoneId = ZoneId.systemDefault()): String =
        day(newer.at, now, zone) + " · " + size(newer.bytes)

    /** The library page's message of a newer file, said once a file (CataloguesCheck.toSay): "Newer site catalogues
     * are out (1 Dec · 52 MB)", its action Download, Settings' flow ([AppLinks]' `/app/catalogues`: CataloguesFlow). */
    fun newerOnPage(newer: CataloguesCheck.Newer, now: Instant = Instant.now(), zone: ZoneId = ZoneId.systemDefault()) =
        PageMessage("Newer site catalogues are out (${newerWords(newer, now, zone)})", DOWNLOAD,
                    AppLinks.PREFIX + "catalogues")

    /** A size as the job says one ("52 MB"). */
    fun size(bytes: Long): String = CataloguesRunner.size(bytes)

    private const val WAITING = "waiting"
    private const val DOWNLOAD = "Download"
    private val OVER = setOf(Job.DONE, Job.FAILED, Job.CANCELLED, Job.INTERRUPTED)
}
