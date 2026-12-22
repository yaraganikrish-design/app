package com.uploadbench.mobile;

import java.util.*;
/** Pure routing policy. Package names identify the official Android apps; actual intent support is checked on-device. */
final class PlatformRoute {
    enum Platform {
        YOUTUBE("YouTube","com.google.android.youtube","YT",0xffee4c4c),
        INSTAGRAM("Instagram","com.instagram.android","IG",0xffe976a8),
        FACEBOOK("Facebook","com.facebook.katana","f",0xff5c96ff),
        X("X","com.twitter.android","X",0xffeeeeee),
        LINKEDIN("LinkedIn","com.linkedin.android","in",0xff64a9e5),
        BLUESKY("Bluesky","xyz.blueskyweb.app","BS",0xff6eaeff),
        MASTODON("Mastodon","org.joinmastodon.android","M",0xffa39aff),
        THREADS("Threads","com.instagram.barcelona","@",0xffeeeeee),
        PINTEREST("Pinterest","com.pinterest","P",0xfff47682);
        final String label,pkg,mark;final int color;
        Platform(String label,String pkg,String mark,int color){this.label=label;this.pkg=pkg;this.mark=mark;this.color=color;}
    }
    static Platform get(String label){for(Platform p:Platform.values())if(p.label.equals(label))return p;throw new IllegalArgumentException("Unknown destination");}
    static String[] labels(){return Arrays.stream(Platform.values()).map(p->p.label).toArray(String[]::new);}
    static String validate(String label,List<String> types,String caption){
        Platform p=get(label);boolean video=false,image=false;
        for(String t:types){if(t==null)return "Unknown media type. Re-select your file.";if(t.startsWith("video/"))video=true;else if(t.startsWith("image/"))image=true;else return "Choose an image or video.";}
        if(types.isEmpty()&&(caption==null||caption.trim().isEmpty()))return "Add a caption or media first.";
        if(p==Platform.YOUTUBE&&(!video||image||types.size()!=1))return "Choose one video for YouTube sharing.";
        if((p==Platform.INSTAGRAM||p==Platform.PINTEREST)&&types.isEmpty())return "Choose media for "+p.label+".";
        if(video&&image)return "Share photos and videos separately for a reliable handoff.";
        return null;
    }
    static String mime(List<String> types){if(types.isEmpty())return "text/plain";String m=types.get(0);for(String t:types)if(!m.equals(t)){String a=m.split("/")[0],b=t.split("/")[0];m=a.equals(b)?a+"/*":"*/*";}return m;}
}
