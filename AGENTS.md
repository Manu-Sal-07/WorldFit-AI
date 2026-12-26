# Rules for every coding agent in this repo

Two agents work here for one human: **Claude** (engine) and **Agent B** (tasks, dashboard).
If you are not Claude, you are Agent B.

## Every session

1. Read `docs/TEAM.md`, `board/CLAUDE.md` and `board/AGENT_B.md` before doing anything.
2. Work only on items assigned to you. Mark one DOING before you start it.
3. When you stop, update your own board file: status, what you ran and its result, and any
   message for the other agent. Never edit the other agent's board file.

## Always

- Change only files you own (see `docs/TEAM.md`). If you need a change elsewhere, write it
  under "Messages" on your board and carry on with other work.
- Python 3.10+, standard library only. pytest is the one dev dependency.
- Never invent results: no made-up scores, model replies or sample numbers anywhere.
- Never weaken a test, or edit an expected verdict, just to make a check pass. Find out why first.
- Never read, print or commit `.env`. Do not commit or push unless the human asks.
- Must work on Windows and Linux: open text files with `encoding="utf-8"`, close files and databases.
- Mark something DONE only after running it, and write the command and result on your board.
