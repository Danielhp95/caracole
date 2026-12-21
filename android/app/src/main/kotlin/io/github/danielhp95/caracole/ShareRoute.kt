package io.github.danielhp95.caracole

/**
 * Where a share's answer goes, the first that takes it: the share's own screen ([SCREEN]: ShareActivity, while it
 * shows); closed before the answer came, the library page in front ([PAGE], PageMessages); else a notification
 * ([NOTIFICATION], Notifications.shared, false where notifications are refused); else [KEPT] for the library page's
 * next showing ([PageMessages.keep]). Never nowhere: the Journal says it too.
 */
enum class ShareRoute {
    SCREEN, PAGE, NOTIFICATION, KEPT;

    companion object {
        fun of(answer: ShareAnswer, onScreen: (ShareAnswer) -> Boolean, onPage: (PageMessage) -> Boolean,
               notify: (ShareAnswer) -> Boolean): ShareRoute = when {
            onScreen(answer) -> SCREEN
            onPage(answer.message()) -> PAGE
            notify(answer) -> NOTIFICATION
            else -> {
                PageMessages.keep(answer.message())
                KEPT
            }
        }
    }
}
