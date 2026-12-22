package com.uploadbench.mobile;
import java.util.*;

final class MetricsCsv {
    static List<List<String>> parse(String text) {
        ArrayList<List<String>> all=new ArrayList<>(); ArrayList<String> row=new ArrayList<>();
        StringBuilder field=new StringBuilder();boolean q=false;
        for(int i=0;i<text.length();i++){
            char c=text.charAt(i);
            if(q){
                if(c=='"'&&i+1<text.length()&&text.charAt(i+1)=='"'){field.append('"');i++;}
                else if(c=='"')q=false;else field.append(c);
            }else if(c=='"'&&field.length()==0)q=true;
            else if(c==','){row.add(field.toString());field.setLength(0);}
            else if(c=='\r'||c=='\n'){
                if(c=='\r'&&i+1<text.length()&&text.charAt(i+1)=='\n')i++;
                row.add(field.toString());all.add(row);row=new ArrayList<>();field.setLength(0);
            }else field.append(c);
        }
        if(q)throw new IllegalArgumentException("Malformed CSV quotation.");
        if(field.length()>0||!row.isEmpty()){row.add(field.toString());all.add(row);}
        return all;
    }
    static List<Metric> importRows(String text,long now){
        List<List<String>> rows=parse(text);if(rows.isEmpty())throw new IllegalArgumentException("CSV is empty.");
        List<String> header=rows.get(0);Map<String,Integer> idx=new HashMap<>();
        for(int i=0;i<header.size();i++)idx.put(header.get(i).replace("\uFEFF","").trim().toLowerCase(Locale.ROOT),i);
        for(String k:Arrays.asList("platform","post_id","views","likes","comments","shares"))if(!idx.containsKey(k))throw new IllegalArgumentException("Missing column: "+k);
        ArrayList<Metric> out=new ArrayList<>();
        for(int i=1;i<rows.size();i++){
            List<String> r=rows.get(i);boolean blank=true;for(String x:r)if(!x.trim().isEmpty())blank=false;if(blank)continue;
            String p=get(r,idx.get("platform")),id=get(r,idx.get("post_id"));
            if(p.isEmpty()||id.isEmpty())throw new IllegalArgumentException("Missing platform or post ID at row "+(i+1));
            String src=idx.containsKey("source")?get(r,idx.get("source")):"Imported CSV";
            out.add(new Metric(p,id,src.isEmpty()?"Imported CSV":src,now,value(get(r,idx.get("views"))),value(get(r,idx.get("likes"))),value(get(r,idx.get("comments"))),value(get(r,idx.get("shares")))));
        }
        return out;
    }
    static Long value(String s){if(s.trim().isEmpty())return null;try{long n=Long.parseLong(s.trim());if(n<0)throw new NumberFormatException();return n;}catch(NumberFormatException ex){throw new IllegalArgumentException("Metric counts must be non-negative integers or blank.");}}
    private static String get(List<String> r,int index){return index<r.size()?r.get(index).trim():"";}
    static String cell(String s){if(s==null)return "";String value=s; // Avoid formula injection when users open exported CSV.
        if(!value.isEmpty()&&"=+-@\t\r".indexOf(value.charAt(0))>=0)value="'"+value;
        return "\""+value.replace("\"","\"\"")+"\"";}
    static String export(List<Metric> metrics){StringBuilder b=new StringBuilder("platform,post_id,views,likes,comments,shares,source\n");for(Metric m:metrics){b.append(cell(m.platform)).append(',').append(cell(m.post)).append(',').append(m.views==null?"":m.views).append(',').append(m.likes==null?"":m.likes).append(',').append(m.comments==null?"":m.comments).append(',').append(m.shares==null?"":m.shares).append(',').append(cell(m.source)).append('\n');}return b.toString();}
}
