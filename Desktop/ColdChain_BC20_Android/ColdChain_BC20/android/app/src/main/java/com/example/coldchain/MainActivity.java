package com.example.coldchain;
import android.Manifest;
import android.app.*;
import android.content.pm.PackageManager;
import android.content.Intent;
import android.net.Uri;
import android.content.ClipboardManager;
import android.content.ClipData;
import android.os.Build;
import android.os.Bundle;
import android.view.View;
import android.widget.*;
import androidx.appcompat.app.AppCompatActivity;
import androidx.lifecycle.ViewModelProvider;
import androidx.recyclerview.widget.LinearLayoutManager;
import androidx.recyclerview.widget.RecyclerView;
import java.text.SimpleDateFormat;
import java.util.*;

public final class MainActivity extends AppCompatActivity {
    MonitorViewModel vm; RowAdapter adapter; TextView summary; EditText url,user,password; View loginPanel,content; boolean alarmTab=false;
    final SimpleDateFormat date=new SimpleDateFormat("MM-dd HH:mm:ss",Locale.getDefault());
    @Override public void onCreate(Bundle state){super.onCreate(state);setContentView(R.layout.activity_main);vm=new ViewModelProvider(this).get(MonitorViewModel.class);
        if(state!=null)alarmTab=state.getBoolean("alarmTab");
        summary=findViewById(R.id.summary);url=findViewById(R.id.server_url);user=findViewById(R.id.username);password=findViewById(R.id.password);loginPanel=findViewById(R.id.login_panel);content=findViewById(R.id.content);
        RecyclerView list=findViewById(R.id.list);list.setLayoutManager(new LinearLayoutManager(this));adapter=new RowAdapter();list.setAdapter(adapter);
        findViewById(R.id.login).setOnClickListener(v->{vm.start();vm.login(url.getText().toString(),user.getText().toString(),password.getText().toString());});
        findViewById(R.id.logout).setOnClickListener(v->{vm.logout();password.setText("");});findViewById(R.id.refresh).setOnClickListener(v->vm.refresh());
        findViewById(R.id.devices).setOnClickListener(v->{alarmTab=false;render();});findViewById(R.id.alarms).setOnClickListener(v->{alarmTab=true;render();});
        vm.logged.observe(this,logged->{loginPanel.setVisibility(logged?View.GONE:View.VISIBLE);content.setVisibility(logged?View.VISIBLE:View.GONE);if(logged){password.setText("");if(Build.VERSION.SDK_INT>=33&&checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS)!=PackageManager.PERMISSION_GRANTED&&!getPreferences(0).getBoolean("asked",false)){getPreferences(0).edit().putBoolean("asked",true).apply();requestPermissions(new String[]{Manifest.permission.POST_NOTIFICATIONS},5);}}});
        vm.status.observe(this,s->((TextView)findViewById(R.id.status)).setText(s));vm.fresh.observe(this,v->render());vm.dashboard.observe(this,d->{render();if(d!=null&&Boolean.TRUE.equals(vm.fresh.getValue()))notifyAlarms(d);});
        vm.history.observe(this,h->{if(h!=null){showHistory(h);vm.clearHistory();}});vm.action.observe(this,a->{if(a!=null){Toast.makeText(this,a,Toast.LENGTH_SHORT).show();vm.action.setValue(null);}});
        getSystemService(NotificationManager.class).createNotificationChannel(new NotificationChannel("alarm","冷链异常预警",NotificationManager.IMPORTANCE_HIGH));
    }
    @Override protected void onStart(){super.onStart();vm.start();}
    @Override protected void onStop(){vm.stop();super.onStop();}
    @Override protected void onSaveInstanceState(Bundle b){b.putBoolean("alarmTab",alarmTab);super.onSaveInstanceState(b);}
    String when(long x){return x<=0?"--":date.format(new Date(x));}
    String kind(String k){switch(k){case "temperature":return "温度异常";case "humidity":return "湿度异常";case "offline":return "设备离线";default:return k;}}
    String number(Double n,String unit){return n==null?"--":String.format(Locale.US,"%.1f%s",n,unit);}
    void render(){Models.Dashboard d=vm.dashboard.getValue();ArrayList<RowAdapter.Row> rows=new ArrayList<>();if(d==null){summary.setText("暂无监测数据");adapter.submitList(rows);return;}
        boolean fresh=Boolean.TRUE.equals(vm.fresh.getValue());int active=0;for(Models.Alarm a:d.alarms)if(a.closed_at==null)active++;
        summary.setText((alarmTab?"预警中心":"设备监测")+" | 设备 "+d.devices.size()+" | 活跃预警 "+active+"\n"+(fresh?"快照时间：":"离线缓存，非实时：")+when(d.server_time));
        if(alarmTab){for(Models.Alarm a:d.alarms)rows.add(new RowAdapter.Row("a"+a.id,kind(a.kind)+" · "+a.device_id,(a.closed_at==null?"未恢复":"已恢复")+" / "+(a.acknowledged==1?"已确认":"未确认")+"\n"+a.detail+"\n发生："+when(a.opened_at),()->{if(fresh)new AlertDialog.Builder(this).setTitle(kind(a.kind)).setMessage(a.detail).setPositiveButton("确认预警",(x,y)->vm.ack(a.id)).setNegativeButton("返回",null).show();}));}
        else {for(Models.Device x:d.devices)rows.add(new RowAdapter.Row("d"+x.id,x.id+" · "+(!fresh?"状态未知":!x.online?"离线":x.stale?"数据过时":"在线"),"温度 "+number(x.temperature," °C")+"    湿度 "+number(x.humidity," %")+"\n服务器接收："+when(x.sample_time)+"\n定位："+location(x.latitude,x.longitude)+" | 包号："+(x.packet_id==null?"--":x.packet_id)+"\n点击查看历史 / 定位 / 阈值",()->deviceOptions(x)));}
        adapter.submitList(rows);
    }
    String location(Double lat,Double lon){return lat==null||lon==null?"无有效定位":String.format(Locale.US,"%.6f, %.6f",lat,lon);}
    void deviceOptions(Models.Device d){new AlertDialog.Builder(this).setTitle(d.id).setItems(new String[]{"历史记录（最近100条）","预警阈值设置","查看 GNSS 位置"},(a,i)->{if(i==2){showLocation(d);return;}if(!Boolean.TRUE.equals(vm.fresh.getValue())){Toast.makeText(this,"网络异常，请恢复连接后操作",Toast.LENGTH_SHORT).show();return;}if(i==0)vm.history(d.id);else threshold(d);}).show();}
    void showLocation(Models.Device d){if(d.latitude==null||d.longitude==null){new AlertDialog.Builder(this).setTitle("暂无有效 GNSS 定位").setMessage("温湿度监测不依赖定位成功。请检查 BC20 天线与室外定位条件。").setPositiveButton("关闭",null).show();return;}
        String coords=location(d.latitude,d.longitude);String raw=String.format(Locale.US,"%.6f,%.6f",d.latitude,d.longitude);
        new AlertDialog.Builder(this).setTitle("GNSS 经纬度（WGS84）").setMessage(coords+"\n服务器接收："+when(d.sample_time)+"\n位置为最后一次数据中的坐标，不代表此刻位置。地图软件可能使用不同坐标系。")
          .setNeutralButton("复制坐标",(a,b)->{getSystemService(ClipboardManager.class).setPrimaryClip(ClipData.newPlainText("WGS84",raw));Toast.makeText(this,"已复制",Toast.LENGTH_SHORT).show();})
          .setPositiveButton("外部地图",(a,b)->{try{startActivity(new Intent(Intent.ACTION_VIEW,Uri.parse("geo:"+raw+"?q="+raw)));}catch(android.content.ActivityNotFoundException e){Toast.makeText(this,"没有可用地图应用，请复制坐标",Toast.LENGTH_LONG).show();}}).setNegativeButton("关闭",null).show();}
    void threshold(Models.Device d){LinearLayout box=new LinearLayout(this);box.setOrientation(LinearLayout.VERTICAL);box.setPadding(24,8,24,8);String[] labels={"最低温度","最高温度","最低湿度","最高湿度"};double[] vals={d.temp_min,d.temp_max,d.hum_min,d.hum_max};EditText[] edits=new EditText[4];for(int i=0;i<4;i++){TextView t=new TextView(this);t.setText(labels[i]);box.addView(t);edits[i]=new EditText(this);edits[i].setInputType(8194|4096);edits[i].setText(String.valueOf(vals[i]));box.addView(edits[i]);}
        AlertDialog dlg=new AlertDialog.Builder(this).setTitle("预警阈值").setView(box).setPositiveButton("保存",null).setNegativeButton("取消",null).create();dlg.setOnShowListener(q->dlg.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener(v->{try{double[] a=new double[4];for(int i=0;i<4;i++)a[i]=Double.parseDouble(edits[i].getText().toString());if(!(a[0]>=-80&&a[0]<a[1]&&a[1]<=100&&a[2]>=0&&a[2]<a[3]&&a[3]<=100))throw new IllegalArgumentException();vm.threshold(d.id,new Models.Threshold(a[0],a[1],a[2],a[3]));dlg.dismiss();}catch(Exception e){Toast.makeText(this,"请输入有效范围，下限必须小于上限",Toast.LENGTH_SHORT).show();}}));dlg.show();}
    void showHistory(List<Models.Reading> records){LinearLayout box=new LinearLayout(this);box.setOrientation(LinearLayout.VERTICAL);box.setPadding(16,8,16,8);if(!records.isEmpty()){TrendView graph=new TrendView(this,records);box.addView(graph,new LinearLayout.LayoutParams(-1,(int)(170*getResources().getDisplayMetrics().density)));}ScrollView scroll=new ScrollView(this);TextView text=new TextView(this);StringBuilder b=new StringBuilder();for(Models.Reading r:records)b.append(when(r.sample_time)).append("   ").append(number(r.temperature,"°C")).append("   ").append(number(r.humidity,"%")).append("  ").append(location(r.latitude,r.longitude)).append('\n');text.setText(b.length()==0?"暂无历史数据":b.toString());scroll.addView(text);box.addView(scroll,new LinearLayout.LayoutParams(-1,(int)(230*getResources().getDisplayMetrics().density)));new AlertDialog.Builder(this).setTitle("历史记录 · 温度趋势（接收时间）").setView(box).setPositiveButton("关闭",null).show();}
    void notifyAlarms(Models.Dashboard d){if(Build.VERSION.SDK_INT>=33&&checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS)!=PackageManager.PERMISSION_GRANTED)return;NotificationManager n=getSystemService(NotificationManager.class);if(!n.areNotificationsEnabled())return;String namespace=url.getText().toString()+":"+user.getText().toString();for(Models.Alarm a:d.alarms){if(a.closed_at!=null||a.acknowledged==1)continue;String k="notified:"+namespace+":"+a.id+":"+a.opened_at;if(getPreferences(0).getBoolean(k,false))continue;Notification notification=new Notification.Builder(this,"alarm").setSmallIcon(android.R.drawable.ic_dialog_alert).setContentTitle(kind(a.kind)+" · "+a.device_id).setContentText(a.detail).setAutoCancel(true).build();n.notify(k.hashCode(),notification);getPreferences(0).edit().putBoolean(k,true).apply();}}
}
