---
name: telar-workspace
description: Use Telar to find and manage workspace information.
integration_version: 1.0.0
---

Call `get_telar_status` once per session to check capabilities and token health; warn when expiry is within 14 days. Search or recall before reading full notes. Read schema-like data once per session. List and search tools accept `include_details` when more than compact results are needed. Use IDs returned by Telar and link to returned paths. Open references for search, notes and folders, errors, diagrams or the app guide as needed. Use telar-tasks for task workflows, telar-work for project work, and telar-memory for memory guidance. telar-finance is available when the token has finance scope.