package com.uploadbench.mobile;

import android.content.Context;
import android.content.SharedPreferences;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.net.Uri;
import android.security.keystore.KeyGenParameterSpec;
import android.security.keystore.KeyProperties;
import android.util.Base64;
import org.json.*;
import java.io.*;
import java.net.*;
import java.nio.charset.StandardCharsets;
import java.security.KeyStore;
import java.time.Instant;
import java.util.*;
import java.util.regex.*;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

/**
 * Local-only, official API test connectors. No OAuth client secret is bundled.
 * Accounts are encrypted by an Android Keystore AES-GCM key. No credential is ever
 * sent to non-platform services or written to workspace state. No write is retried.
 * Except Bluesky app passwords, developers supply short-lived scoped access tokens.
 */
final class MobileDirect {
    static final String[] NAMES={"YouTube","Bluesky","Mastodon","Facebook","Instagram","Threads","LinkedIn","Pinterest"};
    private static final String META="https://graph.facebook.com/v26.0", THREADS="https://graph.threads.com/v1.0", LINKED="https://api.linkedin.com", PIN="https://api.pinterest.com/v5", YT="https://www.googleapis.com/youtube/v3", MASTO="https://mastodon.social";
    private static final String ALIAS="uploadbench-direct-v1";
    private static final long MB=1024L*1024;
    private final Context context;
    private final SharedPreferences prefs;
    MobileDirect(Context c){context=c.getApplicationContext();prefs=context.getSharedPreferences("uploadbench-direct-v1",Context.MODE_PRIVATE);}
    private static void require(boolean ok,String msg)throws IOException{if(!ok)throw new IOException(msg);}
    private static String id(String s,String regex)throws IOException{require(s!=null && s.matches(regex),"Platform response did not contain a valid ID. Check account before retrying.");return s;}
    private static String numeric(String s)throws IOException{return id(s,"[0-9]{1,40}");}
    private static JSONObject obj(Object... args)throws JSONException{JSONObject o=new JSONObject();for(int i=0;i<args.length;i+=2)o.put((String)args[i],args[i+1]);return o;}
    private static Map<String,String> map(String... v){Map<String,String> h=new LinkedHashMap<>();for(int i=0;i<v.length;i+=2)h.put(v[i],v[i+1]);return h;}
    private static byte[] utf(String x){return x.getBytes(StandardCharsets.UTF_8);}
    private static String enc(String x)throws IOException{return URLEncoder.encode(x,"UTF-8");}
    private static boolean in(String value,String... options){return Arrays.asList(options).contains(value);}
    private static String clean(String value){return value==null?"":value.trim();}
    private static boolean supported(String name){return in(name,NAMES);}
    private SecretKey key()throws Exception{
        KeyStore store=KeyStore.getInstance("AndroidKeyStore");store.load(null);
        if(store.containsAlias(ALIAS))return (SecretKey)store.getKey(ALIAS,null);
        KeyGenerator generator=KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES,"AndroidKeyStore");
        generator.init(new KeyGenParameterSpec.Builder(ALIAS,KeyProperties.PURPOSE_ENCRYPT|KeyProperties.PURPOSE_DECRYPT).setBlockModes(KeyProperties.BLOCK_MODE_GCM).setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE).setKeySize(256).build());
        return generator.generateKey();
    }
    synchronized JSONObject account(String name)throws Exception{
        require(supported(name),"Unknown connector.");
        String value=prefs.getString(name,null);
        if(value==null)return null;
        try{
            byte[] all=Base64.decode(value,Base64.NO_WRAP);
            require(all.length>28,"Invalid credential record.");
            Cipher c=Cipher.getInstance("AES/GCM/NoPadding");
            c.init(Cipher.DECRYPT_MODE,key(),new GCMParameterSpec(128,Arrays.copyOfRange(all,0,12)));
            c.updateAAD(utf(name));
            return new JSONObject(new String(c.doFinal(Arrays.copyOfRange(all,12,all.length)),StandardCharsets.UTF_8));
        }catch(Exception e){throw new IOException("Local credential vault could not be opened. Disconnect and reconnect the account.");}
    }
    private synchronized void save(String name,JSONObject a)throws Exception{
        try{
            Cipher c=Cipher.getInstance("AES/GCM/NoPadding");c.init(Cipher.ENCRYPT_MODE,key());c.updateAAD(utf(name));
            byte[] iv=c.getIV(),encrypted=c.doFinal(utf(a.toString()));
            require(iv.length==12,"Invalid local credential encryption.");
            ByteArrayOutputStream bytes=new ByteArrayOutputStream();bytes.write(iv);bytes.write(encrypted);
            require(prefs.edit().putString(name,Base64.encodeToString(bytes.toByteArray(),Base64.NO_WRAP)).commit(),"Credential could not be stored.");
        }catch(Exception e){throw new IOException("Secure local credential vault unavailable. Account not saved.");}
    }
    synchronized void disconnect(String name)throws IOException{require(supported(name),"Unknown connector.");require(prefs.edit().remove(name).commit(),"Could not remove credential.");}

    private static java.net.URI secureUri(String value)throws IOException{
        try{java.net.URI u=new java.net.URI(value);require("https".equals(u.getScheme())&&u.getHost()!=null&&u.getUserInfo()==null&&u.getRawFragment()==null&&(u.getPort()==-1||u.getPort()==443),"Unexpected service address.");return u;}
        catch(URISyntaxException e){throw new IOException("Unexpected service address.");}
    }
    private static boolean blueHost(String h){return h.equals("bsky.social")||h.matches("[a-z0-9.-]+\\.host\\.bsky\\.network");}
    private static boolean validExternalUrl(String value){try{java.net.URI u=secureUri(value);String h=u.getHost();return h.contains(".")&&!h.matches("[0-9.]+")&&!h.equals("localhost")&&!h.endsWith(".local")&&!h.endsWith(".localhost")&&!h.endsWith(".internal");}catch(Exception e){return false;}}
    private interface Body { long length(); void write(OutputStream out)throws IOException; }
    private static Body bytes(byte[] b){return new Body(){public long length(){return b.length;}public void write(OutputStream out)throws IOException{out.write(b);}};}
    private Body file(Workspace.Media m,long offset,long length){return new Body(){
        public long length(){return length;}
        public void write(OutputStream out)throws IOException{
            try(InputStream input=context.getContentResolver().openInputStream(Uri.parse(m.uri))){
                require(input!=null,"Local media could not be opened.");
                long off=offset;while(off>0){long n=input.skip(off);if(n==0){require(input.read()!=-1,"Media changed during upload.");n=1;}off-=n;}
                byte[] block=new byte[64*1024];long remaining=length;
                while(remaining>0){int n=input.read(block,0,(int)Math.min(block.length,remaining));require(n>0,"Media changed during upload.");out.write(block,0,n);remaining-=n;}
                if(offset==0&&length==m.size)require(input.read()==-1,"Media changed during upload.");
            }
        }
    };}
    private static Body concat(List<Body> parts){return new Body(){public long length(){long n=0;for(Body b:parts)n+=b.length();return n;}public void write(OutputStream out)throws IOException{for(Body b:parts)b.write(out);}};}
    private static final class Multipart{final Body body;final String contentType;Multipart(Body b,String type){body=b;contentType=type;}}
    private Multipart multipart(Map<String,String> fields,String fileKey,Workspace.Media m)throws IOException{
        String bound="UploadBench"+UUID.randomUUID().toString().replace("-","");
        List<Body> parts=new ArrayList<>();
        for(Map.Entry<String,String> f:fields.entrySet()){
            require(f.getKey().matches("[A-Za-z0-9_\\-]+"),"Invalid multipart field.");
            parts.add(bytes(utf("--"+bound+"\r\nContent-Disposition: form-data; name=\""+f.getKey()+"\"\r\n\r\n"+f.getValue()+"\r\n")));
        }
        String fileName=m.name.replaceAll("[^A-Za-z0-9._-]","_");if(fileName.isEmpty())fileName="media";
        parts.add(bytes(utf("--"+bound+"\r\nContent-Disposition: form-data; name=\""+fileKey+"\"; filename=\""+fileName+"\"\r\nContent-Type: "+m.type+"\r\n\r\n")));
        parts.add(file(m,0,m.size));parts.add(bytes(utf("\r\n--"+bound+"--\r\n")));
        return new Multipart(concat(parts),"multipart/form-data; boundary="+bound);
    }
    private static final class Response {
        JSONObject json; Map<String,List<String>> headers;
        String header(String key){for(Map.Entry<String,List<String>> e:headers.entrySet())if(e.getKey()!=null&&e.getKey().equalsIgnoreCase(key)&&e.getValue()!=null&&!e.getValue().isEmpty())return e.getValue().get(0);return "";}
        JSONObject object()throws IOException{require(json!=null,"Unreadable platform response. Verify account before retrying.");require(!json.has("error")&&!json.has("errors"),"Platform returned an API error. Verify account before retrying.");return json;}
    }
    private static final String LINKED_IMAGE="linkedin-image", LINKED_VIDEO="linkedin-video", PIN_UPLOAD="pinterest-upload", YT_UPLOAD="youtube-upload", META_UPLOAD="meta-upload";
    private static Response request(String method,String url,String token,Map<String,String> headers,String mime,Body body,String kind)throws IOException{
        java.net.URI u=secureUri(url);String host=u.getHost(),path=u.getPath();boolean allowed;
        if(kind.equals(LINKED_IMAGE)||kind.equals(LINKED_VIDEO))allowed=host.equals("www.linkedin.com")&&path.startsWith("/dms-uploads/")&&(kind.equals(LINKED_IMAGE)||token==null);
        else if(kind.equals(PIN_UPLOAD))allowed=in(host,"pinterest-media-upload.s3-accelerate.amazonaws.com","pinterest-media-upload.s3.amazonaws.com")&&token==null;
        else if(kind.equals(YT_UPLOAD))allowed=in(host,"www.googleapis.com","youtube.googleapis.com")&&path.equals("/upload/youtube/v3/videos");
        else if(kind.equals(META_UPLOAD))allowed=host.equals("rupload.facebook.com")&&path.matches("/(video-upload|ig-api-upload)/v[0-9]+\\.0/[0-9]+")&&u.getRawQuery()==null&&token==null;
        else allowed=in(host,"graph.facebook.com","graph.threads.com","api.linkedin.com","api.pinterest.com","www.googleapis.com","mastodon.social")||blueHost(host);
        require(allowed,"Unrecognized official platform endpoint.");
        HttpURLConnection c=null;
        try{
            c=(HttpURLConnection)u.toURL().openConnection();c.setInstanceFollowRedirects(false);c.setRequestMethod(method);c.setConnectTimeout(15000);c.setReadTimeout(180000);c.setUseCaches(false);
            if(token!=null)c.setRequestProperty("Authorization","Bearer "+token);
            for(Map.Entry<String,String> h:headers.entrySet())c.setRequestProperty(h.getKey(),h.getValue());
            if(body!=null){c.setDoOutput(true);c.setRequestProperty("Content-Type",mime);c.setFixedLengthStreamingMode(body.length());try(OutputStream out=c.getOutputStream()){body.write(out);}}
            int code=c.getResponseCode();if(code<200||code>=300)throw new IOException("Platform returned HTTP "+code+". Verify scope, content and account before retrying.");
            Response r=new Response();r.headers=c.getHeaderFields();
            try(InputStream in=c.getInputStream();ByteArrayOutputStream out=new ByteArrayOutputStream()){
                if(in!=null){byte[] b=new byte[8192];int n;while((n=in.read(b))!=-1){require(out.size()+n<=2*MB,"Platform response exceeded size limit.");out.write(b,0,n);}}
                if(out.size()==0)r.json=new JSONObject();else try{r.json=new JSONObject(out.toString("UTF-8"));}catch(JSONException ignored){}
            }
            return r;
        }catch(IOException e){
            String msg=e.getMessage();
            // Never pass through transport errors, which can contain full signed URLs or tokens.
            if(msg!=null&&(msg.startsWith("Platform returned HTTP ")||msg.equals("Media changed during upload.")||msg.equals("Local media could not be opened.")||msg.equals("Platform response exceeded size limit.")))throw new IOException(msg);
            throw new IOException("Platform request interrupted. Check the account before attempting another publication.");
        }finally{if(c!=null)c.disconnect();}
    }
    private static JSONObject get(String url,String token)throws Exception{return request("GET",url,token,map(),null,null,"").object();}
    private static JSONObject getLinked(String url,String token)throws Exception{return request("GET",url,token,liHeaders(),null,null,"").object();}
    private static Response jsonReq(String url,String token,JSONObject body,Map<String,String> headers)throws Exception{return request("POST",url,token,headers,"application/json",bytes(utf(body.toString())),"");}
    private static JSONObject json(String url,String token,JSONObject body)throws Exception{return jsonReq(url,token,body,map()).object();}
    private static JSONObject form(String url,String token,String... fields)throws Exception{
        StringBuilder b=new StringBuilder();for(int i=0;i<fields.length;i+=2){if(i>0)b.append('&');b.append(enc(fields[i])).append('=').append(enc(fields[i+1]));}
        return request("POST",url,token,map(),"application/x-www-form-urlencoded",bytes(utf(b.toString())),"").object();
    }
    private JSONObject multi(String url,String token,Map<String,String> fields,String key,Workspace.Media media)throws Exception{
        Multipart m=multipart(fields,key,media);return request("POST",url,token,map(),m.contentType,m.body,"").object();
    }
    private static Map<String,String> liHeaders(){return map("Linkedin-Version","202610","X-Restli-Protocol-Version","2.0.0");}
    private static JSONObject onlyChannel(String token)throws Exception{
        JSONArray list=get(YT+"/channels?part=snippet&mine=true&maxResults=50",token).optJSONArray("items");require(list!=null&&list.length()==1,"A single authorized YouTube channel is required.");return list.getJSONObject(0);
    }
    String connect(String name,String token,String accountId,String extra)throws Exception{
        require(supported(name),"Unknown connector.");token=clean(token);accountId=clean(accountId);extra=clean(extra);
        JSONObject a;
        if(name.equals("Bluesky")){
            require(accountId.matches("[A-Za-z0-9.-]+")&&token.matches("[A-Za-z0-9]{4}(?:-[A-Za-z0-9]{4}){3}"),"Enter a Bluesky handle and revocable app password, not your account password.");
            JSONObject s=json("https://bsky.social/xrpc/com.atproto.server.createSession",null,obj("identifier",accountId,"password",token));
            String did=id(s.optString("did"),"did:[A-Za-z0-9:._-]{3,200}"),pds="";
            JSONObject doc=s.optJSONObject("didDoc");
            JSONArray services=doc==null?null:doc.optJSONArray("service");
            if(services!=null)for(int i=0;i<services.length();i++){JSONObject item=services.optJSONObject(i);if(item!=null&&in(item.optString("id"),"#atproto_pds",did+"#atproto_pds"))pds=item.optString("serviceEndpoint");}
            java.net.URI u=secureUri(pds);require(blueHost(u.getHost())&&in(u.getPath(),"","/")&&u.getRawQuery()==null,"Only Bluesky-hosted accounts are supported.");
            require(!s.optString("accessJwt").isEmpty()&&!s.optString("refreshJwt").isEmpty(),"Bluesky authorization was incomplete.");
            a=obj("label",s.optString("handle"),"id",did,"pds","https://"+u.getHost(),"access",s.optString("accessJwt"),"refresh",s.optString("refreshJwt"));
        }else{
            require(token.length()>=12&&!token.matches(".*\\s.*")&&!token.contains("\n")&&!token.contains("\r"),"Enter an official scoped access token, not an account password.");
            switch(name){
                case "YouTube":{JSONObject me=onlyChannel(token);a=obj("label",me.getJSONObject("snippet").optString("title","YouTube channel"),"id",id(me.optString("id"),"[A-Za-z0-9_-]{5,100}"));break;}
                case "Mastodon":{JSONObject me=get(MASTO+"/api/v1/accounts/verify_credentials",token);a=obj("id",numeric(me.optString("id")),"label",me.optString("acct")+" @ mastodon.social");break;}
                case "Facebook":{JSONObject me=get(META+"/me?fields=id,name,category",token);require(!me.optString("category").isEmpty(),"Use an authorized Facebook Page token, not a personal profile token.");a=obj("id",numeric(me.optString("id")),"label",me.optString("name","Facebook Page"));break;}
                case "Instagram":{String ident=numeric(accountId);JSONObject me=get(META+"/"+ident+"?fields=id,username",token);require(ident.equals(me.optString("id"))&&!me.optString("username").isEmpty(),"Professional Instagram account could not be confirmed.");a=obj("id",ident,"label",me.optString("username"));break;}
                case "Threads":{JSONObject me=get(THREADS+"/me?fields=id,username",token);a=obj("id",numeric(me.optString("id")),"label",me.optString("username","Threads account"));break;}
                case "LinkedIn":{JSONObject me=get(LINKED+"/v2/userinfo",token);a=obj("id","urn:li:person:"+id(me.optString("sub"),"[A-Za-z0-9_-]{1,100}"),"label",me.optString("name","LinkedIn member"));break;}
                case "Pinterest":{String board=numeric(extra.isEmpty()?accountId:extra);JSONObject me=get(PIN+"/user_account",token),info=get(PIN+"/boards/"+board,token);String username=me.optString("username");require(!username.isEmpty()&&board.equals(info.optString("id"))&&username.equals(info.getJSONObject("owner").optString("username")),"Select a board owned by the authorized account.");a=obj("id",username,"board_id",board,"board_privacy",info.optString("privacy","UNKNOWN"),"label",username+" / "+info.optString("name","Board"));break;}
                default:throw new IOException("Unknown connector.");
            }
            a.put("access",token);
        }
        require(!a.optString("label").isEmpty(),"Account identity was not confirmed.");save(name,a);return a.optString("label");
    }
    private static boolean image(Workspace.Media m){return in(m.type,"image/jpeg","image/png");}
    private static boolean video(Workspace.Media m){return in(m.type,"video/mp4","video/quicktime");}
    private static boolean contentUri(Workspace.Media m){return m!=null&&"content".equals(Uri.parse(m.uri).getScheme());}
    void preflight(String name,Workspace.Post p,String visibility,String mediaUrl,Workspace.Media cover)throws Exception{
        require(supported(name),"Use assisted publishing for this platform.");
        String body=p.caption(name),title=p.title;List<Workspace.Media> media=p.media;
        for(Workspace.Media m:media)require(contentUri(m)&&m.size>0,"Choose media with a known size through the file picker.");
        Workspace.Media m=media.isEmpty()?null:media.get(0);boolean img=m!=null&&image(m),vid=m!=null&&video(m);
        if(in(name,"Instagram","Threads","LinkedIn","Bluesky"))require(visibility.equals("public"),"This destination requires explicit public posting.");
        switch(name){
            case "YouTube":require(in(visibility,"private","unlisted","public")&&media.size()==1&&vid&&m.size<=4L*1024*MB&&!title.trim().isEmpty()&&title.length()<=100&&body.length()<=5000,"YouTube needs one MP4/MOV up to 4 GB, title 1–100 and description up to 5,000 characters.");break;
            case "Bluesky":
                require(body.codePointCount(0,body.length())<=300&&(!body.trim().isEmpty()||m!=null)&&media.size()<=4,"Bluesky needs content, up to 300 characters and four images.");
                for(Workspace.Media f:media)require(image(f)&&f.size<=10*MB,"Bluesky direct supports JPEG/PNG up to 10 MB (resized below 1 MB), not video.");break;
            case "Mastodon":
                require(in(visibility,"public","unlisted","private")&&body.length()<=500&&(!body.trim().isEmpty()||m!=null)&&media.size()<=4,"Mastodon needs content, up to 500 characters and four images.");
                for(Workspace.Media f:media)require(f.size<=40*MB&&(image(f)||f.type.equals("image/webp")||(media.size()==1&&f.type.equals("video/mp4"))),"Mastodon supports up to four JPEG/PNG/WebP or one MP4, each ≤40 MB.");break;
            case "Facebook":require(in(visibility,"public","draft")&&(!body.trim().isEmpty()||m!=null)&&media.size()<=1&&(m==null||((img||vid)&&m.size<=(img?10:200)*MB)),"Facebook supports single JPEG/PNG ≤10 MB, MP4/MOV ≤200 MB, or text.");break;
            case "Instagram":
                require(media.size()==1&&(img||vid)&&body.length()<=2200&&m.size<=1024*MB,"Instagram needs one JPEG/PNG or MP4/MOV and caption ≤2,200 characters.");
                if(img)require(m.type.equals("image/jpeg")&&validExternalUrl(mediaUrl),"Instagram photos require a JPEG and your existing public HTTPS JPEG URL. Reels can upload locally.");break;
            case "Threads":
                require((!body.trim().isEmpty()||m!=null)&&body.length()<=500&&media.size()<=1&&(m==null||img||vid),"Threads needs text ≤500 characters or one image/video.");
                if(m!=null)require(validExternalUrl(mediaUrl),"Threads media requires your existing public HTTPS media URL.");break;
            case "LinkedIn":require((!body.trim().isEmpty()||m!=null)&&body.length()<=3000&&media.size()<=1&&(m==null||((img||m.type.equals("video/mp4"))&&m.size<=(img?10:500)*MB)),"LinkedIn supports text ≤3,000 characters, one JPEG/PNG ≤10 MB or MP4 ≤500 MB.");break;
            case "Pinterest":
                require(in(visibility,"public","private")&&media.size()==1&&(img||vid)&&m.size<=(img?10:200)*MB&&title.length()<=100&&body.length()<=800,"Pinterest needs one JPEG/PNG ≤10 MB or MP4/MOV ≤200 MB, title ≤100 and description ≤800 characters.");
                if(vid)require(contentUri(cover)&&image(cover)&&cover.size>0&&cover.size<=10*MB,"Pinterest videos require a local JPEG/PNG cover ≤10 MB.");break;
        }
    }
    private static void pollSleep()throws Exception{try{Thread.sleep(3000);}catch(InterruptedException e){Thread.currentThread().interrupt();throw new IOException("Publication interrupted. Check platform before retrying.");}}
    private interface Fetch { JSONObject run()throws Exception; }
    private static JSONObject poll(Fetch fetch,String key,String success,String... fail)throws Exception{
        long end=System.nanoTime()+180_000_000_000L;
        while(true){JSONObject d=fetch.run();String status=d.optString(key);if(status.equals(success))return d;if(in(status,fail))throw new IOException("Platform media processing failed. No final publication requested.");if(System.nanoTime()>=end)throw new IOException("Media processing timed out. Check platform before retrying.");pollSleep();}
    }
    private String permalink(String base,String post,String token,String... hosts)throws Exception{
        try{JSONObject d=get(base+"/"+post+"?fields=id,permalink",token);String link=d.optString("permalink");if(post.equals(d.optString("id"))&&in(secureUri(link).getHost(),hosts))return link;}catch(Exception ignored){}
        return "API receipt "+post+" (permalink unavailable)";
    }
    private void rupload(String url,String container,Workspace.Media m,String token,String type)throws Exception{
        java.net.URI u=secureUri(url);require(u.getPath().matches("/"+type+"/v[0-9]+\\.0/"+container),"Unexpected Meta upload endpoint.");
        JSONObject d=request("POST",url,null,map("Authorization","OAuth "+token,"offset","0","file_size",Long.toString(m.size)),"application/octet-stream",file(m,0,m.size),META_UPLOAD).object();
        require(d.optBoolean("success"),"Meta did not confirm media upload.");
    }
    private String youtube(JSONObject a,Workspace.Post p,String visibility)throws Exception{
        String token=a.getString("access");require(a.getString("id").equals(onlyChannel(token).optString("id")),"Authorized channel changed. Reconnect account.");
        Workspace.Media m=p.media.get(0);JSONArray tags=new JSONArray();for(String s:p.tags.split("[,\\s]+")){s=s.replaceFirst("^#","");if(!s.isEmpty())tags.put(s);}
        JSONObject meta=obj("snippet",obj("title",p.title,"description",p.caption("YouTube"),"tags",tags,"categoryId","22"),"status",obj("privacyStatus",visibility,"selfDeclaredMadeForKids",false));
        Response start=request("POST","https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status&notifySubscribers=false",token,map("X-Upload-Content-Type",m.type,"X-Upload-Content-Length",Long.toString(m.size)),"application/json",bytes(utf(meta.toString())),YT_UPLOAD);
        String url=start.header("Location");require(!url.isEmpty(),"YouTube returned no resumable upload session.");
        java.net.URI session=secureUri(url);require(in(session.getHost(),"www.googleapis.com","youtube.googleapis.com")&&session.getPath().equals("/upload/youtube/v3/videos")&&session.getRawQuery()!=null&&Pattern.compile("(?:^|&)upload_id=[^&]+").matcher(session.getRawQuery()).find(),"YouTube returned an unrecognized resumable upload session.");
        JSONObject result=request("PUT",url,token,map("Content-Range","bytes 0-"+(m.size-1)+"/"+m.size),m.type,file(m,0,m.size),YT_UPLOAD).object();
        String videoId=id(result.optString("id"),"[A-Za-z0-9_-]{11}");JSONObject status=result.optJSONObject("status");String actual=status==null?"":status.optString("privacyStatus");
        if(!actual.isEmpty()&&in(actual,"private","unlisted","public")&&!actual.equals(visibility))return "YouTube receipt "+videoId+" — actual visibility: "+actual+" (requested "+visibility+")";
        return "https://www.youtube.com/watch?v="+videoId;
    }
    private byte[] bskyImage(Workspace.Media m)throws Exception{
        BitmapFactory.Options opt=new BitmapFactory.Options();opt.inJustDecodeBounds=true;
        try(InputStream in=context.getContentResolver().openInputStream(Uri.parse(m.uri))){BitmapFactory.decodeStream(in,null,opt);}
        require(opt.outWidth>0&&opt.outHeight>0,"Could not decode selected image.");
        opt.inJustDecodeBounds=false;opt.inSampleSize=1;while(Math.max(opt.outWidth,opt.outHeight)/opt.inSampleSize>2048)opt.inSampleSize*=2;
        Bitmap bm;try(InputStream in=context.getContentResolver().openInputStream(Uri.parse(m.uri))){bm=BitmapFactory.decodeStream(in,null,opt);}
        require(bm!=null,"Could not decode selected image.");
        try{
            Bitmap.CompressFormat fmt=m.type.equals("image/png")?Bitmap.CompressFormat.PNG:Bitmap.CompressFormat.JPEG;
            ByteArrayOutputStream b=new ByteArrayOutputStream();
            for(int i=0;i<5;i++){b.reset();bm.compress(fmt,Math.max(60,88-i*6),b);if(b.size()<=1_000_000)return b.toByteArray();Bitmap next=Bitmap.createScaledBitmap(bm,Math.max(1,bm.getWidth()*3/4),Math.max(1,bm.getHeight()*3/4),true);if(next!=bm){bm.recycle();bm=next;}}
            throw new IOException("Image exceeds Bluesky limit after resizing.");
        }finally{bm.recycle();}
    }
    private static JSONArray facets(String body)throws Exception{
        JSONArray a=new JSONArray();Matcher m=Pattern.compile("(?<![\\p{L}\\p{N}_#])#([\\p{L}\\p{N}_]+)").matcher(body);
        while(m.find()){String tag=m.group(1);if(!tag.matches(".*[\\p{L}\\p{N}].*"))continue;a.put(obj("index",obj("byteStart",utf(body.substring(0,m.start())).length,"byteEnd",utf(body.substring(0,m.end())).length),"features",new JSONArray().put(obj("$type","app.bsky.richtext.facet#tag","tag",tag))));}
        return a;
    }
    private String bluesky(JSONObject a,Workspace.Post p)throws Exception{
        String did=a.getString("id"),pds=a.getString("pds");require(blueHost(secureUri(pds).getHost()),"Unknown Bluesky server.");
        JSONObject s=request("POST",pds+"/xrpc/com.atproto.server.refreshSession",a.getString("refresh"),map(),null,null,"").object();
        require(did.equals(s.optString("did"))&&!s.optString("accessJwt").isEmpty()&&!s.optString("refreshJwt").isEmpty(),"Reconnect Bluesky.");
        String token=s.getString("accessJwt");a.put("access",token);a.put("refresh",s.getString("refreshJwt"));save("Bluesky",a);
        String body=p.caption("Bluesky");JSONObject record=obj("$type","app.bsky.feed.post","text",body,"createdAt",Instant.now().toString());JSONArray fs=facets(body);if(fs.length()>0)record.put("facets",fs);
        if(!p.media.isEmpty()){JSONArray imgs=new JSONArray();for(Workspace.Media m:p.media){JSONObject blob=request("POST",pds+"/xrpc/com.atproto.repo.uploadBlob",token,map(),m.type,bytes(bskyImage(m)),"").object().optJSONObject("blob");require(blob!=null,"Image upload returned no blob.");imgs.put(obj("alt","","image",blob));}record.put("embed",obj("$type","app.bsky.embed.images","images",imgs));}
        JSONObject result=json(pds+"/xrpc/com.atproto.repo.createRecord",token,obj("repo",did,"collection","app.bsky.feed.post","record",record));
        String prefix="at://"+did+"/app.bsky.feed.post/",uri=result.optString("uri");require(uri.startsWith(prefix)&&!result.optString("cid").isEmpty(),"Bluesky returned no matching receipt.");
        return "https://bsky.app/profile/"+did+"/post/"+id(uri.substring(prefix.length()),"[A-Za-z0-9._~-]+");
    }
    private String mastodon(JSONObject a,Workspace.Post p,String visibility)throws Exception{
        String token=a.getString("access");JSONArray ids=new JSONArray();
        for(Workspace.Media m:p.media){JSONObject item=multi(MASTO+"/api/v2/media",token,map(),"file",m);String mid=numeric(item.optString("id"));long end=System.nanoTime()+120_000_000_000L;while(item.isNull("url")||item.optString("url").isEmpty()){require(System.nanoTime()<end,"Mastodon media processing timed out. No final publication requested.");pollSleep();item=get(MASTO+"/api/v1/media/"+mid,token);}ids.put(mid);}
        JSONObject d=jsonReq(MASTO+"/api/v1/statuses",token,obj("status",p.caption("Mastodon"),"media_ids",ids,"visibility",visibility),map("Idempotency-Key",p.id+"-Mastodon")).object();
        numeric(d.optString("id"));String link=d.optString("url");require(a.getString("id").equals(d.getJSONObject("account").optString("id"))&&secureUri(link).getHost().equals("mastodon.social"),"Mastodon returned no matching receipt.");return link;
    }
    private String facebook(JSONObject a,Workspace.Post p,String visibility)throws Exception{
        String token=a.getString("access"),ident=numeric(a.getString("id")),body=p.caption("Facebook"),post;boolean pub=visibility.equals("public");
        if(p.media.isEmpty())post=id(form(META+"/"+ident+"/feed",token,"message",body,"published",Boolean.toString(pub)).optString("id"),"[0-9]+(?:_[0-9]+)?");
        else{Workspace.Media m=p.media.get(0);if(image(m)){JSONObject d=multi(META+"/"+ident+"/photos",token,map("message",body,"published",Boolean.toString(pub)),"source",m);post=id(d.optString("post_id",d.optString("id")),"[0-9]+(?:_[0-9]+)?");}
            else{JSONObject start=form(META+"/"+ident+"/video_reels",token,"upload_phase","start");post=numeric(start.optString("video_id"));rupload(start.optString("upload_url"),post,m,token,"video-upload");JSONObject d=form(META+"/"+ident+"/video_reels",token,"upload_phase","finish","video_id",post,"video_state",pub?"PUBLISHED":"DRAFT","description",body,"title",p.title);require(d.optBoolean("success"),"Facebook returned no Reel finish receipt.");}}
        return pub?"https://www.facebook.com/"+post:"Facebook draft receipt "+post;
    }
    private String instagram(JSONObject a,Workspace.Post p,String mediaUrl)throws Exception{
        String token=a.getString("access"),ident=numeric(a.getString("id")),body=p.caption("Instagram"),container;
        Workspace.Media m=p.media.get(0);
        if(video(m)){JSONObject d=form(META+"/"+ident+"/media",token,"media_type","REELS","upload_type","resumable","caption",body);container=numeric(d.optString("id"));rupload(d.optString("uri"),container,m,token,"ig-api-upload");}
        else container=numeric(form(META+"/"+ident+"/media",token,"image_url",mediaUrl,"caption",body).optString("id"));
        poll(()->get(META+"/"+container+"?fields=status_code",token),"status_code","FINISHED","ERROR","EXPIRED");
        String post=numeric(form(META+"/"+ident+"/media_publish",token,"creation_id",container).optString("id"));
        return permalink(META,post,token,"www.instagram.com","instagram.com");
    }
    private String threads(JSONObject a,Workspace.Post p,String mediaUrl)throws Exception{
        String token=a.getString("access"),ident=numeric(a.getString("id")),body=p.caption("Threads"),container;
        if(p.media.isEmpty())container=numeric(form(THREADS+"/"+ident+"/threads",token,"text",body,"media_type","TEXT").optString("id"));
        else{boolean img=image(p.media.get(0));container=numeric(form(THREADS+"/"+ident+"/threads",token,"text",body,"media_type",img?"IMAGE":"VIDEO",img?"image_url":"video_url",mediaUrl).optString("id"));poll(()->get(THREADS+"/"+container+"?fields=status",token),"status","FINISHED","ERROR","EXPIRED");}
        String post=numeric(form(THREADS+"/"+ident+"/threads_publish",token,"creation_id",container).optString("id"));
        return permalink(THREADS,post,token,"www.threads.com","threads.com","www.threads.net","threads.net");
    }
    private String linkedin(JSONObject a,Workspace.Post p)throws Exception{
        String token=a.getString("access"),owner=id(a.getString("id"),"urn:li:person:[A-Za-z0-9_-]{1,100}");
        JSONObject data=obj("author",owner,"commentary",p.caption("LinkedIn"),"visibility","PUBLIC","distribution",obj("feedDistribution","MAIN_FEED","targetEntities",new JSONArray(),"thirdPartyDistributionChannels",new JSONArray()),"lifecycleState","PUBLISHED","isReshareDisabledByAuthor",false);
        if(!p.media.isEmpty()){
            Workspace.Media m=p.media.get(0);boolean img=image(m);String type=img?"images":"videos";
            JSONObject args=obj("owner",owner);if(!img){args.put("fileSizeBytes",m.size);args.put("uploadCaptions",false);args.put("uploadThumbnail",false);}
            JSONObject v=jsonReq(LINKED+"/rest/"+type+"?action=initializeUpload",token,obj("initializeUploadRequest",args),liHeaders()).object().getJSONObject("value");
            String urn=id(v.optString(img?"image":"video"),"urn:li:(?:image|video):[A-Za-z0-9_-]+");
            if(img)request("PUT",v.optString("uploadUrl"),token,map(),m.type,file(m,0,m.size),LINKED_IMAGE);
            else{
                JSONArray instructions=v.getJSONArray("uploadInstructions"),parts=new JSONArray();long pos=0;
                for(int i=0;i<instructions.length();i++){JSONObject q=instructions.getJSONObject(i);long first=q.getLong("firstByte"),last=q.getLong("lastByte");require(first==pos&&last>=first&&last-first+1<=16*MB&&first<m.size,"Unexpected LinkedIn upload part range.");long len=Math.min(last+1,m.size)-first;
                    Response r=request("PUT",q.optString("uploadUrl"),null,map(),"application/octet-stream",file(m,first,len),LINKED_VIDEO);String tag=r.header("ETag").replaceFirst("^\"","").replaceFirst("\"$","");require(!tag.isEmpty(),"LinkedIn did not confirm an uploaded part.");parts.put(tag);pos+=len;}
                require(pos==m.size,"Incomplete LinkedIn upload.");
                jsonReq(LINKED+"/rest/videos?action=finalizeUpload",token,obj("finalizeUploadRequest",obj("video",urn,"uploadToken",v.optString("uploadToken"),"uploadedPartIds",parts)),liHeaders()).object();
            }
            if(!img)poll(()->getLinked(LINKED+"/rest/"+type+"/"+enc(urn),token),"status","AVAILABLE","PROCESSING_FAILED","FAILED");
            data.put("content",obj("media",obj("id",urn,"title",p.title.isEmpty()?m.name:p.title)));
        }
        Response response=jsonReq(LINKED+"/rest/posts",token,data,liHeaders());
        String post=id(response.header("x-restli-id"),"urn:li:(?:share|ugcPost):[0-9]+");return "https://www.linkedin.com/feed/update/"+post+"/";
    }
    private byte[] readImage(Workspace.Media m)throws IOException{ByteArrayOutputStream out=new ByteArrayOutputStream((int)m.size);file(m,0,m.size).write(out);return out.toByteArray();}
    private String pinterest(JSONObject a,Workspace.Post p,String visibility,Workspace.Media cover)throws Exception{
        String token=a.getString("access"),board=numeric(a.getString("board_id"));
        JSONObject info=get(PIN+"/boards/"+board,token);require(board.equals(info.optString("id"))&&a.getString("id").equals(info.getJSONObject("owner").optString("username")),"Pinterest board ownership changed.");
        require((visibility.equals("private")&&info.optString("privacy").equals("SECRET"))||(visibility.equals("public")&&info.optString("privacy").equals("PUBLIC")),"Pinterest board privacy no longer matches the selected audience.");
        Workspace.Media m=p.media.get(0);JSONObject source;
        if(image(m))source=obj("source_type","image_base64","content_type",m.type,"data",Base64.encodeToString(readImage(m),Base64.NO_WRAP));
        else{
            JSONObject d=json(PIN+"/media",token,obj("media_type","video"));
            String ident=id(d.optString("media_id"),"[A-Za-z0-9_-]{1,100}");JSONObject fields=d.getJSONObject("upload_parameters");Map<String,String> mp=new LinkedHashMap<>();Iterator<String> keys=fields.keys();
            while(keys.hasNext()){String key=keys.next();Object v=fields.get(key);require(v instanceof String,"Unexpected Pinterest upload parameter.");mp.put(key,(String)v);}
            Multipart multi=multipart(mp,"file",m);request("POST",d.optString("upload_url"),null,map(),multi.contentType,multi.body,PIN_UPLOAD);
            poll(()->get(PIN+"/media/"+ident,token),"status","succeeded","failed");
            source=obj("source_type","video_id","media_id",ident,"cover_image_content_type",cover.type,"cover_image_data",Base64.encodeToString(readImage(cover),Base64.NO_WRAP));
        }
        String post=numeric(json(PIN+"/pins",token,obj("board_id",board,"title",p.title,"description",p.caption("Pinterest"),"media_source",source)).optString("id"));
        return "https://www.pinterest.com/pin/"+post+"/";
    }
    String publish(String name,JSONObject a,Workspace.Post p,String visibility,String mediaUrl,Workspace.Media cover)throws Exception{
        preflight(name,p,visibility,mediaUrl,cover);require(a!=null&&!a.optString("access").isEmpty(),"Connect this account first.");
        try{
            switch(name){
                case "YouTube":return youtube(a,p,visibility);
                case "Bluesky":return bluesky(a,p);
                case "Mastodon":return mastodon(a,p,visibility);
                case "Facebook":return facebook(a,p,visibility);
                case "Instagram":return instagram(a,p,mediaUrl);
                case "Threads":return threads(a,p,mediaUrl);
                case "LinkedIn":return linkedin(a,p);
                case "Pinterest":return pinterest(a,p,visibility,cover);
                default:throw new IOException("Unsupported connector.");
            }
        }catch(JSONException e){throw new IOException("Unexpected platform response. Verify the account before retrying.");}
    }
}
