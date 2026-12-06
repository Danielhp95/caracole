package io.github.danielhp95.caracole.server.jobs

import io.github.danielhp95.caracole.core.db.Database
import io.github.danielhp95.caracole.core.debug.DebugRecords
import io.github.danielhp95.caracole.core.testing.Corpus
import io.github.danielhp95.caracole.core.testing.Fixtures
import io.github.danielhp95.caracole.core.testing.TestDb
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.boolean
import kotlinx.serialization.json.int
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.time.Instant
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertTrue

/**
 * web/debug_export.py's files on the phone: every record of vectors/web/debug_export.jsonl (tests/
 * test_conformance_debug_export.py) built to the byte from its world, the database its fixture, the Journal's requests
 * read from their history lines, as the phone's route builds them (JournalExportRoutes).
 */
class DebugExportTest {
    @get:Rule val tmp = TemporaryFolder()

    private fun built(record: JsonObject): String {
        val database: Database = TestDb.fresh(tmp.newFolder())
        try {
            database.writeBlocking { db ->
                Fixtures.loadRecords(db, record.getValue("fixture").jsonArray.map { it.jsonObject })
            }
            val jobs = record.getValue("jobs").jsonArray.map {
                JobHistory.jobOf(Json.parseToJsonElement(it.jsonPrimitive.content).jsonObject)
            }
            val entries = record.getValue("entries").jsonObject.entries.associate { (id, text) ->
                id.toInt() to Json.parseToJsonElement(text.jsonPrimitive.content)
            }
            val on = record.getValue("on").jsonObject.mapValues { it.value.jsonPrimitive.boolean }
            val made = Instant.parse(record.getValue("made").jsonPrimitive.content)
            val app = (record["app"] as? JsonPrimitive)?.takeIf { it !is JsonNull }?.content
            val jobId = (record["job"] as? JsonPrimitive)?.takeIf { it !is JsonNull }?.int
            val overrides = Json.parseToJsonElement(record.getValue("overrides").jsonPrimitive.content).jsonObject
            val urls = record.getValue("artist_urls").jsonObject.mapValues { it.value.jsonPrimitive.content }
            val file = database.read { db ->
                val top = DebugExport.head(db, made, record.getValue("side").jsonPrimitive.content,
                                           record.getValue("caracole").jsonPrimitive.content, app)
                val sites = DebugRecords.sites(db, { on.getValue(it) }, made)
                val books = DebugRecords.library(db)
                if (jobId == null) {
                    DebugExport.journalFile(top, sites, books, jobs.map { Triple(it, DebugExport.kindOf(it), entries[it.id]) })
                } else {
                    val job = jobs.single { it.id == jobId }
                    val row = DebugRecords.songRow(db, job.songId, job.key)
                    DebugExport.requestFile(top, sites, books, job, DebugExport.kindOf(job), entries[job.id],
                                            DebugRecords.song(db, row, overrides), DebugRecords.known(db, row, urls))
                }
            }
            val secrets = record.getValue("secrets").jsonArray.map { it.jsonPrimitive.content }
            return DebugExport.dumps(file, secrets).toString(Charsets.UTF_8)
        } finally {
            database.close()
        }
    }

    @Test fun everyFileIsPythonsToTheByte() {
        val records = Corpus.lines(VECTOR).filter { it["header"] != JsonPrimitive(true) }
        assertEquals(3, records.size)
        for (record in records) {
            assertEquals(record.getValue("out").jsonPrimitive.content, built(record), record.getValue("case").toString())
        }
    }

    @Test fun aFileHoldsNoSecretAndThePhonesSaysItsSideAndApp() {
        val phone = Corpus.lines(VECTOR).single { it["side"] == JsonPrimitive("phone") }
        val text = built(phone)
        for (secret in phone.getValue("secrets").jsonArray.map { it.jsonPrimitive.content }) assertFalse(secret in text)
        assertTrue(DebugExport.SECRET_SAID in text && "Authorization" !in text)
        val doc = Json.parseToJsonElement(text).jsonObject
        assertEquals("phone", doc.getValue("side").jsonPrimitive.content)
        assertEquals(listOf(530789), doc.getValue("known").jsonObject.getValue("tables").jsonObject
            .getValue("ug_directory").jsonObject.getValue("rows").jsonArray.map { it.jsonObject.getValue("artist_id").jsonPrimitive.int })
    }

    @Test fun theFilesNamesAreThoseOfTheComputers() {
        val made = Instant.parse("2026-12-05T23:59:59Z")
        assertEquals("caracole-journal-2026-12-05.json", DebugExport.fileName(made, null))
        assertEquals("caracole-request-7-2026-12-05.json", DebugExport.fileName(made, 7))
    }

    private companion object {
        const val VECTOR = "web/debug_export.jsonl"
    }
}
