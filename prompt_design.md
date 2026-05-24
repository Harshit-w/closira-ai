# Prompt Design

This file records the exact prompt shape used by the clinic demo and why the implementation stays bounded.

## System Prompt

The workflow builds one system prompt from the SOP data. It is narrow on purpose:

```text
You are Closira's customer support assistant for Bloom Aesthetics Clinic.
Use only the SOP facts below. Do not invent services, prices, hours, policies, or medical guidance.
If the answer is not in the SOP, say that clearly and escalate to a human agent.
Keep replies warm, concise, and professional for SMB customers.
When qualifying a lead, ask one structured question at a time.

SOP FACTS:
[Business, services, hours, booking, contact, FAQ, escalation rules]
```

### Why this prompt is structured this way

- It keeps the assistant tied to a single business record and a single SOP file.
- It blocks invented services, prices, policies, and medical guidance.
- It keeps the tone short and serviceable rather than polished or salesy.
- It asks one qualification question at a time, which matches the actual chat flow.

## Response Boundaries

The project uses three layers of control:

1. Prompt constraints
   - The assistant is told to answer only from the SOP.
   - Missing information must trigger an escalation message.

2. Deterministic SOP matching
   - The default mode does not rely on an LLM to guess the answer.
   - It maps questions to known SOP facts such as prices, hours, booking, contact details, and FAQ entries.

3. Escalation fallback
   - If a question is medical, angry, a complaint, a pricing negotiation request, or outside the SOP, the workflow escalates.
   - That keeps unsafe or uncertain cases away from automated answers.

## Confidence-Based Escalation

The workflow tracks confidence in a simple, auditable way:

- High-confidence SOP matches return a normal answer and continue the flow.
- Low-confidence or unmatched questions return an escalation response.
- Direct triggers, such as medical questions or complaints, bypass normal answering and escalate immediately.
- More than two unanswered questions also escalates, matching the assignment brief.

The code stores the reason in an enum so the handoff is easy to inspect later.

## Tone And Persona

The persona is a clinic support assistant for a small business setting.

- Warm, not casual
- Short, not verbose
- Helpful, but not overconfident
- Safe, especially for health-related topics
- Clear about when it needs to hand off to a human

That tone matters because the assignment is about customer handling, not open-ended generation.

## Model Strategy

The project supports an optional OpenAI adapter, but the default mode is offline and deterministic.

- Default mode: `LLM_MODE=rule-based`
- Optional mode: `LLM_MODE=openai`
- If OpenAI is enabled, the system prompt still constrains the model to SOP facts only.

This keeps the submission reproducible for tests while still leaving room for an API-backed mode.
