---
description: Link this repository to a Telar project folder.
disable-model-invocation: true
---

Use `find_folder` to find the appropriate Telar folder (with a full or assistant token, `list_folder_children` can browse), then confirm the choice with the user. Use the opaque folder ID returned by Telar. Never invent an ID.

Then ask where the link should live, and write nothing until the user chooses:

- **In the repository** (shared with the team): write `.telar/project.json` as JSON with `"folder_id"` set to that ID. Keep any other keys already in the file, such as `"memory"`.
- **Privately, on this machine only**: leave the repository untouched and add an entry to `${XDG_CONFIG_HOME:-$HOME/.config}/telar/projects.json`, shaped `{ "paths": { "/absolute/real/directory": "<folder id>" } }`. Use the directory the user confirms: the repository root by default, or a parent folder if one project should cover several repositories. Telar matches the longest mapped directory that contains the working directory. Read the file first and keep every other entry. If it exists but is not a JSON object with a `paths` object, stop and ask instead of overwriting it. Create the directory with mode 700 if it is missing, write the file, then run `chmod 600` on it. Never send the directory path to Telar, and never save it in a note or memory.

A `folder_id` already in `.telar/project.json` takes precedence over a private entry, so tell the user when one exists. The link applies to sessions that start after the change.