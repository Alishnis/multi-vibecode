# CoopDev fit check

Tells you early when your team's unfinished work doesn't fit together. Ali renames a field, Mei's new page still uses the old name, and each works alone. Git sees no problem. Mei's Claude says so a few seconds after its turn, before anyone merges.

## Set up

Each person, once:

```bash
claude plugin install coopdev --marketplace Alishnis/multi-vibecode
```

One person, once per project: open Claude in the project and say **"turn on CoopDev here"**. This adds one small file, `.coopdev.json`. Commit and push it, and CoopDev is on for every teammate who has the plugin.

You need a **private** GitHub repository that everyone can push to, Git 2.38 or newer, Python 3.9 or newer, and Claude Code 2.1.292 or newer, on Mac or Linux.

## Use

There is nothing to do. It works in the background after each Claude turn and speaks only when something breaks. You can also ask:

| Say to Claude | What happens |
| --- | --- |
| "does everything fit together?" | Checks now, and shows who has unfinished work |
| "let CoopDev run the tests" | Also runs the project's tests on everyone's combined code |
| "turn off CoopDev" | Stops it in your copy and deletes your snapshot |

## How it works

1. After a Claude turn, it saves your unfinished work as a hidden snapshot in your project's own repository, under `refs/coopdev/`. It appears in no branch and no pull request. There is no CoopDev server.
2. It merges your snapshot with each teammate's, and with newer shared code, without touching your files, branches or history.
3. If you allowed it, it runs the project's tests on the combined code. A failure counts only when both sides pass alone.
4. Otherwise, or when the tests pass, Claude reads both changes and looks for a concrete break. This uses your own Claude plan: one short Sonnet question for each teammate whose work, or yours, has changed.
5. It tells you once per problem. Claude suggests the smallest fix and edits nothing until you agree.

## What is shared, and with whom

Anyone who can open the repository can read your snapshot, including work you have not committed.

- **Public repositories are refused.** CoopDev asks GitHub, and asks again every hour. If it can't tell, it shares nothing.
- **Held back:** files in `.gitignore`, `.env` and other files named like secrets, files with common kinds of keys, and files over 2 MB. An ordinary password typed into code is **not** recognised.
- **Snapshots disappear** when your work is merged or you turn CoopDev off. Others ignore one that is older than a week. GitHub may keep deleted data for a while.
- **Running tests means running teammates' unfinished code** on your computer. It is off until you allow it, and it asks again if the command changes.

## Limits

- It checks pairs, not three people's work at once.
- Reading can miss a break or be wrong. Very large changes are read only in part, and the status says so.
- Work appears to teammates after a Claude turn, not while you type.
- Claude Code only, and not tested on Windows.

If nothing seems to happen, ask "does everything fit together?". Trouble in the background is written to `.git/coopdev/log.txt`.

Code: `plugin/fit.py`. Tests: `python3 -m unittest server.test_fit_check`. To test everything step by step, on one Mac and then on two laptops: [TESTING.md](TESTING.md).
