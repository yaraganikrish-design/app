package com.uploadbench.mobile;

import android.app.*;
import android.content.*;
import android.content.ClipboardManager;
import android.content.res.ColorStateList;
import android.database.Cursor;
import android.graphics.*;
import android.graphics.drawable.GradientDrawable;
import android.net.Uri;
import android.os.Bundle;
import android.provider.OpenableColumns;
import android.text.*;
import android.view.*;
import android.widget.*;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.text.DateFormat;
import java.util.*;

public class MainActivity extends Activity {
    private static final int PICK=101,IMPORT=102,EXPORT=103;
    private static final int BG=0xff10131c,PANEL=0xff1b2030,EDGE=0xff343c50,TEXT=0xfff5f5fa,MUTED=0xffaeb8cc,ACCENT=0xffcdc5ff,GREEN=0xff8de9c2,AMBER=0xfff4c279;
    private Workspace w;
    private SharedPreferences prefs;
    private LinearLayout content,root,nav;private ScrollView scroll;
    private String tab="Compose", pickerPost="";
    private boolean storageError=false;
    private final java.util.concurrent.ExecutorService thumbnails=java.util.concurrent.Executors.newFixedThreadPool(2);
    private String pendingExport="";
    private boolean metricBusy=false;
    private final java.util.concurrent.ExecutorService metricWorker=java.util.concurrent.Executors.newSingleThreadExecutor();
    @Override public void onCreate(Bundle b){
        super.onCreate(b);if(android.os.Build.VERSION.SDK_INT>=30)getWindow().setDecorFitsSystemWindows(false);getWindow().setStatusBarColor(BG);getWindow().setNavigationBarColor(BG);
        prefs=getSharedPreferences("uploadbench_v2",MODE_PRIVATE);
        if(b!=null){pickerPost=b.getString("pickerPost","");tab=b.getString("tab","Compose");pendingExport=b.getString("exportKind","");}
        try{w=new Workspace(prefs.getString("workspace",""));}
        catch(IllegalArgumentException ex){storageError=true;w=new Workspace();}
        if(w.current()==null&&w.posts.isEmpty())w.create();else if(w.current()==null)w.active=w.posts.get(0).id;save();
        layout();render();
        if(storageError)new AlertDialog.Builder(this).setTitle("Local storage needs attention").setMessage("Existing saved data could not be read. Changes cannot be saved until you clear the workspace in Settings.").setPositiveButton("OK",null).show();
    }
    @Override protected void onSaveInstanceState(Bundle b){super.onSaveInstanceState(b);b.putString("pickerPost",pickerPost);b.putString("tab",tab);b.putString("exportKind",pendingExport);}
    private int dp(int px){return Math.round(px*getResources().getDisplayMetrics().density);}
    private GradientDrawable bg(int fill,int stroke,int r){GradientDrawable d=new GradientDrawable();d.setColor(fill);d.setCornerRadius(dp(r));if(stroke!=0)d.setStroke(dp(1),stroke);return d;}
    TextView text(String s,int size,int color,boolean bold){TextView t=new TextView(this);t.setText(s);t.setTextSize(size);t.setTextColor(color);t.setTypeface(Typeface.create(bold?"sans-serif-medium":"sans-serif",Typeface.NORMAL));return t;}
    LinearLayout col(){LinearLayout l=new LinearLayout(this);l.setOrientation(LinearLayout.VERTICAL);return l;}
    LinearLayout row(){LinearLayout l=new LinearLayout(this);l.setOrientation(LinearLayout.HORIZONTAL);l.setGravity(Gravity.CENTER_VERTICAL);return l;}
    private void gap(LinearLayout l,int n){View v=new View(this);l.addView(v,new LinearLayout.LayoutParams(1,dp(n)));}
    private LinearLayout card(){LinearLayout l=col();l.setPadding(dp(17),dp(17),dp(17),dp(17));l.setBackground(bg(PANEL,EDGE,21));return l;}
    private Button btn(String s,boolean primary,Runnable act){Button b=new Button(this);b.setText(s);b.setAllCaps(false);b.setTextColor(primary?BG:TEXT);b.setTextSize(14);b.setTypeface(Typeface.create("sans-serif-medium",Typeface.NORMAL));b.setBackground(new android.graphics.drawable.RippleDrawable(ColorStateList.valueOf(0x335e6b87),bg(primary?ACCENT:PANEL,primary?0:EDGE,14),null));b.setMinHeight(dp(48));b.setMinimumHeight(dp(48));b.setPadding(dp(10),dp(8),dp(10),dp(8));b.setOnClickListener(v->act.run());return b;}
    private void button(LinearLayout p,String s,boolean primary,Runnable act){p.addView(btn(s,primary,act),new LinearLayout.LayoutParams(-1,dp(48)));}
    private void two(LinearLayout p,String one,Runnable a,String two,Runnable b){LinearLayout r=row();r.addView(btn(one,false,a),new LinearLayout.LayoutParams(0,dp(48),1));LinearLayout.LayoutParams lp=new LinearLayout.LayoutParams(0,dp(48),1);lp.leftMargin=dp(8);r.addView(btn(two,false,b),lp);p.addView(r);}
    private void attach(LinearLayout c){content.addView(c,new LinearLayout.LayoutParams(-1,-2));gap(content,14);}
    private void layout(){
        root=col();root.setBackgroundColor(BG);
        root.setOnApplyWindowInsetsListener((v,i)->{if(android.os.Build.VERSION.SDK_INT>=30){android.graphics.Insets bars=i.getInsets(WindowInsets.Type.systemBars()|WindowInsets.Type.ime());v.setPadding(bars.left,bars.top,bars.right,bars.bottom);}else v.setFitsSystemWindows(true);return i;});
        LinearLayout top=row();top.setPadding(dp(20),dp(12),dp(20),dp(10));TextView mark=text("↑",24,BG,true);mark.setGravity(Gravity.CENTER);mark.setBackground(bg(ACCENT,0,13));top.addView(mark,new LinearLayout.LayoutParams(dp(43),dp(43)));LinearLayout brand=col();brand.setPadding(dp(11),0,0,0);brand.addView(text("UploadBench",21,TEXT,true));brand.addView(text("Your creator workspace",12,MUTED,false));top.addView(brand,new LinearLayout.LayoutParams(0,-2,1));TextView local=text("● Local",11,GREEN,true);local.setPadding(dp(9),dp(7),dp(9),dp(7));local.setBackground(bg(0xff233b33,0,12));top.addView(local);root.addView(top);
        scroll=new ScrollView(this);scroll.setFillViewport(true);content=col();content.setPadding(dp(20),dp(14),dp(20),dp(24));scroll.addView(content,new ScrollView.LayoutParams(-1,-2));root.addView(scroll,new LinearLayout.LayoutParams(-1,0,1));
        nav=row();nav.setPadding(dp(5),dp(8),dp(5),dp(7));nav.setBackgroundColor(PANEL);root.addView(nav,new LinearLayout.LayoutParams(-1,-2));
        setContentView(root);
    }
    private void render(){
        content.removeAllViews();nav.removeAllViews();for(String n:new String[]{"Compose","Projects","Queue","Analytics","Settings"}){
            boolean active=n.equals(tab);LinearLayout item=col();item.setGravity(Gravity.CENTER);item.setPadding(dp(2),dp(4),dp(2),dp(4));
            String glyph=n.equals("Compose")?"＋":n.equals("Projects")?"▤":n.equals("Queue")?"≡":n.equals("Analytics")?"▥":"⚙";
            TextView icon=text(glyph,21,active?ACCENT:MUTED,true);icon.setGravity(Gravity.CENTER);if(active)icon.setBackground(bg(0xff36324e,0,10));item.addView(icon,new LinearLayout.LayoutParams(dp(43),dp(30)));
            TextView t=text(n,10,active?ACCENT:MUTED,active);t.setGravity(Gravity.CENTER);item.addView(t);item.setContentDescription(n+(active?", selected":""));item.setFocusable(true);item.setOnClickListener(v->{tab=n;render();scroll.scrollTo(0,0);});nav.addView(item,new LinearLayout.LayoutParams(0,dp(59),1));
        }
        switch(tab){case "Projects":projects();break;case "Queue":queue();break;case "Analytics":analytics();break;case "Settings":settings();break;default:compose();}
    }
    private void head(String h,String s){content.addView(text(h,30,TEXT,true));gap(content,4);content.addView(text(s,13,MUTED,false));gap(content,18);}
    private Workspace.Post current(){Workspace.Post p=w.current();if(p==null){p=w.create();save();}return p;}
    private void save(){if(storageError){return;}prefs.edit().putString("workspace",w.json()).apply();}
    private String title(Workspace.Post p){return p.title.trim().isEmpty()?"Untitled post":p.title;}
    private void edit(LinearLayout p,String hint,String value,int lines,java.util.function.Consumer<String> changed){
        EditText e=new EditText(this);e.setText(value);e.setHint(hint);e.setTextColor(TEXT);e.setHintTextColor(MUTED);e.setTextSize(14);
        e.setGravity(Gravity.TOP);e.setMinLines(lines);e.setBackground(bg(BG,EDGE,10));e.setPadding(dp(12),dp(12),dp(12),dp(12));p.addView(e,new LinearLayout.LayoutParams(-1,-2));
        e.addTextChangedListener(new TextWatcher(){public void beforeTextChanged(CharSequence s,int st,int c,int a){}public void onTextChanged(CharSequence s,int a,int b,int c){changed.accept(s.toString());}public void afterTextChanged(Editable e){}});
    }
    private void compose(){
        Workspace.Post p=current();head("Create a post","One workspace. Your own audience.");
        LinearLayout overview=card();GradientDrawable g=new GradientDrawable(GradientDrawable.Orientation.TL_BR,new int[]{0xff3a345b,0xff22273a});g.setCornerRadius(dp(21));g.setStroke(dp(1),0xff514a77);overview.setBackground(g);overview.addView(text("CURRENT DRAFT",11,ACCENT,true));gap(overview,7);overview.addView(text(title(p),21,TEXT,true));gap(overview,9);overview.addView(text(p.media.size()+" files  ·  "+p.destinations.size()+" destinations selected",13,MUTED,false));gap(overview,5);overview.addView(text("Saved on this device",12,GREEN,false));attach(overview);
        LinearLayout media=card();media.addView(text("Media",17,TEXT,true));gap(media,6);
        if(p.media.isEmpty()){LinearLayout empty=col();empty.setGravity(Gravity.CENTER);empty.setPadding(dp(12),dp(20),dp(12),dp(20));empty.setBackground(bg(BG,EDGE,15));TextView plus=text("＋",34,ACCENT,true);plus.setGravity(Gravity.CENTER);empty.addView(plus);empty.addView(text("Add your media",16,TEXT,true));gap(empty,4);empty.addView(text("Photos or videos from your device",12,MUTED,false));media.addView(empty); }
        for(Workspace.Media m:new ArrayList<>(p.media)){
            LinearLayout r=row();ImageView preview=new ImageView(this);preview.setScaleType(ImageView.ScaleType.CENTER_CROP);preview.setBackground(bg(BG,EDGE,8));preview.setContentDescription("Preview of "+m.name);LinearLayout.LayoutParams pp=new LinearLayout.LayoutParams(dp(46),dp(46));pp.rightMargin=dp(10);r.addView(preview,pp);thumbnail(m,preview);
            TextView t=text(m.name+"\n"+pretty(m.size),13,TEXT,false);t.setMaxLines(3);t.setEllipsize(android.text.TextUtils.TruncateAt.END);r.addView(t,new LinearLayout.LayoutParams(0,-2,1));r.addView(btn("Remove",false,()->changeMedia(p,()->{p.media.remove(m);resetAll(p);releaseIfUnused(m.uri);save();render();})),new LinearLayout.LayoutParams(dp(86),dp(48)));media.addView(r);gap(media,5);
        }
        gap(media,7);button(media,"Add photos or videos",true,()->changeMedia(p,()->pick(p)));attach(media);
        LinearLayout fields=card();fields.addView(text("Post details",17,TEXT,true));gap(fields,10);if(p.hasAttempt()){fields.addView(text("Edits here do not modify posts already published. Reset a confirmation explicitly before another share.",12,AMBER,false));gap(fields,8);}
        fields.addView(text("Title",12,MUTED,false));gap(fields,5);edit(fields,"Give your post a name",p.title,1,s->{p.title=s;save();});gap(fields,12);
        fields.addView(text("Shared caption",12,MUTED,false));gap(fields,5);edit(fields,"Write the caption once",p.caption,4,s->{p.caption=s;save();});gap(fields,12);fields.addView(text("Hashtags",12,MUTED,false));gap(fields,5);edit(fields,"creator, app, design",p.tags,2,s->{p.tags=s;save();});gap(fields,6);fields.addView(text("Added once to every caption. Platform-specific tags or mentions may require manual setup.",12,MUTED,false));attach(fields);
        LinearLayout d=card();d.addView(text("Destinations",19,TEXT,true));gap(d,4);d.addView(text("Choose apps to include. Availability is checked on your phone.",12,MUTED,false));gap(d,12);
        two(d,"Select all",()->{p.destinations.addAll(Arrays.asList(Workspace.PLATFORMS));save();render();},"Clear selection",()->{p.destinations.clear();save();render();});gap(d,9);
        for(String name:Workspace.PLATFORMS){PlatformRoute.Platform platform=PlatformRoute.get(name);LinearLayout line=row();line.setPadding(0,dp(4),0,dp(4));line.addView(platformMark(platform));LinearLayout labels=col();labels.setPadding(dp(10),0,0,0);labels.addView(text(name,15,TEXT,true));labels.addView(text(installed(platform)?"App installed":"Check on device / not installed",11,MUTED,false));line.addView(labels,new LinearLayout.LayoutParams(0,-2,1));CheckBox c=new CheckBox(this);c.setButtonTintList(ColorStateList.valueOf(ACCENT));c.setChecked(p.destinations.contains(name));c.setContentDescription("Include "+name);c.setMinHeight(dp(48));c.setOnCheckedChangeListener((v,on)->{if(on)p.destinations.add(name);else p.destinations.remove(name);save();});line.setOnClickListener(v->c.setChecked(!c.isChecked()));line.addView(c);d.addView(line);}
        gap(d,9);button(d,"Customize captions",false,()->chooseCaption(p));attach(d);
        LinearLayout timing=card();timing.addView(text("Plan time",17,TEXT,true));gap(timing,5);timing.addView(text(p.scheduled==0?"Not planned":date(p.scheduled),13,MUTED,false));gap(timing,10);two(timing,"Choose time",()->schedule(p),"Clear time",()->{p.scheduled=0;save();render();});gap(timing,6);timing.addView(text("Local planning only. The app does not publish in the background.",12,MUTED,false));attach(timing);
        button(content,"Start publishing",true,()->{save();tab="Queue";render();scroll.scrollTo(0,0);String next=PostText.next(p.destinations,p.status);if(PostText.pending(p.destinations,p.status)==null&&next!=null)share(p,next);});
    }
    private void changeMedia(Workspace.Post p,Runnable action){
        if(!p.hasAttempt()){action.run();return;}
        new AlertDialog.Builder(this).setTitle("Change media?").setMessage("Changing the set of media resets the local sharing and confirmation status for this draft. Existing published posts remain unchanged.").setNegativeButton("Cancel",null).setPositiveButton("Continue",(d,v)->action.run()).show();
    }
    private void resetAll(Workspace.Post p){p.status.clear();p.links.clear();}
    private void pick(Workspace.Post p){pickerPost=p.id;Intent intent=new Intent(Intent.ACTION_OPEN_DOCUMENT);intent.addCategory(Intent.CATEGORY_OPENABLE);intent.setType("*/*");
        intent.putExtra(Intent.EXTRA_MIME_TYPES,new String[]{"image/*","video/*"});intent.putExtra(Intent.EXTRA_ALLOW_MULTIPLE,true);intent.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION|Intent.FLAG_GRANT_PERSISTABLE_URI_PERMISSION);
        try{startActivityForResult(intent,PICK);}catch(ActivityNotFoundException e){toast("File picker unavailable.");}
    }
    private void chooseCaption(Workspace.Post p){
        if(p.destinations.isEmpty()){toast("Choose at least one destination.");return;}
        String[] list=p.destinations.toArray(new String[0]);new AlertDialog.Builder(this).setTitle("Customize for").setItems(list,(d,i)->caption(p,list[i])).show();
    }
    private void caption(Workspace.Post p,String dest){
        EditText field=new EditText(this);field.setText(p.baseCaption(dest));field.setMinLines(3);
        new AlertDialog.Builder(this).setTitle(dest+" caption").setView(field).setNegativeButton("Cancel",null).setNeutralButton("Use shared",(d,v)->{p.overrides.remove(dest);save();render();}).setPositiveButton("Save",(d,v)->{p.overrides.put(dest,field.getText().toString());save();render();}).show();
    }
    private void schedule(Workspace.Post p){Calendar c=Calendar.getInstance();if(p.scheduled>0)c.setTimeInMillis(p.scheduled);new DatePickerDialog(this,(d,y,m,day)->{c.set(y,m,day);new TimePickerDialog(this,(t,h,min)->{c.set(Calendar.HOUR_OF_DAY,h);c.set(Calendar.MINUTE,min);c.set(Calendar.SECOND,0);c.set(Calendar.MILLISECOND,0);p.scheduled=c.getTimeInMillis();save();render();},c.get(Calendar.HOUR_OF_DAY),c.get(Calendar.MINUTE),true).show();},c.get(Calendar.YEAR),c.get(Calendar.MONTH),c.get(Calendar.DAY_OF_MONTH)).show();}
    private void projects(){
        head("Projects","Every draft and its local publishing history.");
        button(content,"New project",true,()->{w.create();save();tab="Compose";render();scroll.scrollTo(0,0);});gap(content,14);
        for(Workspace.Post p:new ArrayList<>(w.posts)){
            LinearLayout c=card();c.addView(text(title(p),17,TEXT,true));gap(c,5);
            c.addView(text(p.media.size()+" media  ·  "+p.confirmed()+"/"+p.destinations.size()+" manually confirmed",12,MUTED,false));
            gap(c,12);two(c,"Open",()->{w.active=p.id;save();tab="Compose";render();scroll.scrollTo(0,0);},"Queue",()->{w.active=p.id;save();tab="Queue";render();scroll.scrollTo(0,0);});
            gap(c,8);two(c,"Duplicate",()->duplicate(p),"Delete local",()->deletePost(p));attach(c);
        }
    }
    private void duplicate(Workspace.Post p){Workspace.Post n=w.create();n.title=title(p)+" copy";n.caption=p.caption;n.tags=p.tags;n.media.addAll(p.media);n.destinations.clear();n.destinations.addAll(p.destinations);n.overrides.putAll(p.overrides);save();render();toast("Project duplicated without publication confirmations.");}
    private void deletePost(Workspace.Post p){new AlertDialog.Builder(this).setTitle("Delete local project?").setMessage("This removes the draft and its local history. Your original media and published posts remain unchanged.").setNegativeButton("Cancel",null).setPositiveButton("Delete",(d,v)->{w.posts.remove(p);for(Workspace.Media m:p.media)releaseIfUnused(m.uri);if(w.posts.isEmpty())w.create();else if(w.current()==null)w.active=w.posts.get(0).id;save();render();}).show();}
    private void queue(){
        Workspace.Post p=current();head("Publishing queue",title(p)+" · "+p.confirmed()+"/"+p.destinations.size()+" confirmed by you");
        if(!p.destinations.isEmpty()){LinearLayout progress=card();progress.addView(text("Publishing progress",16,TEXT,true));gap(progress,8);ProgressBar bar=new ProgressBar(this,null,android.R.attr.progressBarStyleHorizontal);bar.setMax(p.destinations.size());bar.setProgress(p.confirmed());bar.setProgressTintList(ColorStateList.valueOf(GREEN));bar.setProgressBackgroundTintList(ColorStateList.valueOf(EDGE));progress.addView(bar,new LinearLayout.LayoutParams(-1,dp(10)));gap(progress,8);progress.addView(text(p.confirmed()+" of "+p.destinations.size()+" manually confirmed",13,MUTED,false));attach(progress);}
        String pending=PostText.pending(p.destinations,p.status),next=PostText.next(p.destinations,p.status);
        if(pending!=null){LinearLayout fast=card();fast.addView(text("Reviewing · "+pending,20,TEXT,true));gap(fast,6);fast.addView(text("After checking the actual post, confirm once to continue to the next destination.",12,MUTED,false));gap(fast,10);button(fast,"Published · Continue",true,()->finishAndNext(p,pending,true));gap(fast,8);two(fast,"Reopen",()->share(p,pending),"Do later",()->finishAndNext(p,pending,false));attach(fast);}
        else if(next!=null){LinearLayout fast=card();fast.addView(text("Next up · "+next,20,TEXT,true));gap(fast,6);fast.addView(text("Your caption and compatible media are ready. Final publication is confirmed in the social app.",12,MUTED,false));gap(fast,10);button(fast,"Share to "+next,true,()->share(p,next));attach(fast);}
        if(pending==null&&PostText.canGroupMeta(p.destinations,p.status,p.caption("Instagram"),p.caption("Facebook"))&&getPackageManager().getLaunchIntentForPackage("com.facebook.pages.app")!=null){LinearLayout meta=card();meta.addView(text("Facebook + Instagram",18,TEXT,true));gap(meta,5);meta.addView(text("Use Meta Business Suite for connected accounts. Select both, add the media there, then verify each post.",12,MUTED,false));gap(meta,8);button(meta,"Open Meta Business Suite",true,()->metaHandoff(p));attach(meta);}
        if(p.destinations.isEmpty()){LinearLayout c=card();c.addView(text("Choose destinations in Composer.",14,MUTED,false));attach(c);}
        if(p.scheduled>0){LinearLayout c=card();c.addView(text("Planned: "+date(p.scheduled),14,TEXT,true));c.addView(text(p.scheduled<System.currentTimeMillis()?"Planned time has passed. Review before sharing.":"Local plan. No background auto-publish.",12,AMBER,false));attach(c);}
        for(String dest:Workspace.PLATFORMS){
            if(!p.destinations.contains(dest))continue;LinearLayout c=card();LinearLayout heading=row();heading.addView(platformMark(PlatformRoute.get(dest)));TextView platformName=text(dest,18,TEXT,true);platformName.setPadding(dp(11),0,0,0);heading.addView(platformName);c.addView(heading);gap(c,6);
            String st=p.state(dest);c.addView(text(Workspace.CONFIRMED.equals(st)?"Confirmed by you":Workspace.SHARED.equals(st)?"Handoff started · publication unverified":QueuePolicy.DEFERRED.equals(st)?"Not published · deferred":"Not shared",12,Workspace.CONFIRMED.equals(st)?GREEN:MUTED,false));gap(c,10);
            String cap=p.caption(dest);c.addView(text(cap.length()>150?cap.substring(0,150)+"…":cap.isEmpty()?"No caption":cap,13,MUTED,false));gap(c,10);
            two(c,"Edit caption",()->caption(p,dest),"Copy caption",()->copy(p,dest));gap(c,8);
            if(Workspace.CONFIRMED.equals(st)){if(p.links.containsKey(dest))c.addView(text(p.links.get(dest),11,MUTED,false));gap(c,6);button(c,"Add post link",false,()->addPostLink(p,dest));gap(c,6);button(c,"Reset confirmation",false,()->new AlertDialog.Builder(this).setTitle("Reset confirmation?").setMessage("The post will not be deleted from the platform.").setNegativeButton("Cancel",null).setPositiveButton("Reset",(d,v)->{p.reset(dest);save();render();}).show());}
            else{button(c,"Share to "+dest,true,()->share(p,dest));if(p.media.size()>1){gap(c,7);button(c,"Choose media for this share",false,()->selectMedia(p,dest));}if(Workspace.SHARED.equals(st)){gap(c,7);button(c,"Record link & confirm",false,()->confirm(p,dest));}}
            attach(c);
        }
        LinearLayout hint=card();hint.addView(text("Actual publication",15,TEXT,true));gap(hint,5);hint.addView(text("UploadBench opens the intended official app when it accepts the content. If it cannot, you can use the share menu or open that app manually. Finish publishing and verify the correct account.",12,MUTED,false));attach(hint);
    }
    private void copy(Workspace.Post p,String dest){copyCaption(p,dest);toast("Caption copied.");}
    private void copyCaption(Workspace.Post p,String dest){ClipboardManager cm=(ClipboardManager)getSystemService(CLIPBOARD_SERVICE);if(cm!=null&&!p.caption(dest).isEmpty())cm.setPrimaryClip(ClipData.newPlainText("UploadBench caption",p.caption(dest)));}
    private void finishAndNext(Workspace.Post p,String dest,boolean confirmed){
        if(!Workspace.SHARED.equals(p.state(dest)))return;
        p.status.put(dest,confirmed?QueuePolicy.confirm(p.state(dest)):QueuePolicy.DEFERRED);
        save();render();scroll.scrollTo(0,0);
        if(PostText.pending(p.destinations,p.status)==null){String next=PostText.next(p.destinations,p.status);if(next!=null)share(p,next);}
    }
    private void metaHandoff(Workspace.Post p){
        if(!PostText.canGroupMeta(p.destinations,p.status,p.caption("Instagram"),p.caption("Facebook")))return;
        Intent launch=getPackageManager().getLaunchIntentForPackage("com.facebook.pages.app");
        if(launch==null){toast("Meta Business Suite is unavailable.");return;}
        copyCaption(p,"Instagram");
        try{startActivity(launch);p.status.put("Instagram",QueuePolicy.SHARED);p.status.put("Facebook",QueuePolicy.SHARED);save();render();}
        catch(ActivityNotFoundException|SecurityException ex){toast("Could not open Meta Business Suite.");}
    }
    private boolean installed(PlatformRoute.Platform p){try{getPackageManager().getPackageInfo(p.pkg,0);return true;}catch(android.content.pm.PackageManager.NameNotFoundException|SecurityException e){return false;}}
    private TextView platformMark(PlatformRoute.Platform p){TextView m=text(p.mark,15,p.color,true);m.setGravity(Gravity.CENTER);m.setBackground(bg(0xff242938,EDGE,12));m.setLayoutParams(new LinearLayout.LayoutParams(dp(43),dp(43)));return m;}
    private void handoffStarted(Workspace.Post p,String dest){p.status.put(dest,QueuePolicy.share(p.state(dest)));save();render();}
    private void fallback(Workspace.Post p,String dest,Intent original){
        PlatformRoute.Platform platform=PlatformRoute.get(dest);String info=installed(platform)?"This version of the app does not advertise a compatible share target for the selected media.":"The official app is not visible on this device.";
        new AlertDialog.Builder(this).setTitle("Share to "+dest).setMessage(info+" You can open the system share menu and choose the destination yourself, or open the official app and add the media manually. Publication is never automatic.")
            .setNegativeButton("Cancel",null).setNeutralButton("Open app",(d,v)->{Intent launch=getPackageManager().getLaunchIntentForPackage(platform.pkg);if(launch==null){toast("Official app unavailable. Install it from your app store.");return;}try{startActivity(launch);handoffStarted(p,dest);}catch(ActivityNotFoundException|SecurityException ex){toast("Could not open the app.");}})
            .setPositiveButton("Share menu",(d,v)->{try{Intent chooser=Intent.createChooser(new Intent(original).setPackage(null),"Choose "+dest);chooser.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);startActivity(chooser);handoffStarted(p,dest);}catch(ActivityNotFoundException|SecurityException ex){toast("Sharing unavailable. Open the official app directly.");}}).show();
    }
    private void selectMedia(Workspace.Post p,String dest){
        ArrayList<Workspace.Media> media=new ArrayList<>(p.media);String[] names=new String[media.size()];boolean[] chosen=new boolean[media.size()];for(int i=0;i<media.size();i++)names[i]=media.get(i).name;
        new AlertDialog.Builder(this).setTitle("Choose media for "+dest).setMultiChoiceItems(names,chosen,(d,i,on)->chosen[i]=on).setNegativeButton("Cancel",null).setPositiveButton("Share",(d,v)->{ArrayList<Workspace.Media> selection=new ArrayList<>();for(int i=0;i<chosen.length;i++)if(chosen[i])selection.add(media.get(i));shareSelected(p,dest,selection);}).show();
    }
    private void share(Workspace.Post p,String dest){
        ArrayList<String> types=new ArrayList<>();for(Workspace.Media m:p.media)types.add(m.type);if(p.media.size()>1&&PlatformRoute.validate(dest,types,p.caption(dest))!=null){selectMedia(p,dest);return;}shareSelected(p,dest,new ArrayList<>(p.media));
    }
    private void shareSelected(Workspace.Post p,String dest,List<Workspace.Media> selection){
        if(Workspace.CONFIRMED.equals(p.state(dest))){toast("Reset confirmation first to avoid duplicate posting.");return;}
        ArrayList<String> types=new ArrayList<>();for(Workspace.Media m:selection)types.add(m.type);String invalid=PlatformRoute.validate(dest,types,p.caption(dest));if(invalid!=null){toast(invalid);return;}
        ArrayList<Uri> uris=new ArrayList<>();String mime=PlatformRoute.mime(types);
        for(Workspace.Media m:selection){Uri u=Uri.parse(m.uri);try(InputStream in=getContentResolver().openInputStream(u)){if(in==null)throw new IllegalStateException();}catch(Exception e){toast("Media access expired: "+m.name+". Re-select it.");return;}uris.add(u);}
        Intent i=new Intent(uris.size()>1?Intent.ACTION_SEND_MULTIPLE:Intent.ACTION_SEND);
        i.setType(mime==null?"text/plain":mime);i.putExtra(Intent.EXTRA_TEXT,p.caption(dest));
        if(!p.title.isEmpty())i.putExtra(Intent.EXTRA_SUBJECT,p.title);
        if(!uris.isEmpty()){ClipData clip=ClipData.newUri(getContentResolver(),"UploadBench media",uris.get(0));for(int j=1;j<uris.size();j++)clip.addItem(new ClipData.Item(uris.get(j)));i.setClipData(clip);
            if(uris.size()>1)i.putParcelableArrayListExtra(Intent.EXTRA_STREAM,uris);else i.putExtra(Intent.EXTRA_STREAM,uris.get(0));i.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);}
        copyCaption(p,dest);
        Intent target=new Intent(i).setPackage(PlatformRoute.get(dest).pkg);
        if(target.resolveActivity(getPackageManager())!=null){try{startActivity(target);handoffStarted(p,dest);return;}catch(ActivityNotFoundException|SecurityException ignored){}}
        fallback(p,dest,i);
    }
    private void addPostLink(Workspace.Post p,String dest){
        EditText link=new EditText(this);link.setHint("Published post URL");link.setText(p.links.getOrDefault(dest,""));link.setInputType(android.text.InputType.TYPE_TEXT_VARIATION_URI|android.text.InputType.TYPE_CLASS_TEXT);
        new AlertDialog.Builder(this).setTitle("Add post link for analytics").setView(link).setNegativeButton("Cancel",null).setPositiveButton("Save",(d,v)->{String val=link.getText().toString().trim();if(val.isEmpty())p.links.remove(dest);else{Uri u=Uri.parse(val);if(!"https".equalsIgnoreCase(u.getScheme())||u.getHost()==null){toast("Invalid HTTPS link.");return;}p.links.put(dest,val);}save();render();}).show();
    }
    private void confirm(Workspace.Post p,String dest){EditText link=new EditText(this);link.setHint("Post link (optional)");link.setInputType(android.text.InputType.TYPE_TEXT_VARIATION_URI|android.text.InputType.TYPE_CLASS_TEXT);
        new AlertDialog.Builder(this).setTitle("Confirm "+dest+" publication?").setMessage("Confirm only after checking the post in your intended account. This confirmation is manual.").setView(link).setNegativeButton("Cancel",null).setPositiveButton("Confirm",(d,v)->{
            String val=link.getText().toString().trim();if(!val.isEmpty()){Uri u=Uri.parse(val);if(!"https".equalsIgnoreCase(u.getScheme())||u.getHost()==null){toast("Invalid HTTPS link; confirmation not saved.");return;}p.links.put(dest,val);}
            p.status.put(dest,QueuePolicy.confirm(p.state(dest)));save();render();
        }).show();
    }
    private void analytics(){
        head("Analytics","Public API snapshots and reported creator metrics.");
        LinearLayout a=card();a.addView(text(w.metrics.size()+" tracked posts",22,TEXT,true));gap(a,3);a.addView(text("Refresh public Bluesky and mastodon.social posts directly. Other platforms use manual entries and CSV imports. Views unavailable from public APIs stay blank.",12,MUTED,false));
        gap(a,12);button(a,"Refresh public post",true,()->publicMetricDialog(""));gap(a,8);button(a,"Add reported metrics",false,this::manualMetric);gap(a,8);two(a,"Import CSV",this::importCsv,"Export CSV",()->exportCsv(MetricsCsv.export(w.metrics),"uploadbench-analytics.csv"));gap(a,8);button(a,"Download CSV template",false,()->exportCsv("platform,post_id,views,likes,comments,shares,source\n","uploadbench-template.csv"));attach(a);
        for(Metric m:new ArrayList<>(w.metrics)){
            LinearLayout c=card();c.addView(text(m.platform,17,TEXT,true));c.addView(text(m.post+" · "+m.source,12,MUTED,false));gap(c,8);
            c.addView(text("Views "+num(m.views)+"     Likes "+num(m.likes)+"\nComments "+num(m.comments)+"     "+(m.source.equals("Public API snapshot")?(m.platform.equals("Bluesky")?"Reposts ":"Boosts "):"Shares ")+num(m.shares),14,TEXT,false));gap(c,6);c.addView(text("Recorded "+date(m.time),11,MUTED,false));gap(c,10);if(m.source.equals("Public API snapshot")){button(c,"Refresh counts",true,()->refreshPublic(m.post));gap(c,8);}button(c,"Remove local metric",false,()->{w.metrics.remove(m);save();render();});attach(c);
        }
        if(w.metrics.isEmpty())content.addView(text("No metrics yet. Refresh a public post or add real values from a creator dashboard.",13,MUTED,false));
        gap(content,12);LinearLayout dashboards=card();dashboards.addView(text("Official dashboards / platform pages",16,TEXT,true));gap(dashboards,8);String[] urls={"https://studio.youtube.com/","https://www.instagram.com/","https://business.facebook.com/","https://x.com/","https://www.linkedin.com/feed/","https://bsky.app/","https://mastodon.social/","https://www.threads.com/","https://analytics.pinterest.com/"};for(int i=0;i<Workspace.PLATFORMS.length;i++){String n=Workspace.PLATFORMS[i],url=urls[i];button(dashboards,"Open "+n,false,()->{try{startActivity(new Intent(Intent.ACTION_VIEW,Uri.parse(url)));}catch(ActivityNotFoundException ex){toast("Browser unavailable.");}});gap(dashboards,7);}attach(dashboards);
    }
    private void publicMetricDialog(String initial){if(metricBusy){toast("Refresh already running.");return;}EditText e=new EditText(this);e.setHint("https://bsky.app/profile/…/post/…");e.setInputType(android.text.InputType.TYPE_CLASS_TEXT|android.text.InputType.TYPE_TEXT_VARIATION_URI);e.setText(initial);new AlertDialog.Builder(this).setTitle("Public post link").setMessage("Bluesky or mastodon.social only. Your phone requests engagement counts directly. Cached values may lag; views are unavailable.").setView(e).setNegativeButton("Cancel",null).setPositiveButton("Refresh",(d,v)->refreshPublic(e.getText().toString())).show();}
    private void refreshPublic(String link){if(metricBusy){toast("Refresh already running.");return;}try{PublicMetricRoute.parse(link);}catch(IllegalArgumentException e){toast(e.getMessage());return;}metricBusy=true;toast("Refreshing public counts…");metricWorker.execute(()->{try{Metric m=PublicMetrics.refresh(link);runOnUiThread(()->{metricBusy=false;if(isDestroyed())return;w.mergeMetrics(Collections.singletonList(m));save();render();toast("Public counts refreshed.");});}catch(Exception e){runOnUiThread(()->{metricBusy=false;if(!isDestroyed())toast("Public refresh unavailable. Check the link or try later.");});}});}
    private void manualMetric(){
        LinearLayout fields=col();fields.setPadding(dp(18),dp(5),dp(18),dp(5));EditText[] es=new EditText[6];
        String[] hints={"Platform","Post ID / link","Views (optional)","Likes (optional)","Comments (optional)","Shares (optional)"};
        for(int i=0;i<hints.length;i++){es[i]=new EditText(this);es[i].setHint(hints[i]);if(i>=2)es[i].setInputType(android.text.InputType.TYPE_CLASS_NUMBER);fields.addView(es[i]);}
        ScrollView sv=new ScrollView(this);sv.addView(fields);
        AlertDialog dialog=new AlertDialog.Builder(this).setTitle("Record platform metrics").setView(sv).setNegativeButton("Cancel",null).setPositiveButton("Save",null).create();
        dialog.setOnShowListener(d->dialog.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener(v->{
            try{String p=es[0].getText().toString().trim(),id=es[1].getText().toString().trim();if(p.isEmpty()||id.isEmpty())throw new IllegalArgumentException("Platform and post ID are required.");
                Metric m=new Metric(p,id,"Manual entry",System.currentTimeMillis(),MetricsCsv.value(es[2].getText().toString()),MetricsCsv.value(es[3].getText().toString()),MetricsCsv.value(es[4].getText().toString()),MetricsCsv.value(es[5].getText().toString()));
                w.mergeMetrics(Collections.singletonList(m));save();dialog.dismiss();render();
            }catch(IllegalArgumentException e){toast(e.getMessage());}}));dialog.show();
    }
    private void importCsv(){Intent i=new Intent(Intent.ACTION_OPEN_DOCUMENT);i.addCategory(Intent.CATEGORY_OPENABLE);i.setType("*/*");i.putExtra(Intent.EXTRA_MIME_TYPES,new String[]{"text/csv","text/plain","application/csv","application/vnd.ms-excel"});try{startActivityForResult(i,IMPORT);}catch(ActivityNotFoundException e){toast("File picker unavailable.");}}
    private void exportCsv(String data,String name){pendingExport=name;Intent i=new Intent(Intent.ACTION_CREATE_DOCUMENT);i.addCategory(Intent.CATEGORY_OPENABLE);i.setType("text/csv");i.putExtra(Intent.EXTRA_TITLE,name);try{startActivityForResult(i,EXPORT);}catch(ActivityNotFoundException e){toast("File picker unavailable.");}}
    private void settings(){
        head("Settings","Your workspace belongs to you.");
        LinearLayout c=card();c.addView(text("Free for creators",19,TEXT,true));gap(c,8);c.addView(text("No ads, subscriptions, premium feature gates, paid API or developer-operated cloud. Optional support can be added after store payment configuration; it will never unlock functionality.",13,MUTED,false));attach(c);
        LinearLayout p=card();p.addView(text("Privacy & permissions",17,TEXT,true));gap(p,8);p.addView(text("Internet permission is used only when you explicitly refresh a public Bluesky or mastodon.social post. No background automation service is requested. Files remain with their original source. A temporary read grant is given to the destination receiving your share. Captions, queue and reported metrics are saved on your phone. The receiving social app handles uploads independently.",13,MUTED,false));attach(p);
        LinearLayout z=card();z.addView(text("Device data",17,TEXT,true));gap(z,8);z.addView(text("Local drafts and analytics are not synced. Deleting this app removes its workspace. Original files and published posts are not deleted by UploadBench.",13,MUTED,false));gap(z,10);button(z,"Clear all local data",false,()->new AlertDialog.Builder(this).setTitle("Clear workspace?").setMessage("This deletes all local drafts, metrics and confirmation records. It won't delete published posts or original media.").setNegativeButton("Cancel",null).setPositiveButton("Clear",(d,v)->{Set<String> old=new HashSet<>();for(Workspace.Post pp:w.posts)for(Workspace.Media m:pp.media)old.add(m.uri);w=new Workspace();w.create();for(String u:old)releaseIfUnused(u);storageError=false;prefs.edit().clear().apply();save();tab="Compose";render();}).show());attach(z);
    }
    @Override protected void onActivityResult(int req,int result,Intent data){
        super.onActivityResult(req,result,data);if(result!=RESULT_OK||data==null)return;
        if(req==PICK){Workspace.Post p=w.find(pickerPost);if(p==null){toast("Draft no longer available.");return;}ArrayList<Uri> us=new ArrayList<>();if(data.getClipData()!=null)for(int n=0;n<data.getClipData().getItemCount();n++){Uri u=data.getClipData().getItemAt(n).getUri();if(u!=null)us.add(u);}else if(data.getData()!=null)us.add(data.getData());
            int added=0;for(Uri u:us){String type=getContentResolver().getType(u);if(!"content".equals(u.getScheme())||type==null||!(type.startsWith("image/")||type.startsWith("video/")))continue;boolean exists=false;for(Workspace.Media m:p.media)if(m.uri.equals(u.toString()))exists=true;if(exists)continue;
                try(InputStream in=getContentResolver().openInputStream(u)){if(in==null)continue;}catch(Exception ex){continue;}
                try{getContentResolver().takePersistableUriPermission(u,Intent.FLAG_GRANT_READ_URI_PERMISSION);}catch(SecurityException e){toast("File provider may require re-selection after restart.");}
                String name="Selected media";long size=-1L;
                try(Cursor c=getContentResolver().query(u,new String[]{OpenableColumns.DISPLAY_NAME,OpenableColumns.SIZE},null,null,null)){if(c!=null&&c.moveToFirst()){if(!c.isNull(0))name=c.getString(0);if(!c.isNull(1))size=c.getLong(1);}}catch(Exception ignored){}
                p.media.add(new Workspace.Media(u.toString(),name,type,size));added++;
            }if(added>0)resetAll(p);save();render();toast(added+" file(s) added.");
        }else if(req==IMPORT&&data.getData()!=null){try(InputStream in=getContentResolver().openInputStream(data.getData())){if(in==null)throw new IOException();ByteArrayOutputStream buf=new ByteArrayOutputStream();byte[] block=new byte[8192];int count;while((count=in.read(block))!=-1){if(buf.size()+count>5*1024*1024)throw new IllegalArgumentException("CSV is larger than 5 MB.");buf.write(block,0,count);}List<Metric> rows=MetricsCsv.importRows(new String(buf.toByteArray(),StandardCharsets.UTF_8),System.currentTimeMillis());w.mergeMetrics(rows);save();render();toast(rows.size()+" rows imported locally.");}catch(Exception e){toast(e instanceof IllegalArgumentException?e.getMessage():"Unable to read CSV.");}
        }else if(req==EXPORT&&data.getData()!=null){try(OutputStream out=getContentResolver().openOutputStream(data.getData(),"wt")){if(out==null)throw new IOException();String csv=pendingExport.equals("uploadbench-template.csv")?"platform,post_id,views,likes,comments,shares,source\n":MetricsCsv.export(w.metrics);out.write(csv.getBytes(StandardCharsets.UTF_8));toast("CSV exported.");}catch(Exception ex){toast("Could not save CSV.");}pendingExport="";}
    }
    private void releaseIfUnused(String s){for(Workspace.Post p:w.posts)for(Workspace.Media m:p.media)if(m.uri.equals(s))return;try{getContentResolver().releasePersistableUriPermission(Uri.parse(s),Intent.FLAG_GRANT_READ_URI_PERMISSION);}catch(Exception ignored){}}
    private void thumbnail(Workspace.Media m,ImageView image){
        if(android.os.Build.VERSION.SDK_INT<29)return;
        thumbnails.execute(()->{try{Bitmap b=getContentResolver().loadThumbnail(Uri.parse(m.uri),new android.util.Size(dp(92),dp(92)),null);runOnUiThread(()->{if(!isDestroyed())image.setImageBitmap(b);});}catch(Exception ignored){}});
    }
    @Override protected void onDestroy(){thumbnails.shutdownNow();metricWorker.shutdownNow();super.onDestroy();}
    private String pretty(long n){if(n<0)return "Size unavailable";if(n<1024*1024)return (n/1024)+" KB";return String.format(Locale.ROOT,"%.1f MB",n/1048576.0);}
    private String date(long n){return DateFormat.getDateTimeInstance(DateFormat.MEDIUM,DateFormat.SHORT).format(new Date(n));}
    private String num(Long n){return n==null?"—":String.format(Locale.getDefault(),"%,d",n);}
    private void toast(String s){Toast.makeText(this,s,Toast.LENGTH_LONG).show();}
}
