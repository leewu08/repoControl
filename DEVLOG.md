# RepoControl

## 2026-12-19 · v0.3.0
- desktop.py와 index.html에 pywebview 데스크톱 화면 추가. 기존 app.py와 GitManager 설정 유지. 기존 창에서 자동 업데이트와 Git 전환 기능 제공.
- 버전 필터, 미리보기 창, 드래그 분류, 반영 전 확인, PNG 조회, Git 이력과 fast-forward 업데이트 지원. 변경 전 브랜치와 작업 폴더 검사. 기본 실행본과 PNG 보호.
- labs/versions.json에 선택적 trash 배열 추가. 원래 path를 유지하고 HTML만 labs/trash/<path>로 이동. 복원하면 entries 끝에 추가. 기존 웹 허브의 localStorage 분류와 독립적이다.
- Linux Python 3.12 임시 Git 원격 테스트 3건 통과. 이동과 복원, 프리뷰 HTTP, 기본판과 경로 보호, 변경 폴더 및 오래된 HEAD 거부, 커밋 실패 복구 확인. Node 24로 JS 구문 확인.
- Windows WebView2 실제 표시와 EXE 실행 미검증. PNG 편집과 기본 실행본 교체는 미지원.

## 2026-12-19 · v0.3.1
- labs/versions.json이 없을 때 PNG를 포함한 모든 탭에 원인과 최신 코드 받기 버튼을 표시한다. 새로고침과 원격 업데이트를 구분하고 완료 시 버전과 PNG 개수를 표시한다.
- 미커밋 변경과 분리된 HEAD에서는 안내 버튼을 비활성화한다. 업데이트 요청 직전 화면에 표시했던 브랜치와 HEAD를 재검증한다. 데이터 구조 변경 없음.
- Linux Python 3.12 임시 원격과 구형 로컬 복제본을 포함한 테스트 4개 통과. Node 모의 DOM으로 PNG 탭 안내와 기존 버전 목록 동작 확인. Windows 화면 수동 검증 미실시.
