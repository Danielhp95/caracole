package io.github.danielhp95.caracole

import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonPrimitive

/**
 * What the app says on the library page: a message at its foot (the page's `window.caracoleMessage.say(text, label,
 * href)`, message.js), [action] its one button's label and [href] where it leads (the page's `#song=12`, `#sheet=sync`,
 * `#tab=requests`, or an app link, `/app/…`), and with [done] a step of the Getting started card marked done
 * (`window.caracoleStart.done(name)`, "catalogues" or "computer"). The app has no JavaScript bridge: it runs [script]
 * through `evaluateJavascript`, each argument a JSON literal, so no text is spliced into the script unquoted.
 */
data class PageMessage(val text: String, val action: String? = null, val href: String? = null, val done: String? = null) {
    fun script(): String {
        val say = "window.caracoleMessage&&window.caracoleMessage.say(${json(text)},${json(action)},${json(href)});"
        return if (done == null) say else "$say window.caracoleStart&&window.caracoleStart.done(${json(done)});"
    }

    private fun json(value: String?): String = (if (value == null) JsonNull else JsonPrimitive(value)).toString()
}

/** Where a [PageMessage] goes: the library screen in front, while it shows the library page. */
object PageMessages {
    /** The resumed library screen's (MainActivity's `sayOnPage`), null while none is: true when it took a message. */
    @Volatile var taker: ((PageMessage) -> Boolean)? = null

    /** [message] said on the library page (on the main thread); false when no screen in front shows it. */
    fun offer(message: PageMessage): Boolean = taker?.invoke(message) ?: false
}
