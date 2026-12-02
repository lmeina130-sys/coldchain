package com.example.coldchain;
import android.view.*;
import android.widget.TextView;
import androidx.annotation.NonNull;
import androidx.recyclerview.widget.DiffUtil;
import androidx.recyclerview.widget.ListAdapter;
import androidx.recyclerview.widget.RecyclerView;
import java.util.Objects;

final class RowAdapter extends ListAdapter<RowAdapter.Row,RowAdapter.Holder> {
    static class Row { final String key,title,detail;final Runnable click;Row(String k,String t,String d,Runnable c){key=k;title=t;detail=d;click=c;} }
    RowAdapter(){super(new DiffUtil.ItemCallback<Row>(){public boolean areItemsTheSame(@NonNull Row a,@NonNull Row b){return a.key.equals(b.key);}public boolean areContentsTheSame(@NonNull Row a,@NonNull Row b){return Objects.equals(a.title,b.title)&&Objects.equals(a.detail,b.detail);}});}
    static class Holder extends RecyclerView.ViewHolder{TextView title,detail;Holder(View v){super(v);title=v.findViewById(R.id.title);detail=v.findViewById(R.id.detail);}}
    @NonNull @Override public Holder onCreateViewHolder(@NonNull ViewGroup p,int type){Holder h=new Holder(LayoutInflater.from(p.getContext()).inflate(R.layout.item_row,p,false));h.itemView.setOnClickListener(v->{int pos=h.getBindingAdapterPosition();if(pos!=RecyclerView.NO_POSITION)getItem(pos).click.run();});return h;}
    @Override public void onBindViewHolder(@NonNull Holder h,int p){Row r=getItem(p);h.title.setText(r.title);h.detail.setText(r.detail);}
}
