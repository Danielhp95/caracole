package io.github.danielhp95.caracole

import android.app.Activity
import android.app.AlertDialog
import android.app.Instrumentation
import android.content.Intent
import android.net.Uri
import android.view.View
import android.view.ViewGroup
import android.widget.Button
import android.widget.ImageButton
import android.widget.TextView
import androidx.core.view.children
import androidx.test.core.app.ActivityScenario
import androidx.test.espresso.Espresso.onView
import androidx.test.espresso.action.ViewActions.click
import androidx.test.espresso.assertion.ViewAssertions.matches
import androidx.test.espresso.intent.Intents
import androidx.test.espresso.intent.Intents.intended
import androidx.test.espresso.intent.Intents.intending
import androidx.test.espresso.intent.matcher.IntentMatchers.hasAction
import androidx.test.espresso.intent.matcher.IntentMatchers.hasExtra
import androidx.test.espresso.intent.matcher.IntentMatchers.hasType
import androidx.test.espresso.matcher.RootMatchers.isDialog
import androidx.test.espresso.matcher.RootMatchers.isPlatformPopup
import androidx.test.espresso.matcher.ViewMatchers.withText
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import androidx.work.ListenableWorker
import androidx.work.WorkInfo
import androidx.work.WorkManager
import io.github.danielhp95.caracole.Pages.waitUntil
import io.github.danielhp95.caracole.core.backup.Backups
import io.github.danielhp95.caracole.core.health.Health
import io.github.danielhp95.caracole.core.json.Canonical
import io.github.danielhp95.caracole.core.keys.Normalize
import io.github.danielhp95.caracole.core.library.Kept
import io.github.danielhp95.caracole.core.library.Songs
import io.github.danielhp95.caracole.core.library.Versions
import io.github.danielhp95.caracole.server.Phone
import io.github.danielhp95.caracole.server.jobs.Job
import io.github.danielhp95.caracole.server.jobs.JobSpec
import io.github.danielhp95.caracole.server.lookups.BackupRunner
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import kotlinx.serialization.json.JsonObject
import org.hamcrest.Matchers.allOf
import org.hamcrest.Matchers.containsString
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import java.io.File
import java.time.Instant
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit
import java.util.zip.ZipInputStream

/**
 * The phone's backups in the app (Settings' Backups row, BackupsActivity), on the device:
 *
 *     android/scripts/device-test.sh io.github.danielhp95.caracole.BackupsTest
 *
 * Back up now makes a backup by hand, a queued job, listed once it is over; its ⋯'s Save a
 * copy asks the document picker (ACTION_CREATE_DOCUMENT, answered here as the picker would) and writes one zip of the
 * copy and the kept files there; its Restore, asked first, puts the library back, keeps the cooldown the phone met since and has the render job make
 * the phone's pages again; a saved copy, picked with ACTION_OPEN_DOCUMENT, is taken in, listed and its Restore asked at
 * once; the daily backup is scheduled (WorkManager's unique periodic work, while the phone is idle)
 * and, run, queues a backup labelled daily and waits for it.
 */
@RunWith(AndroidJUnit4::class)
class BackupsTest {
    private val instrumentation = InstrumentationRegistry.getInstrumentation()
    private val context get() = instrumentation.targetContext

    /** A song of the phone's with a kept file, its bytes. */
    private fun seed(title: String, bytes: ByteArray) {
        val phone = Caracole.phone(context)
        phone.parts.database.writeBlocking { db ->
            val now = "2026-11-10T08:00:00Z"
            val song = phone.parts.store.add(db, "Los Fabulosos Cadillacs", title, now = now)
            val version = Versions.upsert(db, "inbox", title, song.id, "sheet", "tabs", 0.0, 0, 1, null, "",
                                          JsonObject(emptyMap()), now)
            Kept.keepFile(db, phone.parts.store, song, version, "tab.txt", bytes, 0, now)
        }
    }

    private fun <T> onActivity(scenario: ActivityScenario<BackupsActivity>, block: (BackupsActivity) -> T): T {
        var out: T? = null
        scenario.onActivity { out = block(it) }
        @Suppress("UNCHECKED_CAST")
        return out as T
    }

    private fun status(scenario: ActivityScenario<BackupsActivity>): String =
        onActivity(scenario) { it.findViewById<TextView>(R.id.backups_status).text.toString() }

    /** Each backup's row in the one list: its file's name. */
    private fun listed(scenario: ActivityScenario<BackupsActivity>): List<String> = onActivity(scenario) { activity ->
        activity.findViewById<ViewGroup>(R.id.backups_list).children.mapNotNull { it.tag as? String }.toList()
    }

    private fun made(phone: Phone, label: String) {
        val made = runBlocking {
            withTimeout(60_000) { phone.queue.await(phone.queue.submit(BackupRunner(phone.parts).backup(label)).first.id) }
        }
        assertEquals(made.asJson().toString(), Job.DONE, made.state)
    }

    /** The screen as it is drawn (the owner's "All" of 2026-12-28): what can be done in one box, a row each, then every
     * backup in one list, newest first whatever its kind, which its line says before its size, with how many there are
     * and what they take beside the list's head; Delete all backups, in red, in a box of its own. */
    @Test fun theBackupsAreOneListUnderWhatCanBeDone() {
        seed("Matador", "e|-1-2-3-|".toByteArray())
        val phone = Caracole.phone(context)
        for (label in listOf(Backups.BY_HAND, Backups.DAILY, Backups.BEFORE_SYNC)) {
            made(phone, label)
            Thread.sleep(1_100)  // a backup is named by its second
        }
        val backups = Backups.list(phone.parts.stateDir)
        val names = mapOf(Backups.BY_HAND to "By hand", Backups.DAILY to "Daily", Backups.BEFORE_SYNC to "Before a sync",
                          Backups.FROM_FILE to "From a file", Backups.BEFORE_RESTORE to "Before a restore")
        ActivityScenario.launch(BackupsActivity::class.java).use { scenario ->
            waitUntil("the backups listed", 30_000) { listed(scenario) == backups.map { it.file.name } }
            onActivity(scenario) { screen ->
                fun row(id: Int) = screen.findViewById<BoxRow>(id)
                fun size(bytes: Long) = Syncs.size(screen, bytes)
                val rows = screen.findViewById<ViewGroup>(R.id.backups_list).children.map { it as BoxRow }.toList()
                assertEquals(backups.map { "${names.getValue(it.label!!)} · ${size(it.size)}" }, rows.map { "${it.line}" })
                assertTrue("${rows.first().name}", Regex("Today, \\d\\d:\\d\\d").matches("${rows.first().name}"))
                assertEquals("${backups.size} · ${size(Backups.takes(backups))}",
                             "${screen.findViewById<TextView>(R.id.backups_count).text}")
                assertEquals("Back up now", "${row(R.id.backup_now_row).name}")
                assertEquals("Last one t" + "${rows.first().name}".drop(1), "${row(R.id.backup_now_row).line}")
                assertEquals("From another phone, or a copy you saved", "${row(R.id.restore_file).line}")
                assertEquals("Three of each kind are kept", "${row(R.id.backups_how).line}")
                assertEquals("Your songs stay", "${row(R.id.backups_delete_all).line}")
                assertTrue(row(R.id.backups_delete_all).isShown)
                assertFalse("nothing said yet", screen.findViewById<View>(R.id.backups_status).isShown)
            }
            // How backups work: the kinds, and the two ways to a new phone. The dialog is up a moment after the press.
            onActivity(scenario) { it.findViewById<View>(R.id.backups_how).performClick() }
            waitUntil("how backups work said", 10_000) {
                onView(withText(containsString("To move to a new phone"))).inRoot(isDialog())
                    .check(matches(withText(containsString("while the phone is idle"))))
                true
            }
            onView(withText(R.string.backups_about_done)).inRoot(isDialog()).perform(click())
        }
    }

    /** A row's ⋯ pressed, then its Save a copy. */
    private fun saveACopy(scenario: ActivityScenario<BackupsActivity>, name: String) {
        onActivity(scenario) { it.window.decorView.findViewWithTag<ImageButton>(BackupsActivity.MENU_TAG + name).performClick() }
        // The menu grows in with the device's animations on: pressed once it is shown whole (a press refused until then
        // presses nothing).
        waitUntil("the backup's menu shown", 10_000) {
            onView(withText(R.string.backup_save_copy)).inRoot(isPlatformPopup()).perform(click())
            true
        }
    }

    @Test fun aBackupByHandIsListedAndExportedThroughTheDocumentPicker() {
        val bytes = "e|-0-3-5-|".toByteArray()
        seed("Matador", bytes)
        val out = File(context.cacheDir, "exported.zip").apply { delete() }
        Intents.init()
        try {
            intending(hasAction(Intent.ACTION_CREATE_DOCUMENT))
                .respondWith(Instrumentation.ActivityResult(Activity.RESULT_OK, Intent().setData(Uri.fromFile(out))))
            val before = Backups.list(Caracole.phone(context).parts.stateDir).map { it.file.name }
            ActivityScenario.launch(BackupsActivity::class.java).use { scenario ->
                waitUntil("the backups listed", 30_000) { listed(scenario).toSet() == before.toSet() }
                onActivity(scenario) { it.findViewById<Button>(R.id.backup_now).performClick() }
                waitUntil("the backup made and listed", 60_000) { listed(scenario).size == before.size + 1 }
                waitUntil("the backup said", 10_000) { status(scenario) == "Backed up" }
                val name = listed(scenario).first()
                assertTrue(name, name.startsWith("by-hand-") && name.endsWith(".sqlite") && name !in before)
                val backup = Backups.list(Caracole.phone(context).parts.stateDir).first()
                assertEquals(name, backup.file.name)

                saveACopy(scenario, name)
                intended(allOf(hasAction(Intent.ACTION_CREATE_DOCUMENT), hasType(BackupsActivity.ZIP),
                               hasExtra(Intent.EXTRA_TITLE, Backups.exportName(backup))))
                waitUntil("the export written", 60_000) { status(scenario) == context.getString(R.string.backup_exported) }
                val entries = LinkedHashMap<String, ByteArray>()
                ZipInputStream(out.inputStream()).use { zip ->
                    while (true) {
                        val entry = zip.nextEntry ?: break
                        entries[entry.name] = zip.readBytes()
                    }
                }
                assertEquals(listOf(name, "blobs/${Canonical.sha256Hex(bytes)}"), entries.keys.toList())
                assertTrue(entries.getValue(name).contentEquals(backup.file.readBytes()))
                assertTrue(entries.getValue("blobs/${Canonical.sha256Hex(bytes)}").contentEquals(bytes))
            }
        } finally {
            Intents.release()
            out.delete()
        }
    }

    @Test fun aRestoreFromTheListPutsTheLibraryBackAndKeepsTheCooldownMetSince() {
        val bytes = "e|-7-5-3-|".toByteArray()
        seed("Matador", bytes)
        val phone = Caracole.phone(context)
        made(phone, Backups.BY_HAND)
        val backup = Backups.list(phone.parts.stateDir).first()
        // Since: a song added, its file kept, the tab's bytes kept again otherwise, and a site that blocked a lookup.
        seed("Vasos vacíos", "e|-0-|".toByteArray())
        val matador = phone.parts.database.read { db ->
            Songs.byKey(db, Normalize.identityKey("Los Fabulosos Cadillacs", "Matador"))!!
        }
        val tab = phone.parts.database.read { db -> Kept.keptFiles(db, matador.id).single() }
        val now = Instant.now()
        phone.parts.database.writeBlocking { db ->
            Kept.keepFile(db, phone.parts.store, matador, tab.versionId, "tab.txt", "e|-changed-|".toByteArray(), 0,
                          "2026-11-10T09:00:00Z")
            Health.recordBlock(db, "ug", now, "403")
        }

        ActivityScenario.launch(BackupsActivity::class.java).use { scenario ->
            waitUntil("the backup listed", 30_000) { backup.file.name in listed(scenario) }
            onActivity(scenario) {
                it.window.decorView.findViewWithTag<Button>(BackupsActivity.RESTORE_TAG + backup.file.name).performClick()
            }
            waitUntil("the restore asked first", 10_000) { onActivity(scenario) { it.asked?.isShowing == true } }
            onActivity(scenario) { it.asked!!.getButton(AlertDialog.BUTTON_POSITIVE).performClick() }
            val restored = "Restored the library of ${BackupRunner.date(backup.at)}"
            waitUntil("the library restored", 60_000) { status(scenario) == restored }
        }
        phone.parts.database.read { db ->
            assertNull("the song added since is gone", Songs.list(db).firstOrNull { it.title == "Vasos vacíos" })
            assertNotNull(Songs.byId(db, matador.id))
            assertTrue("the cooldown met since is kept", Health.isCooling(db, "ug", now))
        }
        assertTrue("the tab as backed up", Kept.holds(File(phone.parts.store.libraryDir, tab.path).toPath(), tab.sha256))
        assertEquals(Canonical.sha256Hex(bytes), tab.sha256)
        // The restore owed every page (none is the phone's until made again): the render job, queued after it,
        // makes them, and nothing else would.
        waitUntil("the pages made again by the render job", 120_000) { !phone.render.stale() }
    }

    /** A row's ⋯'s Delete, then Delete all, each asked first: Delete all keeps the backups made before a restore,
     * which a row's own Delete deletes; the library stays. */
    @Test fun aBackupDeletedFromItsMenuAndThenAllButTheWayBackFromARestoreAskedFirstAndTheLibraryStays() {
        seed("Matador", "e|-1-2-3-|".toByteArray())  // the song every test here seeds: no other kept file left behind
        val phone = Caracole.phone(context)
        for (label in listOf(Backups.BEFORE_RESTORE, Backups.DAILY, Backups.DAILY)) {
            made(phone, label)
            Thread.sleep(1_100)  // a backup is named by its second
        }
        val songs = phone.parts.database.read { db -> Songs.list(db).map { it.id } }
        ActivityScenario.launch(BackupsActivity::class.java).use { scenario ->
            val first = Backups.list(phone.parts.stateDir).first().file.name
            waitUntil("the backups listed", 30_000) { first in listed(scenario) }
            onActivity(scenario) { it.window.decorView.findViewWithTag<ImageButton>(BackupsActivity.MENU_TAG + first).performClick() }
            waitUntil("the backup's menu shown", 10_000) {
                onView(withText(R.string.backup_delete)).inRoot(isPlatformPopup()).perform(click())
                true
            }
            waitUntil("the delete asked first", 10_000) { onActivity(scenario) { it.asked?.isShowing == true } }
            assertTrue("nothing deleted before the answer", File(File(phone.parts.stateDir, Backups.FOLDER), first).isFile)
            onActivity(scenario) { it.asked!!.getButton(AlertDialog.BUTTON_POSITIVE).performClick() }
            waitUntil("the backup deleted and said", 30_000) { status(scenario).startsWith("Deleted 1 backup · ") }
            waitUntil("its row gone", 10_000) { first !in listed(scenario) }
            assertTrue(Backups.list(phone.parts.stateDir).none { it.file.name == first })

            onActivity(scenario) { it.findViewById<View>(R.id.backups_delete_all).performClick() }
            waitUntil("delete all asked first", 10_000) { onActivity(scenario) { it.asked?.isShowing == true } }
            onActivity(scenario) { it.asked!!.getButton(AlertDialog.BUTTON_POSITIVE).performClick() }
            waitUntil("every backup deleted but those before a restore", 30_000) {
                status(scenario).startsWith("Deleted ") && "made before a restore kept" in status(scenario) &&
                    Backups.list(phone.parts.stateDir).all { it.label == Backups.BEFORE_RESTORE }
            }
            val left = Backups.list(phone.parts.stateDir).map { it.file.name }
            assertTrue("the way back from a restore kept", left.isNotEmpty())
            waitUntil("the list as it is", 10_000) { listed(scenario).toSet() == left.toSet() }
            assertEquals(false, onActivity(scenario) { it.findViewById<View>(R.id.backups_delete_all).isShown })

            // A row's own Delete deletes one made before a restore.
            for (name in left) {
                onActivity(scenario) { it.window.decorView.findViewWithTag<ImageButton>(BackupsActivity.MENU_TAG + name).performClick() }
                waitUntil("its menu shown", 10_000) {
                    onView(withText(R.string.backup_delete)).inRoot(isPlatformPopup()).perform(click())
                    true
                }
                waitUntil("its delete asked first", 10_000) { onActivity(scenario) { it.asked?.isShowing == true } }
                onActivity(scenario) { it.asked!!.getButton(AlertDialog.BUTTON_POSITIVE).performClick() }
                waitUntil("its row gone", 30_000) { name !in listed(scenario) }
            }
            onActivity(scenario) {  // none left: said in the list's place, nothing to delete or count
                val list = it.findViewById<ViewGroup>(R.id.backups_list)
                assertEquals("None yet", "${(list.getChildAt(0) as TextView).text}")
                assertFalse(it.findViewById<View>(R.id.backups_count).isShown)
                assertFalse(it.findViewById<View>(R.id.backups_delete_all).isShown)
            }
            assertEquals(emptyList<Any>(), Backups.list(phone.parts.stateDir))
            assertEquals(emptyList<String>(), File(File(phone.parts.stateDir, Backups.FOLDER), Backups.BLOBS).list()?.toList().orEmpty())
        }
        assertEquals("the library stays", songs, phone.parts.database.read { db -> Songs.list(db).map { it.id } })
    }

    /** A backup's Delete answered as the screen turns: the screen that comes back says what was deleted and lists the
     * backups as they are, the delete awaited in the process's own scope as a take-in is. */
    @Test fun aBackupDeletedAsTheScreenTurnsIsSaidAndGoneFromTheScreenThatComesBack() {
        seed("Matador", "e|-1-2-3-|".toByteArray())
        val phone = Caracole.phone(context)
        made(phone, Backups.BY_HAND)
        ActivityScenario.launch(BackupsActivity::class.java).use { scenario ->
            val name = Backups.list(phone.parts.stateDir).first().file.name
            waitUntil("the backups listed", 30_000) { name in listed(scenario) }
            onActivity(scenario) { it.window.decorView.findViewWithTag<ImageButton>(BackupsActivity.MENU_TAG + name).performClick() }
            waitUntil("the backup's menu shown", 10_000) {
                onView(withText(R.string.backup_delete)).inRoot(isPlatformPopup()).perform(click())
                true
            }
            waitUntil("the delete asked first", 10_000) { onActivity(scenario) { it.asked?.isShowing == true } }
            onActivity(scenario) { it.asked!!.getButton(AlertDialog.BUTTON_POSITIVE).performClick() }
            scenario.recreate()
            waitUntil("the delete said by the screen that came back", 30_000) {
                status(scenario).startsWith("Deleted 1 backup · ")
            }
            waitUntil("its row gone", 10_000) { name !in listed(scenario) }
            assertTrue(Backups.list(phone.parts.stateDir).none { it.file.name == name })
        }
    }

    /** Back up now, then a Restore, each asked as the screen turns: the screen that comes back says how it goes and how
     * it ended, and lists what it made, both awaited in the process's own scope as a take-in is. */
    @Test fun aBackupAndARestoreAskedAsTheScreenTurnsAreSaidAndListedByTheScreenThatComesBack() {
        seed("Matador", "e|-2-4-5-|".toByteArray())
        val phone = Caracole.phone(context)
        fun files() = Backups.list(phone.parts.stateDir).map { it.file.name }
        // A job ahead of each holds the queue's worker, so it is still to come as the screen turns.
        fun held(): CountDownLatch = CountDownLatch(1).also { release ->
            phone.queue.submit(JobSpec(title = "ahead", key = "ahead:${System.nanoTime()}", kind = "test", stages = emptyList(),
                                       run = { release.await(60, TimeUnit.SECONDS) }))
        }
        val before = files()
        var release = held()
        try {
            ActivityScenario.launch(BackupsActivity::class.java).use { scenario ->
                waitUntil("the backups listed", 30_000) { listed(scenario) == before }
                onActivity(scenario) { it.findViewById<Button>(R.id.backup_now).performClick() }
                scenario.recreate()
                waitUntil("the backup on its way said by the screen that came back", 10_000) {
                    status(scenario) == context.getString(R.string.backup_working)
                }
                assertFalse(onActivity(scenario) { it.findViewById<Button>(R.id.backup_now).isEnabled })
                release.countDown()
                waitUntil("the backup said", 60_000) { status(scenario) == context.getString(R.string.backup_done) }
                waitUntil("the backup listed", 10_000) { listed(scenario) == files() && files().first() !in before }

                val backup = Backups.list(phone.parts.stateDir).first()
                release = held()
                onActivity(scenario) {
                    it.window.decorView.findViewWithTag<Button>(BackupsActivity.RESTORE_TAG + backup.file.name).performClick()
                }
                waitUntil("the restore asked first", 10_000) { onActivity(scenario) { it.asked?.isShowing == true } }
                onActivity(scenario) { it.asked!!.getButton(AlertDialog.BUTTON_POSITIVE).performClick() }
                scenario.recreate()
                release.countDown()
                val restored = "Restored the library of ${BackupRunner.date(backup.at)}"
                waitUntil("the restore said by the screen that came back", 60_000) { status(scenario) == restored }
                waitUntil("the way back listed", 10_000) {
                    listed(scenario) == files() && files().any { it.startsWith(Backups.BEFORE_RESTORE) }
                }
            }
        } finally {
            release.countDown()
        }
    }

    @Test fun aSavedCopyIsTakenInThroughTheDocumentPickerAndRestored() {
        val bytes = "e|-2-4-5-|".toByteArray()
        seed("Matador", bytes)
        val phone = Caracole.phone(context)
        made(phone, Backups.BY_HAND)
        val backup = Backups.list(phone.parts.stateDir).first()
        val saved = File(context.cacheDir, "saved.zip").apply { outputStream().use { Backups.exportTo(backup.file, it) } }
        // Since: a song added. The saved copy, taken in and restored, takes it away again.
        seed("Vasos vacíos", "e|-0-|".toByteArray())
        val taken = Backups.FROM_FILE + backup.file.name.removePrefix(Backups.BY_HAND)
        Intents.init()
        try {
            intending(hasAction(Intent.ACTION_OPEN_DOCUMENT))
                .respondWith(Instrumentation.ActivityResult(Activity.RESULT_OK, Intent().setData(Uri.fromFile(saved))))
            ActivityScenario.launch(BackupsActivity::class.java).use { scenario ->
                waitUntil("the backups listed", 30_000) { backup.file.name in listed(scenario) }
                onActivity(scenario) { it.findViewById<View>(R.id.restore_file).performClick() }
                intended(hasAction(Intent.ACTION_OPEN_DOCUMENT))
                waitUntil("the file taken in and its restore asked", 60_000) {
                    onActivity(scenario) { it.asked?.isShowing == true }
                }
                waitUntil("the file listed", 30_000) { taken in listed(scenario) }
                onActivity(scenario) { it.asked!!.getButton(AlertDialog.BUTTON_POSITIVE).performClick() }
                val restored = "Restored the library of ${BackupRunner.date(backup.at)}"
                waitUntil("the library restored", 60_000) { status(scenario) == restored }
            }
        } finally {
            Intents.release()
            saved.delete()
        }
        phone.parts.database.read { db ->
            assertNull("the song added since is gone", Songs.list(db).firstOrNull { it.title == "Vasos vacíos" })
            assertNotNull(Songs.list(db).firstOrNull { it.title == "Matador" })
        }
        waitUntil("the pages made again by the render job", 120_000) { !phone.render.stale() }
    }

    @Test fun aSavedCopyTakenInIsAskedToRestoreByTheScreenThatComesBackAfterARotation() {
        seed("Matador", "e|-2-4-5-|".toByteArray())
        val phone = Caracole.phone(context)
        made(phone, Backups.BY_HAND)
        val backup = Backups.list(phone.parts.stateDir).first()
        val saved = File(context.cacheDir, "turned.zip").apply { outputStream().use { Backups.exportTo(backup.file, it) } }
        val taken = Backups.FROM_FILE + backup.file.name.removePrefix(Backups.BY_HAND)
        // A job ahead of it holds the queue's worker, so the file is still being read as the screen turns.
        val release = CountDownLatch(1)
        phone.queue.submit(JobSpec(title = "ahead", key = "ahead:turned", kind = "test", stages = emptyList(),
                                   run = { release.await(60, TimeUnit.SECONDS) }))
        Intents.init()
        try {
            intending(hasAction(Intent.ACTION_OPEN_DOCUMENT))
                .respondWith(Instrumentation.ActivityResult(Activity.RESULT_OK, Intent().setData(Uri.fromFile(saved))))
            ActivityScenario.launch(BackupsActivity::class.java).use { scenario ->
                waitUntil("the backups listed", 30_000) { backup.file.name in listed(scenario) }
                onActivity(scenario) { it.findViewById<View>(R.id.restore_file).performClick() }
                intended(hasAction(Intent.ACTION_OPEN_DOCUMENT))
                scenario.recreate()
                release.countDown()
                waitUntil("the file taken in and its restore asked by the screen that came back", 60_000) {
                    onActivity(scenario) { it.asked?.isShowing == true }
                }
                waitUntil("the file listed", 30_000) { taken in listed(scenario) }
                onActivity(scenario) { it.asked!!.getButton(AlertDialog.BUTTON_NEGATIVE).performClick() }
            }
        } finally {
            release.countDown()
            Intents.release()
            saved.delete()
        }
    }

    @Test fun theDailyBackupIsScheduledAndRunQueuesABackupLabelledDaily() {
        seed("Matador", "e|-0-2-|".toByteArray())
        val phone = Caracole.phone(context)
        val work = WorkManager.getInstance(context).getWorkInfosForUniqueWork(BackupWorker.WORK).get()
        assertEquals(work.toString(), 1, work.size)
        assertTrue(work.toString(), work.single().state == WorkInfo.State.ENQUEUED || work.single().state == WorkInfo.State.RUNNING)
        val daily = Backups.list(phone.parts.stateDir).count { it.label == Backups.DAILY }
        val result = runBlocking { withTimeout(60_000) { BackupWorker.daily(phone) } }
        assertEquals(ListenableWorker.Result.success(), result)
        assertEquals(minOf(Backups.KEEP, daily + 1), Backups.list(phone.parts.stateDir).count { it.label == Backups.DAILY })
        assertEquals(Job.DONE, phone.queue.snapshot().first { it.spec.kind == "backup" }.state)
    }
}
