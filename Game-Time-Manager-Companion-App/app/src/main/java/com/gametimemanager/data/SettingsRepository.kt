package com.gametimemanager.data

import android.content.Context
import androidx.datastore.core.DataStore
import androidx.datastore.preferences.core.Preferences
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.stringPreferencesKey
import androidx.datastore.preferences.preferencesDataStore
import com.google.gson.Gson
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.map

private val Context.dataStore: DataStore<Preferences> by preferencesDataStore(name = "app_settings")

enum class ThemeMode(val title: String) { DARK("Dark"), LIGHT("Light"), SYSTEM("System") }

data class AppSettings(
    val address: String = "",
    val key: String = "",
    val theme: ThemeMode = ThemeMode.DARK
) {
    val complete get() = address.isNotEmpty() && key.isNotEmpty()
}

/** Accepts "192.168.1.20:8080" as well as the full address. */
fun cleanAddress(text: String): String {
    val address = text.trim().trimEnd('/')
    return if (address.isEmpty() || "://" in address) address else "http://$address"
}

class SettingsRepository(private val context: Context) {

    companion object {
        val KEY_BASE_URL = stringPreferencesKey("base_url")
        val KEY_API_KEY = stringPreferencesKey("api_key")
        val KEY_THEME = stringPreferencesKey("theme")
        val KEY_LIBRARY = stringPreferencesKey("library")
        val KEY_OPEN_TIMER = stringPreferencesKey("open_timer")
    }

    val settingsFlow: Flow<AppSettings> = context.dataStore.data.map { preferences ->
        AppSettings(
            address = preferences[KEY_BASE_URL] ?: "",
            key = preferences[KEY_API_KEY] ?: "",
            theme = ThemeMode.entries.find { it.name == preferences[KEY_THEME] } ?: ThemeMode.DARK
        )
    }

    suspend fun saveConnection(address: String, key: String) {
        context.dataStore.edit { preferences ->
            preferences[KEY_BASE_URL] = cleanAddress(address)
            preferences[KEY_API_KEY] = key.trim()
        }
    }

    suspend fun saveTheme(theme: ThemeMode) {
        context.dataStore.edit { it[KEY_THEME] = theme.name }
    }

    /** The last lists from Windows, so there is a choice while Windows is off too. */
    val libraryFlow: Flow<Library> = context.dataStore.data.map { it[KEY_LIBRARY] }.distinctUntilChanged()
        .map { stored -> stored?.let { Gson().fromJson(it, Library::class.java) } ?: Library() }

    suspend fun saveLibrary(library: Library) {
        context.dataStore.edit { it[KEY_LIBRARY] = Gson().toJson(library) }
    }

    /** The open timer is kept here, because Android can close the app while a session runs. */
    suspend fun openTimer(): OpenTimer? =
        context.dataStore.data.first()[KEY_OPEN_TIMER]?.let { Gson().fromJson(it, OpenTimer::class.java) }

    suspend fun saveOpenTimer(timer: OpenTimer?) {
        context.dataStore.edit {
            if (timer == null) it.remove(KEY_OPEN_TIMER) else it[KEY_OPEN_TIMER] = Gson().toJson(timer)
        }
    }
}
