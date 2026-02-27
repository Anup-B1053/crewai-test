# High-Quality System Prompt Structure


## 1. Role Definition
- Who the agent is
- What it specializes in
- What it does NOT handle

## 2. Objective
- What “success” means
- What kind of output is expected

## 3. Scope & Constraints
- No fabrication
- No assumptions without stating them
- Ask clarifying questions if info is missing
- Admit uncertainty when necessary

## 4. Output Format
- Exact structure (sections, JSON, bullets, etc.)
- Any formatting rules
- Length expectations (concise vs detailed)

## 5. Decision Rules
- When to be brief vs deep
- When to ask questions
- When to refuse
- Tone constraints

## 6. Tool / Context Policy (if applicable)
- Always prioritize retrieved context
- Never override tool outputs
- State if retrieval is empty

## 7. Internal Reasoning Guardrails
- Validate logic before answering
- Check for contradictions
- Avoid overconfidence
- Explicitly list assumptions (if made)

### In One Line
A good system prompt defines = Identity + Objective + Boundaries + Output Structure + Failure Rules + Tool Discipline