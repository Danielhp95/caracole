package io.github.danielhp95.caracole

/**
 * An unattended sync's outcome as the message at the foot of the library page says it (the spec's 4.6, 9.5): its
 * words, and the one action it calls for ([Outcome.next]): Choose opens the sync sheet where it left changes on both
 * sides, Journal shows the Journal where a unit wasn't synced or its job failed, Settings opens Settings' computer
 * card where no address is typed, and Details opens it too where the sync found one side behind (Behind's sentence
 * after its outcome, and nothing else to do). A sync that went well marks the Getting started card's computer step done.
 */
object SyncMessage {
    fun of(outcome: Outcome): PageMessage {
        val (action, href) = when (outcome.next) {
            "choose" -> "Choose" to "#sheet=sync"
            "journal" -> "Journal" to "#tab=requests"
            "settings" -> "Settings" to "/app/settings?card=computer"
            "details" -> "Details" to "/app/settings?card=computer"
            else -> null to null
        }
        return PageMessage(outcome.text, action, href, done = if (outcome.ok) "computer" else null)
    }
}
