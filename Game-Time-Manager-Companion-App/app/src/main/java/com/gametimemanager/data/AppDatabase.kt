package com.gametimemanager.data

import android.content.Context
import androidx.room.Database
import androidx.room.Room
import androidx.room.RoomDatabase
import androidx.room.migration.Migration
import androidx.sqlite.db.SupportSQLiteDatabase

@Database(entities = [Session::class], version = 2, exportSchema = false)
abstract class AppDatabase : RoomDatabase() {
    abstract fun sessionDao(): SessionDao

    companion object {
        @Volatile
        private var INSTANCE: AppDatabase? = null

        fun getDatabase(context: Context): AppDatabase {
            return INSTANCE ?: synchronized(this) {
                val instance = Room.databaseBuilder(
                    context.applicationContext,
                    AppDatabase::class.java,
                    "game_time_manager_db"
                ).addMigrations(MIGRATION_1_2).build()
                INSTANCE = instance
                instance
            }
        }

        /** Keeps the sessions that still wait on the phone. */
        private val MIGRATION_1_2 = object : Migration(1, 2) {
            override fun migrate(db: SupportSQLiteDatabase) {
                db.execSQL(
                    "CREATE TABLE sessions (id TEXT NOT NULL PRIMARY KEY, game_name TEXT NOT NULL, tags TEXT NOT NULL, " +
                        "start_time TEXT NOT NULL, end_time TEXT NOT NULL, total_time TEXT NOT NULL)"
                )
                db.query(
                    "SELECT gameName, category, notes, durationMillis, timestamp FROM time_entries ORDER BY timestamp"
                ).use { old ->
                    while (old.moveToNext()) {
                        val s = fromVersion1(
                            old.getString(0), old.getString(1), old.getString(2), old.getLong(3), old.getLong(4)
                        )
                        db.execSQL(
                            "INSERT INTO sessions VALUES (?, ?, ?, ?, ?, ?)",
                            arrayOf(s.id, s.gameName, s.tags, s.startTime, s.endTime, s.totalTime)
                        )
                    }
                }
                db.execSQL("DROP TABLE time_entries")
            }
        }
    }
}
