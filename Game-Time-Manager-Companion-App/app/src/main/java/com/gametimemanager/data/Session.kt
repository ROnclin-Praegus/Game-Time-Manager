package com.gametimemanager.data

import androidx.room.ColumnInfo
import androidx.room.Entity
import androidx.room.PrimaryKey
import com.google.gson.annotations.SerializedName
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale
import java.util.UUID

/** The Windows app refuses a session with a longer text. */
const val MAX_TEXT = 500

/** A saved session that waits for the Windows app. The fields and formats are those of the Windows history table. */
@Entity(tableName = "sessions")
data class Session(
    @PrimaryKey
    @SerializedName("id")
    val id: String,

    @ColumnInfo(name = "game_name")
    @SerializedName("game_name")
    val gameName: String,

    @SerializedName("tags")
    val tags: String,

    @ColumnInfo(name = "start_time")
    @SerializedName("start_time")
    val startTime: String,

    @ColumnInfo(name = "end_time")
    @SerializedName("end_time")
    val endTime: String,

    @ColumnInfo(name = "total_time")
    @SerializedName("total_time")
    val totalTime: String
)

/** The session on the clock. Times are wall-clock milliseconds, so it also survives a restart of the phone. */
data class OpenTimer(
    val game: String,
    val tags: String,
    val started: Long,
    val ended: Long = started,
    val elapsed: Long = 0,
    val runningSince: Long? = started,
    val id: String = UUID.randomUUID().toString() // made here, so saving twice cannot give two sessions
) {
    val running get() = runningSince != null

    fun elapsedAt(now: Long) = elapsed + (runningSince?.let { (now - it).coerceAtLeast(0) } ?: 0)

    fun pause(now: Long) = if (running) copy(elapsed = elapsedAt(now), ended = now, runningSince = null) else this

    fun resume(now: Long) = if (running) this else copy(runningSince = now)

    /** Call it on a paused timer. */
    fun toSession() = Session(id, game, tags, formatStamp(started), formatStamp(ended), formatClock(elapsed))
}

/** Local time as DD/MM/YYYY HH:MM:SS. */
fun formatStamp(millis: Long): String = SimpleDateFormat("dd/MM/yyyy HH:mm:ss", Locale.ROOT).format(Date(millis))

/** HH:MM:SS.hh, always with hours. */
fun formatClock(millis: Long): String = String.format(
    Locale.ROOT, "%02d:%02d:%02d.%02d", millis / 3_600_000, millis / 60_000 % 60, millis / 1000 % 60, millis % 1000 / 10
)

fun cleanName(text: String) = text.trim().replace(Regex("\\s+"), " ").take(MAX_TEXT).trim()

fun cleanTags(text: String) = cleanName(
    splitTags(text).distinct().joinToString(", ")
).trimEnd(',')

/** A session of app version 1. The start is an estimate: only the time of saving and the duration were stored. */
fun fromVersion1(game: String, category: String, notes: String, duration: Long, savedAt: Long) = Session(
    id = UUID.randomUUID().toString(),
    gameName = cleanName(game),
    // "General" was the filler for an empty category. Windows has no notes, so a note is kept as one tag.
    tags = cleanTags(listOf(category.takeIf { it != "General" }.orEmpty(), notes.replace(',', ';')).joinToString(",")),
    startTime = formatStamp(savedAt - duration),
    endTime = formatStamp(savedAt),
    totalTime = formatClock(duration)
)
