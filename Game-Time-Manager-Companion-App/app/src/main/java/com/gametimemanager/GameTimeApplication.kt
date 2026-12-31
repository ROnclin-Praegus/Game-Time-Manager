package com.gametimemanager

import android.app.Application
import com.gametimemanager.data.AppDatabase
import com.gametimemanager.data.SessionRepository
import com.gametimemanager.data.SettingsRepository

class GameTimeApplication : Application() {

    val database by lazy { AppDatabase.getDatabase(this) }
    val sessionRepository by lazy { SessionRepository(database.sessionDao()) }
    val settingsRepository by lazy { SettingsRepository(this) }
}
