import csv, os, sys, threading, tkinter as tk, webbrowser, time
from tkinter import ttk, filedialog, messagebox, simpledialog
from pathlib import Path
from core import *
import direct_publish as direct
import extra_publish as extra
import oauth_setup as setup
import bluesky_oauth
import meta_oauth
import oauth_link_pin
BG='#10131d'; PANEL='#1b2030'; EDGE='#30394c'; TEXT='#f4f5fb'; MUTED='#aeb8cd'; PURPLE='#cdc5ff'; GREEN='#8de9c2'
class App:
    def __init__(self,root):
        self.root=root;root.title('UploadBench · Creator workspace');root.geometry('1200x780');root.minsize(950,650);root.configure(bg=BG)
        self.path=Path(os.getenv('LOCALAPPDATA',str(Path.home()/'.local/share')))/'UploadBench'/'workspace.json'
        try:self.data=load_workspace(self.path);self.readonly=False
        except Exception:
            self.data={'projects':[new_project()],'metrics':[]};self.readonly=True;messagebox.showerror('Workspace error','Saved data could not be read. This session will not overwrite it.')
        for p in self.data['projects']:
            for n,st in list(p['status'].items()):
                if st=='sending':p['status'][n]='unknown'
        self.index=0;self.tab='Compose';self.busy=False;self.direct_busy=False;self.connected={};self.reload_accounts();self.open_widgets={};self.statusvar=tk.StringVar(value='Local workspace · no subscription')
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
        for n in ('Compose','Queue','Accounts','Analytics','Settings'):self.button(nav,n,lambda n=n:self.switch(n),n==self.tab).pack(fill='x',pady=3)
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
        self.open_widgets={};self.head.config(text={'Compose':'Create a post','Queue':'Publishing queue','Accounts':'Connected accounts','Analytics':'Performance overview','Settings':'Workspace settings'}[self.tab]);self.sub.config(text={'Compose':'Create once, then keep publishing from one queue.','Queue':'Submit connected accounts together; review only remaining manual destinations.','Accounts':'Connect once using official account authorization. Credentials stay in Windows Credential Manager.','Analytics':'Authorized YouTube and public Bluesky/Mastodon snapshots; other metrics are manually reported.','Settings':'Your projects and metrics are stored on this PC.'}[self.tab]);getattr(self,self.tab.lower())();self.canvas.yview_moveto(0)
    def input(self,card,label,value,multi=False):
        self.label(card,label,10,MUTED,True).pack(fill='x',pady=(8,4));w=tk.Text(card,height=5,wrap='word',bg=BG,fg=TEXT,insertbackground=TEXT,font=('Segoe UI',11),relief='flat',padx=9,pady=8) if multi else tk.Entry(card,bg=BG,fg=TEXT,insertbackground=TEXT,font=('Segoe UI',11),relief='flat');w.pack(fill='x',ipady=5);w.insert('1.0' if multi else 0,value);return w
    def compose(self):
        p=self.p();a=self.card(self.main);a.pack(fill='x',pady=(0,12));self.label(a,'Post details',16,TEXT,True).pack(fill='x');self.open_widgets['title']=self.input(a,'PROJECT TITLE',p['title']);self.open_widgets['caption']=self.input(a,'SHARED CAPTION',p['caption'],True);self.open_widgets['tags']=self.input(a,'HASHTAGS · space or comma separated',p['tags']);
        self.label(a,'Hashtags become caption text; special platform metadata and @mentions are not automatically resolved.',10,MUTED).pack(fill='x',pady=7)
        media=self.card(self.main);media.pack(fill='x',pady=(0,12));self.label(media,'Media files',16,TEXT,True).pack(fill='x');self.label(media,'Select once. Use the saved paths when a website asks for media.',10,MUTED).pack(fill='x');[self.label(media,Path(f).name,11).pack(fill='x',pady=3) for f in p['files']];r=tk.Frame(media,bg=PANEL);r.pack(fill='x',pady=8);self.button(r,'Add files',self.pick,True).pack(side='left');self.button(r,'Clear selection',self.clear_files).pack(side='left',padx=8)
        d=self.card(self.main);d.pack(fill='x',pady=(0,12));self.label(d,'Destinations',16,TEXT,True).pack(fill='x');self.open_widgets['dest']={};grid=tk.Frame(d,bg=PANEL);grid.pack(fill='x',pady=7)
        for i,n in enumerate(PLATFORMS):v=tk.BooleanVar(value=n in p['destinations']);self.open_widgets['dest'][n]=v;ttk.Checkbutton(grid,text=n+(' · direct' if self.connected.get(n) else ' · assisted'),variable=v).grid(row=i//3,column=i%3,sticky='w',padx=9,pady=7);grid.columnconfigure(i%3,weight=1)
        self.button(d,'Customize platform caption',self.custom).pack(fill='x');self.button(self.main,'Review & publish',self.start_publishing,True).pack(fill='x',pady=6)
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
        if self.direct_candidates():self.review_direct()
        else:
            p=self.p();n=next_destination(p)
            if not pending_destination(p) and n:self.handoff(n)
    def next_after(self,n,confirmed):
        p=self.p()
        if p['status'].get(n)!='handoff':return
        p['status'][n]='confirmed' if confirmed else 'deferred'
        self.save()
        self.render()
        if not pending_destination(p) and not self.direct_candidates():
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
        if p['status'].get(n) in ('confirmed','published_api','draft_api','sending','unknown'):messagebox.showinfo('Already confirmed','Reset local confirmation before another handoff.');return
        c=self.delivery_caption(n)
        if not c and not p['files']:messagebox.showinfo('Add content','Add a caption or media first.');return
        if c:self.copy_text(c)
        if webbrowser.open(destination_url(n,c)):p['status'][n]='handoff';self.save();self.statusvar.set(n+' opened · caption copied if available · publication unverified');self.render()
        else:messagebox.showerror('Browser','Could not open the default browser.')
    def queue(self):
        p=self.p();selected=[n for n in PLATFORMS if n in p['destinations']]
        done=sum(p['status'].get(n) in ('confirmed','published_api') for n in selected)
        a=self.card(self.main);a.pack(fill='x',pady=(0,12))
        self.label(a,f'{done} / {len(selected)} submitted · API receipt or user verification',18,GREEN,True).pack(fill='x')
        if self.direct_candidates():self.button(a,'Review & publish connected accounts',self.review_direct,True).pack(fill='x',pady=(8,2))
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
            q=self.card(self.main);q.pack(fill='x',pady=(0,10));self.label(q,n,16,TEXT,True).pack(fill='x');state=p['status'].get(n,'draft');self.label(q,{'draft':'Not opened','handoff':'Opened · unverified','confirmed':'Confirmed by you','deferred':'Not published · deferred','published_api':'Accepted · API receipt; check processing/visibility','draft_api':'Saved as a platform draft · not published','unknown':'Outcome uncertain · check the account','sending':'Sending · check before retry'}.get(state,'Unknown status'),10,GREEN if state in ('confirmed','published_api') else MUTED).pack(fill='x');self.label(q,p.get('delivery_errors',{}).get(n,''),10,MUTED).pack(fill='x') if state=='unknown' else None;self.label(q,self.delivery_caption(n)[:260] or 'No caption',10,MUTED).pack(fill='x',pady=5);r=tk.Frame(q,bg=PANEL);r.pack(fill='x');
            if state in ('draft','handoff','deferred'):self.button(r,'Copy & open',lambda n=n:self.handoff(n)).pack(side='left');self.button(r,'Copy caption',lambda n=n:self.copy_text(self.delivery_caption(n))).pack(side='left',padx=4);
            if state=='handoff':self.button(r,'Record link & confirm',lambda n=n:self.confirm(n),True).pack(side='left',padx=8)
            if state in ('confirmed','published_api','draft_api'):self.button(r,'Add post link',lambda n=n:self.add_link(n)).pack(side='left');self.button(r,'Reset confirmation',lambda n=n:self.reset(n)).pack(side='left',padx=5);self.label(q,p['links'].get(n,''),10,MUTED).pack(fill='x')
            if state in ('unknown','sending'):self.button(r,'Resolve uncertain result',lambda n=n:self.resolve_unknown(n)).pack(side='left')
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
        if messagebox.askyesno('Reset local status','This does not delete any published post. Continue?'):self.p()['status'].pop(n,None);self.p()['links'].pop(n,None);self.p().get('delivery_errors',{}).pop(n,None);self.save();self.render()
    def analytics(self):
        a=self.card(self.main);a.pack(fill='x',pady=(0,12));self.label(a,'Project engagement snapshots',17,TEXT,True).pack(fill='x');self.label(a,'YouTube: authorized views, likes and comments. Bluesky and mastodon.social: public engagement counts. Unavailable metrics remain blank.',10,MUTED).pack(fill='x',pady=5);self.button(a,'Refresh project metrics',self.refresh_project,True).pack(fill='x',pady=6);self.button(a,'Refresh public post link',self.live).pack(fill='x',pady=6);self.button(a,'Record reported metrics manually',self.manual).pack(fill='x');self.button(a,'Export metrics to CSV',self.export).pack(fill='x',pady=6)
        for m in self.data['metrics']:
            c=self.card(self.main);c.pack(fill='x',pady=(0,8));self.label(c,m['platform']+' · '+m['source'],13,TEXT,True).pack(fill='x');self.label(c,m.get('link',m['post_id']),10,MUTED).pack(fill='x');self.label(c,'   '.join(f'{k.title()}: {m[k] if m[k] is not None else "—"}' for k in ('views','likes','comments','shares')),13,TEXT).pack(fill='x');self.label(c,time.strftime('%d %b %Y %H:%M',time.localtime(m['time'])),10,MUTED).pack(fill='x')
        b=self.card(self.main);b.pack(fill='x',pady=(0,8));self.label(b,'Official creator dashboards or platform pages',15,TEXT,True).pack(fill='x');
        for n,(_,url) in PLATFORMS.items():self.button(b,'Open '+n,lambda url=url:webbrowser.open(url)).pack(fill='x',pady=2)
    def merge(self,m):self.data['metrics']=[x for x in self.data['metrics'] if (x['platform'],x['post_id'])!=(m['platform'],m['post_id'])]+[m];self.save();self.render()
    def refresh_project(self):
        if self.busy or self.direct_busy:return
        links={n:l for n,l in self.p()['links'].items() if n in ('Bluesky','Mastodon') or (n=='YouTube' and self.connected.get(n))}
        if not links:messagebox.showinfo('Metrics','Add published links or submit through a connected account.');return
        self.busy=True;self.statusvar.set('Refreshing project metrics…')
        def worker():
            rows=[];errors=[]
            for n,l in links.items():
                try:rows.append(direct.youtube_metrics(self.connected[n],l) if n=='YouTube' else refresh_public(l))
                except Exception:errors.append(n)
            def done():
                self.busy=False
                for m in rows:self.merge(m)
                self.statusvar.set(f'Refreshed {len(rows)} posts'+(' · unavailable: '+', '.join(errors) if errors else ''))
            self.root.after(0,done)
        threading.Thread(target=worker,daemon=True).start()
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
    def reload_accounts(self):
        for n in direct.NAMES:
            try:self.connected[n]=direct.vault_get(n)
            except Exception:self.connected[n]=None
    def oauth_config(self,n):
        try:return direct.vault_get(setup.vault_key(n))
        except Exception:return None
    def accounts(self):
        overview=self.card(self.main);overview.pack(fill='x',pady=(0,12))
        connected=sum(bool(self.connected.get(n)) for n in direct.NAMES)
        self.label(overview,'Connect your creator accounts',19,TEXT,True).pack(fill='x')
        self.label(overview,f'{connected} of 8 identities connected · Browser sign-in; no access-token copying',12,GREEN,True).pack(fill='x',pady=(5,3))
        self.label(overview,'UploadBench opens the official authorization page once per account, receives the callback on this PC, and keeps credentials in Windows Credential Manager. Developer app registration and permissions are still required on certain platforms.',11,MUTED).pack(fill='x',pady=4)
        if connected<8:self.button(overview,'Connect next account',self.connect_next,True).pack(fill='x',pady=7)
        self.button(overview,'Prepare a live test draft',self.prepare_test_draft).pack(fill='x',pady=3)
        if not(self.connected.get('Facebook') and self.connected.get('Instagram')):
            self.button(overview,'Connect Facebook Page + Instagram together',lambda:self.connect('Facebook',both=True)).pack(fill='x',pady=3)
        details={'YouTube':'Google desktop client setup · private uploads available for testing',
                 'Bluesky':'Official AT Protocol browser OAuth · Bluesky-hosted account · developer test client',
                 'Mastodon':'Official mastodon.social browser OAuth · no developer setup',
                 'Facebook':'Facebook Login for Business · choose an authorized Page',
                 'Instagram':'Facebook Login for Business · linked eligible professional account',
                 'Threads':'Threads OAuth · registered HTTPS local development callback',
                 'LinkedIn':'Native PKCE when enabled · owner-only developer test alternative',
                 'Pinterest':'Official Pinterest OAuth · choose an owned board'}
        for n in PLATFORMS:
            a=self.card(self.main);a.pack(fill='x',pady=(0,10))
            self.label(a,n,17,TEXT,True).pack(fill='x')
            if n not in direct.NAMES:
                self.label(a,'Assisted only · official X API is paid.',11,MUTED).pack(fill='x');continue
            account=self.connected.get(n);k=setup.key_for(n);cfg=self.oauth_config(n) if k in setup.PORTALS else True
            if account:
                self.label(a,'Identity verified at connection · '+str(account.get('label','Account')),11,GREEN,True).pack(fill='x')
                if not (account.get('mode')=='oauth' or account.get('oauth')) and n not in ('YouTube','Mastodon'):self.label(a,'Older local authorization · reconnect using the browser to upgrade.',10,MUTED).pack(fill='x')
            else:self.label(a,'Ready to sign in' if cfg else 'One-time developer setup required',11,GREEN if cfg else MUTED).pack(fill='x')
            self.label(a,details[n],10,MUTED).pack(fill='x',pady=(3,7))
            r=tk.Frame(a,bg=PANEL);r.pack(fill='x')
            self.button(r,('Reconnect' if account else 'Sign in')+' with '+n,lambda n=n:self.connect(n),True).pack(side='left')
            if k in setup.PORTALS:self.button(r,'Developer setup',lambda n=n:self.configure_oauth(n)).pack(side='left',padx=6)
            if account:self.button(r,'Disconnect',lambda n=n:self.disconnect(n)).pack(side='left',padx=4)
    def configure_oauth(self,n):
        key=setup.key_for(n)
        if key not in setup.PORTALS:return None
        existing=self.oauth_config(n) or {};result={}
        if key=='YouTube':
            if not messagebox.askokcancel('Google developer setup',setup.GUIDES[key]+'\n\nImport the downloaded JSON now?'):return None
            f=filedialog.askopenfilename(title='Official Google Desktop client JSON',filetypes=[('Google OAuth JSON','*.json')])
            if not f:return None
            try:
                cfg=setup.validate(key,f);direct.vault_put(setup.vault_key(n),cfg);self.render();return cfg
            except Exception as e:
                messagebox.showerror('Setup not saved',str(e) if isinstance(e,direct.ConnectError) else 'Secure local storage is unavailable.');return None
        win=tk.Toplevel(self.root);win.title(key+' · developer application setup');win.configure(bg=BG);win.geometry('730x670');win.minsize(600,500);win.transient(self.root);win.grab_set()
        top=tk.Frame(win,bg=BG,padx=18,pady=16);top.pack(fill='x')
        self.label(top,key+' · one-time developer setup',19,TEXT,True).pack(fill='x')
        self.label(top,setup.GUIDES[key],11,MUTED).pack(fill='x',pady=5)
        self.button(top,'Open official developer portal',lambda:webbrowser.open(setup.PORTALS[key])).pack(anchor='w')
        foot=tk.Frame(win,bg=BG,padx=18,pady=12);foot.pack(side='bottom',fill='x')
        view=tk.Frame(win,bg=BG);view.pack(fill='both',expand=True)
        canvas=tk.Canvas(view,bg=BG,highlightthickness=0);bar=ttk.Scrollbar(view,orient='vertical',command=canvas.yview);bar.pack(side='right',fill='y');canvas.pack(side='left',fill='both',expand=True);canvas.configure(yscrollcommand=bar.set)
        pane=tk.Frame(canvas,bg=BG,padx=18,pady=4);item=canvas.create_window((0,0),window=pane,anchor='nw');pane.bind('<Configure>',lambda e:canvas.configure(scrollregion=canvas.bbox('all')));canvas.bind('<Configure>',lambda e:canvas.itemconfig(item,width=e.width))
        form={};mode=tk.StringVar(value=existing.get('mode','native'))
        if key=='LinkedIn':
            ttk.Radiobutton(pane,text='Native PKCE (LinkedIn must enable it for your client ID)',value='native',variable=mode).pack(anchor='w',pady=4)
            ttk.Radiobutton(pane,text='My own private developer test · app secret required',value='owner_test',variable=mode).pack(anchor='w',pady=4)
        def field(name,label,secret=False,chooser=False):
            self.label(pane,label,11,TEXT,True).pack(fill='x',pady=(10,3));var=tk.StringVar(value=existing.get(name,''));form[name]=var
            line=tk.Frame(pane,bg=BG);line.pack(fill='x');entry=ttk.Entry(line,textvariable=var,show='•' if secret else '');entry.pack(side='left',fill='x',expand=True,ipady=3)
            if chooser:self.button(line,'Choose…',lambda:var.set(filedialog.askopenfilename(parent=win,filetypes=[('PEM files','*.pem *.crt *.key'),('All files','*.*')]) or var.get())).pack(side='left',padx=(5,0))
        field('client_id','Official app / client ID')
        field('client_secret','Your own application secret (not a social password)' if key!='LinkedIn' else 'Application secret · only used for private developer test',True)
        if key=='Meta':field('config_id','Facebook Login for Business configuration ID')
        if key=='Threads':field('tls_cert','Trusted certificate PEM for uploadbench.local',chooser=True);field('tls_key','Private key PEM for the certificate',chooser=True)
        redirect_label=self.label(pane,'',10,GREEN,True);redirect_label.pack(fill='x',pady=(12,3))
        def show_redirect(*_):
            redirect=setup.redirect_for(key,mode.get())
            redirect_label.config(text='Register this exact redirect URI: '+redirect if redirect else 'Native PKCE uses a dynamically chosen 127.0.0.1 loopback port.')
        mode.trace_add('write',show_redirect);show_redirect()
        self.button(pane,'Copy callback URI',lambda:self.copy_text(setup.redirect_for(key,mode.get()))).pack(anchor='w',pady=4)
        self.label(pane,'For this personal test, secrets stay in Windows Credential Manager. Never distribute your private developer app secret or send it in chat. Provider review may still be needed.',10,MUTED).pack(fill='x',pady=5)
        def save_config():
            raw={k:v.get() for k,v in form.items()};raw['mode']=mode.get()
            try:
                c=setup.validate(key,raw);direct.vault_put(setup.vault_key(n),c);result['config']=c;win.destroy()
            except direct.ConnectError as ex:messagebox.showerror('Setup needs attention',str(ex),parent=win)
            except Exception:messagebox.showerror('Setup needs attention','Secure local storage unavailable.',parent=win)
        self.button(foot,'Save developer setup',save_config,True).pack(fill='x')
        self.button(foot,'Cancel',win.destroy).pack(fill='x',pady=(5,0))
        self.root.wait_window(win)
        if result:self.render()
        return result.get('config')
    def connect_next(self):
        if self.direct_busy:return
        order=('Mastodon','Bluesky','YouTube','Facebook','Instagram','LinkedIn','Threads','Pinterest')
        missing=[n for n in order if not self.connected.get(n)]
        if not missing:return
        ready=[n for n in missing if setup.key_for(n) not in setup.PORTALS or self.oauth_config(n)]
        n=(ready or missing)[0]
        self.connect(n,both=n=='Facebook' and not self.connected.get('Instagram'))
    def prepare_test_draft(self):
        if self.direct_busy:return
        if not messagebox.askokcancel('Prepare a test draft','Create a clearly marked local test draft? This does not publish anything. Only choose designated test accounts and explicitly review visibility before uploading.'):return
        self.new();p=self.p();p['title']='UploadBench connectivity test';p['caption']='UPLOADBENCH TEST — authorized connectivity check. Please ignore.';p['tags']='';p['destinations']=[n for n in direct.NAMES if self.connected.get(n)];self.save();self.project_list();self.render()
    def disconnect(self,n):
        if not messagebox.askyesno('Disconnect account','Remove the locally saved authorization? Revoke the app permission in your platform settings if needed. Developer setup remains on this PC.'):return
        try:direct.vault_remove(n);self.connected[n]=None;self.render()
        except Exception:messagebox.showerror('Disconnect','Could not remove the local authorization.')
    def select_oauth_asset(self,operation,title,choices):
        """Provider enumeration is performed off-thread. Only safe labels reach the GUI."""
        result={};finished=threading.Event()
        def show():
            try:
                window=tk.Toplevel(self.root);window.title(title);window.configure(bg=BG);window.geometry('620x430');window.transient(operation);window.grab_set()
                self.label(window,title,18,TEXT,True).pack(fill='x',padx=18,pady=(15,4))
                self.label(window,'Choose the account or board you intend to publish to.',11,MUTED).pack(fill='x',padx=18,pady=4)
                box=tk.Listbox(window,bg=PANEL,fg=TEXT,selectbackground='#51486b',font=('Segoe UI',11),selectmode='browse',exportselection=False)
                box.pack(fill='both',expand=True,padx=18,pady=8)
                for c in choices:box.insert('end',str(c.get('label') or c.get('name') or 'Account'))
                if len(choices)==1:box.selection_set(0)
                def choose():
                    v=box.curselection()
                    if not v:return
                    result['choice']=choices[v[0]];window.destroy()
                self.button(window,'Use selected account',choose,True).pack(fill='x',padx=18,pady=3)
                self.button(window,'Cancel',window.destroy).pack(fill='x',padx=18,pady=(3,15))
                self.root.wait_window(window)
                if operation.winfo_exists():operation.grab_set()
            finally:finished.set()
        self.root.after(0,show)
        if not finished.wait(300):return None
        return result.get('choice')
    def operation_dialog(self,title,detail):
        win=tk.Toplevel(self.root);win.title(title);win.configure(bg=BG);win.geometry('520x190');win.transient(self.root);win.grab_set()
        win.protocol('WM_DELETE_WINDOW',lambda:None)
        self.label(win,title,18,TEXT,True).pack(fill='x',padx=20,pady=(20,8))
        status=self.label(win,detail,11,MUTED);status.pack(fill='x',padx=20,pady=8)
        return win,status
    def connect(self,n,both=False):
        if self.direct_busy:return
        key=setup.key_for(n);cfg=None;handle=None
        if key in setup.PORTALS:
            cfg=self.oauth_config(n) or self.configure_oauth(n)
            if not cfg:return
        if n=='Bluesky':
            handle=simpledialog.askstring('Bluesky browser sign-in','Your public Bluesky handle (for example you.bsky.social). No password or access token is needed here.')
            if not handle:return
        self.direct_busy=True;win,status=self.operation_dialog('Connecting '+('Facebook + Instagram' if both else n),'Complete sign-in in the official browser. Return here after approval; no access tokens are copied.')
        def select(title,choices):return self.select_oauth_asset(win,title,choices)
        def worker():
            try:
                if n=='YouTube':direct.youtube_connect(cfg)
                elif n=='Mastodon':direct.mastodon_connect()
                elif n=='Bluesky':bluesky_oauth.connect(handle.strip())
                elif n in ('Facebook','Instagram'):meta_oauth.meta_connect(cfg,select,names=('Facebook','Instagram') if both else (n,))
                elif n=='Threads':meta_oauth.threads_connect(cfg,select)
                elif n=='LinkedIn':oauth_link_pin.linkedin_connect(cfg,select)
                elif n=='Pinterest':oauth_link_pin.pinterest_connect(cfg,select)
                err=None
            except direct.ConnectError as e:err=str(e)
            except Exception:err='Could not authorize. Check the registered callback, app approval, scopes, browser sign-in and Windows Credential Manager.'
            def finish():
                self.direct_busy=False;win.destroy();self.reload_accounts();self.render()
                if err:messagebox.showerror('Connection unsuccessful',err)
                else:self.statusvar.set('Authorization completed · verify the selected identity before publishing')
            self.root.after(0,finish)
        threading.Thread(target=worker,daemon=True).start()
    def direct_candidates(self):
        p=self.p()
        return [n for n in PLATFORMS if n in direct.NAMES and self.connected.get(n) and n in p['destinations'] and p['status'].get(n,'draft') in ('draft','deferred')]
    def review_direct(self):
        if self.direct_busy or self.readonly:return
        p=self.p();available=self.direct_candidates()
        if not available:return
        win=tk.Toplevel(self.root);win.title('Review direct publishing');win.configure(bg=BG);win.geometry('780x700');win.minsize(620,500);win.transient(self.root);win.grab_set()
        self.label(win,'Review & publish connected accounts',20,TEXT,True).pack(fill='x',padx=16,pady=(16,5))
        self.label(win,'Choose the accounts, their visibility, and any required media options. Press Publish selected once to send all checked destinations.',11,MUTED).pack(fill='x',padx=16,pady=4)
        self.label(win,'Media: '+(', '.join(Path(x).name for x in p['files']) or 'Text only'),10,TEXT).pack(fill='x',padx=16,pady=4)
        footer=tk.Frame(win,bg=BG,padx=16,pady=12);footer.pack(side='bottom',fill='x')
        viewport=tk.Frame(win,bg=BG);viewport.pack(fill='both',expand=True)
        canvas=tk.Canvas(viewport,bg=BG,highlightthickness=0);scroll=ttk.Scrollbar(viewport,orient='vertical',command=canvas.yview);scroll.pack(side='right',fill='y');canvas.pack(side='left',fill='both',expand=True);canvas.configure(yscrollcommand=scroll.set);inner=tk.Frame(canvas,bg=BG);window=canvas.create_window((0,0),window=inner,anchor='nw');inner.bind('<Configure>',lambda e:canvas.configure(scrollregion=canvas.bbox('all')));canvas.bind('<Configure>',lambda e:canvas.itemconfig(window,width=e.width))
        choices={};audience=tk.BooleanVar(value=False)
        for n in available:
            a=self.card(inner);a.pack(fill='x',padx=16,pady=4);body=self.delivery_caption(n)
            url=tk.StringVar();cover=tk.StringVar()
            defaults={'YouTube':'private','Mastodon':'unlisted','Bluesky':'public','Facebook':'draft','Instagram':'public','Threads':'public','LinkedIn':'public','Pinterest':'private' if self.connected[n].get('board_privacy')=='SECRET' else 'public'}
            privacy=tk.StringVar(value=defaults[n]);selected=tk.BooleanVar(value=False)
            choices[n]=(selected,privacy,body,url,cover)
            try:direct.preflight(n,p['title'],body,p['files'],{})
            except direct.ConnectError as e:initial_error=str(e)
            else:initial_error=None;selected.set(defaults[n]!='public')
            if initial_error:self.label(a,initial_error,10,MUTED).pack(fill='x')
            ttk.Checkbutton(a,text=n+' · '+self.connected[n].get('label',''),variable=selected).pack(anchor='w')
            self.label(a,(body[:100]+'…') if len(body)>100 else body or 'No caption',10,MUTED).pack(fill='x')
            opts={'Facebook':('draft','public'),'Pinterest':('private','public'),'Mastodon':('unlisted','public','private'),'YouTube':('private','unlisted','public')}.get(n,('public',))
            ttk.Combobox(a,textvariable=privacy,values=opts,state='readonly',width=14).pack(anchor='w',pady=3)
            if n=='YouTube':ttk.Checkbutton(a,text='I confirm this video is not made for kids',variable=audience).pack(anchor='w')
            if n in ('Instagram','Threads') and p['files']:
                self.label(a,'Public HTTPS media URL (Threads media and Instagram photos only; Instagram local Reels ignore this). Must match your selected content.',10,MUTED).pack(fill='x')
                ttk.Entry(a,textvariable=url).pack(fill='x',pady=3)
            if n=='Pinterest' and p['files']:
                self.button(a,'Choose video cover image',lambda v=cover:v.set(filedialog.askopenfilename(filetypes=[('Image','*.jpg *.jpeg *.png')]) or v.get())).pack(anchor='w')
                self.label(a,'Video cover must be a local JPEG/PNG.',10,MUTED).pack(fill='x')
        def select_compatible():
            for n,v in choices.items():
                try:direct.preflight(n,p['title'],v[2],p['files'],{'media_url':v[3].get().strip(),'cover_path':v[4].get()})
                except direct.ConnectError:v[0].set(False)
                else:v[0].set(True)
        self.button(footer,'Select all compatible · includes public posts',select_compatible).pack(fill='x',pady=(0,6))
        def begin():
            selected=[]
            for n,v in choices.items():
                if not v[0].get():continue
                options={'media_url':v[3].get().strip(),'cover_path':v[4].get()}
                try:direct.preflight(n,p['title'],v[2],p['files'],options)
                except direct.ConnectError as e:messagebox.showinfo(n+' needs attention',str(e),parent=win);return
                selected.append((n,v[1].get(),v[2],options))
            if not selected:messagebox.showinfo('Select accounts','Choose at least one compatible account.',parent=win);return
            if any(n=='YouTube' for n,_,_,_ in selected) and not audience.get():
                messagebox.showinfo('Audience declaration required','Confirm the actual audience setting or uncheck YouTube and use its official composer.',parent=win);return
            win.destroy();self.run_direct(selected,audience.get())
        self.button(footer,'Submit selected accounts at chosen visibility',begin,True).pack(fill='x')
        self.button(footer,'Cancel',win.destroy).pack(fill='x',pady=(5,0))
    def run_direct(self,selected,not_for_kids):
        import uuid
        if self.direct_busy or self.readonly:return
        p=self.p();snapshot={'title':p['title'],'files':list(p['files']),'tags':p['tags']}
        previous=dict(p['status'])
        for n,_,_,_ in selected:p['status'][n]='sending';p.setdefault('delivery_errors',{}).pop(n,None)
        try:save_workspace(self.path,self.data)
        except OSError:
            p['status']=previous;messagebox.showerror('Workspace','Could not safely save the publication queue. Nothing was sent.');return
        self.direct_busy=True;win,status=self.operation_dialog('Publishing selected accounts','Starting authorized uploads…')
        def worker():
            for n,privacy,body,options in selected:
                self.root.after(0,lambda n=n:status.config(text='Uploading to '+n+'…'))
                try:
                    link=direct.publish(n,self.connected[n],snapshot['title'],body,snapshot['files'],privacy,str(uuid.uuid4()),snapshot['tags'],False if not_for_kids else None,options);err=None
                except direct.ConnectError as e:link=None;err=str(e)
                except Exception:link=None;err='No confirmed API receipt. Check the platform before retrying.'
                def result(n=n,privacy=privacy,link=link,err=err):
                    p['status'][n]=('draft_api' if privacy=='draft' else 'published_api') if link else 'unknown'
                    if link:p['links'][n]=link
                    if err:p.setdefault('delivery_errors',{})[n]=err
                    self.save();self.statusvar.set(n+': '+('API receipt received' if link else err))
                self.root.after(0,result)
            def finish():
                self.direct_busy=False;win.destroy();self.reload_accounts();self.render()
            self.root.after(0,finish)
        threading.Thread(target=worker,daemon=True).start()
    def resolve_unknown(self,n):
        if messagebox.askyesno('Check the actual account','Have you verified the post in the intended account? Yes records it as published. No keeps this item blocked against duplicate uploads.'):
            self.p()['status'][n]='confirmed';self.save();self.render()
        elif messagebox.askyesno('Reset only if not published','If you checked and confirmed nothing was posted, reset this item for a new attempt?'):
            self.p()['status'].pop(n,None);self.save();self.render()
    def settings(self):
        a=self.card(self.main);a.pack(fill='x');self.label(a,'Local & free',18,TEXT,True).pack(fill='x');self.label(a,'No app backend, subscription or paid API. Connected-account tokens are stored in Windows Credential Manager. Public metric lookups send only the chosen post reference directly to the supported platform. Connected accounts use authorized direct publishing. The browser handles assisted posting and sign-in. Supported composer links receive the prepared caption in their URL when explicitly opened; do not place secrets in captions. This test build is not an official platform app.',11,MUTED).pack(fill='x',pady=9);self.label(a,str(self.path),10,MUTED).pack(fill='x')
    def close(self):
        if self.direct_busy:return
        self.collect();self.save();self.root.destroy()
if __name__=='__main__':
    root=tk.Tk();app=App(root)
    if '--smoke' in sys.argv:
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            app.path=Path(d)/'workspace.json';app.readonly=False;app.data={'projects':[new_project()],'metrics':[]};app.index=0;app.render();root.update();app.open_widgets['title'].insert(0,'Smoke draft');app.open_widgets['tags'].insert(0,'Creator');app.switch('Queue');root.update();assert app.p()['title']=='Smoke draft';assert load_workspace(app.path)['projects'][0]['tags']=='Creator';assert next_destination(app.p())=='YouTube';app.switch('Analytics');root.update();app.switch('Accounts');root.update();app.switch('Settings');root.update();app.new();root.update();assert len(app.data['projects'])==2;root.destroy();print('PASS desktop real-window smoke: compose, persistence, queue, analytics, settings, multiple projects')
    else:root.mainloop()
