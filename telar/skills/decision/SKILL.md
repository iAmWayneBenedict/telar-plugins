---
description: Record a decision and the alternatives considered.
disable-model-invocation: true
---

Record the decision the user describes (or the one just made in this session) with `save_decision`. Find the project and pass its folder ID as `project`. The linked folder ID is the `folder_id` in `.telar/project.json` at the repository root. When that file has no `folder_id`, read the private mapping at `${XDG_CONFIG_HOME:-$HOME/.config}/telar/projects.json`: use the folder ID of the longest key in its `paths` object that is the working directory or one of its parents, comparing resolved real paths. A missing or malformed mapping counts as no entry. Pass only the folder ID, never a directory path. If the repository is not linked, tell the user to run `/telar:link` first and stop. Give a short title and brief context, decision, alternatives, and consequences, never secrets. Report the saved title, or the error code without exposing content.