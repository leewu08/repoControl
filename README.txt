RepoControl v0.3.2 · Windows
============================
Git과 Microsoft Edge WebView2 Runtime이 필요합니다. GitHub의 저장소 검색과 Clone에는 GitHub CLI 로그인도 필요합니다. Push는 Git의 origin 인증을 사용합니다.

실행
- GitHub Actions의 RepoControl Windows 빌드가 성공하면 Artifacts에서 RepoControl-Windows를 내려받아 압축을 풀고 RepoControl_v0.3.2.exe를 실행합니다.
- 직접 빌드하려면 Python 3.12와 Python Launcher를 설치하고 build.bat을 실행합니다. 실행 파일은 dist에 생성됩니다. 설치 및 빌드 중에는 콘솔이 표시됩니다.
- 개발 실행은 의존성 설치 후 run.bat을 사용합니다. 기존 GitManager_v0.2.5.exe는 구버전입니다.

사용
1. 기존 GitManager 설정을 읽습니다. 연결된 저장소가 없다면 폴더 연결을 누릅니다.
2. Git 관리 창에서 Clone, 브랜치·태그·커밋 전환, 작업 공간 설정, 자동 업데이트를 사용합니다. 관리 창 작업 후 연결 목록을 갱신합니다. 두 창에서 같은 저장소의 Git 작업을 동시에 진행하지 마세요.
3. labs/versions.json의 entries가 버전 목록입니다. 버전 카드를 짬통 탭으로 끌거나 버튼을 누릅니다. 반대로 끌면 복원됩니다. 기본 실행본은 보호합니다.
4. GitHub에 반영을 누르고 브랜치와 파일을 확인합니다. 커밋 및 푸시를 승인하면 HTML을 labs/trash/ 아래로 옮기고 목록을 갱신합니다. 작업 폴더가 깨끗하고 origin 추적 브랜치와 같아야 합니다. 푸시 실패 시 로컬 커밋이 남습니다. Git 이력에서 단일 관리 커밋을 재시도할 수 있습니다.
5. PNG는 조회 전용입니다. 실행 버튼은 신뢰하는 프로젝트에서 사용하세요. 미리보기 창은 로컬 서버에서 해당 HTML과 리소스를 읽으며 외부 리소스에 의존하는 화면은 제한될 수 있습니다.

Afterglow 웹 허브에서 설정한 브라우저별 짬통과 RepoControl의 저장소 짬통은 별개입니다. 저장소 짬통에서 복원하려면 RepoControl을 사용합니다.

버전 0개와 PNG 0개가 표시되면
연결한 PC의 브랜치와 커밋을 확인합니다. 새로고침은 로컬만 다시 읽습니다. 예전 Afterglow main이라면 최신 코드 받기를 누릅니다. 작업 폴더가 깨끗하고 origin을 추적할 때만 fast-forward 업데이트합니다. 목록이 여전히 없다면 해당 브랜치에 labs/versions.json이 있는지 확인하세요.

실행 프로그램
연결된 저장소의 index.html과 labs/simulator.html을 기본 목록 맨 앞에 표시합니다. 허브는 버전 목록이 있을 때 표시합니다. 그 뒤에는 짬통에 없는 등록 실행본이 이어집니다. 앱과 허브는 이동 대상에서 제외합니다. HTML 템플릿과 빌드 스크립트는 표시하지 않습니다. 실행 창은 임시 로컬 주소이므로 웹에서 사용하던 저장 데이터와 분리되며 종료 후 기록 보존을 보장하지 않습니다.
