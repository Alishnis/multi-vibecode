---
description: Turn off the CoopDev fit check in the user's own copy and delete their hidden snapshot from the shared repository. Use only when the user asks to turn off or leave CoopDev.
---

Run `python3 "${CLAUDE_PLUGIN_ROOT}/fit.py" off` in the project folder and tell the user in one or two plain sentences what it printed. It affects only their copy. Do not delete `.coopdev.json` unless the user asks to turn it off for the whole team.
