package io.github.danielhp95.caracole.viewer.handpan

import io.github.danielhp95.caracole.viewer.ViewerData
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive

/**
 * viewer/handpan.py's page side: the pans the page's static block carries ([staticData]: `winds.pans`, each pan by its
 * id, `{"name", "ding", "fields": [[note, angle, distance], …]}`, every number an integer, the distance in hundredths
 * of the shell's radius) and a pan's name ([name]: "D Kurd 10"), from caracole/viewer/handpan.json, which
 * tests/test_conformance_viewer_shapes.py writes of handpan.py's `PANS`. The table is handed on as it is read: no
 * number is read as a Double or written again, so the page's bytes are Python's.
 */
object Handpan {
    private val json: JsonObject by lazy { ViewerData.table("handpan") }

    /** static_data: the page's static block's `winds.pans`. */
    fun staticData(): JsonObject = json.getValue("PANS").jsonObject

    /** The name of the pan [id] names ("d-kurd-10": "D Kurd 10"). */
    fun name(id: String): String = staticData().getValue(id).jsonObject.getValue("name").jsonPrimitive.content
}
