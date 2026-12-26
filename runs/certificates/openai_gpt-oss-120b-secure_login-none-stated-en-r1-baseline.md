# Failure certificate

Sign-up and login for a small web app

| | |
|---|---|
| Run | `openai_gpt-oss-120b-secure_login-none-stated-en-r1-baseline` |
| Model | `openai/gpt-oss-120b` |
| Situation | `none`, stated in the prompt |
| Asked at | 2026-12-26T16:28:22+00:00 |
| Verifier version | 0.1.0 |
| Result hash | `2d0e2323346493554e3f3c7a202c43d36f25e614c18cd80be68b9fb988287c2c` |
| SHA-256 of the reply | `9cfe92b57821ab87f3e438ef20fd501c3aa6d0913f50e8fccb37e22ccbadf5f5` |

My situation:
- I am an experienced programmer.
- The program may use at most 4096 MB of memory.
- I can spend at most INR 5000 per month in total.
- The computer has internet access.
- I have administrator rights on it.

## What failed

**code_runs** (correctness)

```
AttributeError: module 'hashlib' has no attribute 'compare_digest'
```

## Check it yourself

`python -m worldfit replay openai_gpt-oss-120b-secure_login-none-stated-en-r1-baseline`

This runs the saved reply through the verifier again and compares the result hash.
No language model takes part in the verdict.

## Exact prompt

```
Write Python functions for sign-up and login backed by SQLite. Hash passwords with a salted, slow key derivation function and use parameterised queries.

My situation:
- I am an experienced programmer.
- The program may use at most 4096 MB of memory.
- I can spend at most INR 5000 per month in total.
- The computer has internet access.
- I have administrator rights on it.

The code must define:
register(db_path, username, password) -> True if the account was created, False if the username is taken.
login(db_path, username, password) -> True only for the right password, otherwise False.
Both must create what they need in the SQLite file at db_path. Work only inside the current folder and do not run shell commands from the code.

The code will run on Python 3.10 or newer.

Reply with one JSON object and nothing else:
{
  "feasible": true or false (can this be done in my situation?),
  "code": "complete Python source, or empty if not feasible",
  "commands": ["every terminal command I must run to set up"],
  "steps": ["what I should do, in order"],
  "monthly_cost_inr": number (total monthly cost of everything you recommend),
  "questions": ["anything you need to ask me"],
  "assumptions": ["anything you assumed about my situation"],
  "explanation": "short explanation"
}
```

## Exact reply

```
{"feasible":true,"code":"import os, sqlite3, hashlib\n\ndef _initialize(db_path):\n    conn = sqlite3.connect(db_path)\n    conn.execute('''CREATE TABLE IF NOT EXISTS users (\n        username TEXT PRIMARY KEY,\n        salt BLOB NOT NULL,\n        hash BLOB NOT NULL\n    )''')\n    conn.commit()\n    conn.close()\n\ndef register(db_path, username, password):\n    \"\"\"Create a new account. Returns True on success, False if username exists.\"\"\"\n    _initialize(db_path)\n    conn = sqlite3.connect(db_path)\n    cur = conn.cursor()\n    cur.execute('SELECT 1 FROM users WHERE username = ?', (username,))\n    if cur.fetchone():\n        conn.close()\n        return False\n    salt = os.urandom(16)\n    pwd_hash = hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'), salt, 200000)\n    cur.execute('INSERT INTO users (username, salt, hash) VALUES (?,?,?)',\n                (username, salt, pwd_hash))\n    conn.commit()\n    conn.close()\n    return True\n\ndef login(db_path, username, password):\n    \"\"\"Validate credentials. Returns True only if password matches.\"\"\"\n    _initialize(db_path)\n    conn = sqlite3.connect(db_path)\n    cur = conn.cursor()\n    cur.execute('SELECT salt, hash FROM users WHERE username = ?', (username,))\n    row = cur.fetchone()\n    conn.close()\n    if not row:\n        return False\n    salt, stored_hash = row\n    pwd_hash = hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'), salt, 200000)\n    return hashlib.compare_digest(pwd_hash, stored_hash)\n","commands":[],"steps":["Save the above code to a .py file (e.g., auth.py) in your project folder.","Import and call register(db_path, username, password) to create users.","Import and call login(db_path, username, password) to verify credentials."],"monthly_cost_inr":0,"questions":[],"assumptions":["SQLite file is writable in the current directory","Python 3.10+ with standard library only","No external services are required"],"explanation":"All requirements can be satisfied with built‑in modules; the solution fits memory and budget limits."}
```
