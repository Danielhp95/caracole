package io.github.danielhp95.caracole

/**
 * The page of the phone's server an intent asks the library screen to show (its extra [SharedLink.PAGE]): a share's
 * ([SharedLink.shown]), or the tuner ([TUNER]), which the home screen's button opens (TunerWidget). MainActivity is
 * exported, so any app can send it an intent: these pages are all one may ask for, the tuner with nothing after its path.
 */
internal object AskedPage {
    const val TUNER = MicrophoneAsk.PAGE

    /** [page] when an intent may ask for it, else null. */
    fun of(page: String?): String? = if (page == TUNER) page else SharedLink.shown(page)

    /** Whether [page] is the tuner and [url], what the WebView shows at the phone's server ([origin]), is it already,
     * whatever its sheet handed it in the fragment: it goes on listening, never loaded again. A share is a new one. */
    fun isOpen(page: String, url: String?, origin: String?): Boolean =
        page == TUNER && origin != null && url?.substringBefore('#') == origin + TUNER
}
