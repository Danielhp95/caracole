package io.github.danielhp95.caracole

import android.view.View
import android.widget.TextView
import androidx.test.core.app.ActivityScenario
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import io.github.danielhp95.caracole.Pages.waitUntil
import io.github.danielhp95.caracole.server.lookups.CataloguesCheck
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith

/**
 * Settings' boxes of rows under the pages' head, on the device:
 *
 *     android/scripts/device-test.sh SettingsCardsTest
 *
 * Your library's Redraw sheets row, the sheets' design said under it; Offline's site catalogues row, a newer file said
 * and the next row's switch turning the weekly look off and on again; Reading's text size, the one a pinch sets.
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

    /** Your library holds Redraw sheets beside Backups, the sheets' design said under it (PagesDesign). */
    @Test fun yourLibraryHoldsRedrawSheetsAndSaysTheSheetsDesign() {
        ActivityScenario.launch(SettingsActivity::class.java).use { scenario ->
            val library = on(scenario) { it.findViewById<View>(R.id.card_library) }
            val redraw = on(scenario) { it.findViewById<BoxRow>(R.id.pages_redraw) }
            on(scenario) {
                assertTrue(inside(redraw, library))
                assertEquals("Redraw sheets", redraw.name.toString())
            }
            val states = setOf("Sheets in this version's design", "Sheets in an older design")
            waitUntil("the sheets' design said") {
                on(scenario) { it.findViewById<TextView>(R.id.pages_state).text.toString() } in states
            }
        }
    }

    /** Reading's − and + set the size a pinch does (Settings.textZoom), and Reset, there once it isn't the pages' own,
     * puts it back. */
    @Test fun theTextSizesButtonsSetTheSizeAPinchDoesAndResetPutsItBack() {
        val settings = Settings(context)
        val before = settings.textZoom
        settings.textZoom = TextZoom.DEFAULT
        try {
            ActivityScenario.launch(SettingsActivity::class.java).use { scenario ->
                fun press(id: Int) = on(scenario) { it.findViewById<View>(id).performClick() }
                assertTrue("no Reset at 100%", !on(scenario) { it.findViewById<View>(R.id.reset_text_size).isShown })
                press(R.id.text_larger)
                assertEquals(110, settings.textZoom)
                assertEquals("110%", on(scenario) { it.findViewById<TextView>(R.id.text_size).text.toString() })
                assertTrue("Reset", on(scenario) { it.findViewById<View>(R.id.reset_text_size).isShown })
                press(R.id.reset_text_size)
                assertEquals(TextZoom.DEFAULT, settings.textZoom)
                press(R.id.text_smaller)
                assertEquals(90, settings.textZoom)
            }
        } finally {
            settings.textZoom = before
        }
    }

    /**
     * The site catalogues' row says a newer file the weekly look noted, "Newer ones are out (1 Dec · 52 MB)", under its
     * date; its switch, "Look for newer ones weekly", is on by default, inside Offline's box, its row a 44 px target at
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
                    val row = check.parent as BoxRow  // pressed whole, the switch with it
                    assertEquals("Look for newer ones weekly", row.name.toString())
                    assertTrue("on by default", check.isChecked)
                    assertTrue(inside(check, activity.findViewById(R.id.card_offline)))
                    assertTrue("a 44 px target", row.height >= 44 * activity.resources.displayMetrics.density)
                }
                waitUntil("the work scheduled", 10_000) { scheduled() }
                on(scenario) { (check.parent as BoxRow).performClick() }
                waitUntil("off kept", 10_000) { phone.parts.database.read { it.kvGet(CataloguesCheck.SWITCH) } == "false" }
                assertEquals(null, phone.parts.database.read { it.kvGet(CataloguesCheck.NEWER) })
                waitUntil("the line gone", 10_000) { on(scenario) { !it.findViewById<View>(R.id.catalogues_newer).isShown } }
                waitUntil("the work cancelled", 10_000) { !scheduled() }
                on(scenario) { (check.parent as BoxRow).performClick() }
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
}
