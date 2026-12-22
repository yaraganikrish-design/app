import csv, os, sys, threading, tkinter as tk, webbrowser, time
from tkinter import ttk, filedialog, messagebox, simpledialog
from pathlib import Path
from core import *
BG='#10131d'; PANEL='#1b2030'; EDGE='#30394c'; TEXT='#f4f5fb'; MUTED='#aeb8cd'; PURPLE='#cdc5ff'; GREEN='#8de9c2'
class App:
    def __init__(self,root):
        self.root=root;root.title('UploadBench · Creator workspace');root.geometry('1200x780');root.minsize(950,650);root.configure(bg=BG)
        self.path=Path(os.getenv('LOCALAPPDATA',str(Path.home()/'.local/share')))/'UploadBench'/'workspace.json'
        try:self.data=load_workspace(self.path);self.readonly=False
        except Exception:
            self.data={'projects':[new_project()],'metrics':[]};self.readonly=True;messagebox.showerror('Workspace error','Saved data could not be read. This session will not overwrite it.')
        self.index=0;self.tab='Compose';self.busy=False;self.open_widgets={};self.statusvar=tk.StringVar(value='Local workspace · no subscription')
        self.make_style();self.build();root.protocol('WM_DELETE_WINDOW',self.close)
    def make_style(self):
        st=ttk.Style();st.theme_use('clam');st.configure('TButton',background=PANEL,foreground=TEXT,bordercolor=EDGE,focuscolor=PURPLE,padding=9,font=('Segoe UI',10));st.map('TButton',background=[('active','#30394c')]);st.configure('Accent.TButton',background=PURPLE,foreground=BG,font=('Segoe UI Semibold',10));st.map('Accent.TButton',background=[('active','#b6a8ff')]);st.configure('TCheckbutton',background=PANEL,foreground=TEXT,font=('Segoe UI',10));st.map('TCheckbutton',background=[('active',PANEL)],foreground=[('active',TEXT)]);st.configure('TCombobox',fieldbackground=PANEL,foreground=TEXT)
    def label(self,p,t,size=11,color=TEXT,bold=False):return tk.Label(p,text=t,bg=p['bg'],fg=color,font=('Segoe UI Semibold' if bold else 'Segoe UI',size),wraplength=760,justify='left',anchor='w')
    def button(self,p,t,fn,accent=False):return ttk.Button(p,text=t,command=fn,style='Accent.TButton' if accent else 'TButton')
    def card(self,p):return tk.Frame(p,bg=PANEL,highlightbackground=EDGE,highlightthickness=1,padx=16,pady=12)
    def p(self):return self.data['projects'][self.index]
    def save(self):
        if self.readonly:return
        try:save_workspace(self.path,self.data)
        except OSError as e:self.statusvar.set('Could not save local workspace: '+str(e))
    def collect(self):
        if self.tab!='Compose' or not self.open_widgets:return
        p=self.p();p['title']=self.open_widgets['title'].get();p['caption']=self.open_widgets['caption'].get('1.0','end-1c');p['tags']=self.open_widgets['tags'].get();p['destinations']=[k for k,v in self.open_widgets['dest'].items() if v.get()];self.save()
    def build(self):
        self.shell=tk.Frame(self.root,bg=BG);self.shell.pack(fill='both',expand=True)
        nav=tk.Frame(self.shell,bg=PANEL,width=240,padx=15,pady=19);nav.pack(side='left',fill='y');nav.pack_propagate(False)
        self.label(nav,'↑  UploadBench',21, TEXT,True).pack(fill='x');self.label(nav,'CREATOR WORKSPACE',10,GREEN,True).pack(fill='x',pady=(2,23));
        for n in ('Compose','Queue','Analytics','Settings'):self.button(nav,n,lambda n=n:self.switch(n),n==self.tab).pack(fill='x',pady=3)
        self.label(nav,'PROJECTS',10,MUTED,True).pack(fill='x',pady=(24,6));self.projects=tk.Listbox(nav,bg=BG,fg=TEXT,selectbackground='#51486b',relief='flat',font=('Segoe UI',10),height=10,exportselection=False,highlightthickness=0)
        self.projects.pack(fill='both',expand=True);self.projects.bind('<<ListboxSelect>>',self.select_project);self.project_list();self.button(nav,'＋ New project',self.new,True).pack(fill='x',pady=8);self.button(nav,'Delete local project',self.delete).pack(fill='x');
        area=tk.Frame(self.shell,bg=BG,padx=22,pady=16);area.pack(side='left',fill='both',expand=True)
        self.head=self.label(area,'',26,TEXT,True);self.head.pack(fill='x');self.sub=self.label(area,'',11,MUTED);self.sub.pack(fill='x',pady=(3,15));
        self.canvas=tk.Canvas(area,bg=BG,highlightthickness=0);scroll=ttk.Scrollbar(area,orient='vertical',command=self.canvas.yview);scroll.pack(side='right',fill='y');self.canvas.pack(side='left',fill='both',expand=True);self.canvas.configure(yscrollcommand=scroll.set);self.main=tk.Frame(self.canvas,bg=BG);self.win=self.canvas.create_window((0,0),window=self.main,anchor='nw');self.main.bind('<Configure>',lambda e:self.canvas.configure(scrollregion=self.canvas.bbox('all')));self.canvas.bind('<Configure>',lambda e:self.canvas.itemconfig(self.win,width=e.width));self.canvas.bind_all('<MouseWheel>',lambda e:self.canvas.yview_scroll(int(-e.delta/120),'units'))
        self.label(self.root,'',10).destroy();bar=tk.Label(self.root,textvariable=self.statusvar,bg='#151925',fg=GREEN,font=('Segoe UI',10),anchor='w',padx=16,pady=8);bar.pack(fill='x',side='bottom');self.render()
    def project_list(self):
        self.projects.delete(0,'end');[self.projects.insert('end',p['title'] or 'Untitled draft') for p in self.data['projects']];self.projects.selection_set(self.index)
    def select_project(self,e):
        s=self.projects.curselection()
        if s and s[0]!=self.index:self.collect();self.index=s[0];self.render()
    def switch(self,t):self.collect();self.tab=t;self.project_list();self.render()
    def new(self):self.collect();self.data['projects'].insert(0,new_project());self.index=0;self.tab='Compose';self.save();self.project_list();self.render()
    def delete(self):
        if messagebox.askyesno('Delete local draft','Remove this draft and local history? Original files and published posts stay unchanged.'):
            self.data['projects'].pop(self.index);self.data['projects'] or self.data['projects'].append(new_project());self.index=0;self.tab='Compose';self.save();self.project_list();self.render()
    def render(self):
        for child in self.main.winfo_children():child.destroy()
        self.open_widgets={};self.head.config(text={'Compose':'Create a post','Queue':'Publishing queue','Analytics':'Performance overview','Settings':'Workspace settings'}[self.tab]);self.sub.config(text={'Compose':'Create once, then keep publishing from one queue.','Queue':'Confirm each post once, then automatically open the next draft.','Analytics':'Public snapshots where supported; other metrics are manually reported.','Settings':'Your projects and metrics are stored on this PC.'}[self.tab]);getattr(self,self.tab.lower())();self.canvas.yview_moveto(0)
    def input(self,card,label,value,multi=False):
        self.label(card,label,10,MUTED,True).pack(fill='x',pady=(8,4));w=tk.Text(card,height=5,wrap='word',bg=BG,fg=TEXT,insertbackground=TEXT,font=('Segoe UI',11),relief='flat',padx=9,pady=8) if multi else tk.Entry(card,bg=BG,fg=TEXT,insertbackground=TEXT,font=('Segoe UI',11),relief='flat');w.pack(fill='x',ipady=5);w.insert('1.0' if multi else 0,value);return w
    def compose(self):
        p=self.p();a=self.card(self.main);a.pack(fill='x',pady=(0,12));self.label(a,'Post details',16,TEXT,True).pack(fill='x');self.open_widgets['title']=self.input(a,'PROJECT TITLE',p['title']);self.open_widgets['caption']=self.input(a,'SHARED CAPTION',p['caption'],True);self.open_widgets['tags']=self.input(a,'HASHTAGS · space or comma separated',p['tags']);
        self.label(a,'Hashtags become caption text; special platform metadata and @mentions are not automatically resolved.',10,MUTED).pack(fill='x',pady=7)
        media=self.card(self.main);media.pack(fill='x',pady=(0,12));self.label(media,'Media files',16,TEXT,True).pack(fill='x');self.label(media,'Select once. Use the saved paths when a website asks for media.',10,MUTED).pack(fill='x');[self.label(media,Path(f).name,11).pack(fill='x',pady=3) for f in p['files']];r=tk.Frame(media,bg=PANEL);r.pack(fill='x',pady=8);self.button(r,'Add files',self.pick,True).pack(side='left');self.button(r,'Clear selection',self.clear_files).pack(side='left',padx=8)
        d=self.card(self.main);d.pack(fill='x',pady=(0,12));self.label(d,'Destinations',16,TEXT,True).pack(fill='x');self.open_widgets['dest']={};grid=tk.Frame(d,bg=PANEL);grid.pack(fill='x',pady=7)
        for i,n in enumerate(PLATFORMS):v=tk.BooleanVar(value=n in p['destinations']);self.open_widgets['dest'][n]=v;ttk.Checkbutton(grid,text=n,variable=v).grid(row=i//3,column=i%3,sticky='w',padx=9,pady=7);grid.columnconfigure(i%3,weight=1)
        self.button(d,'Customize platform caption',self.custom).pack(fill='x');self.button(self.main,'Start publishing',self.start_publishing,True).pack(fill='x',pady=6)
    def pick(self):
        self.collect();files=filedialog.askopenfilenames(filetypes=[('Media','*.png *.jpg *.jpeg *.webp *.mp4 *.mov *.m4v'),('All files','*.*')]);self.p()['files']=list(dict.fromkeys(self.p()['files']+list(files)));self.save();self.render()
    def clear_files(self):self.collect();self.p()['files']=[];self.save();self.render()
    def custom(self):
        self.collect();p=self.p();n=simpledialog.askstring('Destination','Platform name: '+', '.join(PLATFORMS));
        if n in PLATFORMS:
            c=simpledialog.askstring(n+' caption','Enter an override, or blank to use shared caption.',initialvalue=p['overrides'].get(n,''));
            if c is not None:
                if c:p['overrides'][n]=c
                else:p['overrides'].pop(n,None)
                self.save();self.render()
    def delivery_caption(self,n):p=self.p();return caption(p['overrides'].get(n,p['caption']),p['tags'])
    def copy_text(self,value):
        if value:self.root.clipboard_clear();self.root.clipboard_append(value);self.root.update_idletasks()
    def start_publishing(self):
        self.switch('Queue')
        p=self.p();n=next_destination(p)
        if not pending_destination(p) and n:self.handoff(n)
    def next_after(self,n,confirmed):
        p=self.p()
        if p['status'].get(n)!='handoff':return
        p['status'][n]='confirmed' if confirmed else 'deferred'
        self.save()
        self.render()
        if not pending_destination(p):
            nxt=next_destination(p)
            if nxt:self.handoff(nxt)
    def meta_handoff(self):
        p=self.p()
        if not can_group_meta(p):return
        if not self.delivery_caption('Instagram') and not p['files']:
            messagebox.showinfo('Add content','Add a caption or media first.');return
        self.copy_text(self.delivery_caption('Instagram'))
        if webbrowser.open('https://business.facebook.com/'):
            for n in ('Instagram','Facebook'):p['status'][n]='handoff'
            self.save();self.statusvar.set('Meta opened · select both connected accounts and verify each post');self.render()
        else:messagebox.showerror('Browser','Could not open the default browser.')
    def copy_paths(self):
        value=media_path_text(self.p()['files'])
        if value:self.copy_text(value);self.statusvar.set('File paths copied · paste into the browser file chooser')
        else:messagebox.showinfo('Media missing','Select the media again.')

    def handoff(self,n):
        p=self.p();
        if p['status'].get(n)=='confirmed':messagebox.showinfo('Already confirmed','Reset local confirmation before another handoff.');return
        c=self.delivery_caption(n)
        if not c and not p['files']:messagebox.showinfo('Add content','Add a caption or media first.');return
        if c:self.copy_text(c)
        if webbrowser.open(destination_url(n,c)):p['status'][n]='handoff';self.save();self.statusvar.set(n+' opened · caption copied if available · publication unverified');self.render()
        else:messagebox.showerror('Browser','Could not open the default browser.')
    def queue(self):
        p=self.p();selected=[n for n in PLATFORMS if n in p['destinations']]
        done=sum(p['status'].get(n)=='confirmed' for n in selected)
        a=self.card(self.main);a.pack(fill='x',pady=(0,12))
        self.label(a,f'{done} / {len(selected)} published · user verified',18,GREEN,True).pack(fill='x')
        pending=pending_destination(p);n=next_destination(p)
        if pending:
            self.label(a,'Currently reviewing: '+pending,20,TEXT,True).pack(fill='x',pady=(10,4))
            self.label(a,'Only confirm if you verified the post. The next draft will open immediately.',10,MUTED).pack(fill='x')
            self.button(a,'Published · Continue',lambda:self.next_after(pending,True),True).pack(fill='x',pady=8)
            r=tk.Frame(a,bg=PANEL);r.pack(fill='x')
            self.button(r,'Reopen '+pending,lambda:self.handoff(pending)).pack(side='left')
            self.button(r,'Not published · do later',lambda:self.next_after(pending,False)).pack(side='left',padx=6)
        elif n:self.button(a,'Open '+n,lambda:self.handoff(n),True).pack(fill='x',pady=9)
        else:self.label(a,'All selected drafts reviewed. Deferred posts can be reopened below.',11,MUTED).pack(fill='x',pady=8)
        if can_group_meta(p) and not pending:
            self.button(a,'Facebook + Instagram in Meta Business Suite',self.meta_handoff).pack(fill='x',pady=6)
            self.label(a,'For connected Facebook Pages and Instagram accounts. Select both inside Meta; verify both separately.',10,MUTED).pack(fill='x')
        if p['files']:
            self.button(a,'Copy saved media paths',self.copy_paths).pack(fill='x',pady=(8,3))
            self.label(a,'Paste paths in the browser file chooser (replaces clipboard caption; use Copy caption below to restore it).',10,MUTED).pack(fill='x')
        for n in selected:
            q=self.card(self.main);q.pack(fill='x',pady=(0,10));self.label(q,n,16,TEXT,True).pack(fill='x');state=p['status'].get(n,'draft');self.label(q,{'draft':'Not opened','handoff':'Opened · unverified','confirmed':'Confirmed by you','deferred':'Not published · deferred'}.get(state,'Unknown status'),10,GREEN if state=='confirmed' else MUTED).pack(fill='x');self.label(q,self.delivery_caption(n)[:260] or 'No caption',10,MUTED).pack(fill='x',pady=5);r=tk.Frame(q,bg=PANEL);r.pack(fill='x');
            if state!='confirmed':self.button(r,'Copy & open',lambda n=n:self.handoff(n)).pack(side='left');self.button(r,'Copy caption',lambda n=n:self.copy_text(self.delivery_caption(n))).pack(side='left',padx=4);
            if state=='handoff':self.button(r,'Record link & confirm',lambda n=n:self.confirm(n),True).pack(side='left',padx=8)
            if state=='confirmed':self.button(r,'Add post link',lambda n=n:self.add_link(n)).pack(side='left');self.button(r,'Reset confirmation',lambda n=n:self.reset(n)).pack(side='left',padx=5);self.label(q,p['links'].get(n,''),10,MUTED).pack(fill='x')
    def confirm(self,n):
        if not messagebox.askyesno('Verify post','Have you checked your actual published post in the intended account?'):return
        link=simpledialog.askstring('Published post','Paste optional HTTPS link for analytics.')
        if link is None:return
        try:
            if link.strip():self.p()['links'][n]=validate_link(link)
            self.p()['status'][n]='confirmed';self.save();self.render()
        except ValueError as e:messagebox.showerror('Invalid link',str(e))
    def add_link(self,n):
        link=simpledialog.askstring('Published post link','Paste the post URL for analytics.',initialvalue=self.p()['links'].get(n,''))
        if link is None:return
        try:
            if link.strip():self.p()['links'][n]=validate_link(link)
            else:self.p()['links'].pop(n,None)
            self.save();self.render()
        except ValueError as e:messagebox.showerror('Invalid link',str(e))
    def reset(self,n):
        if messagebox.askyesno('Reset local status','This does not delete any published post. Continue?'):self.p()['status'].pop(n,None);self.p()['links'].pop(n,None);self.save();self.render()
    def analytics(self):
        a=self.card(self.main);a.pack(fill='x',pady=(0,12));self.label(a,'Public engagement snapshots',17,TEXT,True).pack(fill='x');self.label(a,'Bluesky and mastodon.social public posts: direct official API, no key. Counts may be cached; views are unavailable.',10,MUTED).pack(fill='x',pady=5);self.button(a,'Refresh public post link',self.live,True).pack(fill='x',pady=6);self.button(a,'Record reported metrics manually',self.manual).pack(fill='x');self.button(a,'Export metrics to CSV',self.export).pack(fill='x',pady=6)
        for m in self.data['metrics']:
            c=self.card(self.main);c.pack(fill='x',pady=(0,8));self.label(c,m['platform']+' · '+m['source'],13,TEXT,True).pack(fill='x');self.label(c,m.get('link',m['post_id']),10,MUTED).pack(fill='x');self.label(c,'   '.join(f'{k.title()}: {m[k] if m[k] is not None else "—"}' for k in ('views','likes','comments','shares')),13,TEXT).pack(fill='x');self.label(c,time.strftime('%d %b %Y %H:%M',time.localtime(m['time'])),10,MUTED).pack(fill='x')
        b=self.card(self.main);b.pack(fill='x',pady=(0,8));self.label(b,'Official creator dashboards or platform pages',15,TEXT,True).pack(fill='x');
        for n,(_,url) in PLATFORMS.items():self.button(b,'Open '+n,lambda url=url:webbrowser.open(url)).pack(fill='x',pady=2)
    def merge(self,m):self.data['metrics']=[x for x in self.data['metrics'] if (x['platform'],x['post_id'])!=(m['platform'],m['post_id'])]+[m];self.save();self.render()
    def live(self):
        if self.busy:return
        default=self.p()['links'].get('Bluesky',self.p()['links'].get('Mastodon',''));link=simpledialog.askstring('Public post','Paste a bsky.app post or mastodon.social status link.',initialvalue=default)
        if not link:return
        self.busy=True;self.statusvar.set('Requesting public engagement data…')
        def work():
            try:m=refresh_public(link);self.root.after(0,lambda:self.live_result(m,None))
            except Exception as e:msg=str(e);self.root.after(0,lambda:self.live_result(None,msg))
        threading.Thread(target=work,daemon=True).start()
    def live_result(self,m,err):
        self.busy=False
        if err:self.statusvar.set('Public refresh unavailable');messagebox.showerror('Refresh failed',err)
        else:self.merge(m);self.statusvar.set('Public engagement refreshed · unavailable views stay blank')
    def manual(self):
        n=simpledialog.askstring('Metrics','Platform name: '+', '.join(PLATFORMS));
        if n not in PLATFORMS:return
        link=simpledialog.askstring('Post link/ID','Enter the post link or ID.');
        if not link:return
        m={'platform':n,'post_id':link,'link':link,'source':'Manually reported','time':int(time.time())}
        for k in ('views','likes','comments','shares'):
            v=simpledialog.askstring('Reported '+k,'Enter a nonnegative integer, or leave blank.');
            if v is None:return
            if v.strip() and not v.strip().isdigit():messagebox.showerror('Invalid count','Use a nonnegative integer.');return
            m[k]=int(v) if v.strip() else None
        self.merge(m)
    def export(self):
        path=filedialog.asksaveasfilename(defaultextension='.csv',filetypes=[('CSV','*.csv')]);
        if not path:return
        def safe(v):return "'"+v if isinstance(v,str) and v.startswith(('=','+','-','@','\t','\r')) else v
        with open(path,'w',encoding='utf-8-sig',newline='') as f:
            h=['platform','post_id','views','likes','comments','shares','source'];w=csv.DictWriter(f,fieldnames=h);w.writeheader();[w.writerow({k:safe(m.get(k)) for k in h}) for m in self.data['metrics']]
        self.statusvar.set('Metrics exported locally')
    def settings(self):
        a=self.card(self.main);a.pack(fill='x');self.label(a,'Local & free',18,TEXT,True).pack(fill='x');self.label(a,'No app backend, subscription, social account password or paid API. Public metric lookups send only the chosen post reference directly to the supported platform. The browser handles posting and sign-in. Supported composer links receive the prepared caption in their URL when explicitly opened; do not place secrets in captions. This test build is not an official platform app.',11,MUTED).pack(fill='x',pady=9);self.label(a,str(self.path),10,MUTED).pack(fill='x')
    def close(self):self.collect();self.save();self.root.destroy()
if __name__=='__main__':
    root=tk.Tk();app=App(root)
    if '--smoke' in sys.argv:
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            app.path=Path(d)/'workspace.json';app.readonly=False;app.data={'projects':[new_project()],'metrics':[]};app.index=0;app.render();root.update();app.open_widgets['title'].insert(0,'Smoke draft');app.open_widgets['tags'].insert(0,'Creator');app.switch('Queue');root.update();assert app.p()['title']=='Smoke draft';assert load_workspace(app.path)['projects'][0]['tags']=='Creator';assert next_destination(app.p())=='YouTube';app.switch('Analytics');root.update();app.switch('Settings');root.update();app.new();root.update();assert len(app.data['projects'])==2;root.destroy();print('PASS desktop real-window smoke: compose, persistence, queue, analytics, settings, multiple projects')
    else:root.mainloop()
