import png_library
import json
import os
from pathlib import Path
import subprocess
import sys
import threading
from app import CONFIG, App
from preview import programs, start
from manager import catalog, clean, git, publish, safe, tracking

BASE = Path(__file__).resolve().parent


def settings():
    if CONFIG.is_file():
        return json.loads(CONFIG.read_text(encoding='utf-8'))
    return {}


def repo(name):
    p = Path(settings()[name]).resolve()
    info = App.local_repo(None, p)
    if not info or info[0]['nameWithOwner'].lower() != name.lower():
        raise ValueError('저장소 경로와 origin을 확인하세요.')
    return p


class Api:
    def __init__(self):
        self._lock = threading.Lock()

    def run(self, action, name='', args=None):
        with self._lock:
            try:
                return {'data': self._run(action, name, args or {})}
            except Exception as e:
                return {'error': str(e)}

    def _run(self, action, name, args):
        import webview
        if action == 'legacy':
            exe = [sys.executable] if getattr(sys, 'frozen', False) else [sys.executable, str(BASE/'desktop.py')]
            subprocess.Popen(exe + ['--git'], creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
            return '기존 Git 관리 창을 열었습니다.'
        if action == 'list':
            return sorted(settings())
        if action == 'link':
            paths = webview.windows[0].create_file_dialog(webview.FileDialog.FOLDER)
            if not paths:
                return None
            info = App.local_repo(None, paths[0])
            if not info:
                raise ValueError('GitHub origin이 있는 저장소 폴더를 선택하세요.')
            name = info[0]['nameWithOwner']
            saved = settings()
            if name in saved and saved[name] != info[1]:
                raise ValueError('기존 Git 관리 창에서 연결 경로를 변경하세요.')
            saved[name] = info[1]
            CONFIG.parent.mkdir(parents=True, exist_ok=True)
            CONFIG.write_text(json.dumps(saved, ensure_ascii=False, indent=2), encoding='utf-8')
            return name
        p = repo(name)
        db = CONFIG.with_name('png-visibility.sqlite3')
        if action == 'inspect':
            m = catalog(p)
            images = []
            folder = safe(p, 'assets')
            if folder.is_dir():
                images = sorted(f.relative_to(p).as_posix() for f in folder.rglob('*') if f.suffix.lower() == '.png' and f.is_file())
            return dict(head=git(p,'rev-parse','HEAD'), branch=git(p,'branch','--show-current'),
                        status=git(p,'status','--short'), log=git(p,'log','-12','--oneline'),
                        manifest=m, images=images, hiddenPng=png_library.visibility(db, name, p),
                        programs=programs(p, m))
        if action == 'png':
            return png_library.preview(p, args['path'])
        if action == 'png_visibility':
            return png_library.visibility(db, name, p, args['paths'], args['hide'])
        if action == 'png_save':
            file = png_library.source(p, args['path'])
            choice = webview.windows[0].create_file_dialog(
                webview.FileDialog.SAVE, save_filename=file.name, file_types=('PNG (*.png)',))
            return png_library.export(p, args['path'], choice)
        if action == 'preview':
            url, stop = start(p, args['id'], program=args.get('program') is True)
            try:
                window = webview.create_window('RepoControl · ' + args['id'], url, width=980, height=720)
                window.events.closed += stop
            except Exception:
                stop()
                raise
            return '미리보기 창을 열었습니다.'
        if action == 'open':
            os.startfile(p)
            return '폴더 열기'
        if action == 'pull':
            clean(p)
            branch = tracking(p)
            if branch != args['branch'] or git(p, 'rev-parse', 'HEAD') != args['head']:
                raise ValueError('현재 브랜치나 커밋이 변경되었습니다. 새로고침하세요.')
            git(p, 'pull', '--ff-only')
            return '업데이트 완료'
        if action in ('publish','retry'):
            branch = tracking(p)
            head = git(p,'rev-parse','HEAD')
            if head != args['head'] or branch != args['branch']:
                raise ValueError('브랜치가 변경되었습니다. 새로고침하세요.')
            if action == 'retry':
                clean(p)
                if not git(p,'log','-1','--format=%s').startswith('RepoControl: trash ') or git(p,'rev-parse','HEAD^') != git(p,'rev-parse','@{upstream}'):
                    raise ValueError('재시도할 단일 RepoControl 커밋이 없습니다.')
                git(p,'push','origin','HEAD:refs/heads/' + branch)
                return '푸시 완료'
            return publish(p, head, args['changes'])
        raise ValueError('알 수 없는 작업')


def main():
    if '--git' in sys.argv:
        import tkinter as tk
        root = tk.Tk()
        App(root)
        root.mainloop()
        return
    import webview
    webview.create_window('RepoControl 0.3.3', html=(BASE/'index.html').read_text(encoding='utf-8'),
                          js_api=Api(), width=1280, height=820, min_size=(900,600), background_color='#10141d')
    webview.start(gui='edgechromium')


if __name__ == '__main__':
    main()
