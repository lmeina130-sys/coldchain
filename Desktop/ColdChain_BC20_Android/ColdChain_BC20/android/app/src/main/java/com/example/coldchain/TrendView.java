package com.example.coldchain;
import android.content.Context;
import android.graphics.*;
import android.view.View;
import java.util.*;
final class TrendView extends View {
    final List<Models.Reading> data;final Paint paint=new Paint(Paint.ANTI_ALIAS_FLAG);
    TrendView(Context c,List<Models.Reading> r){super(c);data=new ArrayList<>(r);Collections.reverse(data);}
    @Override protected void onDraw(Canvas c){super.onDraw(c);if(data.isEmpty())return;float left=48,right=getWidth()-12,top=18,bottom=getHeight()-27;double lo=Double.POSITIVE_INFINITY,hi=Double.NEGATIVE_INFINITY;for(Models.Reading r:data){lo=Math.min(lo,r.temperature);hi=Math.max(hi,r.temperature);}if(hi-lo<1){hi+=.5;lo-=.5;}long start=data.get(0).sample_time,end=data.get(data.size()-1).sample_time;
        paint.setColor(0xffa0a9b3);paint.setStrokeWidth(1);paint.setTextSize(12*getResources().getDisplayMetrics().scaledDensity);for(int j=0;j<4;j++){float y=top+(bottom-top)*j/3;c.drawLine(left,y,right,y,paint);c.drawText(String.format(Locale.US,"%.1f",hi-(hi-lo)*j/3),0,y,paint);}paint.setColor(0xff087d76);paint.setStrokeWidth(3);float px=0,py=0;for(int i=0;i<data.size();i++){Models.Reading r=data.get(i);float x=left+(right-left)*(float)((r.sample_time-start)/(double)Math.max(1,end-start)),y=bottom-(bottom-top)*(float)((r.temperature-lo)/(hi-lo));if(i>0)c.drawLine(px,py,x,y,paint);c.drawCircle(x,y,2.5f,paint);px=x;py=y;}c.drawText("时间 →",Math.max(left,right-65),getHeight()-5,paint);}
}
