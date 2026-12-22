package com.uploadbench.mobile;
import java.util.*;
public class ReleaseLogicTest {
    static void check(boolean c,String label){if(!c)throw new AssertionError(label);}
    static void reject(Runnable r){try{r.run();throw new AssertionError("Expected rejection");}catch(IllegalArgumentException | IllegalStateException ok){}}
    public static void main(String[] args){
        check(QueuePolicy.share(QueuePolicy.DRAFT).equals(QueuePolicy.SHARED),"initial handoff");
        check(QueuePolicy.confirm(QueuePolicy.SHARED).equals(QueuePolicy.CONFIRMED),"manual confirm");
        reject(()->QueuePolicy.confirm(QueuePolicy.DRAFT));
        reject(()->QueuePolicy.share(QueuePolicy.CONFIRMED));
        String input="platform,post_id,views,likes,comments,shares,source\r\nInstagram,\"post,1\",100,2,,4,\"official export\"\r\n";
        List<Metric> m=MetricsCsv.importRows(input,1);
        check(m.size()==1,"single row");
        check(m.get(0).post.equals("post,1"),"quoted comma");
        check(m.get(0).views==100L,"view number");
        check(m.get(0).comments==null,"unknown remains blank");
        check(m.get(0).shares==4L,"shares numeric");
        reject(()->MetricsCsv.importRows("wrong,format\n",1));
        reject(()->MetricsCsv.importRows("platform,post_id,views,likes,comments,shares\nX,1,-1,,,\n",1));
        reject(()->MetricsCsv.parse("\"unclosed"));
        check(MetricsCsv.importRows(MetricsCsv.export(m),2).get(0).post.equals("post,1"),"round-trip");
        check(MetricsCsv.cell("=2+2").startsWith("\"'"),"formula defense");
        System.out.println("PASS: 14 release logic assertions: honest queue states, CSV import/export, null metrics and rejection cases.");
    }
}
