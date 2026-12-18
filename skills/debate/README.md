# debate

주문 재시도 정책처럼 실패 조건에 따라 선택이 달라지는 설계를 검토할 때, 승인한 모델들에게 토론을 요청하세요. 모델들이 각자 정책을 제안하고 서로의 제안에 반례를 듭니다. 어떤 정책을 권하는지, 어떤 테스트 결과가 나오면 그 권고를 바꿔야 하는지 확인할 수 있습니다.

**지원 환경** Claude Code · Codex · Orca 봇

실제 토론에는 사용할 모델과 호출 권한이 필요합니다. 공유 가능한 예시를 주고 어떤 모델이 참여해도 되는지 지정하세요.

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
./install.sh --agent claude debate
```

**에이전트에게 설치를 맡길 때**

```text
sungwooHa/agent-toolkit 클론을 준비하고 Claude Code에 debate 스킬을 설치해 줘.
저장소 루트에서 다음 명령을 실행해 줘.
./install.sh --agent claude debate
```

### Codex 설치

`~/.agents/skills/`에 스킬을 연결합니다.

```bash
./install.sh --agent codex debate
```

**에이전트에게 설치를 맡길 때**

```text
sungwooHa/agent-toolkit 클론을 준비하고 Codex에 debate 스킬을 설치해 줘.
저장소 루트에서 다음 명령을 실행해 줘.
./install.sh --agent codex debate
```

### Orca 봇 설치

같은 터미널에서 `export BOT_HOME="/선택한/봇/홈"`의 경로를 실제 봇 홈의 절대 경로로 바꾸어 실행하세요. 그 폴더에는 `bot.json`과 `skills/`가 있어야 합니다.

```bash
./install.sh --agent orca debate
```

**에이전트에게 설치를 맡길 때**

```text
sungwooHa/agent-toolkit 클론을 준비하고 BOT_HOME에 지정한 Orca 봇에 debate 스킬을 설치해 줘. 봇 홈 경로가 없으면 물어봐.
저장소 루트에서 다음 명령을 실행해 줘.
./install.sh --agent orca debate
```

## 첫 사용

설치한 환경에서 새 대화를 열고 요청하세요.

- **Claude Code** `/debate 승인한 두 모델로 가상 주문 큐의 재시도 정책을 토론해 줘. 중복 결제가 생기는 반례를 검토해 줘.`
- **Codex** `$debate 승인한 두 모델로 가상 주문 큐의 재시도 정책을 토론해 줘. 중복 결제가 생기는 반례를 검토해 줘.`
- **Orca 봇** `debate 스킬을 써 줘. 승인한 두 모델로 가상 주문 큐의 재시도 정책을 토론해 줘. 중복 결제가 생기는 반례를 검토해 줘.`

**기대 결과** 정책별 실패 조건, 권고안과 남은 반론을 받습니다. 어느 모델이 실제로 발제하고 검토했는지도 확인할 수 있습니다.
