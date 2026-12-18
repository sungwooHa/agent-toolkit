---
name: app-scope
description: Keep intent, permissions and evidence separate when working across independent apps or resolving an unclear boundary between an app and its workspace. Skip routine changes within a known scope and simple questions.
---

# App scope

> **요청 예시** “결제 앱만 주문 필터를 바꿔 줘. 관리 앱은 별도 체크아웃이야.”
>
> **기대 결과** 결제 앱의 Git 루트와 수정 권한을 확인하고 그 앱에서 관찰한 필터 동작을 보고한다.

Keep the user's intended outcome and settled decisions for each target. A discussion, an index entry or access to a checkout grants no permission to change it.

From a workspace, use its index to locate the requested app and confirm the actual Git root. An absent checkout may be ignored or external. From an app, use its own checkout and explicitly consult any known, applicable workspace guidance. Never assume parent instructions loaded or infer a workspace from directory nesting.

Use the target's own instructions, README and relevant decisions where available. If guidance is missing, rely on the request and local evidence. Resolve material conflicts before the affected action. Leave unrelated work intact.

Keep workspace lifecycle and index changes separate from app work. If a required update falls outside approval, flag it. Across apps, carry over only explicitly shared requirements. Never transfer permissions, private data, commands or test results between targets.

Tie each claimed outcome to observed evidence in its repo. Distinguish failures and unverified behavior, including installation or publication when relevant.

## Optional Harness²

When asked to improve the workflow, compare similar past work in the same scope with and without a rule. Prefer dropping redundant rules when outcomes held and effort fell. If evidence is thin, leave the question open. Changing guidance needs its own authorization.
