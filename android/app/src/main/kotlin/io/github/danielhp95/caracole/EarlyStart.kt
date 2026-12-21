package io.github.danielhp95.caracole

import android.content.Context
import io.github.danielhp95.caracole.core.db.Database
import io.github.danielhp95.caracole.server.Phone
import kotlinx.coroutines.CompletableDeferred

/**
 * The phone's caracole begun at the library screen's first line (MainActivity.onCreate), on a thread of its own, so
 * that it opens the database and starts the server while the screen makes its WebView: what the opening screen says
 * is told as it comes ([updating], [opened]), and the screen awaits [phone]. The start leaves what can wait for after
 * the first page (Caracole.phone's `later`, Caracole.afterDraw). A phone started already is there at once, nothing to
 * say. A start that failed fails [phone]; the screen's Try again begins another.
 */
internal class EarlyStart private constructor() {
    /** Whether the library is upgraded first (OpeningSteps.updating, read before the database opens); null when the
     * phone had started already, or another caller was starting it. */
    val updating = CompletableDeferred<Boolean?>()

    /** The database open: caracole's own server next. */
    val opened = CompletableDeferred<Unit>()

    /** The phone's caracole, its server listening. */
    val phone = CompletableDeferred<Phone>()

    companion object {
        fun begin(context: Context): EarlyStart {
            val early = EarlyStart()
            val app = context.applicationContext
            Caracole.started()?.let { started ->
                early.told(null)
                early.phone.complete(started)
                return early
            }
            Thread({
                try {
                    if (Caracole.started() == null) {
                        early.updating.complete(OpeningSteps.updating(Caracole.databaseFile(app), Database.SCHEMA_VERSION))
                    }
                    val phone = Caracole.phone(app, starting = { early.told(null) }, later = true)
                    early.told(null)
                    early.phone.complete(phone)
                } catch (e: Throwable) {
                    early.told(null)
                    early.phone.completeExceptionally(e)
                }
            }, "caracole-start").start()
            return early
        }
    }

    /** What the opening screen waits for, told: [updating] (when it isn't yet) and [opened]. */
    private fun told(updating: Boolean?) {
        this.updating.complete(updating)
        opened.complete(Unit)
    }
}
