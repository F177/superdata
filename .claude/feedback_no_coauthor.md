---
name: feedback-no-coauthor
description: User does not want Claude listed as co-author on git commits
metadata:
  type: feedback
---

Never add `Co-Authored-By: Claude` lines to git commit messages on this project.

**Why:** User wants to be the sole contributor on GitHub — no Claude attribution in commit history.

**How to apply:** On every `git commit`, use plain `-m "message"` with no Co-Authored-By trailer.
