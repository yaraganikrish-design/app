package com.uploadbench.mobile;
import android.util.Log;
import org.json.*;
import java.io.*;
import java.net.*;
import java.nio.charset.StandardCharsets;
import javax.net.ssl.HttpsURLConnection;
final class PublicMetrics {
    static JSONObject get(String address)throws Exception{
        URL u=new URL(address);if(!"https".equals(u.getProtocol())||!(u.getHost().equals("public.api.bsky.app")||u.getHost().equals("mastodon.social"))||u.getUserInfo()!=null||u.getPort()!=-1&&u.getPort()!=443)throw new IOException("Unsupported API host");
        HttpsURLConnection c=(HttpsURLConnection)u.openConnection();c.setConnectTimeout(10000);c.setReadTimeout(10000);c.setInstanceFollowRedirects(false);c.setUseCaches(false);c.setRequestProperty("Accept","application/json");c.setRequestProperty("User-Agent","UploadBench/0.4 public-metrics");
        try{int status=c.getResponseCode();if(status!=200)throw new IOException("Public API returned HTTP "+status);try(InputStream in=c.getInputStream()){ByteArrayOutputStream b=new ByteArrayOutputStream();byte[] buf=new byte[8192];int n;while((n=in.read(buf))!=-1){if(b.size()+n>1048576)throw new IOException("Response too large");b.write(buf,0,n);}return new JSONObject(new String(b.toByteArray(),StandardCharsets.UTF_8));}}finally{c.disconnect();}
    }
    static Long count(JSONObject j,String name){Object v=j.opt(name);if(v instanceof Number){long n=((Number)v).longValue();double d=((Number)v).doubleValue();if(n>=0&&d==n)return n;}return null;}
    static Metric refresh(String link)throws Exception{
        PublicMetricRoute p=PublicMetricRoute.parse(link);JSONObject item;Long likes,comments,shares;String stable=p.link;
        if(p.platform.equals("Bluesky")){String did=p.actor.startsWith("did:")?p.actor:get(p.profileUrl()).getString("did");String uri=p.postUri(did);JSONArray posts=get(p.postsUrl(did)).getJSONArray("posts");item=null;for(int i=0;i<posts.length();i++){JSONObject j=posts.optJSONObject(i);if(j!=null&&uri.equals(j.optString("uri"))){item=j;break;}}if(item==null)throw new IOException("Post unavailable or not public.");likes=count(item,"likeCount");comments=count(item,"replyCount");shares=count(item,"repostCount");stable="https://bsky.app/profile/"+did+"/post/"+p.key;
        }else{item=get(p.mastodonUrl());String visibility=item.optString("visibility");if(!p.actor.equals(item.optString("id"))||!(visibility.equals("public")||visibility.equals("unlisted")))throw new IOException("Status unavailable or not public.");likes=count(item,"favourites_count");comments=count(item,"replies_count");shares=count(item,"reblogs_count");}
        if(likes==null&&comments==null&&shares==null)throw new IOException("No public counts available.");return new Metric(p.platform,stable,"Public API snapshot",System.currentTimeMillis(),null,likes,comments,shares);
    }
}
