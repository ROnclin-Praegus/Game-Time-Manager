package com.gametimemanager.network

import com.gametimemanager.data.Library
import com.gametimemanager.data.Session
import retrofit2.Response
import retrofit2.http.Body
import retrofit2.http.GET
import retrofit2.http.Header
import retrofit2.http.POST

data class StatusReply(val status: String?)
data class SendReply(val saved: List<String>?)

interface GameTimeApiService {

    @GET("api/status")
    suspend fun status(@Header("Authorization") authorization: String): Response<StatusReply>

    @GET("api/library")
    suspend fun library(@Header("Authorization") authorization: String): Response<Library>

    @POST("api/time-entries")
    suspend fun sendSessions(
        @Header("Authorization") authorization: String,
        @Body sessions: List<Session>
    ): Response<SendReply>
}
