# intent-alignment

Codex가 모호한 요청을 받았을 때, 누구의 어떤 문제를 풀지 확인하고 작업 범위와 완료 기준을 합의합니다.

**지원 환경** Codex

두 자문 역할도 `${CODEX_HOME:-$HOME/.codex}/agents/`에 연결됩니다.

## 설치 준비

Git, Bash, Python 3와 저장소 읽기 권한이 필요합니다. 처음이라면 보관할 위치에서 다음 두 줄을 실행하세요.

```bash
git clone https://github.com/sungwooHa/agent-toolkit-public.git
cd agent-toolkit-public
```

이미 클론했다면 그 폴더로 이동하세요. 아래 설치 명령은 모두 저장소 루트에서 실행합니다.

### Codex 설치

`~/.agents/skills/`에 스킬을 연결합니다.

```bash
./install.sh --agent codex intent-alignment
```

**에이전트에게 설치를 맡길 때**

```text
sungwooHa/agent-toolkit-public 클론을 준비하고 Codex에 intent-alignment 스킬을 설치해 줘.
저장소 루트에서 다음 명령을 실행해 줘.
./install.sh --agent codex intent-alignment
```

## 첫 사용

설치한 환경에서 새 대화를 열고 요청하세요.

- **Codex** `$intent-alignment 예약 화면을 개선하고 싶어. 만들기 전에 누구의 어떤 문제를 풀지부터 맞추자.`

**기대 결과** 예약을 잡는 사람과 운영자 중 누구를 위한 화면인지 묻습니다. 사용자가 빈 시간대를 빨리 찾는 것이 목적이라고 답하면, 그 목표와 확인할 기준을 정리합니다.
