"""Read-only repository PNGs and private per-repository display settings."""
import base64
from contextlib import closing
from pathlib import Path
import shutil
import sqlite3

from manager import safe


def source(root, path):
    if not path.startswith('assets/') or not path.lower().endswith('.png'):
        raise ValueError('assets 폴더의 PNG를 선택하세요.')
    file = safe(root, path)
    if not file.is_file():
        raise ValueError('PNG를 찾을 수 없습니다. 새로고침하세요.')
    return file


def visibility(db, name, root, paths=(), hide=True):
    rows = []
    for path in paths:
        source(root, path)
        rows.append((name.casefold(), path))
    if not rows and not db.exists():
        return []
    db.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(db)) as conn, conn:
        conn.execute('CREATE TABLE IF NOT EXISTS hidden(repo TEXT, path TEXT, PRIMARY KEY(repo,path))')
        if rows:
            sql = ('INSERT OR IGNORE INTO hidden VALUES (?,?)' if hide else
                   'DELETE FROM hidden WHERE repo=? AND path=?')
            conn.executemany(sql, rows)
        return [r[0] for r in conn.execute('SELECT path FROM hidden WHERE repo=? ORDER BY path', (name.casefold(),))]


def preview(root, path):
    file = source(root, path)
    if file.stat().st_size > 8000000:
        raise ValueError('8 MB 초과 · 복사본 저장을 이용하세요.')
    raw = file.read_bytes()
    if not raw.startswith(b'\x89PNG\r\n\x1a\n'):
        raise ValueError('PNG 형식을 확인하세요.')
    return dict(size=len(raw), url='data:image/png;base64,' + base64.b64encode(raw).decode('ascii'))


def export(root, path, selection):
    if not selection:
        return '저장을 취소했습니다.'
    target = Path(selection if isinstance(selection, str) else selection[0])
    if target.suffix.lower() != '.png':
        target = target.with_name(target.name + '.png')
    if target.resolve().is_relative_to(root.resolve()):
        raise ValueError('원본 보호를 위해 현재 저장소 밖에 저장하세요.')
    file = source(root, path)
    try:
        with file.open('rb') as src, target.open('xb') as dst:
            shutil.copyfileobj(src, dst)
    except FileExistsError:
        raise ValueError('같은 이름의 파일이 있습니다. 다른 이름을 선택하세요.') from None
    return '복사본 저장 완료 · ' + str(target)
