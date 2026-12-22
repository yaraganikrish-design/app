package com.uploadbench.mobile;
import org.json.*;
import java.util.*;

final class Workspace {
    static final String[] PLATFORMS=PlatformRoute.labels();
    static final String DRAFT=QueuePolicy.DRAFT, SHARED=QueuePolicy.SHARED, CONFIRMED=QueuePolicy.CONFIRMED;
    static final class Media {
        String uri, name, type; long size;
        Media(String u,String n,String t,long s){uri=u;name=n;type=t;size=s;}
        Media(JSONObject x){this(x.optString("uri"),x.optString("name"),x.optString("type"),x.optLong("size",-1));}
        JSONObject json(){return object("uri",uri,"name",name,"type",type,"size",size);}
    }
    static final class Post {
        String id=UUID.randomUUID().toString(), title="",caption="",tags="";
        long created=System.currentTimeMillis(), scheduled=0L;
        ArrayList<Media> media=new ArrayList<>();
        LinkedHashSet<String> destinations=new LinkedHashSet<>(Arrays.asList("YouTube","Instagram"));
        Map<String,String> overrides=new HashMap<>(), status=new HashMap<>(), links=new HashMap<>(), errors=new HashMap<>();
        Post(){}
        Post(JSONObject x){
            id=x.optString("id",id);title=x.optString("title");caption=x.optString("caption");tags=x.optString("tags","");created=x.optLong("created",created);scheduled=x.optLong("scheduled",0);
            JSONArray m=x.optJSONArray("media");if(m!=null)for(int i=0;i<m.length();i++){JSONObject v=m.optJSONObject(i);if(v!=null)media.add(new Media(v));}
            JSONArray d=x.optJSONArray("destinations");if(d!=null){destinations.clear();for(int i=0;i<d.length();i++){String v=d.optString(i);if(Arrays.asList(PLATFORMS).contains(v))destinations.add(v);}}
            readMap(x.optJSONObject("overrides"),overrides);readMap(x.optJSONObject("status"),status);readMap(x.optJSONObject("links"),links);readMap(x.optJSONObject("errors"),errors);
        }
        JSONObject json(){
            JSONArray m=new JSONArray();for(Media v:media)m.put(v.json());
            return object("id",id,"title",title,"caption",caption,"tags",tags,"created",created,"scheduled",scheduled,"media",m,"destinations",new JSONArray(destinations),"overrides",new JSONObject(overrides),"status",new JSONObject(status),"links",new JSONObject(links),"errors",new JSONObject(errors));
        }
        String baseCaption(String platform){return overrides.getOrDefault(platform,caption);}
        String caption(String platform){return PostText.compose(baseCaption(platform),tags);}
        String state(String p){return status.getOrDefault(p,DRAFT);}
        int confirmed(){int count=0;for(String p:destinations)if(QueuePolicy.completed(state(p)))count++;return count;}
        boolean hasConfirmed(){return confirmed()>0;}
        boolean hasAttempt(){return !status.isEmpty();}
        void reset(String p){status.remove(p);links.remove(p);errors.remove(p);}
    }
    private static Metric metricFrom(JSONObject x){
        return new Metric(x.optString("platform"),x.optString("post"),x.optString("source","Manual"),x.optLong("time",0),number(x,"views"),number(x,"likes"),number(x,"comments"),number(x,"shares"));
    }
    private static JSONObject metricJson(Metric m){
        return object("platform",m.platform,"post",m.post,"source",m.source,"time",m.time,"views",m.views==null?JSONObject.NULL:m.views,"likes",m.likes==null?JSONObject.NULL:m.likes,"comments",m.comments==null?JSONObject.NULL:m.comments,"shares",m.shares==null?JSONObject.NULL:m.shares);
    }
    ArrayList<Post> posts=new ArrayList<>();
    ArrayList<Metric> metrics=new ArrayList<>();
    String active="";
    Workspace(){}
    Workspace(String raw){
        if(raw==null||raw.isEmpty())return;
        try{
            JSONObject x=new JSONObject(raw);active=x.optString("active");
            JSONArray p=x.optJSONArray("posts");if(p!=null)for(int i=0;i<p.length();i++){JSONObject o=p.optJSONObject(i);if(o!=null)posts.add(new Post(o));}
            JSONArray m=x.optJSONArray("metrics");if(m!=null)for(int i=0;i<m.length();i++){JSONObject o=m.optJSONObject(i);if(o!=null)metrics.add(metricFrom(o));}
        }catch(JSONException ex){throw new IllegalArgumentException("Workspace file is invalid",ex);}
    }
    Post current(){for(Post p:posts)if(p.id.equals(active))return p;return null;}
    Post create(){Post p=new Post();posts.add(0,p);active=p.id;return p;}
    Post find(String id){for(Post p:posts)if(p.id.equals(id))return p;return null;}
    String json(){
        JSONArray p=new JSONArray(),m=new JSONArray();for(Post post:posts)p.put(post.json());for(Metric v:metrics)m.put(metricJson(v));
        return object("schema",2,"active",active,"posts",p,"metrics",m).toString();
    }
    void mergeMetrics(List<Metric> rows){LinkedHashMap<String,Metric> m=new LinkedHashMap<>();for(Metric v:metrics)m.put(v.key(),v);for(Metric v:rows)m.put(v.key(),v);metrics=new ArrayList<>(m.values());}
    private static Long number(JSONObject x,String key){return x.isNull(key)||!x.has(key)?null:x.optLong(key);}
    static JSONObject object(Object... values){JSONObject o=new JSONObject();try{for(int i=0;i<values.length;i+=2)o.put((String)values[i],values[i+1]);return o;}catch(JSONException ex){throw new IllegalArgumentException(ex);}}
    private static void readMap(JSONObject x,Map<String,String> dest){if(x==null)return;Iterator<String> i=x.keys();while(i.hasNext()){String k=i.next();if(Arrays.asList(PLATFORMS).contains(k))dest.put(k,x.optString(k));}}
}
