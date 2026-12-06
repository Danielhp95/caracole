package io.github.danielhp95.caracole.core.ireal.internal

import io.github.danielhp95.caracole.core.ireal.IRealTune
import io.github.danielhp95.caracole.core.py.Py
import io.github.danielhp95.caracole.core.py.PyUnicode
import io.github.danielhp95.caracole.core.py.PyUrl

/** ireal.parse_link: a chart link's tunes. */
internal object Links {
    private val SCHEMES = setOf("irealb", "irealbook")

    private fun words(s: String): String = Py.split(s).joinToString(" ")

    fun parseLink(href: String): List<IRealTune> {
        val sep = href.indexOf("://")
        if (sep < 0) return emptyList()
        val scheme = PyUnicode.lower(href.substring(0, sep))
        if (scheme !in SCHEMES) return emptyList()
        val parts = PyUrl.unquote(href.substring(sep + 3)).split("===").toMutableList()
        val playlist = if (parts.size > 1 && parts.last().count { it == '=' } < 5) parts.removeAt(parts.lastIndex) else ""
        val tunes = ArrayList<IRealTune>()
        for (part in parts) {
            val fields = part.split("=")
            val title: String
            val composer: String
            val style: String
            val key: String
            val music: String
            var tempo = ""
            if (scheme == "irealb" && fields.size >= 7) {
                title = fields[0]; composer = fields[1]; style = fields[3]; key = fields[4]; music = fields[6]
                if (fields.size > 8) tempo = fields[8]  // rest[1], the rest being the fields after the music
            } else if (scheme == "irealbook" && fields.size >= 6) {
                title = fields[0]; composer = fields[1]; style = fields[2]; key = fields[3]; music = fields[5]
            } else {
                continue
            }
            val named = words(title)
            if (named.isEmpty() || music.isEmpty()) continue
            val bpm = if (tempo.isNotEmpty() && tempo.length < 5 && tempo.all { it in '0'..'9' }) tempo.toInt() else 0
            tunes.add(IRealTune(named, words(composer), words(style), Py.strip(key), music, scheme, bpm, words(playlist)))
        }
        return tunes
    }
}
