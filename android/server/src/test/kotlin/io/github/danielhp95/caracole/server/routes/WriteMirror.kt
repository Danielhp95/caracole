package io.github.danielhp95.caracole.server.routes

import io.github.danielhp95.caracole.core.json.Canonical
import io.github.danielhp95.caracole.viewer.render.PagesDesign
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put
import java.io.File
import java.net.URLEncoder

/** A mirror's files in [dir], as a sync leaves the computer's pages on the phone: a manifest that lists [path] under
 * [unit], made at the unit's [digest], and its blob. */
internal fun writeMirror(dir: File, path: String, unit: String, digest: String = "0".repeat(64)) {
    val bytes = "<!doctype html><meta name=\"caracole-pages\" content=\"${PagesDesign.VERSION}\">".toByteArray()
    val sha = Canonical.sha256Hex(bytes)
    File(dir, "blobs").apply { mkdirs() }.resolve(sha).writeBytes(bytes)
    val entry = buildJsonObject {
        put("path", path); put("url", "/" + path.split('/').joinToString("/") { URLEncoder.encode(it, Charsets.UTF_8).replace("+", "%20") })
        put("size", bytes.size); put("sha256", sha)
        put("type", "text/html; charset=utf-8"); put("headers", buildJsonObject {}); put("unit", unit)
        put("digest", digest)
    }
    File(dir, "manifest.json").writeText(buildJsonObject {
        put("format", 1); put("start", path); put("files", JsonArray(listOf(entry))); put("skipped", JsonArray(emptyList()))
    }.toString())
}
