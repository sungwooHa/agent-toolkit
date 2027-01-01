# 코딩 전에 AI와 작업 목표 정하기 · intent-alignment

“예약 화면을 개선해 줘”라고 하면 AI가 달력부터 다시 그릴 수 있습니다. 정작 고객이 겪는 문제는 **오늘 예약할 수 있는 시간을 찾기 어렵다**는 것일 수 있습니다. `intent-alignment`를 쓰면 구현 전에 AI가 요청을 어떻게 이해했는지 설명합니다. 어떤 결과를 확인하면 작업이 끝나는지도 함께 정합니다.

## 3단 기어와 두 역할

- **기어 0 (즉시 실행)** 단순 조회, 이미 합의된 후속 작업, 배치·크론·CI·위임 워커 등 무인 실행은 질문 없이 진행합니다(무인 실행에서 필수 입력·권한이 비면 보류 보고 후 종료).
- **기어 1 (대화형 기본값)** 최소 현황·정본 확인 뒤 자기 말로 목적 1문장과 필요한 가설 1개를 제시하고, 미확정 핵심만 한 번에 1개 묻습니다. 별도 자문 에이전트는 기본 0회 호출하며 주 에이전트가 두 렌즈를 직접 적용합니다.
- **기어 2 (고비용·모호 설계)** 1문 1가설로 인터뷰를 확장합니다. 사용자가 별도 자문을 요청하거나 방향이 크게 갈릴 때만 두 역할을 순서대로 호출하며, `grill-me`·`debate`는 명시 요청·수락 시에만 엽니다.

1. [의도 파트너](agents/intent_partner.toml)는 요청을 자기 말로 되짚고, 더 나은 방향이 있으면 이유와 함께 제안합니다.
2. [의도 인터뷰어](agents/intent_interviewer.toml)는 그 해석을 확인할 핵심 질문을 1개씩 고르고 작업 식별자·정본 위치·보호 경로를 포함한 짧은 합의 브리프를 정리합니다.

합의한 내용은 승인된 `project_root` 안의 기존 프로젝트 의도 문서·결정 기록 한 곳에 정본으로 두고 최소 B1 인계 필드(`project_scope`, `project_root`, `task_id`, `canonical_doc`, `expected_version` 또는 `expected_sha256`)를 전달해 다음 세션과 승인된 다른 봇이 재첨부·재질문 없이 이어 읽습니다. 확정된 보호 경로와 반영 대상 시작 상태·사용자 미커밋 기준(`protected_paths`, `apply_targets`, `uncommitted_baseline`, 구체 `approved_changes`)은 `scripts/check_alignment_guard.py`로 0-토큰 검증할 수 있습니다(`python3 scripts/check_alignment_guard.py --help`에서 최소 스키마와 설치 위치 기준 명령 확인).

**지원 환경** Codex, Claude Code, Orca

Codex 설치만 두 자문 역할을 `${CODEX_HOME:-$HOME/.codex}/agents/`에 연결합니다. Claude Code와 Orca는 스킬 본체를 설치하며 호스트별 자문 역할을 자동 등록하지 않습니다.

## 설치 준비

Git, Bash, Python 3와 저장소 읽기 권한이 필요합니다. 처음이라면 보관할 위치에서 다음 두 줄을 실행하세요.

```bash
git clone https://github.com/sungwooHa/agent-toolkit.git
cd agent-toolkit
```

이미 클론했다면 그 폴더로 이동하세요. 아래 설치 명령은 모두 저장소 루트에서 실행합니다.

### Codex 설치

`~/.agents/skills/`에 스킬을 연결합니다.

```bash
./install.sh --agent codex intent-alignment
```

### Claude Code / Orca 설치

```bash
./install.sh --agent claude intent-alignment
BOT_HOME=<bot home> ./install.sh --agent orca intent-alignment
```

Claude Code는 기본 심볼릭 링크(`--copy`·`--force`·`--dry-run` 지원), Orca는 대상 봇의 `skills/intent-alignment/`에 신규 복사합니다.

**에이전트에게 설치를 맡길 때**

```text
sungwooHa/agent-toolkit 클론을 준비하고 Codex에 intent-alignment 스킬을 설치해 줘.
저장소 루트에서 다음 명령을 실행해 줘.
./install.sh --agent codex intent-alignment
```

기존 클론을 업데이트했다면 같은 설치 명령을 다시 실행하세요. 이 클론의 이전 역할 경로를 가리키는 끊어진 링크를 복구합니다. 직접 만든 역할 파일은 덮어쓰지 않습니다.

## 첫 사용

설치한 환경에서 새 대화를 열고 요청하세요.

- **Codex** `$intent-alignment 고객이 예약 달력에서 나가 버려. 달력을 고치기 전에 어떤 결정을 못 하고 나가는지 나와 짚어 줘.`

**기대 결과** 고객이 날짜를 못 찾았는지, 원하는 날짜는 알지만 방문할 시간이 되는지 판단하기 어려웠는지에 따라 개선할 곳이 달라집니다. 실제 상황을 한 가지씩 확인합니다. 고객이 오늘 빈 시간을 빨리 찾도록 돕는 게 목표라면 다음처럼 범위를 제안합니다.

> 예약 첫 화면에서 오늘 예약 가능한 시간만 바로 볼 수 있게 합니다. 결제 절차는 그대로 둡니다. 빈 시간이 있으면 날짜를 따로 선택하지 않아도 가능한 시간이 보이고, 없으면 오늘은 마감됐다고 표시되면 완료입니다.

기존 인터뷰에서 목표와 기준을 정했다면 그 답을 이어 씁니다. 이미 승인한 구현과 검증은 같은 범위 안에서 바로 진행합니다.
