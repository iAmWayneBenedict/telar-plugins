---
description: Save a durable fact to Telar memory.
disable-model-invocation: true
---

Save the requested durable fact with `save_memory`, passing the current project when known. Report any rejection without exposing secret content. If it succeeds, tell the user they can pin the fact on the Memories page; only the user can pin it.