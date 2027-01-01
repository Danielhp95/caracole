package io.github.danielhp95.caracole

import android.app.PendingIntent
import android.appwidget.AppWidgetManager
import android.appwidget.AppWidgetProvider
import android.content.Context
import android.content.Intent
import android.widget.RemoteViews

/**
 * The tuner's button on the home screen (res/xml/tuner_widget.xml, res/layout/tuner_widget.xml). The home screen draws
 * it, and a widget can't hear the microphone: a press opens the library screen at the phone's own tuner
 * ([AskedPage.TUNER]), as a share opens it at its page. It shows nothing that changes, so Android asks for it once, as
 * it is added, and again after a restart or an update of the app.
 */
class TunerWidget : AppWidgetProvider() {
    override fun onUpdate(context: Context, manager: AppWidgetManager, ids: IntArray) {
        val button = RemoteViews(context.packageName, R.layout.tuner_widget)
        button.setOnClickPendingIntent(android.R.id.background, PendingIntent.getActivity(context, PRESSED,
            Intent(context, MainActivity::class.java).putExtra(SharedLink.PAGE, AskedPage.TUNER)
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK),
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT))
        manager.updateAppWidget(ids, button)
    }

    private companion object {
        /** Its pending intent's request code, apart from the notifications' (their ids), which open the same screen. */
        const val PRESSED = 42
    }
}
