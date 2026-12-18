# design-divergence

실제 사례를 우리 화면에 대입한 스케치를 보고 무엇이 유용한지 짚어 봅니다. 다음 턴에는 그 이유를 살린 여러 시안을 갤러리에서 비교합니다.

**지원 환경** Claude Code · Codex

갤러리를 생성하려면 Node.js 18 이상이 필요합니다. 기본 탐색에서는 익숙한 패턴, 기존 패턴 개선, 다른 분야에서 가져온 방식, 실험을 **2:3:3:2** 비율로 제안합니다. 시안 수와 과제에 따라 비율을 조정합니다.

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
./install.sh --agent claude design-divergence
```

**에이전트에게 설치를 맡길 때**

```text
sungwooHa/agent-toolkit 클론을 준비하고 Claude Code에 design-divergence 스킬을 설치해 줘.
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
sungwooHa/agent-toolkit 클론을 준비하고 Codex에 design-divergence 스킬을 설치해 줘.
저장소 루트에서 다음 명령을 실행해 줘.
./install.sh --agent codex design-divergence
```

## 첫 사용

설치한 환경에서 새 대화를 열고 요청하세요.

- **Claude Code** `/design-divergence 고객이 오늘 빈 시간을 바로 찾게 하고 싶어. 다른 예약 서비스와 전혀 다른 분야에서 아이디어를 찾아 우리 화면에 대입해 줘.`
- **Codex** `$design-divergence 고객이 오늘 빈 시간을 바로 찾게 하고 싶어. 다른 예약 서비스와 전혀 다른 분야에서 아이디어를 찾아 우리 화면에 대입해 줘.`

첫 답변에서는 사례마다 출처, 가져올 원리, 같은 예약 데이터로 그린 간단한 스케치를 함께 봅니다. 자료를 열 수 없으면 확인한 범위를 알려 줍니다. “가능한 시간이 한눈에 보여서 좋아. 달력 격자는 빼 줘”처럼 자유롭게 반응하세요.

다음 답변에서는 표시하지 않은 사례까지 활용한 새 시안을 비교합니다. 예를 들어 같은 두 자리를 ‘가장 빨리 시작하려면’과 ‘점심 전에 마치려면’으로 각각 풀 수 있습니다. 어느 쪽에서 내 결정을 더 빨리 내릴 수 있는지, 대신 무엇이 잘 안 보이는지 살펴보세요. 한 방향을 고르면 동작하는 프로토타입을 받습니다. 직접 확인한 뒤 그 동작에 맞는 구현 명세를 받습니다.

UX 탐색에서는 상호작용까지 바꿀 수 있습니다. 구조 탐색은 기능과 결과를, 비주얼 탐색은 흐름과 배치까지 고정합니다. 높음 강도에서는 탐색의 절반가량을 실험에 씁니다.

[갤러리 입력 형식과 실행법](references/gallery.md)
