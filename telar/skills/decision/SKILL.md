---
description: Record a decision and the alternatives considered.
disable-model-invocation: true
---

Record the decision the user describes (or the one just made in this session) with `save_decision`. Find the project from `.telar/project.json` and pass it as `project`; if the repository is not linked, tell the user to run `/telar:link` first and stop. Give a short title and brief context, decision, alternatives, and consequences, never secrets. Report the saved title, or the error code without exposing content.