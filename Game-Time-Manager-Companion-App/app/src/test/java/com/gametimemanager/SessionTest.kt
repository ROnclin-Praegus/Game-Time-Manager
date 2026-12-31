package com.gametimemanager

import com.gametimemanager.data.Library
import com.gametimemanager.data.LibraryGame
import com.gametimemanager.data.OpenTimer
import com.gametimemanager.data.SendResult
import com.gametimemanager.data.Session
import com.gametimemanager.data.SessionDao
import com.gametimemanager.data.SessionRepository
import com.gametimemanager.data.cleanAddress
import com.gametimemanager.data.cleanTags
import com.gametimemanager.data.formatClock
import com.gametimemanager.data.fromVersion1
import com.gametimemanager.data.toggleTag
import com.gametimemanager.network.GameTimeApiService
import com.gametimemanager.network.SendReply
import com.gametimemanager.network.StatusReply
import com.google.gson.Gson
import com.google.gson.JsonParser
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.runBlocking
import okhttp3.ResponseBody.Companion.toResponseBody
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import retrofit2.Response
import java.io.IOException
import java.text.SimpleDateFormat
import java.util.Locale

class SessionTest {
    private val t0 = SimpleDateFormat("yyyy-MM-dd HH:mm:ss", Locale.ROOT).parse("2026-12-31 23:59:00")!!.time

    private class FakeDao(vararg start: Session) : SessionDao {
        val rows = MutableStateFlow(start.toList())
        override fun all() = rows
        override suspend fun insert(session: Session) { rows.value = listOf(session) + rows.value }
        override suspend fun delete(ids: List<String>) { rows.value = rows.value.filter { it.id !in ids } }
    }

    private fun api(answer: suspend (List<Session>) -> Response<SendReply>) = object : GameTimeApiService {
        override suspend fun status(authorization: String): Response<StatusReply> = throw IOException()
        override suspend fun library(authorization: String): Response<Library> =
            Response.error(404, "".toResponseBody())
        override suspend fun sendSessions(authorization: String, sessions: List<Session>) = answer(sessions)
    }

    private fun session(id: String) = Session(id, "Hades", "", "", "", "")

    @Test
    fun pausedTimeDoesNotCount() {
        val timer = OpenTimer("Hades", "Base game - any%", t0).pause(t0 + 60_000).resume(t0 + 3_600_000)
            .pause(t0 + 3_600_000 + 30_250)
        val saved = timer.toSession()
        assertEquals("31/12/2026 23:59:00", saved.startTime)
        assertEquals("01/01/2027 00:59:30", saved.endTime)
        assertEquals("00:01:30.25", saved.totalTime)
        assertEquals("100:00:00.00", formatClock(360_000_000))
    }

    @Test
    fun jsonHasTheWindowsFields() {
        val json = JsonParser.parseString(Gson().toJson(session("a"))).asJsonObject
        assertEquals(setOf("id", "game_name", "tags", "start_time", "end_time", "total_time"), json.keySet())
    }

    @Test
    fun textIsCleaned() {
        assertEquals("DLC 1 - any%, Co-op", cleanTags(" DLC 1 -  any%,,Co-op , Co-op"))
        assertTrue(cleanTags("ab,".repeat(400) + "x".repeat(900)).length <= 500)
        assertEquals("http://192.168.1.20:8080", cleanAddress(" 192.168.1.20:8080/ "))
    }

    @Test
    fun version1SessionIsKept() {
        val old = fromVersion1("Hades", "General", "Boss, second try", 90_000, t0)
        assertEquals("Boss; second try", old.tags)
        assertEquals("31/12/2026 23:57:30", old.startTime)
        assertEquals("00:01:30.00", old.totalTime)
        assertEquals("RPG", fromVersion1("Hades", "RPG", "", 1, t0).tags)
    }

    @Test
    fun onlyConfirmedSessionsLeaveThePhone() = runBlocking {
        val dao = FakeDao(session("refused"), session("ok"))
        val repository = SessionRepository(dao, {
            api { sent ->
                dao.insert(session("saved during the sending"))
                assertEquals(listOf("ok", "refused"), sent.map { it.id })
                Response.success(SendReply(listOf("ok", "saved during the sending")))
            }
        })
        assertEquals(SendResult(1, setOf("refused")), repository.send("", "").getOrThrow())
        assertEquals(listOf("saved during the sending", "refused"), dao.rows.value.map { it.id })
    }

    @Test
    fun dlcAndTagsComeFromTheLibrary() {
        val library = Library(listOf(LibraryGame("Elden Ring", listOf("Erdtree", "Nightreign")), LibraryGame("Hades")),
            listOf("Co-op", "DLC 2 - 100%"))
        assertEquals(listOf("Erdtree - any%", "Erdtree - 100%", "Nightreign - any%", "Nightreign - 100%"),
            library.dlcTags("Elden Ring "))
        assertEquals(emptyList<String>(), library.dlcTags("Hades"))
        assertEquals(listOf("Co-op"), library.generalTags)
        assertEquals(listOf("Elden Ring"), library.suggestions("ring"))
        assertEquals(emptyList<String>(), library.suggestions("Hades"))
        val tags = toggleTag("Co-op", "Nightreign - 100%")
        assertEquals("Co-op, Nightreign - 100%", tags)
        assertEquals("Nightreign - 100%", toggleTag(tags, "Co-op"))
        assertEquals("Co-op", library.withoutDlcTags("$tags, DLC 1 - any%", "Elden Ring"))
    }

    @Test
    fun olderWindowsVersionHasNoLibrary() = runBlocking {
        assertNull(SessionRepository(FakeDao(), { api { throw IOException() } }).library("", ""))
    }

    @Test
    fun nothingLeavesThePhoneWithoutAnAnswer() = runBlocking {
        val dao = FakeDao(session("a"))
        assertTrue(SessionRepository(dao, { api { throw IOException("cut off") } }).send("", "").isFailure)
        assertTrue(SessionRepository(dao, { api { Response.success(SendReply(null)) } }).send("", "").isFailure)
        assertEquals(1, dao.rows.value.size)
    }
}
