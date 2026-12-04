package io.github.danielhp95.caracole

import android.content.Intent
import android.graphics.Rect
import android.view.View
import android.view.ViewGroup
import android.widget.TextView
import androidx.test.core.app.ActivityScenario
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import io.github.danielhp95.caracole.Pages.waitUntil
import io.github.danielhp95.caracole.core.sync.KnownComputer
import io.github.danielhp95.caracole.server.lookups.CataloguesCheck
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith

/**
 * Settings in four cards under the pages' head (the clean design's 5.2), on the device:
 *
 *     android/scripts/device-test.sh SettingsCardsTest
 *
 * The cards in their order, each holding its rows; `CARD = "computer"` opens at the computer's card with its address
 * focused; the head's arrow goes back to the library; a blank address is said without naming Settings; the app's version
 * at the screen's foot, and the computer's under its address once a sync learned it.
 */
@RunWith(AndroidJUnit4::class)
class SettingsCardsTest {
    private val instrumentation = InstrumentationRegistry.getInstrumentation()
    private val context get() = instrumentation.targetContext

    private fun <T> on(scenario: ActivityScenario<SettingsActivity>, block: (SettingsActivity) -> T): T {
        var out: T? = null
        scenario.onActivity { out = block(it) }
        @Suppress("UNCHECKED_CAST")
        return out as T
    }

    /** Whether [child] is [parent] or lies inside it. */
    private fun inside(child: View, parent: View): Boolean {
        var at: View? = child
        while (at != null) {
            if (at === parent) return true
            at = at.parent as? View
        }
        return false
    }

    /** Every TextView's text under [view]. */
    private fun texts(view: View): List<String> = when (view) {
        is TextView -> listOf(view.text.toString())
        is ViewGroup -> (0 until view.childCount).flatMap { texts(view.getChildAt(it)) }
        else -> emptyList()
    }

    @Test fun theFourCardsHoldTheirRowsInOrder() {
        ActivityScenario.launch(SettingsActivity::class.java).use { scenario ->
            on(scenario) { activity ->
                val cards = listOf(R.id.card_computer, R.id.card_offline, R.id.card_text_size, R.id.card_library)
                    .map { activity.findViewById<View>(it) }
                cards.forEach { assertEquals(View.VISIBLE, it.visibility) }
                val tops = cards.map { IntArray(2).also(it::getLocationInWindow)[1] }
                assertEquals("the cards top to bottom", tops.sorted(), tops)
                assertTrue(tops.zipWithNext().all { (a, b) -> a < b })
                val (computer, offline, _, library) = cards
                assertTrue(inside(activity.findViewById(R.id.open_sync), computer))
                assertTrue(inside(activity.findViewById(R.id.backups), library))
                assertTrue(inside(activity.findViewById(R.id.storage), offline))
                val words = texts(activity.window.decorView)
                assertTrue(words.toString(), words.none { it.startsWith("Offline, the phone shows") })
            }
        }
    }

    /** Your library holds Redraw sheets beside Backups, the sheets' design said under it (PagesDesign). */
    @Test fun yourLibraryHoldsRedrawSheetsAndSaysTheSheetsDesign() {
        ActivityScenario.launch(SettingsActivity::class.java).use { scenario ->
            val library = on(scenario) { it.findViewById<View>(R.id.card_library) }
            val redraw = on(scenario) { it.findViewById<TextView>(R.id.pages_redraw) }
            on(scenario) {
                assertTrue(inside(redraw, library))
                assertEquals("Redraw sheets", redraw.text.toString())
            }
            val states = setOf("Sheets in this version's design", "Sheets in an older design")
            waitUntil("the sheets' design said") {
                on(scenario) { it.findViewById<TextView>(R.id.pages_state).text.toString() } in states
            }
        }
    }

    /**
     * The site catalogues' row says a newer file the weekly look noted, "Newer ones are out (1 Dec · 52 MB)", under its
     * date; its switch, "Look for newer ones weekly", is on by default, inside the offline card, a 44 px target at
     * least; off forgets the note and cancels the work (CataloguesWorker), on schedules it again.
     */
    @Test fun theCataloguesRowSaysANewerFileAndItsSwitchTurnsTheWeeklyLookOff() {
        val phone = Caracole.phone(context)
        val at = java.time.Instant.now().minus(java.time.Duration.ofDays(3)).truncatedTo(java.time.temporal.ChronoUnit.MINUTES)
        val stamp = java.time.format.DateTimeFormatter.ofPattern("yyyyMMdd'T'HHmm'Z'").withZone(java.time.ZoneOffset.UTC).format(at)
        val name = "indexes-s${io.github.danielhp95.caracole.core.db.Database.SCHEMA_VERSION}-$stamp.sqlite.gz"
        val newer = CataloguesCheck.Newer(name, 52_000_000L, at)
        phone.parts.database.writeBlocking { db ->
            db.kvDelete(CataloguesCheck.SWITCH)
            db.kvSet(CataloguesCheck.NEWER, """{"bytes": 52000000, "name": "$name"}""")
        }
        val work = androidx.work.WorkManager.getInstance(context)
        fun scheduled() = work.getWorkInfosForUniqueWork(CataloguesWorker.WORK).get()
            .any { it.state == androidx.work.WorkInfo.State.ENQUEUED || it.state == androidx.work.WorkInfo.State.RUNNING }
        try {
            ActivityScenario.launch(SettingsActivity::class.java).use { scenario ->
                val line = "Newer ones are out (${SiteCatalogues.newerWords(newer)})"
                waitUntil("the newer file said", 10_000) {
                    on(scenario) { it.findViewById<TextView>(R.id.catalogues_newer).let { v -> v.isShown && v.text.toString() == line } }
                }
                assertTrue("as \"1 Dec · 52 MB\"", line.endsWith(" · 52 MB)"))
                val check = on(scenario) { it.findViewById<android.widget.Switch>(R.id.catalogues_check) }
                waitUntil("the switch read", 10_000) { on(scenario) { check.isEnabled } }
                on(scenario) { activity ->
                    assertEquals("Look for newer ones weekly", check.text.toString())
                    assertTrue("on by default", check.isChecked)
                    assertTrue(inside(check, activity.findViewById(R.id.card_offline)))
                    assertTrue("a 44 px target", check.height >= 44 * activity.resources.displayMetrics.density)
                }
                waitUntil("the work scheduled", 10_000) { scheduled() }
                on(scenario) { check.performClick() }
                waitUntil("off kept", 10_000) { phone.parts.database.read { it.kvGet(CataloguesCheck.SWITCH) } == "false" }
                assertEquals(null, phone.parts.database.read { it.kvGet(CataloguesCheck.NEWER) })
                waitUntil("the line gone", 10_000) { on(scenario) { !it.findViewById<View>(R.id.catalogues_newer).isShown } }
                waitUntil("the work cancelled", 10_000) { !scheduled() }
                on(scenario) { check.performClick() }
                waitUntil("on kept", 10_000) { phone.parts.database.read { it.kvGet(CataloguesCheck.SWITCH) } == "true" }
                waitUntil("the work scheduled again", 10_000) { scheduled() }
            }
        } finally {
            phone.parts.database.writeBlocking { db ->
                db.kvDelete(CataloguesCheck.SWITCH)
                db.kvDelete(CataloguesCheck.NEWER)
            }
        }
    }

    @Test fun theComputerCardOpensWithTheAddressFocused() {
        val intent = Intent(context, SettingsActivity::class.java).putExtra(SettingsActivity.CARD, "computer")
        ActivityScenario.launch<SettingsActivity>(intent).use { scenario ->
            waitUntil("the address focused", 10_000) { on(scenario) { it.findViewById<View>(R.id.address).isFocused } }
            waitUntil("the computer's card on screen", 10_000) {
                on(scenario) { it.findViewById<View>(R.id.card_computer).getGlobalVisibleRect(Rect()) }
            }
        }
    }

    @Test fun theHeadsArrowGoesBackToTheLibrary() {
        ActivityScenario.launch(SettingsActivity::class.java).use { scenario ->
            on(scenario) { assertEquals(context.getString(R.string.settings), it.findViewById<TextView>(R.id.head_title).text) }
            val finishing = on(scenario) {
                it.findViewById<View>(R.id.back).performClick()
                it.isFinishing
            }
            assertTrue("the arrow finishes Settings", finishing)
        }
    }

    /** The screen's foot says this app's version, selectable, below the last card. */
    @Test fun theFootSaysTheAppsVersionSelectable() {
        ActivityScenario.launch(SettingsActivity::class.java).use { scenario ->
            on(scenario) { activity ->
                val version = activity.findViewById<TextView>(R.id.app_version)
                assertEquals("caracole ${BuildConfig.VERSION_NAME}", version.text.toString())
                assertTrue("selectable", version.isTextSelectable)
                val library = activity.findViewById<View>(R.id.card_library)
                val top = { v: View -> IntArray(2).also(v::getLocationInWindow)[1] }
                assertTrue("below the last card", top(version) >= top(library) + library.height)
            }
        }
    }

    /** The computer's card says what the last sync learned of the computer at the address typed, and nothing for
     * another address. */
    @Test fun theComputersCardSaysItsVersionForTheAddressASyncLearnedItAt() {
        val phone = Caracole.phone(context)
        val mine = BuildConfig.VERSION_NAME.substringBefore("-")  // the app's own: the same version, no dot
        phone.parts.database.writeBlocking { db ->
            db.kvSetJson(KnownComputer.KV, JsonObject(linkedMapOf("address" to JsonPrimitive("http://192.0.2.20:8737"),
                                                                  "name" to JsonPrimitive("Desk"),
                                                                  "caracole" to JsonPrimitive(mine))))
        }
        try {
            Settings(context).server = "192.0.2.20:8737"
            ActivityScenario.launch(SettingsActivity::class.java).use { scenario ->
                val known = on(scenario) { it.findViewById<TextView>(R.id.computer_known) }
                val row = on(scenario) { it.findViewById<View>(R.id.computer_row) }  // the name and version, its dot
                waitUntil("the computer's version said") {
                    on(scenario) { row.visibility == View.VISIBLE && known.text.toString() == "Desk · caracole $mine" }
                }
                on(scenario) { assertTrue(inside(known, it.findViewById(R.id.card_computer))) }
                on(scenario) {  // the same version: no dot, no line
                    assertEquals(View.GONE, it.findViewById<View>(R.id.computer_dot).visibility)
                    assertEquals(View.GONE, it.findViewById<View>(R.id.computer_behind).visibility)
                }
                on(scenario) { it.findViewById<TextView>(R.id.address).setText("192.0.2.21:8737") }
                waitUntil("another address knows none") { on(scenario) { row.visibility == View.GONE } }
            }
        } finally {
            phone.parts.database.writeBlocking { db -> db.kvDelete(KnownComputer.KV) }
            Settings(context).server = ""
        }
    }

    /** While the computer's caracole is older than the app, its card puts an accent dot before its name and version
     * and says so in one short line under them (the behind spec's C). */
    @Test fun theComputersCardSaysWhenItsCaracoleIsOlder() {
        val phone = Caracole.phone(context)
        phone.parts.database.writeBlocking { db ->
            db.kvSetJson(KnownComputer.KV, JsonObject(linkedMapOf("address" to JsonPrimitive("http://192.0.2.20:8737"),
                                                                  "name" to JsonPrimitive("Desk"),
                                                                  "caracole" to JsonPrimitive("0.0.1"))))
        }
        try {
            Settings(context).server = "192.0.2.20:8737"
            ActivityScenario.launch(SettingsActivity::class.java).use { scenario ->
                val line = on(scenario) { it.findViewById<TextView>(R.id.computer_behind) }
                val mine = BuildConfig.VERSION_NAME.substringBefore("-")
                waitUntil("the computer said older") {
                    on(scenario) { line.visibility == View.VISIBLE && line.text.toString() == "Older than this phone's ($mine). Update it." }
                }
                on(scenario) {
                    assertEquals("Desk · caracole 0.0.1", it.findViewById<TextView>(R.id.computer_known).text.toString())
                    assertEquals(View.VISIBLE, it.findViewById<View>(R.id.computer_dot).visibility)
                    assertTrue(inside(line, it.findViewById(R.id.card_computer)))
                }
            }
        } finally {
            phone.parts.database.writeBlocking { db -> db.kvDelete(KnownComputer.KV) }
            Settings(context).server = ""
        }
    }

    @Test fun aBlankAddressSaysSoWithoutNamingSettings() {
        Settings(context).server = ""
        ActivityScenario.launch(SettingsActivity::class.java).use { scenario ->
            on(scenario) { it.findViewById<View>(R.id.open_sync).performClick() }
            val said = on(scenario) { it.findViewById<TextView>(R.id.sync_said).text.toString() }
            assertEquals("Type the computer's address first.", said)
        }
    }
}
