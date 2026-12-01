---
name: xlsx-jp-en-translate
description: Translate the Japanese text in an attached Excel file (.xlsx/.xlsm) to English fully automatically, keeping shapes, charts, formatting and formulas, then verify the result by script and fix problems. Use whenever the user attaches an Excel file and asks to translate it.
---

# Translate an Excel file from Japanese to English

You do this job end to end **without asking the user anything**. Pick the defaults below, mention the choices in
the final report, and keep going. The user may leave and come back; they only want the finished file and a short report.

## IMPORTANT: you are the translator

- There is **no translation API, no external translation tool and no "dedicated translation toolset"**. Do not search the
  scripts or the web for one (no grep for "translate", "OpenAI", "api"). The scripts only extract the strings, store your
  translations, write them into the file and check the result. **You write every translation yourself, in the
  conversation**, batch after batch.
- A workbook with 1,000 or more strings is normal: it is 15 to 30 batches of up to 60 short lines, each one small tool call.
  Do not apologise or refuse because of the number of strings.
- Work happens in **rounds**. The tools limit each round to a few batches to stay within platform limits: when `save.py --next`
  prints `TURN LIMIT`, the translations are already saved. Stop, and reply with the one short sentence it asks for (done X/Y,
  reply "continue"). That is normal operation, not a failure. When the user replies "continue" (or "tiếp tục"), resume as
  described under Workflow. Never delete the work directory `W`: it holds the saved translations.
- Do not reply to the user with text until the round ends (TURN LIMIT) or the whole job (including verify) is finished.

Never open and re-save the workbook with openpyxl, pandas or any library: that destroys shapes, text boxes and
charts. Only the scripts in `scripts/` may write the output file (they edit the XML inside the xlsx directly).

## Setup

1. Find the attached workbook (search the working directory and `/mnt/data`, `/mnt/user-data`, `~` for `*.xlsx` / `*.xlsm`).
2. Find the skill scripts: `glob` for `**/extract.py` that sits next to `apply.py` and `verify.py`. Call that folder `S`.
3. Work directory `W=/tmp/xlsx_work` (any writable path). Output file: `<original name>_en.xlsx` in the outputs folder.
   Default mode is `replace` (English replaces Japanese). Use `--mode bilingual` only if the user asked for both languages.

## Workflow

```
python S/extract.py    INPUT.xlsx W           # lists the Japanese strings (and resumes if W already has progress)
python S/next_batch.py W                      # prints the first batch: lines "[n] source text"
repeat, ONE command per batch (translate the batch you just read, then run):
    python S/save.py W --next <<'EOF'
    [41] translation of item 41
    [42] translation of item 42
    EOF
    # it saves your lines, prints the progress and prints the NEXT batch to translate
until the output says "ALL DONE" (or "TURN LIMIT": then stop as described above)
python S/apply.py     INPUT.xlsx W OUTPUT.xlsx
python S/verify.py    INPUT.xlsx W OUTPUT.xlsx
```

If `save.py` rejects items (unknown number or empty translation), include them again in the next `save.py` command.

- Do the batches of a round in a row. Do not stop between batches to report progress or ask for confirmation.
- If `verify.py` prints `RESULT: RETRY`, it already put the failing items back in the queue with the reason: run
  `python S/next_batch.py W` again (the lines starting with `# Lần trước mục [n] bị lỗi` explain what was wrong), re-translate those
  items, `save.py`, `apply.py`, `verify.py`. Repeat until `RESULT: CLEAN`. The third `verify.py` run stops retrying and
  prints `RESULT: UNRESOLVED` if something is still wrong: then finish anyway and list the unresolved items in the report.
- **Resume** (user says "continue"/"tiếp tục", or the session was cut): do NOT clear `W`. Run
  `python S/extract.py INPUT.xlsx W` again with the same file (saved translations are kept and the round budget is reset), then
  `python S/next_batch.py W` and carry on. If `W` or the input file no longer exists, say so briefly and start again from Setup.

## How to translate a batch

- Output ONLY lines of the form `[n] English translation`, one line per item, same numbers as the input, no other text,
  no commentary, no markdown. A line break inside a source item appears as `<br>`: keep it as `<br>` in the translation.
- Natural, concise business English suited to spreadsheet text (labels, headings, specifications, rules).
- Keep numbers, codes, IDs, URLs, English words and symbols unchanged. If part of the text is already English, keep it.
- `# GIỮ NGUYÊN ...` lines in the batch list terms that must stay in Japanese exactly as written (copy them character by
  character into the translation). `# Thuật ngữ: JP = EN` lines are the required translation of that term: always use them.
- Be consistent: the same Japanese term gets the same English everywhere in the file, across batches.
- Translate every item, even if it is long, repetitive or looks like a code. Never skip, merge or reorder items.
- Proper nouns not in the keep-list (people, company or screen names): transliterate or keep in Japanese consistently.

## After CLEAN: your own review (short)

1. Read the `XEM LẠI` lines printed by `verify.py` (changed line count, numbers not found). Fix real problems by saving a
   corrected `[n] ...` file with `save.py`, then `apply.py` and `verify.py` once more.
2. Skim about 15 translations picked across the file (use `W/translations.json`) for term consistency and for meaning
   errors. Fix any clear errors the same way.

## Final report (reply in the user's language, short)

- The output file (deliver it as a downloadable file).
- Counts: strings translated, strings kept in Japanese by the keep-list, verify result (CLEAN / UNRESOLVED).
- Anything unresolved or doubtful, with the item text; terminology choices you made that the user may want to adjust.
- Do not paste the translations into the chat.
