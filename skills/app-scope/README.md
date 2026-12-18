# app-scope

여러 앱이 있는 작업 공간에서 요청한 앱의 Git 저장소와 변경 권한을 확인하고, 그 앱 안에서 수정 결과를 검증합니다.

**지원 환경** Claude Code · Codex · Orca 봇

첫 요청은 대상 앱을 찾을 수 있는 작업 공간에서 시작하세요.

## 설치 준비

Git, Bash, Python 3와 저장소 읽기 권한이 필요합니다. 처음이라면 보관할 위치에서 다음 두 줄을 실행하세요.

```bash
git clone https://github.com/sungwooHa/agent-toolkit-public.git
cd agent-toolkit-public
```

이미 클론했다면 그 폴더로 이동하세요. 아래 설치 명령은 모두 저장소 루트에서 실행합니다.

### Claude Code 설치

기본 설치 위치는 `~/.claude/skills/`입니다. `CLAUDE_CONFIG_DIR` 또는 `CLAUDE_HOME`을 설정했다면 해당 경로를 사용합니다.

```bash
./install.sh --agent claude app-scope
```

**에이전트에게 설치를 맡길 때**

```text
sungwooHa/agent-toolkit-public 클론을 준비하고 Claude Code에 app-scope 스킬을 설치해 줘.
저장소 루트에서 다음 명령을 실행해 줘.
./install.sh --agent claude app-scope
```

### Codex 설치

`~/.agents/skills/`에 스킬을 연결합니다.

```bash
./install.sh --agent codex app-scope
```

**에이전트에게 설치를 맡길 때**

```text
sungwooHa/agent-toolkit-public 클론을 준비하고 Codex에 app-scope 스킬을 설치해 줘.
저장소 루트에서 다음 명령을 실행해 줘.
./install.sh --agent codex app-scope
```

### Orca 봇 설치

같은 터미널에서 `export BOT_HOME="/선택한/봇/홈"`의 경로를 실제 봇 홈의 절대 경로로 바꾸어 실행하세요. 그 폴더에는 `bot.json`과 `skills/`가 있어야 합니다.

```bash
./install.sh --agent orca app-scope
```

**에이전트에게 설치를 맡길 때**

```text
sungwooHa/agent-toolkit-public 클론을 준비하고 BOT_HOME에 지정한 Orca 봇에 app-scope 스킬을 설치해 줘. 봇 홈 경로가 없으면 물어봐.
저장소 루트에서 다음 명령을 실행해 줘.
./install.sh --agent orca app-scope
```

## 첫 사용

설치한 환경에서 새 대화를 열고 요청하세요.

- **Claude Code** `/app-scope 고객 앱과 관리 앱은 별도 저장소야. 고객 앱에서만 주문 필터를 고치고 고객 앱의 주문 목록으로 검증해 줘.`
- **Codex** `$app-scope 고객 앱과 관리 앱은 별도 저장소야. 고객 앱에서만 주문 필터를 고치고 고객 앱의 주문 목록으로 검증해 줘.`
- **Orca 봇** `app-scope 스킬을 써 줘. 고객 앱과 관리 앱은 별도 저장소야. 고객 앱에서만 주문 필터를 고치고 고객 앱의 주문 목록으로 검증해 줘.`

**기대 결과** 고객 앱의 Git 루트를 확인하고 그 저장소에서 필터를 수정합니다. 고객 앱에서 확인한 주문 목록 동작과 검증 결과를 받습니다.
