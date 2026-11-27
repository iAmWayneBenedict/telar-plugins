---
description: Link this repository to a Telar project folder.
disable-model-invocation: true
---

Use `find_folder` to find the appropriate Telar folder (with a full or assistant token, `list_folder_children` can browse), then confirm the choice with the user. Write `.telar/project.json` in the repository as JSON containing only `{ "folder_id": "…" }`, using the opaque folder ID returned by Telar. Never invent an ID.