package com.gametimemanager.data

import androidx.room.Dao
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

@Dao
interface SessionDao {
    @Query("SELECT * FROM sessions ORDER BY rowid DESC")
    fun all(): Flow<List<Session>>

    @Insert(onConflict = OnConflictStrategy.IGNORE)
    suspend fun insert(session: Session)

    @Query("DELETE FROM sessions WHERE id IN (:ids)")
    suspend fun delete(ids: List<String>)
}
