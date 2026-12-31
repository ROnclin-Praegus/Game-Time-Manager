package com.gametimemanager.data

import com.gametimemanager.network.GameTimeApiService
import com.gametimemanager.network.NetworkClient
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.first

enum class WindowsStatus { UNKNOWN, ACTIVE, OFFLINE, WRONG_KEY }

/** [refused]: ids that Windows did not confirm. */
data class SendResult(val sent: Int, val refused: Set<String>)

class SessionRepository(
    private val dao: SessionDao,
    private val api: (String) -> GameTimeApiService = NetworkClient::getApiService
) {
    val waiting: Flow<List<Session>> = dao.all()

    suspend fun add(session: Session) = dao.insert(session)

    suspend fun delete(sessions: List<Session>) = sessions.map { it.id }.chunked(BATCH).forEach { dao.delete(it) }

    /** Is the Windows app open, with its phone API switched on? */
    suspend fun status(address: String, key: String): WindowsStatus = try {
        val response = api(address).status("Bearer $key")
        when {
            response.code() == 401 -> WindowsStatus.WRONG_KEY
            response.isSuccessful && response.body()?.status == "ok" -> WindowsStatus.ACTIVE
            else -> WindowsStatus.OFFLINE
        }
    } catch (e: CancellationException) {
        throw e
    } catch (e: Exception) {
        WindowsStatus.OFFLINE
    }

    /**
     * Sends the waiting sessions, oldest first. Only a session that Windows confirms leaves the phone, so one that is
     * saved during the sending, refused, or cut off by a lost connection stays.
     */
    suspend fun send(address: String, key: String): Result<SendResult> = try {
        var sent = 0
        val refused = mutableSetOf<String>()
        for (batch in dao.all().first().reversed().chunked(BATCH)) {
            val response = api(address).sendSessions("Bearer $key", batch)
            if (!response.isSuccessful) error("Windows answered with error ${response.code()}")
            val saved = response.body()?.saved ?: error("The answer is not from Game Time Manager")
            val confirmed = batch.map { it.id }.filter(saved.toSet()::contains)
            refused += batch.map { it.id } - confirmed.toSet()
            dao.delete(confirmed)
            sent += confirmed.size
        }
        Result.success(SendResult(sent, refused))
    } catch (e: CancellationException) {
        throw e
    } catch (e: Exception) {
        Result.failure(e)
    }

    /** The current lists of the Windows app, or null when it does not give them, such as a version without them. */
    suspend fun library(address: String, key: String): Library? = try {
        api(address).library("Bearer $key").takeIf { it.isSuccessful }?.body()
    } catch (e: CancellationException) {
        throw e
    } catch (e: Exception) {
        null
    }

    private companion object {
        const val BATCH = 100 // stays below the 1 MB that Windows accepts in one request
    }
}
