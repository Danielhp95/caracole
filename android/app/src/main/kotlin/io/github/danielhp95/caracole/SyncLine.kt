package io.github.danielhp95.caracole

/**
 * The library screen's line under its bar, for a sync: nothing while one runs (the owner's ask of 2026-12-01: "remove
 * the 'syncing with computer' that shows up on the phone upon syncing. It takes too much text on the screen"; a pull's
 * spinner and the sync sheet say it runs), then what it came to ([Outcome.text]: "Up to date: 1 taken", "2 changed on
 * both sides: tap Sync to choose", why it failed) for [SHOW_ENDED_MS] after its end.
 */
object SyncLine {
    const val SHOW_ENDED_MS = 5_000L

    /** The line's words for [state] at [now] (ms since the epoch), or null for no line. */
    fun text(state: SyncState, now: Long): String? = when (state) {
        SyncState.Idle, is SyncState.Running -> null
        is SyncState.Ended -> state.outcome.text.takeIf { now - state.outcome.at <= SHOW_ENDED_MS }
    }
}
