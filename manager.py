"""Repository operations for RepoControl. All paths come from a validated manifest."""
import json
import os
from pathlib import Path
from app import cmd

MANIFEST = 'labs/versions.json'


def git(root, *args):
    return cmd('git', *args, cwd=root)


def safe(root, relative):
    p = root
    for part in relative.split('/'):
        if part in ('', '.', '..') or part.startswith('.') or any(c in part for c in '\\:*?"<>|') or part.endswith((' ', '.')):
            raise ValueError('잘못된 경로: ' + relative)
        p = p / part
        if p.is_symlink() or getattr(p, 'is_junction', lambda: False)():
            raise ValueError('링크 경로는 지원하지 않습니다.')
    if not p.resolve().is_relative_to(root.resolve()):
        raise ValueError('저장소 밖의 경로입니다.')
    return p


def catalog(root):
    path = safe(root, MANIFEST)
    if not path.is_file():
        return None
    m = json.loads(path.read_text(encoding='utf-8'))
    ids, paths = set(), set()
    for e in m['entries'] + m.get('trash', []):
        name = e['path']
        if not e['id'] or e['id'] in ids or name.casefold() in paths or not name.endswith('.html') or name.startswith('trash/'):
            raise ValueError('중복되거나 잘못된 버전: ' + name)
        safe(root, 'labs/' + name)
        ids.add(e['id'])
        paths.add(name.casefold())
    if not any(e['id'] == m['defaultId'] for e in m['entries']):
        raise ValueError('기본 버전을 확인하세요.')
    return m


def plan(root, m, changes):
    if not changes or m['defaultId'] in changes:
        raise ValueError('기본 실행본은 유지해야 합니다.')
    moves = []
    active, trash = [], []
    for hidden, items in [(False, m['entries']), (True, m.get('trash', []))]:
        for e in items:
            target = changes.get(e['id'], hidden)
            if type(target) is not bool:
                raise ValueError('잘못된 분류')
            if target != hidden:
                pair = ['labs/' + e['path'], 'labs/trash/' + e['path']]
                src, dst = pair[::-1] if hidden else pair
                if not safe(root, src).is_file() or safe(root, dst).exists():
                    raise ValueError('원본 누락 또는 경로 충돌: ' + e['path'])
                moves.append((src, dst))
            (trash if target else active).append(e)
    if len(moves) != len(changes):
        raise ValueError('버전 목록을 새로고침하세요.')
    return dict(m, entries=active, trash=trash), moves


def clean(root):
    if git(root, 'status', '--porcelain', '--untracked-files=all'):
        raise RuntimeError('미커밋 변경이 있어 중단했습니다.')


def tracking(root):
    branch = git(root, 'branch', '--show-current')
    if not branch or git(root, 'rev-parse', '--abbrev-ref', '@{upstream}') != 'origin/' + branch:
        raise RuntimeError('origin을 추적하는 브랜치를 선택하세요.')
    return branch


def publish(root, head, changes):
    clean(root)
    branch = tracking(root)
    git(root, 'fetch', 'origin')
    if head != git(root, 'rev-parse', 'HEAD') or head != git(root, 'rev-parse', '@{upstream}'):
        raise RuntimeError('원격 또는 로컬 이력이 달라졌습니다. 업데이트 후 다시 확인하세요.')
    m, moves = plan(root, catalog(root), changes)
    path = root / MANIFEST
    before = path.read_bytes()
    done = []
    files = [MANIFEST]
    clean(root)
    try:
        for src, dst in moves:
            a, b = safe(root, src), safe(root, dst)
            b.parent.mkdir(parents=True, exist_ok=True)
            if b.exists():
                raise FileExistsError(dst)
            a.rename(b)
            done.append((a, b))
            files.extend([src, dst])
        path.write_bytes((json.dumps(m, ensure_ascii=False, indent=2) + '\n').encode())
        git(root, '--literal-pathspecs', 'add', '--', *files)
        git(root, '--literal-pathspecs', 'commit', '--only', '-m',
            f'RepoControl: trash {sum(changes.values())}, restore {len(changes)-sum(changes.values())}', '--', *files)
    except Exception:
        if git(root, 'rev-parse', 'HEAD') == head:
            path.write_bytes(before)
            for a, b in reversed(done):
                if not a.exists():
                    b.rename(a)
            git(root, '--literal-pathspecs', 'reset', '-q', 'HEAD', '--', *files)
        raise
    try:
        git(root, 'push', 'origin', 'HEAD:refs/heads/' + branch)
        return 'GitHub 반영 완료'
    except RuntimeError as exc:
        return '로컬 커밋 완료 · 푸시 실패. Git 탭에서 재시도하세요. ' + str(exc)
