# app-scope

상위 저장소와 독립 앱에서 각각 무엇을 바꿀 권한이 있고 어디까지 검증했는지 구분하는 스킬입니다. 인덱스에 적힌 경로를 실제 Git 루트와 대조합니다.

여러 프로젝트에서 작업 단계를 빠뜨리지 않으려는 요청에서 출발했습니다. 기존 스킬과 역할이 겹치지 않도록 저장소별 수정 권한과 검증 범위를 구분하는 데 집중했습니다.

- **쓰면 좋은 경우** 앱 구현과 상위 인덱스 등록을 함께 요청받았을 때, 한 작업이 여러 앱 저장소에 걸칠 때, 또는 한 앱만 고치더라도 앱과 상위 작업공간의 수정 범위가 불분명할 때
- **건너뛰어도 되는 경우** 한 앱 안에서 수정 범위가 분명한 일상적인 작업이나 간단한 질문을 다룰 때

**지원 환경** Claude Code · Codex · Orca 봇

예를 들어 새 앱의 구현과 등록을 함께 요청하면 기능은 앱 저장소에 구현하고, 상위 인덱스에는 앱 목록 한 행을 추가합니다. 앱 저장소에서는 실행한 테스트 결과를 보고하고, 인덱스 저장소에서는 이번에 추가한 행과 작업 전부터 있던 변경을 구분합니다. 설치를 실행하지 않았다면 설치 여부는 미확인으로 남깁니다.

## 설치 준비

Git, Bash, Python 3와 저장소 읽기 권한이 필요합니다. 처음이라면 보관할 위치에서 다음 두 줄을 실행하세요.

```bash
git clone https://github.com/sungwooHa/agent-toolkit.git
cd agent-toolkit
```

이미 클론했다면 그 폴더로 이동하세요. 아래 설치 명령은 모두 저장소 루트에서 실행합니다.

### Claude Code 설치

기본 설치 위치는 `~/.claude/skills/`입니다. `CLAUDE_CONFIG_DIR` 또는 `CLAUDE_HOME`을 설정했다면 해당 경로를 사용합니다.

```bash
./install.sh --agent claude app-scope
```

**에이전트에게 설치를 맡길 때**

```text
sungwooHa/agent-toolkit 클론을 준비하고 Claude Code에 app-scope 스킬을 설치해 줘.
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
sungwooHa/agent-toolkit 클론을 준비하고 Codex에 app-scope 스킬을 설치해 줘.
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
sungwooHa/agent-toolkit 클론을 준비하고 BOT_HOME에 지정한 Orca 봇에 app-scope 스킬을 설치해 줘. 봇 홈 경로가 없으면 물어봐.
저장소 루트에서 다음 명령을 실행해 줘.
./install.sh --agent orca app-scope
```

## 첫 사용

설치한 환경에서 새 대화를 열고 요청하세요.

- **Claude Code** `/app-scope 고객 앱과 관리 앱은 별도 저장소야. 고객 앱에서만 주문 필터를 고치고 고객 앱의 주문 목록으로 검증해 줘.`
- **Codex** `$app-scope 고객 앱과 관리 앱은 별도 저장소야. 고객 앱에서만 주문 필터를 고치고 고객 앱의 주문 목록으로 검증해 줘.`
- **Orca 봇** `app-scope 스킬을 써 줘. 고객 앱과 관리 앱은 별도 저장소야. 고객 앱에서만 주문 필터를 고치고 고객 앱의 주문 목록으로 검증해 줘.`

**기대 결과** 고객 앱의 Git 루트를 확인하고 그 저장소에서 필터를 수정합니다. 고객 앱에서 확인한 주문 목록 동작과 검증 결과를 받습니다.
