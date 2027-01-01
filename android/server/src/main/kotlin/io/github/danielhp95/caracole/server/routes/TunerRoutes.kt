package io.github.danielhp95.caracole.server.routes

import io.github.danielhp95.caracole.server.http.App
import io.github.danielhp95.caracole.server.http.Body
import io.github.danielhp95.caracole.server.http.GetAnswer
import io.github.danielhp95.caracole.server.http.LibraryName
import io.github.danielhp95.caracole.server.http.MessagePage
import io.github.danielhp95.caracole.server.http.Response
import io.github.danielhp95.caracole.server.http.Route
import io.github.danielhp95.caracole.server.http.RouteModule
import io.github.danielhp95.caracole.server.tuner.TunerPage

/**
 * web/tuner_routes.py on the phone: the tuner a sheet's bar opens ([TunerPage]), answered as caracole serve answers it
 * (vectors/web/tuner.jsonl).
 *
 *     GET /tuner    the page
 *
 * The same for everyone: nothing is read for it but the library's name ([libraryName]), and it asks the server for
 * nothing more. It is served in no sandbox, which no WebView gives the microphone, with its own policy.
 */
class TunerRoutes(private val libraryName: () -> LibraryName) : RouteModule {
    override val routes: List<Route> = listOf(
        Route("GET", "/tuner", "the tuner, which a sheet's bar opens", get = GetAnswer { tuner() }),
    )

    private fun tuner(): Response =
        Response(200, Body.Bytes(TunerPage.build(libraryName()).toByteArray(Charsets.UTF_8)),
                 mutableListOf("Content-Type" to MessagePage.HTML,
                               "Content-Security-Policy" to "${TunerPage.policy()}; ${App.FRAMES}"))
}
