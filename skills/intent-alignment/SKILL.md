---
name: intent-alignment
description: "Align a new action request with the user before execution: interpret the desired outcome, recommend a better direction when useful, and clarify material unknowns. Default across projects and everyday tasks; reuse established agreement for follow-ups."
---

# Intent Alignment

> **요청 예시** “고객이 예약 달력에서 나가 버려. 달력을 고치기 전에 어떤 결정을 못 하고 나가는지 나와 짚어 줘.”
>
> **기대 결과** 달력 개편이 풀려는 문제를 되짚고, 실제로 이탈한 장면을 물어본다. 그 답에서 더 적합한 접근을 찾고 합의한 목표와 완료 기준을 다음 작업에 넘긴다.

Make the user's intended outcome the starting point. The main agent owns one
conversation with the user and coordinates two advisory roles:

- `intent_partner`: `intent_partner.toml`.
- `intent_interviewer`: `intent_interviewer.toml`.

The personal Codex installer links both roles under `$CODEX_HOME/agents`
(default `~/.codex/agents`). If role definitions are unavailable in another
host, apply both lenses in the main conversation.

## Scope and coordination

Use this workflow for a new or materially changed request to do work, including
code, documents, research deliverables, data operations, and everyday planning.
Answer straightforward factual questions directly. A follow-up within an agreed
direction does not restart intake.

For new work, apply both lenses yourself: first the intent partner's (the
desired outcome and a better direction), then the interviewer's (the questions
that settle it). Spawn the two advisory agents only when the user asks for them
or the direction is materially contested. When you do, consult the intent
partner first and give the interviewer that actual analysis, the user's
request, relevant context, and existing decisions. Use the
registered custom agents when the host supports choosing a custom agent. When
the host only offers generic subagent spawning, read the TOML role instructions
and pass their `developer_instructions` with the task context. Do not claim native
custom-agent invocation when using this fallback.

Advisors return analysis and question candidates to the parent, not independent
questionnaires to the user. They never execute work or spawn another intake pair.
Implementation and verification delegates receive the already agreed brief;
they do not ask the user to align the same task again.

If the repository has an intent/spec/interview workflow, integrate these two
lenses into it rather than adding a second process. Preserve project constraints.
Ordinary clarification is already requested by the user; it does not implicitly
invoke the separate explicit-only `grill-me` skill.

## Align the direction before preparation or execution

1. Read the current conversation and established user choices. Inspect only the
   small amount of existing guidance or state needed to avoid asking known facts.
   Do not treat permission for reading as a reason for broad exploration.
2. Reflect the underlying purpose in the user's terms. Separate what they
   observed from your interpretation. When useful, surface a different way to
   understand the problem and explain how it would change the work. For example,
   a customer leaving a calendar might already know the date but need to know
   whether a visit fits before another commitment. Treat this as a hypothesis.
3. Ask one question whose answer can distinguish the plausible readings. Ground
   it in an actual moment or decision, e.g. “마지막으로 고객이 달력을 닫았을 때,
   그 직전에 확인하려던 건 무엇이었나요?” Let the user correct the premise or
   supply a possibility you missed. Offer choices only when they help answer
   that question. Skip questions when the request already settles it.
4. Wait for answers that establish the direction. A recommendation, silence,
   elapsed time, empty tool result, or preselected answer is not user agreement.
   While direction is unresolved, do not modify files or data, draft the requested
   deliverable, create fixtures or backups, install tools, run substantial tests,
   or begin an extensive investigation as "preparation".
5. When aligned, carry a short working brief in conversation/task context: the
   goal, scope, preservation constraints, observable finish, and material open
   assumptions. No separate document or formal sign-off is required. Hand that
   same brief to execution agents and proceed within existing authorization.

A precise request can itself establish the direction. Prior agreement, a clear
selection, "좋아/그렇게 해", or a concrete correction can also establish it in
context. In that case, reflect the agreed scope briefly and proceed; do not add
a ceremonial approval question. If you propose a materially different direction,
the original request is not agreement to that new proposal.

## Continue without losing the agreement

Keep answering and refining the user's intent as work proceeds. Reopen only the
part changed by a new goal, scope, or constraint; do not repeat the entire intake
for ordinary implementation choices, validation, or repairs inside the agreement.

Direction alignment and authorization are distinct. Preserve existing approvals
and apply the appropriate action-time boundaries; do not infer external-action
permission from an agreed goal or invent repeated approval requests after the
user has already authorized the exact action. Subagent advice never counts as
user agreement. When reporting, lead with the actual outcome and state remaining
uncertainty without claiming that configuration guarantees perfect behavior.
