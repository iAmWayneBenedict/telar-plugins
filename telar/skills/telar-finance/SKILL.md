---
name: telar-finance
description: Review finance information and propose changes for owner approval.
---

Use `include_details` when compact finance results need more context.

Use `list_notifications` for reminders, and verify current balances before answering. Use `finance_summary`, `list_finance_accounts`, `list_finance_activity`, `list_finance_categories`, `list_finance_budgets`, `list_finance_plans`, `list_finance_plan_occurrences`, `list_finance_goals`, `list_finance_obligations`, and `finance_report` to inspect finances. Propose changes with `propose_finance_account`, `propose_finance_activity`, `propose_finance_account_update`, `propose_finance_activity_state`, `propose_finance_category`, or `propose_finance_category_update`. Proposals require owner approval; never report them as completed changes. Re-read stale information before a new proposal.