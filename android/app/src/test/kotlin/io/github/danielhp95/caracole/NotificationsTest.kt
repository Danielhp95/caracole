package io.github.danielhp95.caracole

import android.app.NotificationManager
import org.junit.Test
import kotlin.test.assertFalse
import kotlin.test.assertTrue

/** Whether a notification reaches the owner: a share's answer posted where nobody sees it is kept for the library
 * page instead (ShareRoute). */
class NotificationsTest {
    @Test
    fun `a notification reaches the owner only with notifications on and its channel not blocked`() {
        assertTrue(Notifications.reaches(true, NotificationManager.IMPORTANCE_DEFAULT))
        assertTrue(Notifications.reaches(true, null))
        assertFalse(Notifications.reaches(false, NotificationManager.IMPORTANCE_DEFAULT))
        assertFalse(Notifications.reaches(true, NotificationManager.IMPORTANCE_NONE))
    }
}
