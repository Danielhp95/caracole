package io.github.danielhp95.caracole

import java.net.URI
import java.net.URISyntaxException

/**
 * Which page of the library screen's WebView may have the phone's microphone: the tuner alone ([PAGE], the phone's own
 * page, which a sheet's bar opens), at the phone's server's own origin, and the microphone alone. Every other page is told
 * no, whatever Android has given the app: a sheet, whose text came from other sites, is in a sandbox and can't even ask.
 * MainActivity asks Android, the first time, where this says yes.
 */
internal object MicrophoneAsk {
    /** The tuner's path on the phone's server (the server's TunerRoutes). */
    const val PAGE = "/tuner"

    /** What a page asks the WebView for when it asks for the microphone (PermissionRequest.RESOURCE_AUDIO_CAPTURE). */
    const val MICROPHONE = "android.webkit.resource.AUDIO_CAPTURE"

    /** Whether [asking], the origin that asks for [resources] while the WebView shows [page], may have them; [origin] is
     * the phone's server's, null before it has started. */
    fun grants(asking: String?, page: String?, origin: String?, resources: List<String>): Boolean =
        origin != null && resources == listOf(MICROPHONE) && pathAt(asking, origin) != null && pathAt(page, origin) == PAGE

    /** [url]'s path at [origin] (scheme, host and port the same, no user named), else null. */
    private fun pathAt(url: String?, origin: String): String? = try {
        val u = URI(url.orEmpty())
        val o = URI(origin)
        if (u.scheme == o.scheme && u.host == o.host && u.port == o.port && u.rawUserInfo == null) u.path.orEmpty() else null
    } catch (e: URISyntaxException) {
        null
    }
}
