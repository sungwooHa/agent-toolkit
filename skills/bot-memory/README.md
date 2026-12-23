# bot-memory

다음 대화에서도 필요한 결정은 Orca 봇의 기억에 기록하고, 리뷰 대기처럼 바뀌는 상태는 해당 작업 항목(Item)에 남깁니다. Orca에서 봇을 만들 때마다 기억 방식을 설정하기가 쉽지 않아 만든 스킬입니다.

- **쓰면 좋은 경우** 봇에게 결정을 기억해 달라고 할 때, 절차나 결정의 근거를 메모로 남길 때, 이전 작업을 찾아보거나 잘못 저장한 사실을 바로잡고 싶을 때
- **건너뛰어도 되는 경우** 봇의 기억이나 작업 기록을 읽거나 바꿀 필요가 없을 때

**지원 환경** Orca 봇 · Claude Code (Orca 봇에서 사용)

Orca 봇의 홈과 현재 Item에 접근할 수 있어야 합니다. Claude Code에서도 해당 봇의 작업 맥락이 필요합니다.

## 설치 준비

Git, Bash, Python 3와 저장소 읽기 권한이 필요합니다. 처음이라면 보관할 위치에서 다음 두 줄을 실행하세요.

```bash
git clone https://github.com/sungwooHa/agent-toolkit.git
cd agent-toolkit
```

이미 클론했다면 그 폴더로 이동하세요. 아래 설치 명령은 모두 저장소 루트에서 실행합니다.

### Orca 봇 설치

같은 터미널에서 `export BOT_HOME="/선택한/봇/홈"`의 경로를 실제 봇 홈의 절대 경로로 바꾸어 실행하세요. 그 폴더에는 `bot.json`과 `skills/`가 있어야 합니다.

```bash
./install.sh --agent orca bot-memory
```

**에이전트에게 설치를 맡길 때**

```text
sungwooHa/agent-toolkit 클론을 준비하고 BOT_HOME에 지정한 Orca 봇에 bot-memory 스킬을 설치해 줘. 봇 홈 경로가 없으면 물어봐.
저장소 루트에서 다음 명령을 실행해 줘.
./install.sh --agent orca bot-memory
```

### Claude Code 설치

기본 설치 위치는 `~/.claude/skills/`입니다. `CLAUDE_CONFIG_DIR` 또는 `CLAUDE_HOME`을 설정했다면 해당 경로를 사용합니다.

```bash
./install.sh --agent claude bot-memory
```

**에이전트에게 설치를 맡길 때**

```text
sungwooHa/agent-toolkit 클론을 준비하고 Orca 봇에서 쓰는 Claude Code에 bot-memory 스킬을 설치해 줘.
저장소 루트에서 다음 명령을 실행해 줘.
./install.sh --agent claude bot-memory
```

## 첫 사용

설치한 봇의 새 대화에서 요청하세요.

- **Orca 봇** `bot-memory 스킬을 써 줘. 내보내기 시간대는 UTC로 결정했어. 이 결정은 기억하고 샘플 리뷰가 대기 중이라는 건 현재 Item에 남겨 줘.`
- **Claude Code** `/bot-memory 내보내기 시간대는 UTC로 결정했어. 이 결정은 기억하고 샘플 리뷰가 대기 중이라는 건 현재 Item에 남겨 줘.`

**기대 결과** 다음 대화에서도 봇의 기억에서 UTC 결정을 다시 확인할 수 있습니다. 샘플 리뷰 상태는 해당 Item에서 추적할 수 있습니다.
