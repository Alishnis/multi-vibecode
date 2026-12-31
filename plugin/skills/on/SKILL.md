---
description: Turn on the CoopDev fit check in this project, or let it run the project's tests. Use only when the user asks to turn on, set up or join CoopDev, or to allow its tests.
---

Turn on the CoopDev fit check for the user. It shares hidden snapshots of their unfinished work through the project's own private Git remote, and warns when teammates' work breaks together.

1. Look for the command that runs this project's tests (package.json scripts, a tests folder, CI files). Use one only if it is really there and does not start a server or change data. Never invent one.
2. Run one of these in the project folder:
   - with tests: `python3 "${CLAUDE_PLUGIN_ROOT}/fit.py" on --test "<command>"`
   - without tests, or if `.coopdev.json` already exists: `python3 "${CLAUDE_PLUGIN_ROOT}/fit.py" on`
3. If it refuses, tell the user the reason in plain words and stop. Never work around a refusal. Add `--private-host` only after the user has told you, in this conversation, that the repository is private.
4. Tell the user what it printed: what is shared and who can read it. If `.coopdev.json` is new, offer to commit and push it so that teammates get it. Do that only after they say yes.
5. If there is a test command, explain that running it means running teammates' unfinished code on this computer, and ask whether to allow that. Only after a yes, run: `python3 "${CLAUDE_PLUGIN_ROOT}/fit.py" allow-tests`. Without it the check still works: Claude reads both changes in the background.

Keep your answer short and free of jargon.
