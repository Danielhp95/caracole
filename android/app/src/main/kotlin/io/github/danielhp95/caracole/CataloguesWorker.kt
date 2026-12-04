package io.github.danielhp95.caracole

import android.content.Context
import android.util.Log
import androidx.work.Constraints
import androidx.work.CoroutineWorker
import androidx.work.ExistingPeriodicWorkPolicy
import androidx.work.NetworkType
import androidx.work.PeriodicWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.WorkerParameters
import io.github.danielhp95.caracole.server.Phone
import io.github.danielhp95.caracole.server.lookups.CataloguesCheck
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.util.concurrent.TimeUnit

/**
 * The weekly look for newer site catalogues (CataloguesCheck, the spec of 2026-12-04), as WorkManager work, as the
 * daily backup and YouTube's pass are: once a day on an unmetered network with the battery not low, it asks
 * CataloguesCheck to look, which asks nothing within 7 days of its last look (nor with the switch off, on a phone that
 * never downloaded the catalogues, before GitHub's time, on a metered network, or while a catalogues job waits or
 * runs). It is no job and queues none: one request at most, the release's listing, never the file. What it noted is
 * said in Settings and, once, on the library page (MainActivity); no notification.
 */
class CataloguesWorker(context: Context, params: WorkerParameters) : CoroutineWorker(context, params) {
    override suspend fun doWork(): Result {
        look(applicationContext, withContext(Dispatchers.IO) { Caracole.phone(applicationContext) })
        return Result.success()
    }

    companion object {
        /** The unique periodic work's name. */
        const val WORK = "catalogues-check"

        /** The phone's check, its GitHub the catalogues' job's (a test's), the network Android's (a test's), and how
         * fresh the phone's site indexes are as Settings says it (SiteCatalogues.read). */
        fun check(context: Context, phone: Phone): CataloguesCheck =
            CataloguesCheck(phone.parts, source = phone.catalogues.source, fresh = { SiteCatalogues.read(it)?.at },
                            metered = { Caracole.metered(context) })

        /** A look, what it came to logged; anything it throws (a bug, the database) logged too, never the app's end. */
        suspend fun look(context: Context, phone: Phone): CataloguesCheck.Looked? =
            guarded("the weekly look for newer site catalogues") { check(context, phone).look() }
                .onSuccess { Log.i("caracole", "the weekly look for newer site catalogues: $it") }
                .getOrNull()

        /** The daily work scheduled (KEEP) while the switch is on, else cancelled. */
        fun schedule(context: Context, phone: Phone = Caracole.phone(context)) {
            val manager = try {
                WorkManager.getInstance(context)
            } catch (_: IllegalStateException) {
                return  // WorkManager isn't there (a test's context)
            }
            if (!phone.parts.database.read(CataloguesCheck::on)) {
                manager.cancelUniqueWork(WORK)
                return
            }
            val constraints = Constraints.Builder()
                .setRequiredNetworkType(NetworkType.UNMETERED)
                .setRequiresBatteryNotLow(true)
                .build()
            val request = PeriodicWorkRequestBuilder<CataloguesWorker>(1, TimeUnit.DAYS).setConstraints(constraints).build()
            manager.enqueueUniquePeriodicWork(WORK, ExistingPeriodicWorkPolicy.KEEP, request)
        }
    }
}
