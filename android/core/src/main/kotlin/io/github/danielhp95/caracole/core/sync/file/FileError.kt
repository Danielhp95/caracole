package io.github.danielhp95.caracole.core.sync.file

/**
 * peer_file.FileError on the phone: a `.caracole` file refused, or one that can't be written, said in the owner's
 * words, the same on both sides (the sync redesign's §3.3).
 */
class FileError(message: String) : Exception(message) {
    companion object {
        const val NOT_A_FILE =
            "That isn't a file caracole exported: a .caracole file, or site catalogues from caracole index export."
        const val OWN_EXPORT = "That file is this library's own export: a library takes nothing from itself. " +
            "caracole backup keeps copies of the computer's database to go back to."

        /** Why a song is left out of an export (Made.left). */
        const val CHANGED = "a file it keeps changed, or is gone, since caracole kept it"
        const val TOO_BIG = "a file it keeps is bigger than a file carries (64 MiB)"

        /** peer_file.OTHER_KEYS: a file of a caracole whose songs are keyed by other rules (its manifest's
         * `key_version`, Units.otherKeys). */
        const val OTHER_KEYS = "That file's caracole and this one name songs by different rules: update both to " +
            "the same version, then export it again."

        fun otherFormat(format: String) =
            "That file was made by another version of caracole (format $format): export it again with this one."

        fun older(name: String, day: String) = "Nothing in this file is newer than your sync with $name on $day."

        fun unreadable(why: String) = "That file can't be read whole ($why): export it again."
    }
}
