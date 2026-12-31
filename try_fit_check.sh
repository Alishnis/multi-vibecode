#!/bin/sh
# Practise the fit check on one Mac: two people, Ali and Mei, with a private
# shared folder in place of GitHub. Everything stays in ~/coopdev-fit.
#
#     sh try_fit_check.sh
set -e
here=$(cd "$(dirname "$0")" && pwd)
folder="$HOME/coopdev-fit"
if [ -e "$folder" ]; then
    echo "$folder already exists. Delete it yourself if you want to start again."
    exit 1
fi
mkdir "$folder" && cd "$folder"
git init -q --bare -b main shared.git
git clone -q shared.git ali 2>/dev/null
cd ali
git config user.name Ali && git config user.email ali@example.com
mkdir web
cat > app.py <<'CODE'
from flask import Flask, jsonify

app = Flask(__name__)
TODOS = [{"id": 1, "title": "Buy milk", "done": False}]


@app.get("/todos")
def todos():
    return jsonify(TODOS)
CODE
cat > web/list.js <<'CODE'
export async function loadTodos() {
  const response = await fetch("/todos");
  return response.json();
}
CODE
cat > prices.py <<'CODE'
def price(item):
    return {"milk": 2, "bread": 3}[item]
CODE
cat > test_prices.py <<'CODE'
import unittest

from prices import price


class PriceTest(unittest.TestCase):
    def test_price(self):
        self.assertEqual(price("milk"), 2)
CODE
printf '__pycache__/\n' > .gitignore
git add -A && git commit -qm "Start" && git push -q origin main
python3 "$here/plugin/fit.py" on --test "python3 -m unittest" > /dev/null
git add .coopdev.json && git commit -qm "Turn on CoopDev" && git push -q origin main
cd ..
git clone -q shared.git mei
cd mei
git config user.name Mei && git config user.email mei@example.com
python3 "$here/plugin/fit.py" on > /dev/null

cat <<TEXT
Ready. Open two terminals.

Terminal 1 is Ali:
  cd "$folder/ali" && claude --plugin-dir "$here/plugin"
  Ask:  In app.py rename the todo field "title" to "text" everywhere.

When Ali's Claude has finished, terminal 2 is Mei:
  cd "$folder/mei" && claude --plugin-dir "$here/plugin"
  Ask:  Create web/render.js that shows each todo title as an <li> in #list. Use loadTodos from ./list.js.

Mei's Claude finishes. Type nothing. Within about 20 seconds it should speak up by itself:
Ali renamed the field, so Mei's list would be empty.
TEXT
