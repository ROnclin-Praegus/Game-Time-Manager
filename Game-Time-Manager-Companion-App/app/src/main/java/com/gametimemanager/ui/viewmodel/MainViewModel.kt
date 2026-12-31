package com.gametimemanager.ui.viewmodel

import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import androidx.lifecycle.viewModelScope
import com.gametimemanager.data.AppSettings
import com.gametimemanager.data.Library
import com.gametimemanager.data.OpenTimer
import com.gametimemanager.data.Session
import com.gametimemanager.data.SessionRepository
import com.gametimemanager.data.SettingsRepository
import com.gametimemanager.data.ThemeMode
import com.gametimemanager.data.WindowsStatus
import com.gametimemanager.data.cleanName
import com.gametimemanager.data.cleanTags
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.launch

data class Notice(val text: String, val isError: Boolean = false)

class MainViewModel(
    private val sessions: SessionRepository,
    private val settingsRepository: SettingsRepository
) : ViewModel() {

    /** Null until the settings are read, so the app does not start in the wrong theme. */
    val settings: StateFlow<AppSettings?> =
        settingsRepository.settingsFlow.stateIn(viewModelScope, SharingStarted.Eagerly, null)

    val waiting: StateFlow<List<Session>> =
        sessions.waiting.stateIn(viewModelScope, SharingStarted.Eagerly, emptyList())

    val library: StateFlow<Library> =
        settingsRepository.libraryFlow.stateIn(viewModelScope, SharingStarted.Eagerly, Library())

    private val _timer = MutableStateFlow<OpenTimer?>(null)
    val timer: StateFlow<OpenTimer?> = _timer.asStateFlow()

    /** The timer before this one; its game and tags are filled in for the next. */
    var previous: OpenTimer? = null
        private set

    private val _status = MutableStateFlow(WindowsStatus.UNKNOWN)
    val status: StateFlow<WindowsStatus> = _status.asStateFlow()

    private val _refused = MutableStateFlow<Set<String>>(emptySet())
    val refused: StateFlow<Set<String>> = _refused.asStateFlow()

    private val _busy = MutableStateFlow(false)
    val busy: StateFlow<Boolean> = _busy.asStateFlow()

    private val _notice = MutableStateFlow<Notice?>(null)
    val notice: StateFlow<Notice?> = _notice.asStateFlow()

    init {
        viewModelScope.launch {
            val stored = settingsRepository.openTimer()
            if (_timer.value == null) _timer.value = stored
        }
    }

    // --- Timer ---
    private fun setTimer(timer: OpenTimer?) {
        _timer.value = timer
        viewModelScope.launch { settingsRepository.saveOpenTimer(timer) }
    }

    fun start(game: String, tags: String) =
        setTimer(OpenTimer(cleanName(game), cleanTags(tags), System.currentTimeMillis()))

    fun resume() = setTimer(_timer.value?.resume(System.currentTimeMillis()))

    fun pause() = setTimer(_timer.value?.pause(System.currentTimeMillis()))

    fun discard() {
        previous = _timer.value
        setTimer(null)
        _notice.value = Notice("Timer discarded.")
    }

    fun save() {
        val timer = _timer.value?.pause(System.currentTimeMillis()) ?: return
        setTimer(timer)
        viewModelScope.launch {
            sessions.add(timer.toSession())
            previous = timer
            setTimer(null)
            _notice.value = Notice("Session saved.")
            sync()
        }
    }

    // --- Waiting sessions ---
    fun delete(gone: List<Session>) {
        viewModelScope.launch { sessions.delete(gone) }
    }

    /** Looks whether the Windows app is active and, if so, sends what waits. Reports a problem only when [asked]. */
    fun sync(asked: Boolean = false) {
        if (_busy.value) return
        _busy.value = true
        viewModelScope.launch {
            try {
                val connection = settingsRepository.settingsFlow.first()
                if (!connection.complete) {
                    _status.value = WindowsStatus.UNKNOWN
                    if (asked) _notice.value = Notice("Fill in the address and the key first.", true)
                    return@launch
                }
                _status.value = sessions.status(connection.address, connection.key)
                if (_status.value == WindowsStatus.ACTIVE) {
                    send(connection, asked)
                    sessions.library(connection.address, connection.key)?.let { settingsRepository.saveLibrary(it) }
                } else if (asked) {
                    _notice.value = Notice(
                        if (_status.value == WindowsStatus.WRONG_KEY) "Windows refused the key."
                        else "The Windows app does not answer.", true
                    )
                }
            } finally {
                _busy.value = false
            }
        }
    }

    private suspend fun send(connection: AppSettings, asked: Boolean) {
        val count = sessions.waiting.first().size
        if (count == 0) {
            if (asked) _notice.value = Notice("Connected to the Windows app.")
            return
        }
        sessions.send(connection.address, connection.key).onSuccess { (sent, refused) ->
            _refused.value = refused
            if (sent > 0) _notice.value = Notice("Sent $sent session${if (sent == 1) "" else "s"} to Windows.")
            else if (asked) _notice.value = Notice("Windows did not accept these sessions.", true)
        }.onFailure {
            if (asked) _notice.value = Notice("Sending failed: ${it.localizedMessage}", true)
        }
    }

    // --- Settings ---
    fun connect(address: String, key: String) {
        viewModelScope.launch {
            settingsRepository.saveConnection(address, key)
            sync(asked = true)
        }
    }

    fun setTheme(theme: ThemeMode) {
        viewModelScope.launch { settingsRepository.saveTheme(theme) }
    }

    fun clearNotice() {
        _notice.value = null
    }
}

class MainViewModelFactory(
    private val sessions: SessionRepository,
    private val settingsRepository: SettingsRepository
) : ViewModelProvider.Factory {
    override fun <T : ViewModel> create(modelClass: Class<T>): T {
        if (modelClass.isAssignableFrom(MainViewModel::class.java)) {
            @Suppress("UNCHECKED_CAST")
            return MainViewModel(sessions, settingsRepository) as T
        }
        throw IllegalArgumentException("Unknown ViewModel class")
    }
}
