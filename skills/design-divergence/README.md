# design-divergence

같은 과제를 서로 다른 화면으로 풀어 보고, 갤러리에서 고른 요소를 프로토타입과 구현 명세로 발전시킵니다.

**지원 환경** Claude Code · Codex

갤러리를 생성하려면 Node.js 18 이상이 필요합니다. 기본 탐색에서는 익숙한 패턴, 기존 패턴 개선, 다른 분야에서 가져온 방식, 실험을 **2:3:3:2** 비율로 제안합니다. 시안 수와 과제에 따라 비율을 조정합니다.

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
./install.sh --agent claude design-divergence
```

**에이전트에게 설치를 맡길 때**

```text
sungwooHa/agent-toolkit-public 클론을 준비하고 Claude Code에 design-divergence 스킬을 설치해 줘.
저장소 루트에서 다음 명령을 실행해 줘.
./install.sh --agent claude design-divergence
```

### Codex 설치

`~/.agents/skills/`에 스킬을 연결합니다.

```bash
./install.sh --agent codex design-divergence
```

**에이전트에게 설치를 맡길 때**

```text
sungwooHa/agent-toolkit-public 클론을 준비하고 Codex에 design-divergence 스킬을 설치해 줘.
저장소 루트에서 다음 명령을 실행해 줘.
./install.sh --agent codex design-divergence
```

## 첫 사용

설치한 환경에서 새 대화를 열고 요청하세요.

- **Claude Code** `/design-divergence 예약자가 빈 시간대를 쉽게 찾도록 목록형, 시간표형 등 서로 다른 시안을 보여 줘. 날짜와 예약 현황은 같게 해 줘.`
- **Codex** `$design-divergence 예약자가 빈 시간대를 쉽게 찾도록 목록형, 시간표형 등 서로 다른 시안을 보여 줘. 날짜와 예약 현황은 같게 해 줘.`

**기대 결과** 같은 조건을 담은 시안을 갤러리에서 비교합니다. 원하는 요소를 고르면 선택 내용을 반영한 프로토타입과 구현 명세를 받습니다.

[갤러리 입력 형식과 실행법](references/gallery.md)
