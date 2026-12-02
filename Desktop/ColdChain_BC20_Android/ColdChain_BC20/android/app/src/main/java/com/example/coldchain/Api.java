package com.example.coldchain;
import java.util.List;
import retrofit2.Call;
import retrofit2.http.*;

interface Api {
    @POST("api/login") Call<Models.Token> login(@Body Models.Login request);
    @POST("api/logout") Call<Models.Result> logout();
    @GET("api/dashboard") Call<Models.Dashboard> dashboard();
    @GET("api/devices/{id}/history") Call<List<Models.Reading>> history(@Path("id") String id,@Query("limit") int limit);
    @PUT("api/devices/{id}/threshold") Call<Models.Result> threshold(@Path("id") String id,@Body Models.Threshold value);
    @PUT("api/alarms/{id}/ack") Call<Models.Result> acknowledge(@Path("id") long id);
}
