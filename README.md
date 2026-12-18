# Agent Toolkit

Claude Code·Codex·Orca에서 하고 싶은 일을 골라 필요한 스킬 하나를 설치하고, 첫 요청까지 해 볼 수 있는 도구 모음입니다.

## 빠른 설치

Git, Bash, Python 3가 필요합니다. 예를 들어 Codex에서 목표와 완료 기준을 먼저 합의하려면 다음 명령으로 스킬과 두 자문 역할을 연결하세요.

```bash
git clone https://github.com/sungwooHa/agent-toolkit-public.git
cd agent-toolkit-public
./install.sh --agent codex intent-alignment
```

새 Codex 대화에서 `$intent-alignment 예약 화면을 개선하고 싶어. 누구의 어떤 문제를 풀지부터 정하자.`라고 요청하세요. Claude Code와 Codex의 기본 설치는 클론에 연결하므로 설치 후에도 클론을 같은 경로에 보관하세요.

## 할 일로 스킬 고르기

| 하고 싶은 일 | 직접 제작한 스킬 |
|---|---|
| 모호한 요청에서 무엇을 해결할지 정하기 | [intent-alignment](skills/intent-alignment/README.md)로 목표와 완료 기준을 합의한 뒤 Codex 작업을 시작합니다. |
| 같은 문제를 푸는 여러 화면 비교하기 | [design-divergence](skills/design-divergence/README.md)로 익숙한 패턴·기존 패턴 개선·다른 분야 방식·실험을 탐색합니다. 기본 제안 비율은 2:3:3:2입니다. |
| 설계 대안이 어떤 조건에서 실패하는지 알아보기 | [debate](skills/debate/README.md)로 승인한 모델들이 각자 대안을 내고 서로의 반례를 검토하게 합니다. |
| 여러 앱 중 요청한 앱만 고치기 | [app-scope](skills/app-scope/README.md)로 고객 앱과 관리 앱 중 고객 앱의 저장소를 찾아 그 앱만 수정하고 검증합니다. |
| 다음 대화에서도 결정과 진행 상황 이어가기 | [bot-memory](skills/bot-memory/README.md)로 확정한 결정은 Orca 봇의 기억에, 진행 상황은 해당 작업 항목에 남깁니다. |

## 함께 쓰는 예

- **예약 화면을 설계할 때** `intent-alignment`로 “사용자가 빈 시간대를 찾는다”를 목표로 정합니다. `design-divergence`에 같은 날짜와 예약 현황을 주고, 목록형과 시간표형 중 어느 쪽에서 빈 시간을 찾기 쉬운지 비교합니다.
- **주문 재시도를 바꿀 때** `debate`로 중복 요청이 와도 두 번 결제되지 않을 정책을 고릅니다. 이어서 `app-scope`에 합의한 정책을 전달해 결제 앱에서만 수정하고 중복 요청으로 검증합니다.

## 외부 추천

한 질문씩 범위를 좁히는 `interview-me`, 목표를 자기 말로 되짚는 `in-your-own-words`, 설계 결정을 점검하는 `grill-me`, UI 설계·검수에 쓰는 `UI UX Pro Max`는 원저자 배포처에서 설치하세요. 디자인 검수에 참조하는 `unslop`과 Apple HIG도 안내합니다. [공식 설치법과 저작권 고지](docs/external-skills.md)

이 저장소의 범용 스킬 다섯 종과 설치 도구는 MIT 라이선스로 배포합니다. [라이선스 전문](LICENSE)
