package io.github.danielhp95.caracole

import android.Manifest
import android.app.Activity
import android.app.AlertDialog
import android.os.Build
import android.view.View
import android.widget.TextView
import androidx.sqlite.driver.bundled.BundledSQLiteDriver
import androidx.lifecycle.Lifecycle
import androidx.test.core.app.ActivityScenario
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import androidx.test.runner.lifecycle.ActivityLifecycleMonitorRegistry
import androidx.test.runner.lifecycle.Stage
import io.github.danielhp95.caracole.core.catalogues.Catalogues
import io.github.danielhp95.caracole.core.catalogues.Names
import io.github.danielhp95.caracole.core.db.Database
import io.github.danielhp95.caracole.core.index.IndexTransfer
import io.github.danielhp95.caracole.core.index.ListedIndexes
import io.github.danielhp95.caracole.core.index.Stamps
import io.github.danielhp95.caracole.core.index.TabCounts
import io.github.danielhp95.caracole.core.testing.Corpus
import io.github.danielhp95.caracole.core.testing.Fixtures
import io.github.danielhp95.caracole.server.jobs.JobViews
import io.github.danielhp95.caracole.server.jobs.PhoneKinds
import io.github.danielhp95.caracole.server.lookups.CataloguesRunner
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.FixMethodOrder
import org.junit.Test
import org.junit.runner.RunWith
import org.junit.runners.MethodSorters
import java.io.ByteArrayOutputStream
import java.io.File
import java.net.InetAddress
import java.net.ServerSocket
import java.net.Socket
import java.net.URI
import java.security.MessageDigest
import java.util.concurrent.ConcurrentHashMap
import java.util.concurrent.CopyOnWriteArrayList
import java.util.zip.GZIPOutputStream
import kotlin.concurrent.thread
import kotlin.random.Random

/**
 * The site catalogues in the app, on the device:
 *
 *     android/scripts/device-test.sh io.github.danielhp95.caracole.CataloguesTest
 *
 * GitHub is this test's own server on the device's loopback ([GitHub]: its API's release by its tag and an asset's
 * bytes, as CatalogueSource.Api asks them), which [Caracole.cataloguesForTests] points the job at. On a first start
 * (the app's data cleared, as device-test.sh clears it before each class) the library opens, no Settings, its
 * Getting started card's first row "Download the site catalogues"; tapped, it imports them and its circle fills, and
 * Settings (the tab row's ⋮) says their date (the file's); a second Download is Up to date. On a metered network the
 * job stops before downloading and asks "… on a metered network?": Settings, asked again by the screen a rotation
 * makes, and the library under the card's row alike; Download there is the go-ahead, which imports. A job queued by
 * no screen of the app's (the Journal's Try again) that stops so is asked about too, once.
 */
@RunWith(AndroidJUnit4::class)
@FixMethodOrder(MethodSorters.NAME_ASCENDING)
class CataloguesTest {
    private val instrumentation = InstrumentationRegistry.getInstrumentation()
    private val context get() = instrumentation.targetContext
    private val github = GitHub()

    @Before fun pointAtTheTestsGitHub() {
        Corpus.open = { name -> runCatching { instrumentation.context.assets.open("conformance/$name") }.getOrNull() }
        Caracole.cataloguesForTests = github.base
        Caracole.meteredForTests = false
        // Download asks to show notifications (from Android 13): granted, so that no system dialog pauses Settings.
        if (Build.VERSION.SDK_INT >= 33) {
            instrumentation.uiAutomation.grantRuntimePermission(context.packageName, Manifest.permission.POST_NOTIFICATIONS)
        }
    }

    @After fun close() {
        Caracole.cataloguesForTests = null
        Caracole.meteredForTests = null
        github.close()
    }

    /** A file's day as the phone says it, in its own zone (its name's minute: 24 Nov 03:12 UTC is 23 Nov west of
     * UTC): core.catalogues' Names, SiteCatalogues.day. */
    private fun dayOf(name: String): String = SiteCatalogues.day(Names.read(name)!!.at)

    private fun kv(key: String): String? = Caracole.phone(context).parts.database.read { it.kvGet(key) }

    private val first = "indexes-s${Database.SCHEMA_VERSION}-20261124T0312Z.sqlite.gz"
    private val second = "indexes-s${Database.SCHEMA_VERSION}-20261201T0312Z.sqlite.gz"
    private val third = "indexes-s${Database.SCHEMA_VERSION}-20261208T0312Z.sqlite.gz"
    private val fourth = "indexes-s${Database.SCHEMA_VERSION}-20261215T0312Z.sqlite.gz"
    private val fifth = "indexes-s${Database.SCHEMA_VERSION}-20261218T0312Z.sqlite.gz"

    @Test fun a_theGettingStartedRowDownloadsThemAndSettingsSaysTheirDate() {
        github.publish(first)
        ActivityScenario.launch(MainActivity::class.java).use { scenario ->
            // A first start opens the library, its Getting started card first in the list, and no Settings.
            waitUntil("the card's catalogues row", 60_000) { row(scenario) }
            assertFalse("no Settings by itself", onMain { resumedScreens() }.any { it is SettingsActivity })
            assertEquals(listOf<String>(), github.asked)  // no request until the row is tapped
            Pages.tapElement(scenario, CATALOGUES_ROW)
            waitUntil("the catalogues imported", 60_000) { kv(Catalogues.IMPORTED) == first }
            assertTrue(Caracole.phone(context).parts.database.read { TabCounts.of(it) }.values.any { it > 0 })
            // The page's circle filled as the download ended (window.caracoleStart.done), its line said at the foot.
            waitUntil("the step done on the page") {
                Pages.evaluate(scenario, "document.querySelector('[data-step=catalogues]').dataset.done") == "true"
            }
            assertFalse("still no Settings", onMain { resumedScreens() }.any { it is SettingsActivity })

            Pages.tapElement(scenario, "#app-more")
            val settings = resumed<SettingsActivity>()
            // The file's own date (its name's minute), never the newest read the phone's indexes hold.
            waitUntil("their date in Settings") { text(settings, R.id.catalogues_date).startsWith("Of ${dayOf(first)} · ") }
            waitUntil("the job's line") { text(settings, R.id.catalogues_status) == "Catalogues of ${dayOf(first)}" }

            onMain { settings.findViewById<View>(R.id.catalogues_download).performClick() }
            waitUntil("a second tap: up to date") {
                text(settings, R.id.catalogues_status) == "Up to date: the catalogues of ${dayOf(first)}"
            }
            onMain { settings.finish() }
        }
        // No catalogue imported (the record gone, as on a phone whose indexes came from a .caracole file), yet tabs
        // there: the newest of the sitemap and listing records the indexes hold (ListedIndexes, held to Merge's keys
        // by core's ListedIndexesTest). This export holds gtptabs.com's and harptabs.com's indexes alone, whose newest
        // read IndexTransfer.newest takes from their sitemaps' records and harptabs.com's artists, none read later than
        // the sitemaps, so here the two agree; with UG's artist pages or harptabs.com's artists read later they
        // wouldn't.
        val database = Caracole.phone(context).parts.database
        val listed = database.read { ListedIndexes.newest(it) }!!.let { Stamps.instant(Stamps.parse(it)!!) }
        val sitemaps = database.read { IndexTransfer.newest(it) }.values.mapNotNull { Stamps.parse(it)?.let(Stamps::instant) }.max()
        assertEquals(sitemaps, listed)
        database.writeBlocking { it.kvDelete(Catalogues.IMPORTED) }
        ActivityScenario.launch(SettingsActivity::class.java).use { scenario ->
            waitUntil("the indexes' date") {
                text(find(scenario), R.id.catalogues_date).startsWith("Of ${SiteCatalogues.day(sitemaps)} · ")
            }
        }
        database.writeBlocking { it.kvSet(Catalogues.IMPORTED, first) }
        // The next start, still with no computer set, opens no Settings either.
        ActivityScenario.launch(MainActivity::class.java).use { scenario ->
            waitUntil("the library page") { LibraryAt.isLibrary(Pages.url(scenario), Pages.origin()) }
            Thread.sleep(2_000)  // Settings, were it opened, comes with the page
            assertFalse(onMain { resumedScreens() }.any { it is SettingsActivity })
        }
    }

    @Test fun b_onMobileDataSettingsAsksFirst() {
        github.publish(second)
        Caracole.meteredForTests = true
        ActivityScenario.launch(SettingsActivity::class.java).use { scenario ->
            val settings = find(scenario)
            onMain { settings.findViewById<View>(R.id.catalogues_download).performClick() }
            var asked: AlertDialog? = null
            waitUntil("the question", 60_000) { onMain { settings.asked }.also { asked = it } != null }
            assertFalse("waiting for the go-ahead, nothing imported", kv(Catalogues.IMPORTED) == second)
            // The kind's wait, in whatever words it has (PhoneKinds' otherwise, its size filled in).
            assertTrue(PhoneKinds.fits(text(settings, R.id.catalogues_status), PhoneKinds.CATALOGUES.otherwise!!))
            assertNotNull(kv(CataloguesRunner.ASKING))
            // A rotation: the question goes with its window, unanswered and leaking nothing, and the new screen asks it.
            scenario.recreate()
            val again = find(scenario)
            waitUntil("the question again, after a rotation") { onMain { again.asked }.also { asked = it } != null }
            onMain { asked!!.getButton(AlertDialog.BUTTON_POSITIVE).performClick() }
            waitUntil("the go-ahead imports", 60_000) { kv(Catalogues.IMPORTED) == second }
            waitUntil("its line") { text(again, R.id.catalogues_status) == "Catalogues of ${dayOf(second)}" }
        }
    }

    @Test fun c_onMobileDataTheCardAsksFirst() {
        github.publish(third)
        Caracole.meteredForTests = true
        // The card shows again (a step left), as it does while the page says "shown" or has no songs.
        ActivityScenario.launch(MainActivity::class.java).use { scenario ->
            waitUntil("the card's catalogues row", 60_000) { row(scenario) }
            Pages.tapElement(scenario, CATALOGUES_ROW)
            var asked: AlertDialog? = null
            waitUntil("the question over the library", 60_000) {
                onMain { find(scenario).cataloguesAsked }.also { asked = it } != null
            }
            val size = SiteCatalogues.size(SiteCatalogues.asking(kv(CataloguesRunner.ASKING))!!.bytes)
            assertEquals(context.getString(R.string.catalogues_asking_title, size),
                         onMain { titleOf(asked!!) })
            assertFalse("waiting for the go-ahead, nothing imported", kv(Catalogues.IMPORTED) == third)
            onMain { asked!!.getButton(AlertDialog.BUTTON_POSITIVE).performClick() }
            waitUntil("the go-ahead imports", 60_000) { kv(Catalogues.IMPORTED) == third }
        }
    }

    @Test fun d_aStopTheAppDidntQueueIsAskedAboutOnce() {
        github.publish(fourth)
        Caracole.meteredForTests = true
        // The Journal's Try again: the plain job queued again, by no screen of the app's.
        val phone = Caracole.phone(context)
        val tried = phone.queue.submit(phone.catalogues.spec(meteredOk = false)).first
        waitUntil("the job stopped for the go-ahead", 60_000) { phone.queue.job(tried.id)?.state == "done" }
        ActivityScenario.launch(SettingsActivity::class.java).use { scenario ->
            val settings = find(scenario)
            var asked: AlertDialog? = null
            waitUntil("the question") { onMain { settings.asked }.also { asked = it } != null }
            onMain { asked!!.getButton(AlertDialog.BUTTON_NEGATIVE).performClick() }
        }
        // Answered: the next screen says the job's line and asks nothing.
        ActivityScenario.launch(SettingsActivity::class.java).use { scenario ->
            val settings = find(scenario)
            waitUntil("its line") {
                PhoneKinds.fits(text(settings, R.id.catalogues_status), PhoneKinds.CATALOGUES.otherwise!!)
            }
            Thread.sleep(1_000)  // the question, were it asked, comes with the line
            assertEquals(null, onMain { settings.asked })
        }
    }

    @Test fun e_aDownloadThatEndedWhileSettingsWasAwayLeavesNoStop() {
        github.publish(fifth)
        ActivityScenario.launch(SettingsActivity::class.java).use { scenario ->
            val settings = find(scenario)
            // Its Stop up as a download went on, then Settings left for another screen (its scope ended).
            onMain { settings.findViewById<View>(R.id.catalogues_stop).visibility = View.VISIBLE }
            scenario.moveToState(Lifecycle.State.CREATED)
            val phone = Caracole.phone(context)
            val job = phone.queue.submit(phone.catalogues.spec(meteredOk = false)).first
            waitUntil("the download over", 60_000) { phone.queue.job(job.id)?.state == "done" }
            scenario.moveToState(Lifecycle.State.RESUMED)
            waitUntil("its line") { text(settings, R.id.catalogues_status) == "Catalogues of ${dayOf(fifth)}" }
            waitUntil("no Stop") { onMain { settings.findViewById<View>(R.id.catalogues_stop).visibility } == View.GONE }
        }
    }

    // --- the screens ------------------------------------------------------------------------------------------------

    /** Pages.waitUntil, its failure saying where the catalogues stand. */
    private fun waitUntil(what: String, timeoutMs: Long = 30_000, condition: () -> Boolean) = try {
        Pages.waitUntil(what, timeoutMs, condition)
    } catch (e: AssertionError) {
        throw AssertionError("${e.message}; ${standing()}", e)
    }

    /** The catalogues jobs, the kv records, the screens and what GitHub was asked. */
    private fun standing(): String = runCatching {
        val phone = Caracole.phone(context)
        val jobs = phone.queue.snapshot().joinToString(" | ") { job ->
            "${job.id} ${job.spec.kind} ${job.state} «${JobViews.line(job).text}» " +
                job.stages.joinToString(",") { "${it.name}:${it.state}:${it.detail}" } + " " + job.steps.joinToString { it.output.joinToString("/") }
        }
        val kv = phone.parts.database.read { db ->
            listOf(Catalogues.IMPORTED, CataloguesRunner.ASKING).associateWith { db.kvGet(it) } to
                TabCounts.of(db)
        }
        var screens = ""
        instrumentation.runOnMainSync {
            screens = ActivityLifecycleMonitorRegistry.getInstance().getActivitiesInStage(Stage.RESUMED)
                .joinToString { it.javaClass.simpleName }
        }
        "jobs: $jobs; kv: ${kv.first}; tabs: ${kv.second}; resumed: $screens; asked: ${github.asked}; " +
            "server: «${Settings(context).server}»"
    }.getOrElse { "(${it})" }

    /** The Getting started card's catalogues row, a link to the app's `/app/catalogues`. */
    private val CATALOGUES_ROW = "#start a[href=\"/app/catalogues\"]"

    /** Whether the library page shows the card's catalogues row. */
    private fun row(scenario: ActivityScenario<MainActivity>): Boolean =
        Pages.evaluate(scenario, "!!document.querySelector(${org.json.JSONObject.quote(CATALOGUES_ROW)})") == true

    private fun resumedScreens(): Collection<Activity> =
        ActivityLifecycleMonitorRegistry.getInstance().getActivitiesInStage(Stage.RESUMED)

    /** A dialog's title as its window shows it, where android.R.id.title isn't its view. */
    private fun titleOf(dialog: AlertDialog): String =
        dialog.window!!.decorView.findViewById<TextView>(
            dialog.context.resources.getIdentifier("alertTitle", "id", "android"))?.text?.toString().orEmpty()

    private fun <T> onMain(block: () -> T): T {
        var out: Result<T>? = null
        instrumentation.runOnMainSync { out = runCatching(block) }
        return out!!.getOrThrow()
    }

    private fun <A : Activity> find(scenario: ActivityScenario<A>): A {
        var found: A? = null
        scenario.onActivity { found = it }
        return found!!
    }

    private inline fun <reified A : Activity> resumed(): A {
        var shown: A? = null
        waitUntil("${A::class.java.simpleName} shown") {
            onMain {
                shown = ActivityLifecycleMonitorRegistry.getInstance().getActivitiesInStage(Stage.RESUMED)
                    .filterIsInstance<A>().firstOrNull()
            }
            shown != null
        }
        return shown!!
    }

    private fun text(activity: Activity, id: Int): String = onMain { activity.findViewById<TextView>(id).text.toString() }

    // --- GitHub -----------------------------------------------------------------------------------------------------

    /** An index export of gtptabs.com's and harptabs.com's indexes (the corpus's partial export), at this schema, with
     * bytes that don't compress (as CataloguesRunnerTest's), gzipped. */
    private fun export(): ByteArray {
        val file = File(context.cacheDir, "catalogue-export-${System.nanoTime()}.sqlite")
        try {
            Fixtures.loadRaw(file, "index/fixtures/partial-export.jsonl")
            val c = BundledSQLiteDriver().open(file.path)
            try {
                c.prepare("UPDATE caracole_export SET value = ? WHERE key = 'schema'").use {
                    it.bindText(1, "${Database.SCHEMA_VERSION}")
                    it.step()
                }
                // Bytes that don't compress, in a table no merge reads, as a real index's mostly don't.
                c.prepare("CREATE TABLE padding (bytes BLOB NOT NULL)").use { it.step() }
                c.prepare("INSERT INTO padding (bytes) VALUES (?)").use {
                    it.bindBlob(1, Random(17).nextBytes(40_000))
                    it.step()
                }
            } finally {
                c.close()
            }
            val out = ByteArrayOutputStream()
            GZIPOutputStream(out).use { it.write(file.readBytes()) }
            return out.toByteArray()
        } finally {
            file.delete()
            File(file.path + "-journal").delete()
        }
    }

    /**
     * GitHub's API on the device's loopback, as CatalogueSource.Api asks it: `/repos/{REPO}/releases/tags/{TAG}`, the
     * release whose assets [publish] lists, and each asset's bytes at its API address. Plain HTTP/1.1, one request a
     * connection; [asked] each request's path.
     */
    private inner class GitHub : AutoCloseable {
        private val socket = ServerSocket(0, 16, InetAddress.getByName("127.0.0.1"))
        val base: URI = URI("http://127.0.0.1:${socket.localPort}")
        val asked = CopyOnWriteArrayList<String>()
        private val routes = ConcurrentHashMap<String, ByteArray>()
        private val assets = mutableListOf<String>()

        init {
            thread(isDaemon = true, name = "test-github") {
                while (!socket.isClosed) {
                    val client = try {
                        socket.accept()
                    } catch (e: java.io.IOException) {
                        break
                    }
                    thread(isDaemon = true) { answer(client) }
                }
            }
        }

        /** The release lists [name] among the files published so far, with its bytes. */
        fun publish(name: String) {
            val gz = export()
            assets += name
            val path = "/repos/${Catalogues.REPO}/releases/assets/${assets.size}"
            routes[path] = gz
            val listed = assets.mapIndexed { i, each ->
                val bytes = routes.getValue("/repos/${Catalogues.REPO}/releases/assets/${i + 1}")
                """{"name": "$each", "url": "$base/repos/${Catalogues.REPO}/releases/assets/${i + 1}", """ +
                    """"size": ${bytes.size}, "digest": "sha256:${sha256(bytes)}", "state": "uploaded"}"""
            }
            routes["/repos/${Catalogues.REPO}/releases/tags/${Catalogues.TAG}"] =
                """{"tag_name": "${Catalogues.TAG}", "assets": [${listed.joinToString(", ")}]}""".toByteArray()
        }

        private fun answer(client: Socket) = client.use {
            val input = client.getInputStream()
            val head = StringBuilder()
            while (!head.endsWith("\r\n\r\n")) {
                val b = input.read()
                if (b < 0) return
                head.append(b.toChar())
            }
            val path = head.lineSequence().first().split(" ").getOrElse(1) { "" }.substringBefore('?')
            asked += path
            val body = routes[path]
            val status = if (body == null) "404 Not Found" else "200 OK"
            val bytes = body ?: """{"message": "Not Found"}""".toByteArray()
            val out = client.getOutputStream()
            out.write(("HTTP/1.1 $status\r\nContent-Length: ${bytes.size}\r\nContent-Type: application/octet-stream\r\n" +
                "Connection: close\r\n\r\n").toByteArray(Charsets.ISO_8859_1))
            out.write(bytes)
            out.flush()
        }

        override fun close() = socket.close()
    }

    private fun sha256(bytes: ByteArray): String =
        MessageDigest.getInstance("SHA-256").digest(bytes).joinToString("") { "%02x".format(it) }
}
