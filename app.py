import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import subprocess, json, os, threading, queue, shutil
from pathlib import Path

CONFIG = Path(os.getenv('LOCALAPPDATA', str(Path.home()))) / 'GitManager' / 'settings.json'
def find_exe(name):
    found = shutil.which(name)
    if found:
        return str(Path(found).resolve())
    candidates = []
    if name == 'git':
        for base in (os.getenv('ProgramFiles'), os.getenv('ProgramW6432'), os.getenv('ProgramFiles(x86)'), r'C:\Program Files'):
            if base: candidates.append(Path(base) / 'Git' / 'cmd' / 'git.exe')
        if os.getenv('LOCALAPPDATA'):
            candidates.append(Path(os.environ['LOCALAPPDATA']) / 'Programs' / 'Git' / 'cmd' / 'git.exe')
    elif name == 'gh':
        for base in (os.getenv('ProgramFiles'), os.getenv('ProgramW6432'), os.getenv('ProgramFiles(x86)'), r'C:\Program Files'):
            if base: candidates.append(Path(base) / 'GitHub CLI' / 'gh.exe')
        if os.getenv('LOCALAPPDATA'):
            candidates.append(Path(os.environ['LOCALAPPDATA']) / 'Microsoft' / 'WinGet' / 'Links' / 'gh.exe')
    return next((str(p) for p in candidates if p.is_file()), None)

def cmd(*args, cwd=None):
    exe = find_exe(args[0])
    if not exe:
        raise RuntimeError(f'{args[0]} 실행 파일을 찾지 못했습니다. 설치 경로를 확인하세요.')
    env = os.environ.copy()
    dirs = [str(Path(p).parent) for p in (find_exe('git'), find_exe('gh')) if p]
    env['PATH'] = os.pathsep.join(dirs + [env.get('PATH', '')])
    p = subprocess.run((exe, *args[1:]), cwd=cwd, env=env, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=300, creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    if p.returncode: raise RuntimeError(p.stderr.strip() or p.stdout.strip() or '명령 실패')
    return p.stdout.strip()

class App:
    def __init__(self, root):
        self.root=root; root.title('GitManager v0.2.5'); root.geometry('1050x650'); root.minsize(800,450)
        try: self.paths=json.loads(CONFIG.read_text(encoding='utf-8'))
        except (OSError, ValueError): self.paths={}
        self.workspace_file=CONFIG.with_name('workspace.json')
        try: self.workspace=json.loads(self.workspace_file.read_text(encoding='utf-8')).get('root','')
        except (OSError,ValueError): self.workspace=''
        self.workspace_var=tk.StringVar(value=self.workspace or '기본 작업 경로 미설정')
        self.auto_file=CONFIG.with_name('auto.json')
        try: self.auto_repos=json.loads(self.auto_file.read_text(encoding='utf-8'))
        except (OSError,ValueError): self.auto_repos={}
        self.auto_var=tk.BooleanVar(value=True); self.auto_status=tk.StringVar(value='자동 동기화 대기'); self.search=tk.StringVar(); self.all_refs=[]
        self.repos=[]; self.repo=None; self.refs=[]; self.busy=False; self.events=queue.Queue()
        self.status=tk.StringVar(value='준비 중'); self.path=tk.StringVar(); self.current=tk.StringVar(value='작업 폴더 미연결')
        top=ttk.Frame(root,padding=10); top.pack(fill='x'); self.account=ttk.Label(top,text='GitHub'); self.account.pack(side='left')
        self.refresh=ttk.Button(top,text='로컬 저장소 검색',command=self.load); self.refresh.pack(side='right')
        pane=ttk.Panedwindow(root,orient='horizontal'); pane.pack(fill='both',expand=True,padx=10)
        left=ttk.Frame(pane,padding=5); right=ttk.Frame(pane,padding=5); pane.add(left,weight=1); pane.add(right,weight=3)
        ttk.Label(left,text='저장소').pack(anchor='w'); self.list=tk.Listbox(left,exportselection=False,width=30); self.list.pack(fill='both',expand=True); self.list.bind('<<ListboxSelect>>',self.select)
        self.title=ttk.Label(right,text='저장소 선택',font=('Segoe UI',16)); self.title.pack(anchor='w',pady=8)
        row=ttk.Frame(right); row.pack(fill='x'); ttk.Entry(row,textvariable=self.path,state='readonly').pack(side='left',fill='x',expand=True)
        self.buttons=[]
        self.add_button=ttk.Button(left,text='+ 저장소 추가 / Clone',command=self.add_repo); self.add_button.pack(fill='x',pady=5)
        def button(parent,label,fn):
            b=ttk.Button(parent,text=label,command=fn); b.pack(side='left',padx=3); self.buttons.append(b)
        actions=ttk.Frame(right); actions.pack(fill='x')
        button(actions,'폴더 연결',self.link); button(actions,'Clone',self.clone); button(actions,'폴더 열기',self.open); button(actions,'연결 해제',self.unlink)
        workspace=ttk.Frame(root,padding=5); workspace.pack(fill='x',before=pane)
        ttk.Label(workspace,text='기본 작업 폴더:').pack(side='left')
        ttk.Entry(workspace,textvariable=self.workspace_var,state='readonly').pack(side='left',fill='x',expand=True)
        button(workspace,'경로 설정',self.set_workspace); button(workspace,'열기',self.open_workspace); button(workspace,'폴더 관리',self.manage_workspace)
        ttk.Label(right,textvariable=self.current).pack(anchor='w',pady=8)
        tools=ttk.Frame(right); tools.pack(fill='x')
        self.auto_check=ttk.Checkbutton(tools,text='자동 업데이트 (30초)',variable=self.auto_var,command=self.toggle_auto,state='disabled'); self.auto_check.pack(side='left')
        ttk.Label(tools,text='검색').pack(side='left',padx=8); ttk.Entry(tools,textvariable=self.search).pack(side='left',fill='x',expand=True)
        self.search.trace_add('write',lambda *_:self.render_refs())
        ttk.Label(right,textvariable=self.auto_status).pack(anchor='w')
        table=ttk.Frame(right); table.pack(fill='both',expand=True)
        self.tree=ttk.Treeview(table,columns=('kind','name','date','message'),show='headings',selectmode='browse')
        for col,label,width in [('kind','유형',65),('name','브랜치 / SHA',125),('date','날짜 (UTC)',145),('message','커밋 메시지',320)]:
            self.tree.heading(col,text=label); self.tree.column(col,width=width,stretch=col=='message')
        scroll=ttk.Scrollbar(table,command=self.tree.yview); self.tree.configure(yscrollcommand=scroll.set); scroll.pack(side='right',fill='y'); self.tree.pack(side='left',fill='both',expand=True)
        bar=ttk.Frame(right); bar.pack(fill='x',pady=8); button(bar,'버전 새로고침',self.inspect); button(bar,'선택 버전 적용',self.apply); button(bar,'최신 코드 업데이트',self.pull); button(bar,'최신 복귀',self.latest)
        ttk.Label(root,textvariable=self.status,padding=10,wraplength=950).pack(fill='x'); root.after(100,self.poll); self.load(); root.after(30000,self.auto_tick)
    def task(self,label,fn,done):
        if self.busy:return
        self.busy=True; self.status.set(label); self.refresh.configure(state='disabled'); self.list.configure(state='disabled')
        for b in self.buttons:b.configure(state='disabled')
        def work():
            try:self.events.put((done,fn(),None))
            except Exception as e:self.events.put((done,None,str(e)))
        threading.Thread(target=work,daemon=True).start()
    def poll(self):
        try:
            done,result,error=self.events.get_nowait(); self.busy=False; self.refresh.configure(state='normal'); self.list.configure(state='normal')
            for b in self.buttons:b.configure(state='normal')
            if error:self.status.set(error); messagebox.showerror('오류',error)
            else:
                self.status.set('완료'); done(result)
        except queue.Empty:pass
        self.root.after(100,self.poll)
    def local_repo(self,p):
        import re
        p=Path(p)
        if not (p/'.git').exists():return None
        try:
            remote=cmd('git','remote','get-url','origin',cwd=p)
            m=re.fullmatch(r'(?:https://github\.com/|git@github\.com:|ssh://git@github\.com/)([^/]+/[^/]+?)(?:\.git)?/?',remote,re.I)
            if not m:return None
            name=m.group(1)
            try: default=cmd('git','symbolic-ref','--short','refs/remotes/origin/HEAD',cwd=p).split('/',1)[1]
            except Exception: default=cmd('git','branch','--show-current',cwd=p) or 'main'
            return {'nameWithOwner':name,'url':'https://github.com/'+name,'defaultBranchRef':{'name':default}},str(p.resolve())
        except Exception:return None
    def load(self):
        roots=[Path(self.workspace)] if self.workspace else []
        roots += [Path.home()/x for x in ('Documents','Downloads','Desktop','source','repos','Projects','OneDrive')]
        roots += [Path.home(),Path('C:/Projects')]
        old=list(self.paths.values())
        def work():
            if not find_exe('git'):raise RuntimeError('Git 실행 파일을 찾지 못했습니다. Git 설치 경로를 확인하세요.')
            found={}; seen=set()
            def visit(p):
                key=str(p.resolve()).casefold()
                if key in seen:return
                seen.add(key)
                result=self.local_repo(p)
                if result:
                    r,path=result; found.setdefault(r['nameWithOwner'].lower(),(r,path))
            for p in old:visit(Path(p))
            for base in roots:
                if not base.is_dir():continue
                for folder,dirs,files in os.walk(base,followlinks=False):
                    path=Path(folder); depth=len(path.relative_to(base).parts)
                    if '.git' in dirs or '.git' in files:visit(path); dirs[:]=[]; continue
                    dirs[:]=[d for d in dirs if not d.startswith('.') and d.lower() not in ('node_modules','appdata','venv','dist','build','windows','program files','program files (x86)') and not (path/d).is_symlink()]
                    if depth >= (1 if base==Path.home() else 4):dirs[:]=[]
            return list(found.values())
        def done(data):
            self.repos=[r for r,p in data]; self.paths={r['nameWithOwner']:p for r,p in data}; CONFIG.parent.mkdir(parents=True,exist_ok=True); CONFIG.write_text(json.dumps(self.paths,ensure_ascii=False,indent=2),encoding='utf-8')
            self.list.delete(0,'end'); self.repo=None; self.auto_check.configure(state='disabled'); self.path.set(''); self.current.set('저장소 선택'); self.tree.delete(*self.tree.get_children())
            for r in self.repos:self.list.insert('end',r['nameWithOwner'])
            self.status.set(f'로컬 저장소 {len(data)}개 발견'); self.root.after(100,self.auto_tick,False)
        self.task('로컬 저장소 검색 중',work,done)
    def add_repo(self):
        if self.busy:return
        def work():
            account=cmd('gh','api','user','--jq','.login')
            return json.loads(cmd('gh','repo','list',account,'--limit','1000','--json','nameWithOwner,url,defaultBranchRef'))
        def done(repos):
            win=tk.Toplevel(self.root); win.title('Clone할 저장소 선택'); win.geometry('520x420'); q=tk.StringVar(); ttk.Entry(win,textvariable=q).pack(fill='x',padx=8,pady=8); lb=tk.Listbox(win); lb.pack(fill='both',expand=True,padx=8)
            names=[r['nameWithOwner'] for r in repos if r['nameWithOwner'].lower() not in {n.lower() for n in self.paths}]
            def render(*_):
                lb.delete(0,'end')
                for n in names:
                    if q.get().casefold() in n.casefold():lb.insert('end',n)
            def clone_selected():
                if not lb.curselection() or self.busy:return
                name=lb.get(lb.curselection()[0]); parent=self.workspace or filedialog.askdirectory(parent=win,title='Clone 상위 폴더')
                if not parent:return
                p=Path(parent)/name.split('/')[-1]
                if p.exists():messagebox.showwarning('안내','폴더가 이미 존재합니다. 로컬 검색을 사용하세요.',parent=win);return
                win.destroy()
                def saved(_):
                    self.paths[name]=str(p); self.load()
                self.task('Clone 중',lambda:cmd('gh','repo','clone',name,str(p)),saved)
            q.trace_add('write',render); render(); ttk.Button(win,text='선택 저장소 Clone',command=clone_selected).pack(pady=8); lb.bind('<Double-1>',lambda _:clone_selected())
        self.task('Clone 가능한 저장소 조회 중',work,done)
    def select(self,event=None):
        if self.busy or not self.list.curselection():return
        self.auto_check.configure(state='normal'); self.repo=self.repos[self.list.curselection()[0]]; name=self.repo['nameWithOwner']; self.title.configure(text=name); self.path.set(self.paths.get(name,'')); self.auto_var.set(bool(self.auto_repos.get(name,True))); self.inspect()
    def save(self,p):
        self.paths[self.repo['nameWithOwner']]=str(p); CONFIG.parent.mkdir(parents=True,exist_ok=True); CONFIG.write_text(json.dumps(self.paths,ensure_ascii=False,indent=2),encoding='utf-8'); self.path.set(str(p)); self.root.after(1000,self.auto_tick,False)
    def link(self):
        if not self.repo:return
        p=filedialog.askdirectory();
        if not p:return
        name=self.repo['nameWithOwner'].lower()
        def work():
            remote=cmd('git','remote','get-url','origin',cwd=p).lower().rstrip('/').removesuffix('.git'); expected=('https://github.com/'+name,'git@github.com:'+name,'ssh://git@github.com/'+name)
            if remote not in expected:raise RuntimeError('선택한 폴더의 origin이 저장소와 일치하지 않습니다.')
            if Path(cmd('git','rev-parse','--show-toplevel',cwd=p)).resolve()!=Path(p).resolve():raise RuntimeError('저장소 최상위 폴더를 선택하세요.')
            return p
        self.task('폴더 확인 중',work,lambda p:(self.save(p),self.inspect()))
    def clone(self):
        if not self.repo:return
        parent=self.workspace or filedialog.askdirectory(title='저장소를 만들 상위 폴더');
        if not parent:return
        name=self.repo['nameWithOwner']; p=Path(parent)/name.split('/')[-1]
        if p.exists():messagebox.showwarning('안내','이미 존재하는 폴더입니다. 폴더 연결을 사용하세요.');return
        self.task('Clone 중',lambda:(cmd('gh','repo','clone',name,str(p)),p)[1],lambda p:(self.save(p),self.inspect()))
    def set_workspace(self):
        p=filedialog.askdirectory(title='기본 작업 폴더 선택',initialdir=self.workspace or str(Path.home()))
        if not p:return
        self.workspace=str(Path(p).resolve()); self.workspace_var.set(self.workspace)
        CONFIG.parent.mkdir(parents=True,exist_ok=True)
        self.workspace_file.write_text(json.dumps({'root':self.workspace},ensure_ascii=False),encoding='utf-8'); self.load()
    def open_workspace(self):
        if self.workspace and Path(self.workspace).is_dir():os.startfile(self.workspace)
        else:messagebox.showinfo('안내','기본 작업 폴더를 먼저 설정하세요.')
    def unlink(self):
        if not self.repo:return
        name=self.repo['nameWithOwner']
        if not messagebox.askyesno('연결 해제','연결만 해제합니다. 실제 파일은 삭제하지 않습니다.'):return
        self.paths.pop(name,None); CONFIG.parent.mkdir(parents=True,exist_ok=True)
        CONFIG.write_text(json.dumps(self.paths,ensure_ascii=False,indent=2),encoding='utf-8'); self.path.set(''); self.inspect()
    def manage_workspace(self):
        if self.busy:return
        win=tk.Toplevel(self.root); win.title('작업 폴더 관리'); win.geometry('850x400'); win.transient(self.root)
        tree=ttk.Treeview(win,columns=('repo','path','state'),show='headings')
        for key,label,width in [('repo','저장소',220),('path','작업 경로',470),('state','상태',100)]:tree.heading(key,text=label); tree.column(key,width=width)
        tree.pack(fill='both',expand=True)
        for r in self.repos:
            name=r['nameWithOwner']; p=self.paths.get(name,''); tree.insert('','end',values=(name,p,'연결됨' if p and Path(p).is_dir() else '경로 없음' if p else '미연결'))
        def choose():
            sel=tree.selection()
            if not sel:return
            name=tree.item(sel[0],'values')[0]; win.destroy()
            for i,r in enumerate(self.repos):
                if r['nameWithOwner']==name:
                    self.list.selection_clear(0,'end'); self.list.selection_set(i); self.list.see(i); self.select(); break
        def open_selected():
            sel=tree.selection()
            if sel:
                p=tree.item(sel[0],'values')[1]
                if p and Path(p).is_dir():os.startfile(p)
        ttk.Button(win,text='저장소 선택 / 연결 관리',command=choose).pack(side='left',padx=8,pady=8)
        ttk.Button(win,text='폴더 열기',command=open_selected).pack(side='left',padx=8)
        tree.bind('<Double-1>',lambda _:choose())
    def inspect(self):
        if not self.repo:return
        repo=dict(self.repo); p=self.path.get(); url=repo['url']+'.git'; self.all_refs=[]; self.tree.delete(*self.tree.get_children()); self.current.set('조회 중')
        def work():
            if p:
                branch=cmd('git','branch','--show-current',cwd=p); head=cmd('git','rev-parse','--short','HEAD',cwd=p); tags=cmd('git','tag','--points-at','HEAD',cwd=p); dirty=cmd('git','status','--porcelain',cwd=p); current=(branch or tags.replace('\n',', ') or head)+' · '+head+(' · 수정 파일 있음' if dirty else ' · 깨끗함'); raw=cmd('git','ls-remote','--heads','--tags','--refs','origin',cwd=p)
            else:current='작업 폴더 미연결'; raw=cmd('git','ls-remote','--heads','--tags','--refs',url)
            refs=[]
            for line in raw.splitlines():
                _,ref=line.split('\t',1); kind='브랜치' if ref.startswith('refs/heads/') else '태그'; refs.append((kind,ref.split('/',2)[2],'',''))
            default=(repo.get('defaultBranchRef') or {}).get('name')
            if default:
                commits=json.loads(cmd('gh','api','repos/'+repo['nameWithOwner']+'/commits','-X','GET','-f','sha='+default,'-F','per_page=5'))
                for c in commits:
                    refs.append(('커밋',c['sha'],c['commit']['committer']['date'].replace('T',' ').replace('Z',''),c['commit']['message'].splitlines()[0] if c['commit']['message'] else ''))
            return current,refs
        def done(data):
            current,refs=data; self.current.set(current)
            self.all_refs=refs; self.render_refs()
        self.task('버전 조회 중',work,done)
    def clean(self,p):
        if cmd('git','status','--porcelain',cwd=p):raise RuntimeError('미커밋 또는 미추적 파일이 있습니다. 먼저 저장하거나 커밋하세요.')
    def apply(self):
        p=self.path.get(); sel=self.tree.selection()
        if not p or not sel:return
        kind,name,*_=self.tree.item(sel[0],'values')
        if not messagebox.askyesno('버전 적용',name+' 버전으로 전환할까요? 실행 중인 프로그램은 먼저 종료하세요.'):return
        def work():
            self.clean(p); cmd('git','fetch','origin','--tags','--prune',cwd=p); self.clean(p)
            if kind=='커밋':cmd('git','switch','--detach',name,cwd=p)
            elif kind=='태그':cmd('git','switch','--detach','refs/tags/'+name,cwd=p)
            else:
                branches=cmd('git','branch','--format=%(refname:short)',cwd=p).splitlines()
                if name in branches:
                    cmd('git','switch','--',name,cwd=p); cmd('git','merge','--ff-only','refs/remotes/origin/'+name,cwd=p)
                else:cmd('git','switch','--track','-c',name,'origin/'+name,cwd=p)
        self.task('버전 적용 중',work,lambda _:self.inspect())
    def pull(self):
        p=self.path.get()
        if not p:return
        def work():
            self.clean(p); branch=cmd('git','branch','--show-current',cwd=p)
            if not branch:raise RuntimeError('태그 상태입니다. 브랜치를 먼저 선택하세요.')
            cmd('git','pull','--ff-only','origin',branch,cwd=p)
        self.task('Pull 중',work,lambda _:self.inspect())
    def render_refs(self):
        self.tree.delete(*self.tree.get_children()); q=self.search.get().casefold()
        for row in self.all_refs:
            if q in ' '.join(row).casefold(): self.tree.insert('','end',values=row)
    def toggle_auto(self):
        if not self.repo:
            return
        self.auto_repos[self.repo['nameWithOwner']]=self.auto_var.get()
        self.auto_file.parent.mkdir(parents=True,exist_ok=True)
        self.auto_file.write_text(json.dumps(self.auto_repos),encoding='utf-8')
        if self.auto_var.get(): self.auto_tick(schedule=False)
        else:self.auto_status.set('자동 업데이트 꺼짐')
    def latest(self):
        if not self.repo:return
        default=(self.repo.get('defaultBranchRef') or {}).get('name')
        for item in self.tree.get_children():
            if self.tree.item(item,'values')[:2]==('브랜치',default):
                self.tree.selection_set(item); self.apply(); return
        self.status.set('검색을 지우고 버전 새로고침을 해주세요.')
    def auto_tick(self,schedule=True):
        if schedule:self.root.after(30000,self.auto_tick)
        if self.busy:return
        targets=[(n,p) for n,p in self.paths.items() if self.auto_repos.get(n,True)]
        if not targets:return
        def work():
            results=[]; changed=[]
            for name,p in targets:
                if not self.auto_repos.get(name,True):continue
                try:
                    remote=cmd('git','remote','get-url','origin',cwd=p).lower().rstrip('/').removesuffix('.git')
                    if remote not in ('https://github.com/'+name.lower(),'git@github.com:'+name.lower(),'ssh://git@github.com/'+name.lower()):raise RuntimeError('origin 불일치')
                    branch=cmd('git','branch','--show-current',cwd=p)
                    if not branch:results.append(name+': 이전 버전 유지');continue
                    if cmd('git','status','--porcelain',cwd=p):results.append(name+': 수정 파일 보호');continue
                    upstream=cmd('git','rev-parse','--abbrev-ref','--symbolic-full-name','@{upstream}',cwd=p)
                    if upstream!='origin/'+branch:raise RuntimeError('origin 추적 브랜치 없음')
                    remote_head=cmd('git','ls-remote','--heads','origin','refs/heads/'+branch,cwd=p).split()
                    before=cmd('git','rev-parse','HEAD',cwd=p)
                    if not remote_head or remote_head[0]==before:results.append(name+': 변경 없음');continue
                    cmd('git','fetch','--no-tags','origin',branch,cwd=p)
                    before=cmd('git','rev-parse','HEAD',cwd=p)
                    if cmd('git','branch','--show-current',cwd=p)!=branch or cmd('git','status','--porcelain',cwd=p):continue
                    if not self.auto_repos.get(name,True):continue
                    cmd('git','merge','--ff-only','FETCH_HEAD',cwd=p)
                    after=cmd('git','rev-parse','HEAD',cwd=p)
                    if before!=after:changed.append(name);results.append(name+': 업데이트 완료 '+after[:7])
                    else:results.append(name+': 변경 없음')
                except Exception as e:results.append(name+': '+str(e)[:160])
            return results,changed
        def done(data):
            results,changed=data; self.auto_status.set(' | '.join(results)); self.status.set('자동 확인 완료')
            if self.repo and self.repo['nameWithOwner'] in changed:self.inspect()
        self.task('자동 업데이트 확인 중',work,done)
    def open(self):
        p=self.path.get()
        if p and Path(p).is_dir():os.startfile(p)
if __name__=='__main__':
    root=tk.Tk(); App(root); root.mainloop()
