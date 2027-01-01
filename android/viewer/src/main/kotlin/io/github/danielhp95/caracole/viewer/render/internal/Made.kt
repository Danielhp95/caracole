package io.github.danielhp95.caracole.viewer.render.internal

/**
 * What a song's pages are made of that takes nothing but what it is asked with, no database and no file: its sheets'
 * texts and keys, what they play, its pages. Each answer is kept by all it was asked with, its key, which compares as
 * data does.
 *
 * A pass that only looks ahead ([looking]: it reads the song, on another thread, and writes nothing) asks for them, and
 * [work] makes them once its read is over. The song's own pass then reads the song as it is at its turn, as it would
 * alone, and takes from here each answer it asks for with the very same key; any other it works out itself. So a song
 * that changed meanwhile is drawn as it is now, and what failed ahead fails in the song's own pass, where it is said.
 */
internal class Made {
    /** An answer, which may be none. */
    class Answer<out T>(val value: T)

    private val found = HashMap<Any, Answer<*>>()
    private val asked = LinkedHashMap<Any, () -> Any?>()

    /** Whether the pass that asks only looks ahead. */
    var looking = false
        private set

    /** How many answers the song's own pass worked out itself. */
    var late = 0
        private set

    /** [make]'s answer for [key], worked out at once where it isn't here: what the rest of the pass is asked with. */
    fun <T> now(key: Any, make: () -> T): T = answer(key, make).value

    /** [make]'s answer for [key]; null while the pass looks ahead, for which [work] makes it. */
    fun <T> later(key: Any, make: () -> T): Answer<T>? {
        if (looking && key !in found) {
            asked[key] = make
            return null
        }
        return answer(key, make)
    }

    private fun <T> answer(key: Any, make: () -> T): Answer<T> {
        @Suppress("UNCHECKED_CAST") // a key names what it asks, and its parts what it is asked with
        found[key]?.let { return it as Answer<T> }
        val answer = Answer(make())
        if (looking) found[key] = answer else late++
        return answer
    }

    /** [pass] looking ahead. */
    fun look(pass: () -> Unit) {
        looking = true
        try {
            pass()
        } finally {
            looking = false
        }
    }

    /** What [look]'s pass asked for made, one after another, until [over]; what fails is left to the song's own pass. */
    fun work(over: () -> Boolean) {
        for ((key, make) in asked) {
            if (over()) break
            try {
                found[key] = Answer(make())
            } catch (_: Exception) {
            } catch (_: StackOverflowError) {
            }
        }
        asked.clear()
    }
}
