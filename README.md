# Agent Toolkit

Claude Code·Codex·Orca에서 하고 싶은 일을 골라 필요한 스킬 하나를 설치하고, 첫 요청까지 해 볼 수 있는 도구 모음입니다.

## 할 일로 스킬 고르기

| 하고 싶은 일 | 스킬과 기대 결과 |
|---|---|
| **코딩 전에 AI가 요청을 어떻게 이해했는지 확인하고 완료 기준 맞추기** | [intent-alignment](skills/intent-alignment/README.md)로 “예약 화면을 개선하자”는 요청을 Codex가 어떻게 이해했는지 듣습니다. 예약자와 운영자 중 누구의 문제를 풀지, 무엇을 확인하면 완료인지 합의합니다. |
| **같은 목적의 화면을 AI로 여러 방식으로 만들어 비교하기** | [design-divergence](skills/design-divergence/README.md)로 같은 예약 현황을 목록형과 시간표형 시안으로 만들어 갤러리에서 비교합니다. 빈 시간대를 찾기 쉬운 흐름을 고르고 프로토타입으로 확인하면 구현 명세를 받습니다. |
| **여러 AI 모델의 토론으로 설계 근거 다듬기** | [debate](skills/debate/README.md)에 Gemini·Codex·Claude 중 참여할 모델을 지정해 토론을 요청합니다. 각 모델이 주문 재시도 정책을 제안하고 서로의 설계에서 중복 결제 반례를 찾습니다. 권고안과 그 결론을 바꿀 조건을 받습니다. |
| **앱 등록에 필요한 변경과 검증을 저장소별로 확인하기** | [app-scope](skills/app-scope/README.md)로 앱과 상위 인덱스의 실제 Git 루트와 수정 권한을 확인합니다. 앱에서 실행한 테스트, 인덱스에 추가한 한 행, 아직 검증하지 않은 항목을 구분해 보고합니다. |
| **다음 대화에서 지난 결정과 진행 상황 다시 찾기** | [bot-memory](skills/bot-memory/README.md)로 확정한 내보내기 시간대를 해당 Orca 봇의 `MEMORY.md`에 남깁니다. 샘플 리뷰가 끝났는지는 담당 작업 항목(Item)에서 확인합니다. |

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
