package com.uploadbench.mobile;
import java.util.*;
public class PlatformRouteTest {
    static int checks=0;
    static void check(boolean value,String label){checks++;if(!value)throw new AssertionError(label);}
    public static void main(String[] args){
        String[] packages={"com.google.android.youtube","com.instagram.android","com.facebook.katana","com.twitter.android","com.linkedin.android","xyz.blueskyweb.app","org.joinmastodon.android","com.instagram.barcelona","com.pinterest"};
        String[] names={"YouTube","Instagram","Facebook","X","LinkedIn","Bluesky","Mastodon","Threads","Pinterest"};
        check(Arrays.equals(names,PlatformRoute.labels()),"nine route names");
        for(int i=0;i<names.length;i++){String name=names[i];check(PlatformRoute.get(name).pkg.equals(packages[i]),name+" package");check(PlatformRoute.validate(name,Collections.emptyList(),"")!=null,name+" empty");check(PlatformRoute.validate(name,List.of("video/mp4"),"")==null,name+" local video validation");check(PlatformRoute.validate(name,List.of("application/pdf"),"x")!=null,name+" unsupported media");check(PlatformRoute.validate(name,List.of("image/png","video/mp4"),"x")!=null,name+" mixed media");boolean mediaRequired=Set.of("YouTube","Instagram","Pinterest").contains(name);check((PlatformRoute.validate(name,Collections.emptyList(),"caption")!=null)==mediaRequired,name+" local text rule");System.out.println("PASS (routing policy only): "+name);}
        check(PlatformRoute.validate("YouTube",List.of("image/png"),"x")!=null,"YouTube image only");check(PlatformRoute.validate("YouTube",List.of("video/mp4","video/mp4"),"")!=null,"YouTube multiple videos");check(PlatformRoute.mime(List.of("image/jpeg","image/png")).equals("image/*"),"image wildcard");check(PlatformRoute.mime(List.of("video/mp4")).equals("video/mp4"),"video MIME");check(PlatformRoute.mime(List.of()).equals("text/plain"),"text MIME");System.out.println("PASS: "+checks+" platform routing assertions. Live receiving-app tests are not included.");
    }
}
