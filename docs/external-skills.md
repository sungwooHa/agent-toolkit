# 외부 스킬 설치와 출처

아래 스킬은 각 제작자가 배포합니다. 스킬을 쓸 프로젝트나 에이전트에 필요한 항목만 설치하세요. 공식 문서와 라이선스 링크는 확인한 커밋에 고정했습니다. 설치 명령을 실행하면 그 시점의 배포본을 받습니다.

## interview-me

Addy Osmani가 만든 요구사항 인터뷰 스킬입니다. Node.js와 npm이 있는 프로젝트에서 다음 명령으로 Claude Code용 스킬 하나를 설치합니다. 다른 에이전트를 고르려면 `--agent claude-code --yes`를 생략해 설치 대화상자를 여세요.

```bash
npx skills add addyosmani/agent-skills --skill interview-me --agent claude-code --yes
```

이 도구 모음에서는 막연한 불편을 실제 장면으로 좁힐 때 활용합니다. 예를 들어 “예약이 불편하다는 말만 들었어. 내가 놓친 사정을 떠올릴 수 있게 마지막으로 막힌 장면부터 하나씩 물어봐 줘”라고 요청하세요. “고객이 달력을 닫기 직전에 무엇을 확인하려 했나요?”라는 질문에 “점심이 끝나기 전에 돌아올 수 있는지요”라고 답하면, 화면 개편 전에 소요 시간부터 살펴볼 이유가 생깁니다. 확인한 목적은 다음 스킬에 넘깁니다. [예약 화면 조합 예시](skill-workflows.md)

MIT, Copyright (c) 2025 Addy Osmani. [공식 스킬](https://github.com/addyosmani/agent-skills/blob/57d90c8b288b6d87787e6451f24af6e095ef4488/skills/interview-me/SKILL.md) · [설치 안내](https://github.com/addyosmani/agent-skills/blob/57d90c8b288b6d87787e6451f24af6e095ef4488/README.md) · [동봉 저작권 고지](licenses/interview-me-MIT.txt) · [공식 라이선스](https://github.com/addyosmani/agent-skills/blob/57d90c8b288b6d87787e6451f24af6e095ef4488/LICENSE)

## in-your-own-words

Lauren Tan의 pstack에 포함된 스킬입니다. 호출하면 에이전트가 사용자의 목표와 풀어야 할 문제를 자기 말로 설명합니다. Cursor에서는 채팅에 `/add-plugin pstack`을 입력하세요. Claude Code에서는 터미널에서 pstack 플러그인 전체를 설치합니다.

```bash
claude plugin marketplace add https://github.com/cursor/plugins.git
claude plugin install pstack@cursor-plugins
```

MIT, Copyright (c) 2026 Lauren Tan. [공식 스킬](https://github.com/cursor/plugins/blob/afb86ec1a63782b2fbf7c7baa77753f5b232135d/pstack/skills/in-your-own-words/SKILL.md) · [설치 안내](https://github.com/cursor/plugins/blob/afb86ec1a63782b2fbf7c7baa77753f5b232135d/pstack/README.md#install) · [공식 라이선스](https://github.com/cursor/plugins/blob/afb86ec1a63782b2fbf7c7baa77753f5b232135d/pstack/LICENSE)

## grill-me

Matt Pocock의 플러그인은 설계 결정을 질문으로 점검합니다. 현재 패키지에서 `grill-me`가 사용하는 `grilling`도 함께 설치됩니다.

**Claude Code**

```bash
claude plugin install mattpocock-skills@claude-plugins-official
```

**Codex**

```bash
codex plugin marketplace add mattpocock/skills
codex plugin add mattpocock-skills@mattpocock
```

MIT, Copyright (c) 2026 Matt Pocock. [공식 스킬](https://github.com/mattpocock/skills/blob/61703f8f71d668e40369940cc95e0d758d02e67b/skills/productivity/grill-me/SKILL.md) · [설치 안내](https://github.com/mattpocock/skills/blob/61703f8f71d668e40369940cc95e0d758d02e67b/README.md) · [공식 라이선스](https://github.com/mattpocock/skills/blob/61703f8f71d668e40369940cc95e0d758d02e67b/LICENSE)

## UI UX Pro Max

Next Level Builder의 UI 패턴 검색과 디자인 검수 도구입니다. Node.js와 npm이 있는 프로젝트 루트에서 사용할 에이전트에 맞는 명령 하나를 실행하세요.

**Claude Code**

```bash
npm exec --yes --package=ui-ux-pro-max-cli -- uipro init --ai claude
```

**Codex**

```bash
npm exec --yes --package=ui-ux-pro-max-cli -- uipro init --ai codex
```

MIT, Copyright (c) 2024 Next Level Builder. [공식 스킬](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill/blob/b8120d26abb98dd435d8fdc47f780e44475b357b/.claude/skills/ui-ux-pro-max/SKILL.md) · [설치 안내](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill/blob/b8120d26abb98dd435d8fdc47f780e44475b357b/README.md) · [공식 라이선스](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill/blob/b8120d26abb98dd435d8fdc47f780e44475b357b/LICENSE)

## 디자인 검수 참고 자료

- **unslop**은 Damir Sokolovsky가 만든 디자인 검수 스킬이며 CC BY 4.0으로 배포됩니다. [설치 안내](https://github.com/heydamir/unslop/blob/896748a3220f50b16070b065941d9abba9e9b4f3/README.md) · [저작자 고지](https://github.com/heydamir/unslop/blob/896748a3220f50b16070b065941d9abba9e9b4f3/CITATION.cff) · [라이선스](https://github.com/heydamir/unslop/blob/896748a3220f50b16070b065941d9abba9e9b4f3/LICENSE)
- **Apple Human Interface Guidelines**는 Apple 플랫폼의 상호작용과 접근성을 검토할 때 읽는 지침입니다. [공식 가이드](https://developer.apple.com/design/human-interface-guidelines/)
