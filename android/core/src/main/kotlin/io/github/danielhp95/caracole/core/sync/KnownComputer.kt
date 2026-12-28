package io.github.danielhp95.caracole.core.sync

import io.github.danielhp95.caracole.core.db.Db
import io.github.danielhp95.caracole.core.py.Py
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive

/**
 * What the phone keeps of the computer it syncs with beside its settings (docs/superpowers/specs/2026-12-04-one-version-
 * shown.md): its library's name and its caracole's version (GET /api/peer/state's `name` and `caracole`), as a sync's
 * agree stage read them, with the address it read them at: kv [KV], `{"address", "name", "caracole"}` (`caracole`
 * null for a state that names none, an older caracole's: PeerState's "?"), replacing the last, in the agree's write
 * as [SyncEngine.takeSettings]. Settings says it in the computer's card ("Desk · caracole 0.9.9") while the address
 * typed is that one ([at]): an address changed forgets it. A restore keeps it (OwnRecords), as `phone:settings`.
 * Nothing compares two versions here.
 */
object KnownComputer {
    const val KV = "phone:computer"

    /** The computer's [name] and its caracole's [version] (null: its state named none). */
    data class Known(val name: String, val version: String?) {
        /** The computer's card's line: "Desk · caracole 0.9.9", "Desk · an older caracole". */
        fun line(): String = "$name · " + (version?.let { "caracole $it" } ?: "an older caracole")
    }

    /** What [state] says of the computer. */
    fun of(state: PeerState): Known =
        Known(state.name, state.caracole.takeIf { Py.strip(it).isNotEmpty() && it != UNNAMED })

    /** [of] [state], read at [address] (a [SyncEngine.peerAddress]), kept. */
    fun take(db: Db, address: String, state: PeerState) {
        val computer = of(state)
        db.kvSetJson(KV, JsonObject(linkedMapOf(
            "address" to JsonPrimitive(address), "name" to JsonPrimitive(computer.name),
            "caracole" to (computer.version?.let(::JsonPrimitive) ?: JsonNull),
        )))
    }

    /** What the last sync learned of the computer at [typed] (an address as typed, read as peer_address reads it);
     * null for none, another address, or one that isn't an address. */
    fun at(db: Db, typed: String): Known? {
        val address = runCatching { SyncEngine.peerAddress(Py.strip(typed)) }.getOrNull() ?: return null
        return kept(db)?.takeIf { text(it, "address") == address }?.let(::known)
    }

    /** What the last sync learned of the computer it was with, wherever that one is now: its network may have given it
     * another address since. Null before any. */
    fun last(db: Db): Known? = kept(db)?.let(::known)

    private fun kept(db: Db): JsonObject? = runCatching { db.kvGetJson(KV) }.getOrNull() as? JsonObject

    private fun known(kept: JsonObject): Known? =
        text(kept, "name")?.let { name -> Known(name, text(kept, "caracole")?.takeIf { Py.strip(it).isNotEmpty() }) }

    private fun text(kept: JsonObject, name: String): String? = (kept[name] as? JsonPrimitive)?.takeIf { it.isString }?.content

    /** PeerState's version for a state that names none. */
    private const val UNNAMED = "?"
}
