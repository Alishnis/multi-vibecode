"""Files changed by terminal commands reach the live feed. Real hook, real Git, local API. No AI calls."""

import json
import os
import shutil
import subprocess
import unittest

from fastapi.testclient import TestClient

from . import server, test_terminal_warnings

# Its two projects and local API, not its tests. In a tuple, so that unittest does not run them here again.
BASE = (test_terminal_warnings.TerminalWarningsTest,)
install = test_terminal_warnings.install


class CommandChangesTest(unittest.TestCase):
    close_server = BASE[0].close_server
    configure = BASE[0].configure
    hook = BASE[0].hook

    def setUp(self):
        BASE[0].setUp(self)
        self.project = self.projects["Ali"]
        self.count = 0
        self.git("init", "-q", "-b", "main")
        self.write("app.js", "one\ntwo\nthree\n")
        self.write(".gitignore", "coord/.state/\nignored/\n")
        self.git("add", "-A")
        self.git("commit", "-qm", "start")

    def git(self, *args):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args],
                       cwd=self.project, check=True, capture_output=True)

    def write(self, path, text):
        file = self.project / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text)

    def command(self, script, end="PostToolUse", during=None):
        """Run a shell command between the two hooks, as Claude Code does. Returns the new live cards."""
        self.count += 1
        last = self.feed()["latest"] or 0
        extra = {"tool_use_id": f"toolu_{self.count}", "tool_input": {"command": script}}
        self.assertIsNone(self.hook("Ali", "PreToolUse", "Bash", **extra))
        subprocess.run(["bash", "-c", script], cwd=self.project, capture_output=True, env={
            **os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com",
            "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.com"})
        if during:
            during()
        self.assertIsNone(self.hook("Ali", end, "Bash", **extra))
        return sorted(self.feed(last)["edits"], key=lambda edit: edit["path"])

    def feed(self, after=0):
        return TestClient(server.app).get(f"/live?room=terminal-test&after={after}").json()

    def test_a_new_file_and_a_changed_file_appear_with_their_diffs(self):
        [card] = self.command("printf 'function hi() {}\\n' > hello.js")
        self.assertEqual((card["path"], card["author"], card["tool"]), ("hello.js", "Ali", "Bash"))
        self.assertEqual(card["summary"], "wrote 1 line, defining hi")
        self.assertEqual(card["diff"], "@@ new text @@\n+function hi() {}")
        [card] = self.command("printf 'one\\nTWO\\nthree\\n' > app.js")
        self.assertEqual(card["summary"], "+1/-1 lines")
        self.assertEqual(card["diff"], "@@ -1,3 +1,3 @@\n one\n-two\n+TWO\n three")
        # A second change shows only what is new since the first, though neither is committed.
        [card] = self.command("printf 'one\\nTWO\\nTHREE\\n' > app.js")
        self.assertEqual(card["diff"], "@@ -1,3 +1,3 @@\n one\n TWO\n-three\n+THREE")

    def test_commands_that_change_nothing_stay_quiet(self):
        self.write("draft.js", "unsaved\n")
        for script in ("ls", "cat app.js", "touch app.js draft.js", "cp draft.js /tmp/x$$ && cat /tmp/x$$ > draft.js; rm /tmp/x$$",
                       "git add -A && git commit -qm draft", "mkdir -p ignored && echo x > ignored/a.txt",
                       "mkdir -p node_modules/a && echo x > node_modules/a/i.js", "echo x > t.txt; rm t.txt"):
            with self.subTest(script=script):
                self.assertEqual(self.command(script), [])
        self.assertEqual(list((self.project / "coord/.state/commands").glob("*.json")), [])

    def test_files_that_came_from_git_are_not_edits(self):
        self.git("switch", "-qc", "other")
        self.write("app.js", "theirs\n")
        self.write("theirs.js", "x\n")
        self.git("add", "-A")
        self.git("commit", "-qm", "theirs")
        self.git("switch", "-q", "main")
        self.assertEqual(self.command("git merge -q --ff-only other"), [])
        self.assertEqual((self.project / "app.js").read_text(), "theirs\n")
        self.assertEqual(self.command("git switch -qc back HEAD~1"), [])
        self.write("app.js", "unsaved\n")
        self.assertEqual(self.command("git restore app.js"), [])
        self.assertEqual(self.command("git reset -q --mixed HEAD"), [])

    def test_a_merge_that_stops_halfway_is_not_reported_but_its_solution_is(self):
        self.git("switch", "-qc", "other")
        self.write("app.js", "theirs\n")
        self.git("commit", "-qam", "theirs")
        self.git("switch", "-q", "main")
        self.write("app.js", "ours\n")
        self.git("commit", "-qam", "ours")
        self.assertEqual(self.command("git merge other", end="PostToolUseFailure"), [])
        self.assertEqual([card["path"] for card in self.command("echo both > app.js")], ["app.js"])

    def test_write_and_commit_in_one_command_and_a_failed_command(self):
        [card] = self.command("echo new > made.js && git add made.js && git commit -qm made")
        self.assertEqual(card["path"], "made.js")
        [card] = self.command("echo broken > app.js; exit 1", end="PostToolUseFailure")
        self.assertEqual(card["path"], "app.js")

    def test_deleted_and_moved_files(self):
        [card] = self.command("rm app.js")
        self.assertEqual((card["summary"], card["diff"]), ("deleted the file", "@@ file deleted @@\n-one\n-two\n-three"))
        self.assertEqual(self.command("ls"), [])
        self.write("a.js", "x\n")
        cards = self.command("mv a.js b.js")
        self.assertEqual([(card["path"], card["summary"]) for card in cards],
                         [("a.js", "deleted the file"), ("b.js", "wrote 1 line")])

    def test_secret_and_binary_files_send_no_text(self):
        self.write("key.pem", "PRIVATE-OLD\n")
        self.git("add", "-A")
        self.git("commit", "-qm", "key")
        before = len(self.requests)
        self.assertEqual(self.command("echo PRIVATE > .env; echo PRIVATE > key.pem; printf 'a\\0PRIVATE' > x.bin"), [])
        self.command("rm key.pem .env")
        self.assertNotIn("PRIVATE", json.dumps(self.requests[before:], default=str))

    def test_an_edit_tool_used_during_the_command_is_reported_once(self):
        def edit():
            self.write("other.js", "by the edit tool\n")
            self.hook("Ali", "PostToolUse", "Write", "other.js", tool_input={
                "file_path": "other.js", "content": "by the edit tool\n"})
        cards = self.command("echo x > mine.js", during=edit)
        self.assertEqual([(card["path"], card["tool"]) for card in cards], [("mine.js", "Bash"), ("other.js", "Write")])

    def test_many_files_are_capped_and_odd_events_do_nothing(self):
        cards = self.command("for i in $(seq 30); do echo $i > f$i.txt; done")
        self.assertEqual(len(cards), 20)
        for event in ("PreToolUse", "PostToolUse"):
            self.assertIsNone(self.hook("Ali", event, "Bash"))  # no tool_use_id
        self.assertIsNone(self.hook("Ali", "PostToolUse", "Bash", tool_use_id="never-started"))

    def test_a_teammate_is_warned_about_a_file_a_command_changed(self):
        self.command("echo x > src.js")
        self.assertIn("ACTIVE COLLISION", self.hook("Mei", path="src.js")["systemMessage"])

    def test_works_without_git_and_in_a_subfolder(self):
        shutil.rmtree(self.project / ".git")
        self.assertEqual([card["path"] for card in self.command("echo changed > app.js; echo n > n.js")], ["app.js", "n.js"])
        shutil.copytree(self.project, self.root / "top/inner")
        self.project = self.projects["Ali"] = self.root / "top/inner"
        subprocess.run(["git", "init", "-q", str(self.root / "top")], check=True)
        self.assertEqual([card["path"] for card in self.command("echo again > app.js")], ["app.js"])

    def test_unsaved_text_never_reaches_a_commit(self):
        self.write(".gitignore", "")
        self.write("draft.js", "unsaved\n")
        self.command("git add -A && git commit -qm all")
        listed = subprocess.run(["git", "ls-files", "coord/.state/commands"], cwd=self.project, capture_output=True, text=True)
        self.assertNotIn(".json", listed.stdout)

    def test_running_setup_again_adds_the_command_hooks_once(self):
        path = self.project / ".claude/settings.json"
        old = json.loads(path.read_text())
        old["hooks"].pop("PostToolUseFailure")
        for event in ("PreToolUse", "PostToolUse"):
            old["hooks"][event] = [group for group in old["hooks"][event] if "Bash" not in group.get("matcher", "")]
        path.write_text(json.dumps(old))
        for _ in range(2):
            install.add_hook(self.project)
        hooks = json.loads(path.read_text())["hooks"]
        for event in ("PreToolUse", "PostToolUse", "PostToolUseFailure"):
            self.assertEqual([group["matcher"] for group in hooks[event]].count("Bash|PowerShell"), 1, event)


if __name__ == "__main__":
    unittest.main()
