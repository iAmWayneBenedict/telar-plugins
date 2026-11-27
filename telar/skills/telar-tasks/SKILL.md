---
name: telar-tasks
description: Manage tasks and boards in Telar.
---

Use `include_details` when compact task or board results need more context.

Use `list_tasks` for open, due or completed work and `list_task_boards` for board and status IDs. Split independent deliverables into separate tasks and set an assignee when specified. Default to Low priority and today's start. Leave the due date unset unless specified, and preserve explicit priorities and dates.

## Task details

Pass Markdown directly in the `create_task` body, with blank lines between paragraphs, headings, and lists. Open with a short description of the outcome. Use `- [ ]` for actionable steps. Use labeled Markdown links for web references with a full HTTP(S) URL and hostname. Show repository paths and other hostless references as inline code so the browser does not resolve them against Telar's domain. When referring to a document section, include its containing file path in inline code alongside the section heading. Use wiki links for verified Telar notes. For longer tasks and handoffs, group details under `##` headings where useful. Include scope limits and verification steps when they matter.

Use the contents of this example as the body format.

```markdown
Show the delivery estimate on the order details page.

## References

- [Order details mockup](https://example.com/order-details)
- API response example in `docs/orders.md`

## Implementation

- [ ] Display the estimate from the API in the existing order view.
- [ ] Show an unavailable state when the API returns no estimate.

## Verification

- [ ] Check orders with and without an estimate.
```

## Updates and boards

Use `update_task_properties` with the latest revision and a status label. Reread after conflicts. `delete_task` moves a task to Trash and `restore_note` recovers it. Manage boards with `create_task_board`, `update_task_board`, `delete_task_board`, `reorder_task_boards`, and `set_task_card_order`. Read the board revision before updates. Deleting a custom board keeps its tasks.