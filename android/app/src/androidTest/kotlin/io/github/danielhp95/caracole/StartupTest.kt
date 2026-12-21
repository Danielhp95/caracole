package io.github.danielhp95.caracole

import android.view.View
import androidx.test.core.app.ActivityScenario
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import androidx.work.WorkInfo
import androidx.work.WorkManager
import io.github.danielhp95.caracole.Pages.evaluate
import io.github.danielhp95.caracole.Pages.waitUntil
import io.github.danielhp95.caracole.viewer.render.PagesDesign
import org.junit.Assert.assertEquals
import org.junit.Assume.assumeTrue
import org.junit.Test
import org.junit.runner.RunWith

/**
 * The library screen's start in a process of its own (EarlyStart, Caracole.phone's `later`): the screen begins the
 * phone's caracole, the first page is drawn, and what the start left for after it is done all the same
 * (Caracole.afterStart: Phone.start's design noted, YouTube's daily work scheduled on a phone with no computer), the
 * page loaded once (its check, `server.check`, finds it current: no reload).
 *
 *     android/scripts/device-test.sh StartupTest
 */
@RunWith(AndroidJUnit4::class)
class StartupTest {
    private val context get() = InstrumentationRegistry.getInstrumentation().targetContext

    @Test
    fun whatTheStartLeftForAfterTheFirstPageIsDoneOnceItIsDrawn() {
        assumeTrue("a process whose phone hasn't started (device-test.sh: a class a process)", Caracole.started() == null)
        ActivityScenario.launch(MainActivity::class.java).use { main ->
            waitUntil("the library page drawn", 120_000) {
                Caracole.started() != null && evaluate(main, DRAWN) == true
            }
            waitUntil("the opening screen gone", 30_000) {
                var gone = false
                main.onActivity { gone = it.findViewById<View>(R.id.loading).visibility == View.GONE }
                gone
            }
            val phone = Caracole.started()!!
            val work = WorkManager.getInstance(context)
            waitUntil("the start's work done after the page", 30_000) {
                val noted = phone.parts.database.read { db -> db.kvGet(PagesDesign.DESIGN_KEY) } != null
                val daily = phone.youtube == null || work.getWorkInfosForUniqueWork(YouTubeWorker.DAILY).get()
                    .any { it.state == WorkInfo.State.ENQUEUED || it.state == WorkInfo.State.RUNNING }
                noted && daily
            }
            // The page's check has had its answer by now; the page wasn't loaded again.
            Thread.sleep(3_000)
            assertEquals("navigate", evaluate(main, NAVIGATION))
            WorkManager.getInstance(context).cancelUniqueWork(YouTubeWorker.DAILY).result.get()
        }
    }

    private companion object {
        const val DRAWN = "location.protocol === 'http:' && document.readyState === 'complete' && !!document.body && " +
            "!document.body.classList.contains('drawing')"
        const val NAVIGATION = "String(performance.getEntriesByType('navigation')[0].type)"
    }
}
