package com.uploadbench.mobile;
import java.util.*;
import java.util.regex.*;
final class PostText {
    static List<String> tags(String raw){LinkedHashMap<String,String> out=new LinkedHashMap<>();for(String s:raw.split("[\\s,]+")){String t=s.replaceFirst("^#+","");if(!t.matches("[\\p{L}\\p{M}\\p{N}_]{1,40}")||!t.matches(".*[\\p{L}\\p{N}].*"))continue;String tag="#"+t;out.putIfAbsent(tag.toLowerCase(Locale.ROOT),tag);if(out.size()==20)break;}return new ArrayList<>(out.values());}
    static String compose(String base,String raw){Set<String> existing=new HashSet<>();Matcher m=Pattern.compile("#[\\p{L}\\p{M}\\p{N}_]+").matcher(base);while(m.find())existing.add(m.group().toLowerCase(Locale.ROOT));List<String> extra=new ArrayList<>();for(String tag:tags(raw))if(!existing.contains(tag.toLowerCase(Locale.ROOT)))extra.add(tag);String clean=base.trim();return clean+(extra.isEmpty()?"":(clean.isEmpty()?"":"\n\n")+String.join(" ",extra));}
    static String next(Collection<String> destinations,Map<String,String> status){for(String name:PlatformRoute.labels())if(destinations.contains(name)&&QueuePolicy.DRAFT.equals(status.getOrDefault(name,QueuePolicy.DRAFT)))return name;return null;}

    static String pending(Collection<String> destinations,Map<String,String> status){for(String name:PlatformRoute.labels())if(destinations.contains(name)&&QueuePolicy.SHARED.equals(status.get(name)))return name;return null;}
    static boolean canGroupMeta(Collection<String> destinations,Map<String,String> status,String instagramCaption,String facebookCaption){return destinations.contains("Instagram")&&destinations.contains("Facebook")&&QueuePolicy.DRAFT.equals(status.getOrDefault("Instagram",QueuePolicy.DRAFT))&&QueuePolicy.DRAFT.equals(status.getOrDefault("Facebook",QueuePolicy.DRAFT))&&instagramCaption.equals(facebookCaption);}
}
