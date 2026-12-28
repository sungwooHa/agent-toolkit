# Agent Toolkit

Claude Code·Codex·Orca에서 하려는 일에 맞는 스킬 하나를 골라 설치하고 첫 요청까지 해 볼 수 있는 도구 모음입니다.

예약 화면 예시로 목표 합의부터 설계 토론과 시안 제작까지 따라 해 보세요. 기존 프로젝트에 도입하려면 먼저 비교 요청문을 복사해 에이전트에게 보내세요. [스킬 조합 가이드](docs/skill-workflows.md) · [프로젝트 적용 절차와 요청문](docs/project-adoption.md)

<a id="할-일로-스킬-고르기"></a>

## 직접 만든 스킬

이 저장소에서 만드는 여섯 스킬입니다. 각 스킬 이름을 누르면 지원 환경과 공식 설치 명령을 볼 수 있습니다.

| 스킬 | 목적 | 사용 예시 |
|---|---|---|
| [intent-alignment](skills/intent-alignment/README.md) | 코딩 전에 AI와 목표·완료 기준 맞추기 | 고객이 예약 달력에서 나가 버려. 달력을 고치기 전에 어떤 결정을 못 하고 나가는지 나와 짚어 줘. |
| [design-divergence](skills/design-divergence/README.md) | 시안을 비교해 원하는 경험을 구체화하고 뜻밖의 대안 찾기 | 오늘 빈 시간을 바로 찾게 하고 싶어. 다른 예약 서비스와 전혀 다른 분야에서 아이디어를 찾아 우리 화면에 대입해 줘. |
| [debate](skills/debate/README.md) | AI 모델 간 토론으로 설계안 고르기 | Gemini·Codex·Claude가 결제 재시도 설계안을 내고 서로 반례를 들어 중복 결제를 막을 안을 골라 줘. |
| [app-scope](skills/app-scope/README.md) | 앱과 상위 인덱스의 변경 따로 검증하기 | 새 앱은 앱 저장소에 구현하고 상위 인덱스에는 한 줄만 등록한 뒤 각각 검증해 줘. |
| [bot-memory](skills/bot-memory/README.md) | 봇에 결정과 진행 상황을 나눠 기록하기 | 내보내기 시간대는 UTC로 기억하고 샘플 리뷰 대기는 현재 작업 항목에 남겨 줘. |
| [stats](skills/stats/README.md) | Mac 리소스와 실행 중 작업 확인하기 | /stats CPU·RAM·SSD와 진행 중인 작업을 보여 줘. |

<a id="외부-추천"></a>

## 함께 쓰는 스킬

스킬 이름은 한국어 설치 예시로 연결됩니다. 출처 열에서 원작자의 스킬과 공식 설치 안내를 확인하세요.

| 스킬 | 목적 | 사용 예시 | 출처 |
|---|---|---|---|
| [interview-me](docs/external-skills.md#interview-me) | 막연한 요구를 질문으로 구체화하기 | 예약이 불편하다는 말만 들었어. 내가 놓친 사정을 떠올릴 수 있게 마지막으로 막힌 장면부터 하나씩 물어봐 줘. | [Addy Osmani](https://github.com/addyosmani/agent-skills/blob/57d90c8b288b6d87787e6451f24af6e095ef4488/skills/interview-me/SKILL.md) · [설치](https://github.com/addyosmani/agent-skills/blob/57d90c8b288b6d87787e6451f24af6e095ef4488/README.md#quick-start) |
| [in-your-own-words](docs/external-skills.md#in-your-own-words) | AI가 이해한 내용 확인하기 | 수정에 앞서 내가 해결하려는 문제를 네 말로 설명해 줘. | [Lauren Tan · pstack](https://github.com/cursor/plugins/blob/afb86ec1a63782b2fbf7c7baa77753f5b232135d/pstack/skills/in-your-own-words/SKILL.md) · [설치](https://github.com/cursor/plugins/blob/afb86ec1a63782b2fbf7c7baa77753f5b232135d/pstack/README.md#install) |
| [grill-me](docs/external-skills.md#grill-me) | 설계의 가정 점검하기 | 결제 재시도를 세 번 허용한다는 설계에서 내가 놓친 전제를 하나씩 질문해 줘. | [Matt Pocock](https://github.com/mattpocock/skills/blob/61703f8f71d668e40369940cc95e0d758d02e67b/skills/productivity/grill-me/SKILL.md) · [설치](https://github.com/mattpocock/skills/blob/61703f8f71d668e40369940cc95e0d758d02e67b/README.md#installation-30-second-setup) |
| [UI UX Pro Max](docs/external-skills.md#ui-ux-pro-max) | 화면의 접근성과 사용성 검토하기 | 색상을 구별하기 어려운 사람도 예약 가능한 시간을 찾을 수 있는지 검토해 줘. | [Next Level Builder](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill/blob/b8120d26abb98dd435d8fdc47f780e44475b357b/.claude/skills/ui-ux-pro-max/SKILL.md) · [설치](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill/blob/b8120d26abb98dd435d8fdc47f780e44475b357b/README.md#installation) |

[공식 설치법과 저작권 고지](docs/external-skills.md)에서 디자인 검수 자료인 unslop과 Apple HIG도 확인할 수 있습니다.

## 빠른 설치

Git, Bash, Python 3가 필요합니다. 예를 들어 Codex에서 목표와 완료 기준을 먼저 합의하려면 다음 명령으로 스킬과 두 자문 역할을 연결하세요.

```bash
git clone https://github.com/sungwooHa/agent-toolkit.git
cd agent-toolkit
./install.sh --agent codex intent-alignment
```

새 Codex 대화에서 `$intent-alignment 예약 화면을 개선하고 싶어. 누구의 어떤 문제를 풀지부터 정하자.`라고 요청하세요. Claude Code와 Codex에서는 기본 설치 시 스킬을 클론에 연결합니다. 설치 후에도 클론을 같은 경로에 두세요.

## 함께 쓰는 예

- **예약 화면을 설계할 때** `intent-alignment`로 고객이 시간을 고를 때 막히는 지점을 확인합니다. `design-divergence`로 기존 헤더와 복귀 흐름을 고정한 뒤 여러 결의 원재료 시안을 갤러리에서 비교하고, 장점을 골라 융합·재발산을 원하는 만큼 반복한 다음 클릭 목업에서 위치와 동작을 확인합니다. [설치와 단계별 요청 예시](skills/design-divergence/README.md)
- **주문 재시도를 바꿀 때** `debate`로 중복 요청이 와도 두 번 결제되지 않을 정책을 고릅니다. 주문 앱과 결제 앱이 별도 저장소라면 `app-scope`로 수정 범위를 확인하고, 합의한 정책을 결제 앱에 적용한 뒤 중복 요청으로 검증합니다.

이 저장소의 범용 스킬 여섯 종과 설치 도구는 MIT 라이선스로 배포합니다. [라이선스 전문](LICENSE)
