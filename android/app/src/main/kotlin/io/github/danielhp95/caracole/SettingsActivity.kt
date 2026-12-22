package io.github.danielhp95.caracole

import android.Manifest
import android.app.Activity
import android.app.AlertDialog
import android.content.Intent
import android.content.pm.PackageManager
import android.content.res.Configuration
import android.os.Build
import android.os.Bundle
import android.text.Editable
import android.text.TextWatcher
import android.util.Log
import android.view.View
import android.view.inputmethod.InputMethodManager
import android.widget.Button
import android.widget.EditText
import android.widget.ScrollView
import android.widget.Switch
import android.widget.TextView
import androidx.core.view.ViewCompat
import androidx.core.view.WindowCompat
import androidx.core.view.WindowInsetsCompat
import io.github.danielhp95.caracole.core.backup.Backups
import io.github.danielhp95.caracole.core.sync.Behind
import io.github.danielhp95.caracole.core.sync.KnownComputer
import io.github.danielhp95.caracole.server.Phone
import io.github.danielhp95.caracole.server.YouTubeRow
import io.github.danielhp95.caracole.server.lookups.CataloguesCheck
import io.github.danielhp95.caracole.server.lookups.YouTubeAuto
import io.github.danielhp95.caracole.server.jobs.QueueFull
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Deferred
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.MainScope
import kotlinx.coroutines.async
import kotlinx.coroutines.cancel
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.time.Instant

/**
 * The settings, under the pages' head (its arrow back to the library), in boxes of rows ([Box], [BoxRow]) by subject:
 * Computer, Offline, Reading, Your library ([CARD] opens at the computer's, its address focused).
 *
 * - Computer: caracole serve's address, typed in its row, under it what the last sync learned of the computer there
 *   (KnownComputer: "Desk · caracole 0.9.9", "Desk · an older caracole"), "Computer's address" for none or another
 *   address; while its version and the app's differ (Behind), an accent dot before it and one short line under it, which
 *   the sync's message's Details opens Settings at. Sync: the sync sheet alone at its sync flow over Settings
 *   ([SyncSheetActivity]), for the address typed, which says whether a caracole answers there; a blank one is said in place, and nothing opens (no Test beside
 *   it, one way to each thing). Sync on Wi-Fi by itself (that sync, unattended: [Syncs]).
 * - Offline: the site catalogues, what they are for until there are some, then the date of the ones imported last ("Of 24
 *   Nov · 3 weeks old"), or of the computer's indexes a sync merged ("From the computer · 3 Nov · …"), else of the
 *   indexes the phone holds (SiteCatalogues.fresh), and Download, which asks GitHub nothing until it is tapped, then
 *   queues CataloguesRunner's job and says its line as it goes ([CataloguesFlow]); a job a metered network stopped is
 *   asked about ("52 MB on a metered network?") while the network is still metered, whoever queued it (the Journal's Try
 *   again too), Download then the owner's go-ahead, the question kept for the next screen until it is answered (a
 *   rotation's). Download asks to show notifications first, the download's own with its bar. Under the date, "Newer ones
 *   are out (1 Dec · 52 MB)" while the weekly look has a newer file noted, its switch the next row
 *   ([showCataloguesCheck], CataloguesWorker). Chords from audio (ChordModelsRow): the models' line ("Not downloaded · 55
 *   MB", "Downloading · 21 of 55 MB", "Ready · 55 MB on the phone", "Not downloaded: {why}", "Waiting for your go-ahead
 *   (a metered network)"), Download (§6's question, then a metered network's, then ModelsRunner's job queued, its line
 *   followed) or, once they are here, a chevron that unfolds Remove (its question, then ModelsRunner.remove, its refusal
 *   said). YouTube audio ([YouTubeRow], the phone-youtube design's §7): what a sheet from a YouTube video stands on now
 *   ("On · 2 of 50 YouTube visits in the last 24 hours", off, the chord models needed, a cooldown, out of
 *   date), and the automatic pass's switch; neither in a build without yt-dlp. In the debug build, a row for each bench
 *   after its subject's. Under the box, the storage the copy takes.
 * - Reading: the text size, as a pinch or its − and + left it, with Reset once it isn't the pages' own.
 * - Your library: Export and Import a file (the sync sheet alone at that flow, over Settings: [SyncSheetActivity]), the phone's
 *   backups ([BackupsActivity]; when the last one was made), and Redraw sheets (the sheets' design under it: "Sheets in
 *   this version's design" or "… an older design", PagesDesign; a tap does what the library page's Redraw does, whatever
 *   the state, Phone.redrawPages).
 *
 * At the screen's foot, this app's version ("caracole 0.9.9", a debug build's whole versionName), selectable. A phone's
 * caracole that can't start is said in the catalogues' row ("Couldn't start · …"), never a crash, and its start tried
 * again as the screen comes back. No item's text ends in "…".
 */
class SettingsActivity : Activity() {
    private lateinit var settings: Settings
    /** The flow whose sheet waits for Android's question to notify ([alone]), kept across a rotation. */
    private var waiting: String? = null
    /** A sheet's screen asked for ([sheet]) and not yet closed; [covered] once it is up over Settings. */
    private var opening = false
    private var covered = false
    private lateinit var address: EditText
    private lateinit var syncSaid: TextView
    private lateinit var storage: TextView
    private lateinit var textSize: TextView
    private lateinit var resetTextSize: View
    private lateinit var cataloguesDate: TextView
    private lateinit var cataloguesStatus: TextView
    private lateinit var chordsLine: TextView
    private lateinit var chordsDownload: Button
    private lateinit var chordsRemove: BoxRow
    private lateinit var chordsRow: BoxRow
    private lateinit var chordsStatus: TextView
    private lateinit var pagesState: TextView
    private lateinit var computerKnown: TextView
    private lateinit var computerBehind: TextView
    private var scope: CoroutineScope = MainScope()

    /** The catalogues' download, its line under the button and its metered question ([CataloguesFlow]). */
    private lateinit var catalogues: CataloguesFlow

    /** The question a metered network's stop asks, while it is open (a device test answers it). */
    internal val asked: AlertDialog? get() = catalogues.asked

    /** Chords from audio unfolded, its Remove showing. */
    private var chordsOpen = false

    /** The chord models' job followed now, if any. */
    private var followingChords: kotlinx.coroutines.Job? = null

    /** The chords row's question open now (Download's, the metered network's, Remove's; a device test answers it). */
    internal var chordsAsked: AlertDialog? = null
        private set

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        waiting = savedInstanceState?.getString(WAITING)
        if (savedInstanceState == null) Answered.cancel(this, intent)  // opened by a notification's button
        WindowCompat.setDecorFitsSystemWindows(window, false)
        WindowCompat.getInsetsController(window, window.decorView).isAppearanceLightStatusBars = !night()
        setContentView(R.layout.activity_settings)
        fitInsets()
        settings = Settings(this)
        findViewById<TextView>(R.id.head_title).setText(R.string.settings)
        findViewById<View>(R.id.back).setOnClickListener { finish() }

        address = findViewById(R.id.address)
        syncSaid = findViewById(R.id.sync_said)
        storage = findViewById(R.id.storage)
        textSize = findViewById(R.id.text_size)
        resetTextSize = findViewById(R.id.reset_text_size)
        cataloguesDate = findViewById(R.id.catalogues_date)
        cataloguesStatus = findViewById(R.id.catalogues_status)
        chordsLine = findViewById(R.id.chords_line)
        chordsDownload = findViewById(R.id.chords_download)
        chordsRemove = findViewById(R.id.chords_remove)
        chordsRow = findViewById(R.id.chords_row)
        chordsStatus = findViewById(R.id.chords_status)

        computerKnown = findViewById(R.id.computer_known)
        computerBehind = findViewById(R.id.computer_behind)
        findViewById<TextView>(R.id.app_version).text = getString(R.string.app_version, BuildConfig.VERSION_NAME)

        address.setText(settings.server)
        address.addTextChangedListener(object : TextWatcher {
            override fun beforeTextChanged(s: CharSequence?, start: Int, count: Int, after: Int) {}
            override fun onTextChanged(s: CharSequence?, start: Int, before: Int, count: Int) {}
            override fun afterTextChanged(s: Editable?) {
                settings.server = s?.toString().orEmpty().trim()
                syncSaid.visibility = View.GONE  // what Sync said of the address before, gone with it
                showComputer()  // what a sync learned of the computer at that address alone
                showLastSync()
            }
        })

        val wifi = findViewById<Switch>(R.id.wifi)
        wifi.isChecked = settings.syncOnWifi
        wifi.setOnCheckedChangeListener { _, on ->
            settings.syncOnWifi = on  // off: what Wi-Fi found no longer said
            Syncs.onWifi(this, on)
            showLastSync()
            // The notification of the conflicts it leaves, from Android 13 only once asked.
            if (on) askToNotify()
        }

        findViewById<Button>(R.id.open_sync).setOnClickListener { openSync() }
        // A press beside the address's words types there too; a screen reader and the keyboard have the field itself.
        findViewById<View>(R.id.computer_row).apply {
            setOnClickListener { typeAddress() }
            isFocusable = false
            importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
        }
        findViewById<BoxRow>(R.id.export).goes { alone(EXPORT) }
        findViewById<BoxRow>(R.id.import_file).goes { alone(IMPORT) }

        findViewById<View>(R.id.text_smaller).setOnClickListener { sizeText(TextZoom.pressed(settings.textZoom, larger = false)) }
        findViewById<View>(R.id.text_larger).setOnClickListener { sizeText(TextZoom.pressed(settings.textZoom, larger = true)) }
        resetTextSize.setOnClickListener { sizeText(TextZoom.DEFAULT) }

        findViewById<BoxRow>(R.id.backups).goes { startActivity(Intent(this, BackupsActivity::class.java)) }
        pagesState = findViewById(R.id.pages_state)
        findViewById<View>(R.id.pages_redraw).setOnClickListener { redrawPages() }
        if (BuildConfig.CHORDS_BENCH) addChordsBench()
        if (BuildConfig.DEBUG) addYouTubeBench()
        val cataloguesStop = findViewById<Button>(R.id.catalogues_stop)
        catalogues = CataloguesFlow(this, { scope }, settings, ::phone, ::say, ended = { showCatalogues() },
                                    canStop = { on -> cataloguesStop.visibility = if (on) View.VISIBLE else View.GONE })
        findViewById<Button>(R.id.catalogues_download).setOnClickListener {
            askToNotify()  // the download's notification, with its bar
            catalogues.download(meteredOk = false)
        }
        cataloguesStop.setOnClickListener { catalogues.stop() }
        chordsDownload.setOnClickListener { askToDownloadChords() }
        findViewById<Button>(R.id.chords_stop).setOnClickListener { stopChords() }
        chordsRemove.removes()
        chordsRemove.setOnClickListener { askToRemoveChords() }
        chordsRow.setOnClickListener {
            chordsOpen = !chordsOpen
            unfoldChords(removable = true)
        }
        unfoldChords(removable = false)
        if (savedInstanceState == null && intent.getStringExtra(CARD) == COMPUTER) atTheComputer()
    }

    /** The computer's card scrolled to, its address focused with the keyboard up (the page's
     * `/app/settings?card=computer`). */
    private fun atTheComputer() {
        val scroll = findViewById<ScrollView>(R.id.scroll)
        scroll.post {
            scroll.smoothScrollTo(0, findViewById<View>(R.id.head_computer).top)
            typeAddress()
        }
    }

    /** The address focused, the keyboard up. */
    private fun typeAddress() {
        if (!address.requestFocus()) return
        getSystemService(InputMethodManager::class.java).showSoftInput(address, InputMethodManager.SHOW_IMPLICIT)
    }

    /** The system's dark theme: light status icons over the page's dark background. */
    private fun night() =
        resources.configuration.uiMode and Configuration.UI_MODE_NIGHT_MASK == Configuration.UI_MODE_NIGHT_YES

    override fun onResume() {
        super.onResume()
        if (covered) {  // back from the sheet's screen: Sync, Export and Import a file open one again
            covered = false
            opening = false
        }
        if (startFailed) starting = null  // a start that failed is tried again as the screen comes back, once
        showTextSize()
        showStorage()
        showCatalogues()
        catalogues.follow()
        followChords()
        showYouTube()
        showPages()
        showComputer()
        showLastSync()
        showLastBackup()
    }

    /**
     * The last sync, when and what it came to ("Last sync today, 10:20 · Up to date": Syncs.last, the unattended one's
     * outcome or the sheet's newest sync job, the queue's history); and, while the last Sync on Wi-Fi found no caracole
     * at the address typed (Settings.unreached), that, its words and what to check. Neither before any.
     */
    private fun showLastSync() {
        val typed = address.text.toString().trim()
        val unreached = settings.unreached
        val kept = settings.lastOutcome
        scope.launch {
            val phone = phone()
            val jobs = withContext(Dispatchers.IO) { phone?.queue?.snapshot().orEmpty() }
            if (address.text.toString().trim() != typed) return@launch  // typed on since: its own read says it
            val last = Syncs.last(kept, jobs)
            findViewById<TextView>(R.id.sync_last).say(last?.let { getString(R.string.sync_last, whenSaid(it.at), it.text) })
            findViewById<TextView>(R.id.sync_unreached).say(
                Syncs.unreachedSaid(unreached, typed, jobs)
                    ?.let { getString(R.string.sync_unreached, whenSaid(it.at), it.words.trimEnd('.')) })
        }
    }

    /** "today, 10:20", "yesterday, 10:20", "18 Dec, 21:40" (BackupCards.made's days). */
    private fun whenSaid(at: Long): String {
        val (day, said) = BackupCards.made(Instant.ofEpochMilli(at))
        return when (day) {
            BackupCards.Day.TODAY -> getString(R.string.when_today, said)
            BackupCards.Day.YESTERDAY -> getString(R.string.when_yesterday, said)
            BackupCards.Day.OTHER -> said
        }
    }

    /** What the last sync learned of the computer at the address typed (KnownComputer.at): "Desk · caracole 0.9.9";
     * "Computer's address" for none, another address, or a read that failed (logged). While its version and the app's
     * differ (Behind.of), an accent dot before it and one line under it ("Older than this phone's (1.0.0). Update
     * it."). */
    private fun showComputer() {
        val typed = address.text.toString()
        scope.launch {
            val phone = phone() ?: return@launch
            val known = withContext(Dispatchers.IO) {
                guarded("the computer's version couldn't be read") {
                    phone.parts.database.read { db -> KnownComputer.at(db, typed) }
                }
            }.getOrNull()
            if (address.text.toString() != typed) return@launch  // typed on since: its own read says it
            val behind = Behind.of(BuildConfig.VERSION_NAME, known)
            computerKnown.text = known?.line() ?: getString(R.string.address_label)
            computerKnown.setCompoundDrawablesRelativeWithIntrinsicBounds(if (behind == null) 0 else R.drawable.dot, 0, 0, 0)
            computerBehind.say(behind?.line)
        }
    }

    /** Settings' YouTube audio row (YouTubeRow): its line read off the main thread, as the screen comes back; no row in
     * a build that carries no yt-dlp (the phone's engine decides, before its problem is read), and none while the
     * phone's caracole can't start (said in the catalogues' row). A read that fails is said in the row, and
     * logged, as the catalogues' date says its failure. */
    private fun showYouTube() {
        scope.launch {
            val phone = phone() ?: return@launch
            if (phone.youtube == null) return@launch  // the rows gone, as the layout has them
            val read = withContext(Dispatchers.IO) {
                runCatching {
                    val problem = phone.youtubeProblem()
                    phone.parts.database.read { db ->
                        YouTubeRow.line(YouTubeRow.of(db, engine = true, problem = problem,
                                                      version = BuildConfig.YTDLP_VERSION, now = Instant.now())) to
                            YouTubeAuto.on(db)
                    }
                }
            }
            // The automatic pass's switch: as the phone holds it; a read that failed leaves it unknown (off, and not to
            // be pressed), a write that fails puts it back and says so.
            val auto = findViewById<Switch>(R.id.youtube_auto)
            auto.setOnCheckedChangeListener(null)
            val known = read.getOrNull()?.second
            auto.isChecked = known == true
            auto.isEnabled = known != null
            var reverting = false
            auto.setOnCheckedChangeListener { button, on ->
                if (reverting) return@setOnCheckedChangeListener
                scope.launch {
                    val kept = withContext(Dispatchers.IO) {
                        runCatching { phone.parts.database.writeBlocking { db -> YouTubeAuto.set(db, on) } }
                    }
                    kept.onFailure { e ->  // not kept: the switch back as it was, and said
                        Log.w("caracole", "the automatic YouTube pass's switch couldn't be kept", e)
                        reverting = true
                        button.isChecked = !on
                        reverting = false
                        findViewById<TextView>(R.id.youtube_line).text = getString(R.string.youtube_auto_failed, why(e))
                        return@launch
                    }
                    val scheduled = withContext(Dispatchers.IO) {
                        runCatching {
                            YouTubeWorker.schedule(this@SettingsActivity, phone)
                            if (on) YouTubeWorker.switchedOn(this@SettingsActivity, phone)
                        }
                    }
                    scheduled.onFailure { e ->  // kept as written; its work not (re)scheduled, said
                        Log.w("caracole", "the automatic YouTube pass's work couldn't be scheduled", e)
                        findViewById<TextView>(R.id.youtube_line).text =
                            getString(R.string.youtube_auto_unscheduled, why(e))
                    }
                }
            }
            val line = read.map { it.first }.getOrElse { e ->
                Log.w("caracole", "Settings' YouTube audio row couldn't be read", e)
                getString(R.string.youtube_failed, why(e))
            }
            for (row in listOf(R.id.youtube_row, R.id.youtube_auto_row)) {
                findViewById<View>(row).visibility = if (line == null) View.GONE else View.VISIBLE
            }
            findViewById<TextView>(R.id.youtube_line).text = line.orEmpty()
        }
    }

    override fun onStart() {
        super.onStart()
        scope = MainScope()
    }

    override fun onStop() {
        scope.cancel()
        super.onStop()
    }

    override fun onDestroy() {
        // A rotation, say: the question goes with its window, unanswered (Settings.cataloguesAnswered not written), so
        // the next screen asks it again, and no window is leaked.
        catalogues.close()
        chordsAsked?.let { it.setOnDismissListener(null); it.dismiss() }
        chordsAsked = null
        super.onDestroy()
    }

    /** The phone's caracole asked for, should the library screen's start have failed, once each time the screen comes
     * back (onResume), never once a row: an update's migration that ran out of room is long. In the process's scope. */
    private var starting: Deferred<Result<Phone>>? = null
    private var startFailed = false

    /** The phone's caracole, or null once why it can't start is said ([cantStart]). */
    private suspend fun phone(): Phone? {
        val app = applicationContext
        val asked = starting ?: Caracole.background.async(Dispatchers.IO) { guarded("the phone's caracole didn't start") { Caracole.phone(app) } }
            .also { starting = it }
        val started = asked.await()
        startFailed = started.isFailure
        return started.onFailure(::cantStart).getOrNull()
    }

    /** "Couldn't start · database or disk is full", in the catalogues' row: the library screen's words. */
    private fun cantStart(e: Throwable) = say(getString(R.string.no_server, why(e)))

    /** Sync, Export and Import a file: the sync sheet alone at [flow] (sync, export, import) in a screen of its own
     * over Settings, which stays open under it and is back once the sheet closes ([SyncSheetActivity]); the address
     * typed kept first. With the right to notify not given yet (Android 13 and later), Android's question first, over
     * Settings, and the sheet once it is answered, either way ([onRequestPermissionsResult]): never the question left
     * under the sheet. One sheet at a time: a second tap before it is up opens none ([opening], and the screen's
     * single top). */
    private fun alone(flow: String) {
        if (opening || waiting != null) return
        settings.server = address.text.toString().trim()
        if (Build.VERSION.SDK_INT >= 33 &&
            checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) {
            waiting = flow
            requestPermissions(arrayOf(Manifest.permission.POST_NOTIFICATIONS), NOTIFY_THEN_SHEET)
            return
        }
        sheet(flow)
    }

    private fun sheet(flow: String) {
        opening = true
        startActivity(Intent(this, SyncSheetActivity::class.java)
            .putExtra(SyncSheetActivity.FLOW, flow)
            .addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP))
    }

    /** Android's question to notify answered, for a sheet waiting on it ([alone]): the sheet now, whatever the answer
     * (a sync's notification shown or not). */
    override fun onRequestPermissionsResult(requestCode: Int, permissions: Array<out String>, grantResults: IntArray) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults)
        if (requestCode != NOTIFY_THEN_SHEET) return
        val flow = waiting ?: return
        waiting = null
        sheet(flow)
    }

    override fun onSaveInstanceState(outState: Bundle) {
        super.onSaveInstanceState(outState)
        waiting?.let { outState.putString(WAITING, it) }
    }

    override fun onPause() {
        super.onPause()
        if (opening) covered = true  // the sheet's screen is up over Settings
    }

    /** Sync: the sheet at its sync flow for the address typed, which says whether a caracole answers there; with
     * none, why nothing opens, in place ("Type the computer's address first."). */
    private fun openSync() {
        if (address.text.toString().isNotBlank()) {
            syncSaid.visibility = View.GONE
            alone(MainActivity.SYNC)
            return
        }
        syncSaid.visibility = View.VISIBLE
        syncSaid.text = getString(R.string.sync_no_address)
    }

    /** Android 13 and later show the notification of a sync that left conflicts, and the site catalogues' download's
     * (SyncService, its bar), only once asked. */
    private fun askToNotify() {
        if (Build.VERSION.SDK_INT < 33) return
        if (checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) == PackageManager.PERMISSION_GRANTED) return
        requestPermissions(arrayOf(Manifest.permission.POST_NOTIFICATIONS), NOTIFY)
    }

    /** "The computer's pages on the phone · 41 MB", the copy a sync keeps. */
    private fun showStorage() {
        val mirror = Caracole.mirror(this)
        scope.launch {
            val bytes = withContext(Dispatchers.IO) { mirror.storageBytes() }
            storage.text = getString(R.string.storage, Syncs.size(this@SettingsActivity, bytes))
        }
    }

    /** Backups' row: when the last one was made, "Last one today, 04:10"; what they are for with none, or where they
     * couldn't be listed (logged; the Backups screen says why). */
    private fun showLastBackup() {
        scope.launch {
            val phone = phone() ?: return@launch
            val last = withContext(Dispatchers.IO) {
                guarded("the backups couldn't be listed") { Backups.list(phone.parts.stateDir).firstOrNull() }
            }.getOrNull()
            findViewById<BoxRow>(R.id.backups).line = last?.let {
                val (day, at) = BackupCards.made(it.at)
                getString(when (day) {
                    BackupCards.Day.TODAY -> R.string.backups_last_today
                    BackupCards.Day.YESTERDAY -> R.string.backups_last_yesterday
                    BackupCards.Day.OTHER -> R.string.backups_last
                }, at)
            } ?: getString(R.string.backups_hint)
        }
    }

    /** "Of 24 Nov · 3 weeks old", the catalogues imported last (or, neither imported nor synced, the newest
     * sitemap or listing read the phone's indexes hold); "From the computer · …", a sync's; with none,
     * what they are for (SiteCatalogues.fresh). */
    private fun showCatalogues() {
        scope.launch {
            val phone = phone() ?: return@launch
            val fresh = withContext(Dispatchers.IO) {
                guarded("the site catalogues' date couldn't be read") { phone.parts.database.read { db -> SiteCatalogues.read(db) } }
            }.getOrElse {
                say(getString(R.string.catalogues_date_failed, why(it)))
                return@launch
            }
            findViewById<View>(R.id.catalogues_hint).visibility = if (fresh == null) View.VISIBLE else View.GONE
            showCataloguesSize(phone)
            cataloguesDate.say(when (fresh?.source) {
                null -> null
                SiteCatalogues.Source.CATALOGUES, SiteCatalogues.Source.INDEXES ->
                    getString(R.string.catalogues_of, SiteCatalogues.day(fresh.at), ageOf(fresh.at))
                SiteCatalogues.Source.COMPUTER ->
                    getString(R.string.catalogues_of_computer, SiteCatalogues.day(fresh.at), ageOf(fresh.at))
            })
            showCataloguesCheck(phone)
        }
    }

    /** Download's size before the tap ("Download · 52 MB"), from what the phone knows already (SiteCatalogues.sizeBefore:
     * the weekly look's note, a metered stop's record, the last run's listing), never a request of its own; plain
     * "Download" before any of those. */
    private suspend fun showCataloguesSize(phone: Phone) {
        val bytes = withContext(Dispatchers.IO) {
            guarded("the site catalogues' size couldn't be read") {
                phone.parts.database.read { db -> SiteCatalogues.sizeBefore(db) }
            }
        }.getOrNull()
        val button = findViewById<Button>(R.id.catalogues_download)
        if (bytes == null) {
            button.setText(R.string.download)
            button.contentDescription = getString(R.string.catalogues_download)
        } else {
            val size = SiteCatalogues.size(bytes)
            button.text = getString(R.string.download_size, size)
            button.contentDescription = getString(R.string.catalogues_download_size, size)
        }
    }

    /** Under the catalogues' date, "Newer ones are out (1 Dec · 52 MB)" while the weekly look has one noted
     * (CataloguesCheck.newer), the Download button as it is; and its switch, "Look for newer ones weekly", as the phone
     * holds it (on by default): off forgets the note and cancels the work (CataloguesWorker), on schedules it. A read
     * that failed leaves the switch unknown (off, and not to be pressed); a write that fails puts it back and says so. */
    private suspend fun showCataloguesCheck(phone: Phone) {
        val read = withContext(Dispatchers.IO) {
            guarded("the weekly look's note couldn't be read") {
                phone.parts.database.read { db -> CataloguesCheck.newer(db) to CataloguesCheck.on(db) }
            }
        }
        val newer = findViewById<TextView>(R.id.catalogues_newer)
        val noted = read.getOrNull()?.first
        newer.say(noted?.let { getString(R.string.catalogues_newer, SiteCatalogues.newerWords(it)) })
        val check = findViewById<Switch>(R.id.catalogues_check)
        check.setOnCheckedChangeListener(null)
        val known = read.getOrNull()?.second
        check.isChecked = known == true
        check.isEnabled = known != null
        var reverting = false
        check.setOnCheckedChangeListener { button, on ->
            if (reverting) return@setOnCheckedChangeListener
            scope.launch {
                val kept = withContext(Dispatchers.IO) {
                    guarded("the weekly look's switch couldn't be kept") {
                        phone.parts.database.writeBlocking { db -> CataloguesCheck.set(db, on) }
                        CataloguesWorker.schedule(this@SettingsActivity, phone)
                    }
                }
                kept.onFailure { e ->  // not kept (or not scheduled): the switch back as it was, and said
                    reverting = true
                    button.isChecked = !on
                    reverting = false
                    say(getString(R.string.catalogues_check_failed, why(e)))
                    return@launch
                }
                if (!on) newer.visibility = View.GONE  // off forgets the note
            }
        }
    }

    /** "3 weeks old", "today". */
    private fun ageOf(at: Instant): String {
        val age = SiteCatalogues.age(at, Instant.now())
        val plural = when (age.unit) {
            SiteCatalogues.Unit.TODAY -> return getString(R.string.catalogues_today)
            SiteCatalogues.Unit.DAYS -> R.plurals.catalogues_days
            SiteCatalogues.Unit.WEEKS -> R.plurals.catalogues_weeks
            SiteCatalogues.Unit.MONTHS -> R.plurals.catalogues_months
            SiteCatalogues.Unit.YEARS -> R.plurals.catalogues_years
        }
        return resources.getQuantityString(plural, age.count, age.count)
    }

    /** The sheets' design under Redraw sheets: "Sheets in this version's design", or "… an older design" while the
     * library page's question waits (PagesDesign.pending). */
    private fun showPages() {
        scope.launch {
            val phone = phone() ?: return@launch
            val current = withContext(Dispatchers.IO) {
                guarded("the sheets' design couldn't be read") { phone.pagesCurrent() }
            }.getOrNull() ?: return@launch
            pagesState.text = getString(if (current) R.string.pages_current else R.string.pages_older)
        }
    }

    /** Redraw sheets: what the library page's Redraw does, whatever the state (Phone.redrawPages: the render job,
     * its progress the notification's bar); a full queue said in its place. */
    private fun redrawPages() {
        askToNotify()  // the job's notification, with its bar
        scope.launch {
            val phone = phone() ?: return@launch
            val done = withContext(Dispatchers.IO) { guarded("the sheets couldn't be redrawn") { phone.redrawPages() } }
            pagesState.text = done.fold({ getString(R.string.pages_redrawing) }, { why(it) })
        }
    }

    /** What the catalogues' job says, in its row. */
    private fun say(text: String) = cataloguesStatus.say(text)

    // --- Chords from audio (ChordModelsRow) --------------------------------------------------------------------------

    /** The row as the phone has it now: the models' size, whether they are here (ModelsRunner.ready, the files'
     * answer), what keeps this phone from chords whatever the models (Phone.chordsProblem), the newest models job. */
    private suspend fun chordsRow(phone: Phone): ChordModelsRow.Row = withContext(Dispatchers.IO) {
        ChordModelsRow.of(phone.models.bytes(), phone.models.ready(), phone.chordsProblem(),
                          ChordModelsRow.lastOf(phone.queue.snapshot()))
    }

    /** The row drawn: its line, Download where it offers it, and what it unfolds where it offers Remove. */
    private fun showChords(row: ChordModelsRow.Row, bytes: Long?) {
        chordsLine.text = when (row.line) {
            ChordModelsRow.Line.NOT_DOWNLOADED -> getString(R.string.chords_not_downloaded, row.text)
            ChordModelsRow.Line.DOWNLOADING -> getString(R.string.chords_downloading, row.text)
            ChordModelsRow.Line.READY -> getString(R.string.chords_ready, row.text)
            ChordModelsRow.Line.CANT -> getString(R.string.chords_cant, row.text)
            ChordModelsRow.Line.WAITING -> getString(R.string.chords_waiting)
        }
        chordsDownload.visibility = if (row.download) View.VISIBLE else View.GONE
        findViewById<View>(R.id.chords_stop).visibility = if (row.stop) View.VISIBLE else View.GONE
        bytes?.let { chordsDownload.contentDescription = getString(R.string.chords_download, SiteCatalogues.size(it)) }
        // What the models are for, until they are here.
        findViewById<View>(R.id.chords_hint).visibility = if (row.line == ChordModelsRow.Line.READY) View.GONE else View.VISIBLE
        unfoldChords(row.remove)
    }

    /** The row's chevron, where the models can be removed, and Remove under it while it is unfolded. */
    private fun unfoldChords(removable: Boolean) {
        if (!removable) chordsOpen = false
        chordsRow.unfolds(if (removable) chordsOpen else null)
        chordsRemove.visibility = if (chordsOpen) View.VISIBLE else View.GONE
    }

    /** The row drawn now, then followed while the newest models job waits or runs ("Downloading · 21 of 55 MB"). */
    private fun followChords() {
        followingChords?.cancel()
        followingChords = scope.launch {
            val phone = phone() ?: return@launch
            while (true) {
                val row = chordsRow(phone)
                showChords(row, phone.models.bytes())
                if (row.line != ChordModelsRow.Line.DOWNLOADING) return@launch
                delay(FOLLOW_MS)
            }
        }
    }

    /** Download: §6's question with what a download would ask for now (ModelsRunner.toDownload: a file a failed
     * download kept is no download), then, on a metered network, its own; then the `models` job queued, the second
     * answer its go-ahead (ModelsRunner.spec(meteredOk)). */
    private fun askToDownloadChords() {
        scope.launch {
            val phone = phone() ?: return@launch
            val app = applicationContext
            val (left, metered) = withContext(Dispatchers.IO) { phone.models.toDownload() to Caracole.metered(app) }
            val size = SiteCatalogues.size(left ?: phone.models.bytes() ?: 0)
            askChords(AlertDialog.Builder(this@SettingsActivity)
                .setTitle(R.string.chords_ask_title)
                .setMessage(getString(R.string.chords_ask_message, size))
                .setPositiveButton(R.string.chords_ask_yes) { _, _ ->
                    if (metered) askMetered(size) else downloadChords(meteredOk = false)
                }
                .setNegativeButton(R.string.chords_ask_no, null))
        }
    }

    /** "You're on a metered network. Download 55 MB anyway?": Download, the go-ahead; Not now queues nothing. */
    private fun askMetered(size: String) {
        askChords(AlertDialog.Builder(this)
            .setMessage(getString(R.string.chords_metered, size))
            .setPositiveButton(R.string.chords_ask_yes) { _, _ -> downloadChords(meteredOk = true) }
            .setNegativeButton(R.string.chords_ask_no, null))
    }

    /** The `models` job queued and followed; the queue full said. */
    private fun downloadChords(meteredOk: Boolean) {
        askToNotify()
        scope.launch {
            val phone = phone() ?: return@launch
            val queued = withContext(Dispatchers.IO) {
                try {
                    phone.queue.submit(phone.models.spec(meteredOk)).first
                } catch (_: QueueFull) {
                    null
                }
            }
            if (queued == null) sayChords(getString(R.string.chords_queue_full)) else chordsStatus.visibility = View.GONE
            followChords()
        }
    }

    /** Stop: the running models job asked to stop (JobQueue.stop); its row says "Not downloaded" again once it has,
     * nothing installed (whole files kept for the next try, as a failed download keeps them). */
    private fun stopChords() {
        findViewById<View>(R.id.chords_stop).visibility = View.GONE
        scope.launch {
            val phone = phone() ?: return@launch
            withContext(Dispatchers.IO) {
                ChordModelsRow.lastOf(phone.queue.snapshot())?.let { phone.queue.stop(it.id) }
            }
            followChords()
        }
    }

    /** Remove: its question, then ModelsRunner.remove (refused while a job uses the models, said in its words). */
    private fun askToRemoveChords() {
        askChords(AlertDialog.Builder(this)
            .setTitle(R.string.chords_remove_title)
            .setMessage(R.string.chords_remove_message)
            .setPositiveButton(R.string.chords_remove_yes) { _, _ -> removeChords() }
            .setNegativeButton(R.string.chords_remove_no, null))
    }

    private fun removeChords() {
        scope.launch {
            val phone = phone() ?: return@launch
            val refused = withContext(Dispatchers.IO) { phone.models.remove() }
            if (refused != null) sayChords(refused) else chordsStatus.visibility = View.GONE
            followChords()
        }
    }

    private fun askChords(builder: AlertDialog.Builder) {
        chordsAsked?.let { it.setOnDismissListener(null); it.dismiss() }
        chordsAsked = builder.setOnDismissListener { chordsAsked = null }.show()
    }

    /** What the chords row's actions say, in the row. */
    private fun sayChords(text: String) = chordsStatus.say(text)

    /** The pages' text at [size], as a pinch leaves it: the library screen takes it as it comes back. */
    private fun sizeText(size: Int) {
        settings.textZoom = size
        showTextSize()
    }

    /** "120%", as the last pinch or press left it, − and + off at their limits; Reset only when it isn't the pages'
     * own. */
    private fun showTextSize() {
        val zoom = settings.textZoom
        textSize.text = getString(R.string.text_size, zoom)
        textSize.contentDescription = getString(R.string.text_size_said, zoom)
        findViewById<View>(R.id.text_smaller).isEnabled = zoom > TextZoom.MIN
        findViewById<View>(R.id.text_larger).isEnabled = zoom < TextZoom.MAX
        resetTextSize.visibility = if (zoom == TextZoom.DEFAULT) View.GONE else View.VISIBLE
    }

    /** The debug build's Chords bench (src/debugMl's ChordsBenchActivity, the chords-on-the-phone design's §9.1), a row
     * after Chords from audio's: a debug build with :ml alone (BuildConfig.CHORDS_BENCH, false in a release and in a
     * debug build of another shell, and R8 drops this). */
    private fun addChordsBench() = addBench(CHORDS_BENCH, "ChordsBenchActivity", R.drawable.glyph_audio, R.id.chords_remove)

    /** The debug build's YouTube bench (src/debug's YouTubeBenchActivity, the phone-youtube design's §4.2), a row after
     * YouTube audio's two; a release has none (BuildConfig.DEBUG is false there, and R8 drops this). */
    private fun addYouTubeBench() = addBench(YOUTUBE_BENCH, "YouTubeBenchActivity", R.drawable.glyph_video, R.id.youtube_auto_row)

    /** A bench's row after the row [after], opening [activity] by its class's name alone (a main source names no debug
     * class). */
    private fun addBench(words: String, activity: String, glyph: Int, after: Int) {
        val before = findViewById<View>(after)
        val box = before.parent as Box
        box.addView(BoxRow(this).apply {
            tag = words
            name = words
            glyph(glyph)
            goes { startActivity(Intent().setClassName(this@SettingsActivity, "$PACKAGE.$activity")) }
        }, box.indexOfChild(before) + 1)
    }

    private fun fitInsets() {
        // No bar: the page's background under the status bar, the head below it.
        ViewCompat.setOnApplyWindowInsetsListener(findViewById(R.id.root)) { root, insets ->
            val sys = insets.getInsets(WindowInsetsCompat.Type.systemBars() or WindowInsetsCompat.Type.displayCutout())
            val ime = insets.getInsets(WindowInsetsCompat.Type.ime())
            root.setPadding(sys.left, sys.top, sys.right, maxOf(sys.bottom, ime.bottom))
            WindowInsetsCompat.CONSUMED
        }
    }

    companion object {
        /** The debug build's Chords bench row's words, and its tag (ChordsBenchTest finds it by it). */
        const val CHORDS_BENCH = "Chords bench"

        /** The debug build's YouTube bench row's words, and its tag (YouTubeBenchTest finds it by it). */
        const val YOUTUBE_BENCH = "YouTube bench"
        private const val PACKAGE = "io.github.danielhp95.caracole"

        /** An extra: the card to open at; [COMPUTER] scrolls to the computer's and focuses its address. */
        const val CARD = "io.github.danielhp95.caracole.CARD"
        const val COMPUTER = "computer"

        private const val NOTIFY = 2
        /** Android's question to notify, asked before a sheet opens ([alone]). */
        private const val NOTIFY_THEN_SHEET = 3
        private const val WAITING = "waiting"
        private const val FOLLOW_MS = 400L
        private const val EXPORT = "export"
        private const val IMPORT = "import"
    }
}
