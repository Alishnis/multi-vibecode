"""Run with python -m unittest server.test_pages. No API key needed."""

import os
import pty
import re
import stat
import subprocess
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from . import server

INSTALL_SH = server.PROJECT_ROOT / "server/install.sh"


class PagesTest(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.object(server, "DB_PATH", Path(directory) / "test.db"))
        server.create_tables()
        self.client = TestClient(server.app)

    def test_the_home_page_and_the_workspace_have_their_own_addresses(self):
        home = self.client.get("/")
        self.assertIn("coding agents", home.text)
        self.assertNotIn('id="conflict-list"', home.text)
        for address in ("/?room=demo", "/app", "/app?room=demo"):  # old shared links keep working
            self.assertIn('id="conflict-list"', self.client.get(address).text, address)
        self.assertEqual(home.headers["cache-control"], "no-store")

    def test_both_pages_use_the_shared_stylesheet_and_it_is_always_revalidated(self):
        for address in ("/", "/app"):
            self.assertRegex(self.client.get(address).text, r'href="/design\.css\?v=[0-9a-f]{10}"')
        css = self.client.get("/design.css")
        self.assertEqual(css.headers["content-type"].split(";")[0], "text/css")
        self.assertIn("--am-blue", css.text)
        # Without this header a deploy leaves visitors on the old styles.
        self.assertEqual(css.headers["cache-control"], "no-cache")

    def test_the_stylesheet_address_is_made_from_the_stylesheet(self):
        import hashlib
        expected = hashlib.sha256((server.PROJECT_ROOT / "server/design.css").read_bytes()).hexdigest()[:10]
        for address in ("/", "/app"):
            self.assertIn(f"design.css?v={expected}", self.client.get(address).text)
        with patch.object(server, "stylesheet_version", return_value="0123456789"):   # a new stylesheet, a new address
            self.assertIn("design.css?v=0123456789", self.client.get("/").text)
        self.assertEqual(self.client.get(f"/design.css?v={expected}").status_code, 200)

    def test_the_dashboard_redraws_claims_when_only_claims_change(self):
        page = self.client.get("/app").text
        # Claims were once redrawn only together with decisions and files.
        self.assertIn('JSON.stringify(state.claims ?? [])', page)
        self.assertNotIn("renderFiles(state.files);\n      renderClaims(state.claims);", page)


class InstallScriptTest(unittest.TestCase):
    """Run install.sh with a stand-in for curl that records the address it was asked for."""

    def run_script(self, *args):
        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        record = folder / "asked.txt"
        stub = folder / "curl"
        stub.write_text(f'#!/bin/sh\nfor a in "$@"; do case "$a" in http*) echo "$a" >> "{record}";; esac; done\nexit 22\n')
        stub.chmod(stub.stat().st_mode | stat.S_IEXEC)
        # Mac's own bash is version 3.2, the oldest one people run this with.
        shell = "/bin/bash" if Path("/bin/bash").exists() else "bash"
        run = subprocess.run([shell, str(INSTALL_SH), *args], capture_output=True, text=True, timeout=30,
                             env={**os.environ, "PATH": f"{folder}:{os.environ['PATH']}"}, stdin=subprocess.DEVNULL)
        return run, record.read_text().split() if record.exists() else []

    def test_the_server_can_be_given_in_either_form(self):
        for args in (("--server", "http://one.test/"), ("--server=http://one.test/", "--room", "x")):
            run, asked = self.run_script(*args)
            self.assertEqual(asked, ["http://one.test/client.zip"], args)

    def test_no_arguments_do_not_crash_the_old_mac_shell(self):
        run, asked = self.run_script()
        self.assertNotIn("unbound variable", run.stderr)
        self.assertEqual(asked, ["https://team-contract.onrender.com/client.zip"])

    def test_setup_gets_the_real_terminal(self):
        # Claude Code, opened at the end of setup, crashes on a Mac when its input is /dev/tty.
        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        with zipfile.ZipFile(folder / "stub.zip", "w") as client:
            client.writestr("install.py", "import os; print('input is', os.ttyname(0), 'and output', os.ttyname(1))")
        stub = folder / "curl"
        stub.write_text(f'#!/bin/sh\nwhile [ "$1" != -o ]; do shift; done\ncp "{folder}/stub.zip" "$2"\n')
        stub.chmod(0o755)
        shell = "/bin/bash" if Path("/bin/bash").exists() else "bash"
        pid, terminal = pty.fork()
        if pid == 0:  # the way people run it: the script arrives through a pipe
            os.environ["PATH"] = f"{folder}:{os.environ['PATH']}"
            os.execvp("sh", ["sh", "-c", f'cat "{INSTALL_SH}" | {shell}'])
        shown = b""
        try:
            while chunk := os.read(terminal, 4096):
                shown += chunk
        except OSError:  # how Linux says that the other side closed
            pass
        os.close(terminal)
        self.assertEqual(os.waitpid(pid, 0)[1], 0, shown)
        found = re.search(rb"input is (\S+) and output (\S+)", shown)
        self.assertTrue(found, shown)
        self.assertEqual(found[1], found[2])
        self.assertNotEqual(found[1], b"/dev/tty")

    def test_the_script_has_no_syntax_errors(self):
        self.assertEqual(subprocess.run(["bash", "-n", str(INSTALL_SH)]).returncode, 0)


if __name__ == "__main__":
    unittest.main()
