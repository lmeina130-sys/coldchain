package com.example.coldchain;
import android.content.Context;
import android.content.SharedPreferences;
import com.google.gson.Gson;
import java.util.concurrent.TimeUnit;
import okhttp3.OkHttpClient;
import retrofit2.Retrofit;
import retrofit2.converter.gson.GsonConverterFactory;

final class Repository {
    final Api api;
    final Gson gson=new Gson();
    final SharedPreferences prefs;
    final String cacheKey;
    volatile String token="";
    Repository(Context context,String base,String user){
        if(!base.endsWith("/")) base+="/";
        cacheKey="snapshot:"+base+":"+user;
        prefs=context.getSharedPreferences("coldchain",Context.MODE_PRIVATE);
        OkHttpClient client=new OkHttpClient.Builder().connectTimeout(3,TimeUnit.SECONDS).readTimeout(5,TimeUnit.SECONDS).callTimeout(8,TimeUnit.SECONDS)
            .addInterceptor(chain->{String t=token;return chain.proceed(t.isEmpty()?chain.request():chain.request().newBuilder().header("Authorization","Bearer "+t).build());}).build();
        api=new Retrofit.Builder().baseUrl(base).client(client).addConverterFactory(GsonConverterFactory.create(gson)).build().create(Api.class);
    }
    void save(Models.Dashboard d){prefs.edit().putString(cacheKey,gson.toJson(d)).apply();}
    Models.Dashboard cache(){try{return gson.fromJson(prefs.getString(cacheKey,"null"),Models.Dashboard.class);}catch(Exception e){return null;}}
}
