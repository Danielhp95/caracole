package io.github.danielhp95.caracole.server.http

/** What the App says in a route's answer in place of the ports' words (the phone's own, PhoneWords): [said] gives
 * [body], a JSON answer or an HTML page ([html]) as written, back in those words, byte for byte the same elsewhere. */
fun interface Words {
    fun said(body: String, html: Boolean): String
}
