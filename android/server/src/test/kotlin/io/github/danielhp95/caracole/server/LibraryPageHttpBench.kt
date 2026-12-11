package io.github.danielhp95.caracole.server

import io.github.danielhp95.caracole.core.db.Database
import io.github.danielhp95.caracole.core.json.Canonical
import io.github.danielhp95.caracole.core.testing.Corpus
import io.github.danielhp95.caracole.core.testing.Fixtures
import io.github.danielhp95.caracole.core.testing.RefusingTransport
import io.github.danielhp95.caracole.core.testing.TestDb
import io.github.danielhp95.caracole.server.http.Body
import io.github.danielhp95.caracole.server.http.Request
import io.github.danielhp95.caracole.server.http.Response
import io.github.danielhp95.caracole.server.http.Security
import io.github.danielhp95.caracole.server.page.PageRoutes
import io.github.danielhp95.caracole.server.routes.SyncSettings
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.io.File
import java.net.HttpURLConnection
import java.net.URI
import kotlin.test.assertEquals

/**
 * Where a request for the library page goes once its data is kept (the page-transitions work's A5, mend 6): the phone
 * as the app assembles it (server.Phone, a library of the corpus's `own_versions`), its page asked again and again,
 * each part of the answer timed apart: `library_ms` (PageRoutes.library: the controls, the fingerprint, the kept data
 * written out with this request's `server`), `said_ms` (the phone's words over the page, App's `said`: its facts,
 * `facts_ms`, its page text and its data block, `json_data_block_ms`), `decode_encode_ms` (the page's bytes to text
 * and back, as `said` takes them), `etag_ms` (the SHA-256 of its bytes), `handle_ms` and `handle_304_ms` (App.handle, a 200 and a 304), and `http_ms` and
 * `http_304_ms` (the same over loopback through LocalServer, Ktor CIO: the whole answer read). Each the median of
 * [RUNS] after [WARM] untimed. The line `LibraryPageHttpBench: {json}` is printed. A `*Bench`:
 * `gradle -p android :server:bench --tests '*LibraryPageHttpBench'`.
 */
class LibraryPageHttpBench {
    @get:Rule val tmp = TemporaryFolder()

    private object NoAddress : SyncSettings {
        override val address: String? = null
        override fun remember(address: String) = Unit
    }

    private val secret = "s".repeat(64)
    private val own = mapOf("cookie" to "${Security.SECRET_COOKIE}=$secret", "host" to "127.0.0.1:8738",
                            "sec-fetch-site" to "same-origin")

    private fun bytes(r: Response): ByteArray = when (val b = r.body) {
        Body.Empty -> ByteArray(0)
        is Body.Bytes -> b.bytes
        is Body.FromFile -> b.open().use { it.readBytes() }
    }

    private fun load(database: Database, library: File) {
        val record = Corpus.records("viewer/render.jsonl").first { it.extra["case"] == JsonPrimitive("own_versions") }
        database.writeBlocking { db -> Fixtures.loadRecords(db, record.args[0].jsonArray.map { it.jsonObject }, library) }
    }

    private fun dataBlock(page: String): String {
        val open = page.indexOf("<script type=\"application/json\"")
        val start = page.indexOf('>', open)
        return page.substring(start + 1, page.indexOf("</script>", start))
    }

    private fun median(block: () -> Unit): Double {
        repeat(WARM) { block() }
        val times = (1..RUNS).map {
            val start = System.nanoTime()
            block()
            (System.nanoTime() - start) / 1e6
        }.sorted()
        return times[times.size / 2]
    }

    private fun get(origin: String, etag: String? = null): Int {
        val connection = URI("$origin/").toURL().openConnection() as HttpURLConnection
        connection.setRequestProperty("Cookie", "${Security.SECRET_COOKIE}=$secret")
        if (etag != null) connection.setRequestProperty("If-None-Match", etag)
        val status = connection.responseCode
        connection.inputStream.use { it.readBytes() }
        return status
    }

    @Test fun whereAKeptLibraryPagesAnswerGoes() {
        val scope = CoroutineScope(SupervisorJob() + Dispatchers.Default)
        try {
            TestDb.fresh(tmp.root).use { database ->
                val library = tmp.newFolder("library")
                load(database, library)
                val deps = PhoneDeps(database, library, tmp.newFolder("state"), null, scope, NoAddress,
                                     secret = secret, csrf = "tok", transport = { RefusingTransport })
                val phone = Phone(deps)
                phone.start()
                runBlocking { withTimeout(120_000) { for (job in phone.queue.snapshot().filter { it.active }) phone.queue.await(job.id) } }
                val pages = Phone::class.java.getDeclaredField("pages").apply { isAccessible = true }.get(phone) as PageRoutes

                val first = phone.app.handle(Request("GET", "/", own, ByteArray(0)))
                assertEquals(200, first.status)
                val etag = first.headers.first { it.first == "ETag" }.second
                val page = bytes(first)
                val text = page.toString(Charsets.UTF_8)
                val built = String(bytes(pages.library()), Charsets.UTF_8)

                val result = linkedMapOf<String, Any>(
                    "page_bytes" to page.size,
                    "touches" to PhoneWords.touches(built),
                    "library_ms" to median { pages.library() },
                    "said_ms" to median { phone.words.said(built, true) },
                    "touches_ms" to median { PhoneWords.touches(built) },
                    "facts_ms" to median { database.read { db -> PhoneWords.Facts.of(db, java.time.Instant.now()) } },
                    "html_known_facts_ms" to run {
                        val facts = database.read { db -> PhoneWords.Facts.of(db, java.time.Instant.now()) }
                        median { PhoneWords.html(built) { facts } }
                    },
                    "data_block_bytes" to dataBlock(built).length,
                    "json_data_block_ms" to run {
                        val facts = database.read { db -> PhoneWords.Facts.of(db, java.time.Instant.now()) }
                        val block = dataBlock(built)
                        median { PhoneWords.json(block, { facts }, html = true) }
                    },
                    "decode_encode_ms" to median { page.toString(Charsets.UTF_8).toByteArray(Charsets.UTF_8) },
                    "etag_ms" to median { Canonical.sha256Hex(page) },
                    "handle_ms" to median { phone.app.handle(Request("GET", "/", own, ByteArray(0))) },
                    "handle_304_ms" to median {
                        val r = phone.app.handle(Request("GET", "/", own + ("if-none-match" to etag), ByteArray(0)))
                        check(r.status == 304) { "a 304: ${r.status}" }
                    },
                )
                val port = phone.server.start(0)
                try {
                    val origin = "http://127.0.0.1:$port"
                    result["http_ms"] = median { check(get(origin) == 200) }
                    result["http_304_ms"] = median { check(get(origin, etag) == 304) }
                } finally {
                    phone.server.close()
                }
                check(text.isNotEmpty())
                println("LibraryPageHttpBench: " + result.entries.joinToString(", ", "{", "}") { (k, v) -> "\"$k\": $v" })
            }
        } finally {
            scope.cancel()
        }
    }

    private companion object {
        const val WARM = 5
        const val RUNS = 15
    }
}
