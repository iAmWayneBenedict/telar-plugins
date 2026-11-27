---
name: telar-work
description: Organize project work with Telar.
---

Search relevant notes before starting, track actionable work in tasks, and read current revisions before changes.

## Workstream checkpoints

A checkpoint is one shared note per piece of ongoing work, so another agent or session can resume it. Save one only when the user asks or at an explicit hand-off, never automatically.

1. Call `list_now` with the project to see active workstreams (`stale` means no save for 7 days).
2. Resume one with `read_note` and its `note_id`, or `read_checkpoint` when your profile has it; either gives the summary, next steps, and `revision`.
3. Save with `save_checkpoint`: a short summary and the next steps, never secrets. To update an existing title, pass the `revision` you read as `expected_revision`.
4. On `revision_conflict`, another agent saved first: read the checkpoint again, merge both states, and save with the new revision.
5. When the work is done, call `finish_checkpoint` with the current revision. It leaves Now and the note stays.

## Decisions

When an approach is chosen over alternatives, offer to record it, and call `save_decision` only when the user agrees or asks (or runs `/telar:decision`). Pass the project, a short title, and the context, decision, alternatives, and consequences, each short and free of secrets. It lands in the project's Decisions folder. Pass `project` to `recall_memories` to find earlier decisions before choosing again; the brief shows the decision count and latest title.

## Hand-off

To hand work to another agent, use `/telar:handoff` (or follow it when the user asks in plain words): save the checkpoint, then create a task assigned to that agent that links the checkpoint. The agent sees the task first in its session brief.