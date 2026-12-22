package com.uploadbench.mobile;
import java.net.URI;
import java.net.URLEncoder;
import java.util.regex.*;
final class PublicMetricRoute {
    final String platform,actor,key,link;
    private PublicMetricRoute(String p,String a,String k,String l){platform=p;actor=a;key=k;link=l;}
    static PublicMetricRoute parse(String input){try{URI u=new URI(input.trim());String host=u.getHost();if(!"https".equalsIgnoreCase(u.getScheme())||u.getUserInfo()!=null||u.getPort()!=-1&&u.getPort()!=443)throw new Exception();
        if("bsky.app".equalsIgnoreCase(host)){Matcher m=Pattern.compile("/profile/([a-zA-Z0-9.:-]+)/post/([a-zA-Z0-9._~-]+)/?").matcher(u.getPath());if(m.matches())return new PublicMetricRoute("Bluesky",m.group(1),m.group(2),"https://bsky.app/profile/"+m.group(1)+"/post/"+m.group(2));}
        if("mastodon.social".equalsIgnoreCase(host)){Matcher m=Pattern.compile("/(@[a-zA-Z0-9_]+)/([0-9]+)/?").matcher(u.getPath());if(m.matches())return new PublicMetricRoute("Mastodon",m.group(2),null,"https://mastodon.social/"+m.group(1)+"/"+m.group(2));}
    }catch(Exception ignored){}throw new IllegalArgumentException("Use a public bsky.app post or mastodon.social status link.");}
    static String encode(String t){try{return URLEncoder.encode(t,"UTF-8");}catch(java.io.UnsupportedEncodingException e){throw new AssertionError(e);}}
    String profileUrl(){return "https://public.api.bsky.app/xrpc/app.bsky.actor.getProfile?actor="+encode(actor);}
    String postUri(String did){if(!did.matches("did:[a-z]+:[A-Za-z0-9.:%_-]+"))throw new IllegalArgumentException("Could not resolve profile.");return "at://"+did+"/app.bsky.feed.post/"+key;}
    String postsUrl(String did){return "https://public.api.bsky.app/xrpc/app.bsky.feed.getPosts?uris="+encode(postUri(did));}
    String mastodonUrl(){return "https://mastodon.social/api/v1/statuses/"+actor;}
}
