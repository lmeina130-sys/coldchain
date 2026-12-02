package com.example.coldchain;
import java.util.List;
import java.util.ArrayList;

final class Models {
    static class Login { String username,password; Login(String u,String p){username=u;password=p;} }
    static class Token { String token; }
    static class Result { boolean ok; }
    static class Dashboard { List<Device> devices=new ArrayList<>(); List<Alarm> alarms=new ArrayList<>(); long server_time; }
    static class Device { String id; long last_seen,sample_time; Double temperature,humidity,latitude,longitude; Long packet_id; boolean online,stale; double temp_min,temp_max,hum_min,hum_max; }
    static class Reading { String device_id,message_id; long sample_time,received_at; double temperature,humidity; Double latitude,longitude; Long packet_id; }
    static class Alarm { long id,opened_at; Long closed_at; int acknowledged; String device_id,kind,detail; }
    static class Threshold { double temp_min,temp_max,hum_min,hum_max; Threshold(double a,double b,double c,double d){temp_min=a;temp_max=b;hum_min=c;hum_max=d;} }
}
