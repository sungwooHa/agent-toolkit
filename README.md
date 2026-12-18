# Agent Toolkit

Claude Code·Codex·Orca에서 하고 싶은 일을 골라 필요한 스킬 하나를 설치하고, 첫 요청까지 해 볼 수 있는 도구 모음입니다.

## 할 일로 스킬 고르기

| 목적 | 사용 예시 | 스킬 |
|---|---|---|
| 코딩 전에 AI와 목표·완료 기준 맞추기 | 예약 화면을 고치기 전에 내 의도를 네 말로 설명하고 완료 기준을 물어봐 줘. | [intent-alignment](skills/intent-alignment/README.md) |
| AI로 같은 화면의 여러 시안 만들기 | 빈 시간을 찾는 예약 화면을 목록·달력·시간표 시안으로 만들어 비교해 줘. | [design-divergence](skills/design-divergence/README.md) |
| AI 모델 간 토론으로 설계안 고르기 | Gemini·Codex·Claude가 결제 재시도 설계안을 내고 서로 반례를 들어 중복 결제를 막을 안을 골라 줘. | [debate](skills/debate/README.md) |
| 앱과 상위 인덱스의 변경 따로 검증하기 | 새 앱은 앱 저장소에 구현하고 상위 인덱스에는 한 줄만 등록한 뒤 각각 검증해 줘. | [app-scope](skills/app-scope/README.md) |
| 봇에 결정과 진행 상황을 나눠 기록하기 | 내보내기 시간대는 UTC로 기억하고 샘플 리뷰 대기는 현재 작업 항목에 남겨 줘. | [bot-memory](skills/bot-memory/README.md) |

## 빠른 설치

Git, Bash, Python 3가 필요합니다. 예를 들어 Codex에서 목표와 완료 기준을 먼저 합의하려면 다음 명령으로 스킬과 두 자문 역할을 연결하세요.

```bash
git clone https://github.com/sungwooHa/agent-toolkit.git
cd agent-toolkit
./install.sh --agent codex intent-alignment
```

새 Codex 대화에서 `$intent-alignment 예약 화면을 개선하고 싶어. 누구의 어떤 문제를 풀지부터 정하자.`라고 요청하세요. Claude Code와 Codex의 기본 설치는 클론에 연결하므로 설치 후에도 클론을 같은 경로에 보관하세요.

## 함께 쓰는 예

- **예약 화면을 설계할 때** `intent-alignment`로 “사용자가 빈 시간대를 찾는다”를 목표로 정합니다. `design-divergence`에 같은 날짜와 예약 현황을 주고, 목록형과 시간표형 중 어느 쪽에서 빈 시간을 찾기 쉬운지 비교합니다.
- **주문 재시도를 바꿀 때** `debate`로 중복 요청이 와도 두 번 결제되지 않을 정책을 고릅니다. 주문 앱과 결제 앱이 별도 저장소라면 `app-scope`로 수정 범위를 확인하고, 합의한 정책을 결제 앱에 적용한 뒤 중복 요청으로 검증합니다.

## 외부 추천

한 질문씩 범위를 좁히는 `interview-me`, 목표를 자기 말로 되짚는 `in-your-own-words`, 설계 결정을 점검하는 `grill-me`, UI 설계·검수에 쓰는 `UI UX Pro Max`는 원저자 배포처에서 설치하세요. 디자인 검수에 참조하는 `unslop`과 Apple HIG도 안내합니다. [공식 설치법과 저작권 고지](docs/external-skills.md)

이 저장소의 범용 스킬 다섯 종과 설치 도구는 MIT 라이선스로 배포합니다. [라이선스 전문](LICENSE)
