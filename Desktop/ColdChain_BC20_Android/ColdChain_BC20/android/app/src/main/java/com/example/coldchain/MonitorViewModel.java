package com.example.coldchain;
import android.app.Application;
import android.os.Handler;
import android.os.Looper;
import androidx.annotation.NonNull;
import androidx.lifecycle.AndroidViewModel;
import androidx.lifecycle.MutableLiveData;
import retrofit2.Call;
import retrofit2.Callback;
import retrofit2.Response;
import java.util.List;

public final class MonitorViewModel extends AndroidViewModel {
    final MutableLiveData<Boolean> logged=new MutableLiveData<>(false);
    final MutableLiveData<String> status=new MutableLiveData<>("请登录");
    final MutableLiveData<Models.Dashboard> dashboard=new MutableLiveData<>();
    final MutableLiveData<Boolean> fresh=new MutableLiveData<>(false);
    final MutableLiveData<List<Models.Reading>> history=new MutableLiveData<>();
    final MutableLiveData<String> action=new MutableLiveData<>();
    private final Handler handler=new Handler(Looper.getMainLooper());
    private Repository repo;
    private Call<?> loginCall,poll,operation;
    private boolean visible=false;
    private int generation=0;
    private final Runnable timer=this::refresh;
    public MonitorViewModel(@NonNull Application a){super(a);}
    void login(String base,String user,String password){
        if(loginCall!=null) return;
        try{repo=new Repository(getApplication(),base.trim(),user);}catch(Exception e){status.setValue("服务器地址格式错误");return;}
        Repository r=repo; int g=++generation; status.setValue("正在登录…");
        Call<Models.Token> c=r.api.login(new Models.Login(user,password)); loginCall=c;
        c.enqueue(new Callback<Models.Token>(){
            public void onResponse(Call<Models.Token> call,Response<Models.Token> res){if(g!=generation)return;loginCall=null;if(res.isSuccessful()&&res.body()!=null&&res.body().token!=null){r.token=res.body().token;fresh.setValue(false);dashboard.setValue(r.cache());logged.setValue(true);refresh();}else status.setValue("登录失败 HTTP "+res.code());}
            public void onFailure(Call<Models.Token> call,Throwable t){if(g!=generation)return;loginCall=null;status.setValue("登录连接失败："+t.getClass().getSimpleName());}
        });
    }
    void start(){visible=true;refresh();}
    void stop(){visible=false;fresh.setValue(false);handler.removeCallbacks(timer);Call<?> old=poll;poll=null;if(old!=null)old.cancel();}
    void refresh(){
        if(!visible||!Boolean.TRUE.equals(logged.getValue())||poll!=null)return;
        handler.removeCallbacks(timer); Repository r=repo; int g=generation;
        Call<Models.Dashboard> c=r.api.dashboard();poll=c;
        c.enqueue(new Callback<Models.Dashboard>(){
            public void onResponse(Call<Models.Dashboard> call,Response<Models.Dashboard> res){if(g!=generation||poll!=call)return;poll=null;if(res.code()==401){logout();status.setValue("登录已过期，请重新登录");return;}if(res.isSuccessful()&&res.body()!=null){r.save(res.body());fresh.setValue(true);dashboard.setValue(res.body());status.setValue("服务器连接正常 · 每3秒刷新");}else{fresh.setValue(false);status.setValue("请求失败 HTTP "+res.code()+" · 缓存数据");}schedule();}
            public void onFailure(Call<Models.Dashboard> call,Throwable t){if(g!=generation||poll!=call)return;poll=null;fresh.setValue(false);status.setValue("网络异常 · 缓存数据（非实时）");schedule();}
        });
    }
    private void schedule(){if(visible)handler.postDelayed(timer,3000);}
    void logout(){
        generation++; stop(); if(loginCall!=null)loginCall.cancel();loginCall=null;if(operation!=null)operation.cancel();operation=null;
        Repository r=repo;repo=null;if(r!=null&&!r.token.isEmpty()){r.api.logout().enqueue(new Callback<Models.Result>(){public void onResponse(Call<Models.Result> c,Response<Models.Result> x){}public void onFailure(Call<Models.Result> c,Throwable t){}});}
        dashboard.setValue(null);history.setValue(null);fresh.setValue(false);logged.setValue(false);status.setValue("已退出，请登录");
    }
    void history(String id){if(repo==null||operation!=null)return;int g=generation;Call<List<Models.Reading>> c=repo.api.history(id,100);operation=c;c.enqueue(new Callback<List<Models.Reading>>(){public void onResponse(Call<List<Models.Reading>> call,Response<List<Models.Reading>> r){if(g!=generation)return;operation=null;if(r.isSuccessful()&&r.body()!=null)history.setValue(r.body());else action.setValue("历史查询失败 HTTP "+r.code());}public void onFailure(Call<List<Models.Reading>> call,Throwable t){if(g!=generation)return;operation=null;action.setValue("历史查询网络异常");}});}
    void clearHistory(){history.setValue(null);}
    void ack(long id){if(repo!=null)mutate(repo.api.acknowledge(id));}
    void threshold(String id,Models.Threshold p){if(repo!=null)mutate(repo.api.threshold(id,p));}
    private void mutate(Call<Models.Result> c){if(operation!=null){action.setValue("请等待当前操作完成");return;}operation=c;int g=generation;c.enqueue(new Callback<Models.Result>(){public void onResponse(Call<Models.Result> call,Response<Models.Result> r){if(g!=generation)return;operation=null;action.setValue(r.isSuccessful()?"操作成功":"操作失败 HTTP "+r.code());refresh();}public void onFailure(Call<Models.Result> call,Throwable t){if(g!=generation)return;operation=null;action.setValue("操作失败：网络异常");}});}
    @Override protected void onCleared(){generation++;stop();if(loginCall!=null)loginCall.cancel();if(operation!=null)operation.cancel();super.onCleared();}
}
