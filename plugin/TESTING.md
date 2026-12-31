# Test the fit check, step by step

Three parts. Do them in order.

| Part | You need | Time | What it proves |
| --- | --- | --- | --- |
| 1 | One Mac | about 15 min | Every feature works |
| 2 | Two laptops, a private GitHub repository | about 20 min | It works for a real team |
| 3 | One Mac | 1 min | The automatic tests pass |

## Before you start

Run this on every laptop you will use:

```bash
claude --version; git --version; python3 --version; git config --global user.name; git config --global user.email
```

You need Claude Code 2.1.292 or newer (update with `claude update`), Git 2.38 or newer, and Python 3.9 or newer. The last two lines must show a name and an email. If they are empty, set them:

```bash
git config --global user.name "Your Name"
```

```bash
git config --global user.email "you@example.com"
```

You must also be signed in to Claude: open `claude` once and check that it answers.

---

## Part 1: two people on one Mac

You play both people, Ali and Mei, in two Terminal windows. A folder on your Mac stands in for GitHub, so nothing goes online except what Claude itself reads.

### 1.1 Create the practice project

In the `multi-vibecode` folder:

```bash
sh try_fit_check.sh
```

It creates `~/coopdev-fit` and prints two commands, one for Ali and one for Mei.

### 1.2 Open both windows

1. Open Terminal window 1 and paste the **Ali** command.
2. Open Terminal window 2 and paste the **Mei** command.
3. If Claude asks whether you trust the folder, answer yes. It is the practice folder you just made. CoopDev does nothing until you do.

Keep both windows open until the end of Part 1. When Claude asks to edit a file or run a `python3 ... fit.py` command, allow it.

### 1.3 The main test: it catches a break by itself

**Ali's window:**

```text
In app.py rename the todo field "title" to "text" everywhere.
```

Wait until Ali's Claude has finished, then 5 more seconds.

**Mei's window:**

```text
Create web/render.js that shows each todo title as an <li> in #list. Use loadTodos from ./list.js.
```

When Mei's Claude has finished, **type nothing** and wait up to 30 seconds.

✅ **Pass:** Mei's Claude starts talking again by itself. It says that Ali renamed `title` to `text`, so Mei's list would be empty, and it suggests a fix without editing anything.

❌ **Fail:** a minute passes and nothing happens. Go to [If something goes wrong](#if-something-goes-wrong).

### 1.4 Ask for the status

**Mei's window:**

```text
does everything fit together?
```

✅ **Pass:** it says no, and names Ali's change and `web/render.js`.

### 1.5 Fix it

**Mei's window:**

```text
Yes, make that fix in my file.
```

Wait about 20 seconds after it finishes, then ask again:

```text
does everything fit together?
```

✅ **Pass:** the answer is yes. You may also see the line "CoopDev: Your work and Ali's fit together again."

### 1.6 It stays quiet when nothing is wrong

**Ali's window:**

```text
In app.py add "priority": 1 to each todo.
```

Wait until it finishes, then 5 more seconds. **Mei's window:**

```text
Create web/about.html with a heading and one sentence about this app.
```

Wait 30 seconds without typing.

✅ **Pass:** nothing else appears. False alarms would make people switch it off, so this matters as much as 1.3.

### 1.7 Secrets are not shared

Open a third Terminal window. Create a pretend secret in Mei's copy:

```bash
echo "API_KEY=practice" > ~/coopdev-fit/mei/.env
```

**Mei's window:**

```text
does everything fit together?
```

✅ **Pass:** it says that `.env` was held back.

Now see for yourself what was shared. In the third window:

```bash
cd ~/coopdev-fit/shared.git && for r in $(git for-each-ref --format='%(refname)' refs/coopdev); do echo "== $r"; git ls-tree -r --name-only $r; done
```

✅ **Pass:** you see two snapshots. One contains `web/render.js`, and neither contains `.env`.

### 1.8 It leaves your project alone

In the third window:

```bash
cd ~/coopdev-fit/mei && git status --short && git log --oneline && git branch -a
```

✅ **Pass:** only the files you asked for are listed (`.env`, `web/about.html`, `web/render.js`). There are two commits, and the only branch is `main`, with its `origin` copies.

### 1.9 Tests on the combined code

**Mei's window:**

```text
let CoopDev run the tests
```

It should tell you that this runs teammates' unfinished code on your computer. If it asks for permission, answer:

```text
yes, allow it
```

**Ali's window:**

```text
In prices.py rename the function price to cost, and update test_prices.py to match.
```

Wait until it finishes, then 5 more seconds. **Mei's window:**

```text
Create cart.py with a function total(items) that adds up price(item) from prices.py, and test_cart.py with a unittest for it.
```

Wait up to 30 seconds without typing.

✅ **Pass:** Mei's Claude says by itself that `test_cart.py` fails on the combined code, because Ali renamed `price` to `cost`. Each person's own tests still pass.

### 1.10 Turn it off

**Mei's window:**

```text
turn off CoopDev
```

In the third window:

```bash
git -C ~/coopdev-fit/shared.git for-each-ref refs/coopdev
```

✅ **Pass:** one line is left, Ali's. Mei's snapshot is gone.

### 1.11 Public repositories are refused

`multi-vibecode` is public, so it is a good test. In that folder:

```bash
python3 plugin/fit.py on
```

✅ **Pass:** "This repository is public, so anyone could read your unfinished work. CoopDev shares nothing here."

---

## Part 2: two laptops

This is the test that matters most, because it has not been done yet. Person A has `multi-vibecode` and has finished Part 1. Person B is a teammate.

### 2.1 Person A: make a private repository

This copies the practice project, without CoopDev switched on, to a new private repository on your GitHub account:

```bash
git clone -q ~/coopdev-fit/shared.git ~/coopdev-laptops && cd ~/coopdev-laptops && git remote remove origin
```

```bash
git rm -q .coopdev.json && git commit -qm "Start without CoopDev"
```

```bash
gh repo create coopdev-test --private --source . --push
```

On GitHub, open the new repository, then **Settings → Collaborators → Add people**, and add person B. **B must accept the invitation** (it comes by email).

### 2.2 Person A: send the plugin to person B

The plugin is not on GitHub yet, so send it as a file. In the `multi-vibecode` folder:

```bash
zip -qr ~/Desktop/coopdev-plugin.zip plugin -x '*__pycache__*'
```

Send `coopdev-plugin.zip` to B with AirDrop or a chat. B saves it in Downloads and double-clicks it. B now has `~/Downloads/plugin`.

### 2.3 Person A: turn it on

Replace the path if your `multi-vibecode` folder is somewhere else:

```bash
cd ~/coopdev-laptops && claude --plugin-dir ~/Desktop/hacks/CoopDev/multi-vibecode/plugin
```

```text
turn on CoopDev here
```

- When it offers to commit and push `.coopdev.json`, say **yes**.
- When it asks about running the tests, say **not now**.

✅ **Pass:** it says CoopDev is on, and that anyone who can open the repository can read the snapshots.

### 2.4 Person B: join

**Start a timer.** B signs in to GitHub if needed (`gh auth login`), then runs this, with A's GitHub name in place of `NAME`:

```bash
gh repo clone NAME/coopdev-test ~/coopdev-laptops
```

```bash
cd ~/coopdev-laptops && claude --plugin-dir ~/Downloads/plugin
```

✅ **Pass:** after B trusts the folder, a message says "CoopDev is on in this project". **Stop the timer.** The goal is under two minutes.

### 2.5 The main test again, on two laptops

Do step 1.3 again: **A types Ali's request** and **B types Mei's request**.

✅ **Pass:** B's Claude warns by itself within about 30 seconds.

Now A sends any small request, for example "add a comment at the top of prices.py". ✅ **Pass:** A's Claude also warns about the same break, unless B has already fixed it.

### 2.6 Look at GitHub

On the repository's page, open **Branches** and **Pull requests**.

✅ **Pass:** the only branch is `main`, and there are no pull requests. The hidden snapshots show up only with this command:

```bash
cd ~/coopdev-laptops && git ls-remote origin 'refs/coopdev/*'
```

You should see two lines, one for each person.

### 2.7 Use it for real

Work for 30 minutes on the practice project or your own private one, each on a different feature. Write down every warning, whether it was right, and every real clash it missed. Those numbers are also good material for your pitch.

---

## Part 3: automatic tests

In the `multi-vibecode` folder:

```bash
python3 -m unittest server.test_fit_check
```

✅ **Pass:** the last line is `OK`, after 26 tests.

---

## Result sheet

| Step | Check | Pass? |
| --- | --- | --- |
| 1.3 | Warns by itself about the renamed field | |
| 1.4 | Status names the break | |
| 1.5 | Says it fits again after the fix | |
| 1.6 | Quiet on harmless changes | |
| 1.7 | `.env` is not shared | |
| 1.8 | No extra commits, branches or files | |
| 1.9 | Tests catch a break in the combined code | |
| 1.10 | Turning off removes the snapshot | |
| 1.11 | Public repository refused | |
| 2.4 | B joined in under two minutes: ____ | |
| 2.5 | Warning on the second laptop, after ____ seconds | |
| 2.6 | Nothing visible in Branches or Pull requests | |
| 3 | 26 automatic tests pass | |

## If something goes wrong

First, see what happened in the background. Run this in the project folder:

```bash
cat .git/coopdev/log.txt
```

"No such file" means that no check has failed.

| What you see | What to do |
| --- | --- |
| No warning in 1.3 or 2.5 | Ask "does everything fit together?". If it now finds the break, the check works but the automatic wake-up did not: note that down. If it says everything fits, Claude missed the break: note that too. |
| "Nobody else has unfinished work here" | The other person's Claude has not finished a turn yet, or that person has already pushed the work. |
| "CoopDev is not on in this project" | `.coopdev.json` is missing. Run `git pull`, or say "turn on CoopDev here". |
| Claude doesn't know `/coopdev:status` | Claude was opened without the plugin. Close it and use the full command with `--plugin-dir`. |
| "Could not confirm that the repository is private" | Check the internet connection, run `gh auth login`, and try again. |
| `git push failed` in the log | Run `git push` yourself. If it asks for a password, run `gh auth login`, then `gh auth setup-git`. B may not have accepted the invitation. |
| "coopdev-fit already exists" | You have run the practice setup before. See Clean up. |

## Clean up

Close the Claude windows first. This deletes the practice project:

```bash
rm -rf ~/coopdev-fit
```

After Part 2, each person can also delete `~/coopdev-laptops`. Delete the test repository on GitHub under **Settings → Delete this repository**.

## Later: the one-command install

Once the plugin is on GitHub, nobody needs the zip file or `--plugin-dir`. Each person runs this once:

```bash
claude plugin install coopdev --marketplace Alishnis/multi-vibecode
```

Repeat Part 2 with it before you show it to anyone.
