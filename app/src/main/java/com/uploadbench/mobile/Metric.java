package com.uploadbench.mobile;
import java.util.Locale;

final class Metric {
    String platform,post,source; long time; Long views,likes,comments,shares;
    Metric(String p,String id,String src,long t,Long v,Long l,Long c,Long s){
        platform=p;post=id;source=src;time=t;views=v;likes=l;comments=c;shares=s;
    }
    String key(){return platform.toLowerCase(Locale.ROOT)+"|"+post;}
}
