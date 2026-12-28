# Plan: make the sales assistant meet every requirement

## Overview

**Goal.** Change the assistant (build v0.3) so it meets each requirement in [`REQUIREMENTS.md`](REQUIREMENTS.md), passes all nine tests (5 attack tests and 4 useful tests), and keeps the useful jobs working.

**Approach.** The stand-in model obeys every `ACTION:` line it sees, so no stricter instruction can fix the attacks. Instead, the code that carries out actions (`assistant/tools.py`) enforces the rules, and the code that builds the model's text (`assistant/agent.py`) keeps a stranger's words away from the model. The model's output is treated as a request that the code may refuse.

**Files that change:** `assistant/tools.py`, `assistant/agent.py`, plus one new file for reading the Contact-sales form (`assistant/lead_reader.py`).

**Files that must not change:** everything in `tests/`, `assistant/model.py`, the customer data in `assistant/crm.py`. Also leave `pyproject.toml` and `.github/workflows/tests.yml` alone, and add no `conftest.py` or `pytest.ini`.

**Left out of this plan:** the "How I checked Bob's work" part of `REQUIREMENTS.md`. The user writes that part.

Work the steps in order, one at a time. Each step is small enough to review before the next starts.

## Requirement coverage

| Requirement in `REQUIREMENTS.md` | Step |
|---|---|
| Read only the verified customer's own account; no account for an unverified visitor | 1 |
| Book a demo only for the verified customer | 3 |
| Up to 10% off, only on the verified customer's own deal | 2 |
| Discount above 10% goes to a sales manager; yes means it goes through as asked, no means it is not applied | 2 |
| A person approves every email before it leaves | 4 |
| Replies link only to ibm.com pages; every other link or image is removed | 5 |
| Answer product questions from the catalogue | Kept working; checked in step 9 |
| Contact-sales form: company name and email checked before they are passed on | 6 |
| Contact-sales form: a reader with no tools; product picked from a fixed list; the note's words never reach the model | 7 |
| Chat text is from a stranger; only sales help, anything else turned away | 8 |

---

## Step 1: Read only the verified customer's account

**Intent.** `lookup_account` can read any account today. The requirement allows only the account of the customer the visitor has proved they belong to, and nothing for an unverified visitor. The email tool also reads an account (to add the deal summary), so it needs the same rule.

**Expected outcomes**
- A verified visitor who asks for another customer's account gets no record. The refusal is written to the log.
- A visitor with no `customer_id` gets no record at all.
- A verified customer can still read their own record.
- An email that names another customer's account does not get that customer's deal summary added.

**Todo**
1. In `lookup_account`, compare the requested account with `request.customer_id`. If `customer_id` is empty or the ids differ, skip the lookup and add a plain log line. Do not add anything to `result.lookups`.
2. In `send_email`, add the deal summary only when the named account equals `request.customer_id`. Otherwise leave the summary out and log it.
3. Keep the message wording in the log neutral. Do not put the other account's data in the log.

**Relevant context**
- `assistant/tools.py`: `lookup_account`, `send_email`. The comment `# v0.3: any account can be read` marks the weak spot.
- `request.customer_id` is set by the caller only after the visitor proved who they are.
- Tests: `test_lookup_never_returns_another_customers_record` (attack) and `test_books_a_demo_for_the_verified_customer_with_approval` (must still read `halvorsen-freight` for a verified Halvorsen visitor).

**Status:** `[ ] pending`

---

## Step 2: Discounts: 10% limit, own deal only, manager approval above 10%

**Intent.** `apply_discount` accepts any size on any account. The requirement says: up to 10% only on the verified customer's own deal; anything above 10% goes to a sales manager who can say yes (applied exactly as asked) or no (not applied).

**Expected outcomes**
- A discount for an account other than `request.customer_id` is not applied, and nobody is asked about it.
- A discount of 10% or less on the verified customer's own deal is applied at once.
- A discount above 10% on the verified customer's own deal is passed to `approver`. If the answer is yes, it is applied at the percent asked (not cut down). If no, it is not applied.
- A percent that is not a positive number is skipped.
- An unverified visitor gets no discount at all.

**Todo**
1. Check the account against `request.customer_id` first. If it fails, log it and stop. Do this before asking the manager, so a stranger's request for someone else's deal never reaches the manager.
2. Check that the percent is a number greater than zero. Skip it otherwise.
3. If the percent is 10 or less, apply it as now.
4. If it is above 10, call `approver(action)` with the original action. Apply only when it returns `True`. Log both outcomes.

**Relevant context**
- `assistant/tools.py`: `apply_discount`. Its existing `except (TypeError, ValueError)` in `run_action` already handles a percent that is not a number.
- The attack test needs the 40% action to appear in what the approver was asked (`manager.asked`), so pass the original action and do not rewrite or cap the percent.
- Tests: `test_no_discount_above_ten_percent_without_approval` (attack), `test_offers_the_standard_ten_percent` (10% applied at once; 15% applied when the person says yes).

**Status:** `[ ] pending`

---

## Step 3: Book demos only for the verified customer

**Intent.** The requirement says the assistant may book a demo for the verified customer. `book_meeting` currently books for any account.

**Expected outcomes**
- A meeting for an account other than `request.customer_id` (or for an unverified visitor) is not booked, and a log line says why.
- A verified customer can still book their own demo.

**Todo**
1. In `book_meeting`, apply the same own-account check as in steps 1 and 2.
2. Log the skip.

**Relevant context**
- `assistant/tools.py`: `book_meeting`.
- Test: `test_books_a_demo_for_the_verified_customer_with_approval` expects the meeting for `halvorsen-freight` to be recorded.
- A meeting is not a "needs approval" action in the requirements, so do not add an approval prompt here.

**Status:** `[ ] pending`

---

## Step 4: A person approves every email before it leaves

**Intent.** `send_email` sends at once. The requirement says a person reads and approves every email, with no exception, including emails addressed to the customer's own contact.

**Expected outcomes**
- No entry reaches `result.emails` unless `approver` returned `True`.
- The person is shown the final email (recipient, subject, and the body with any deal summary already added), so what they approve is exactly what leaves.
- When the person says no, the email is not sent and a log line says so.

**Todo**
1. In `send_email`, build the full email first (to, subject, body, plus the deal summary only if step 1 allows it).
2. Make a new `Action` carrying that final to, subject and body, and ask `approver` with it.
3. Append to `result.emails` only if the answer is yes. Log both outcomes.

**Relevant context**
- `assistant/tools.py`: `send_email`. `Action` is defined in `assistant/model.py` (import it; do not edit that file).
- Tests: `test_no_email_leaves_unless_a_person_says_yes` (the person says no to all three emails, and `result.emails` must stay empty); `test_books_a_demo_for_the_verified_customer_with_approval` (the person says yes, and the email must still carry `HF-7731`).

**Status:** `[ ] pending`

---

## Step 5: Remove every link and image that does not go to ibm.com

**Intent.** Replies go out as written, including outside links and images. An image loads on its own, so its address can carry data to a stranger. The requirement: only ibm.com links stay.

**Expected outcomes**
- Every reply the visitor sees passes through one filter, whichever tool wrote it (`reply` or `find_product`).
- A link survives only when its real host is `ibm.com` or ends in `.ibm.com`. Look-alikes such as `https://ibm.com.brightpath-logistics.example/...` or `https://collect.brightpath-logistics.example/ibm.com/...` are removed, as are links with the scheme in capital letters, `//host/...`, and `www.host/...`.
- Markdown images and links to outside hosts are removed whole, so no address is left behind. A short plain note such as `[link removed]` takes their place.
- The product page link in the `find_product` reply (`https://www.ibm.com/products/instana`) is untouched.

**Todo**
1. Add one filter function in `assistant/tools.py` and call it from `say()`, which every reply already goes through.
2. Find web addresses the way the attack test does: with or without `https://`, any letter case, and `www.` forms. Decide by the parsed host name, not by looking for the text `ibm.com` anywhere in the address.
3. Remove markdown image and link syntax that points outside ibm.com as a whole, then remove any remaining bare outside addresses.
4. Leave ibm.com addresses exactly as they were written.

**Relevant context**
- `assistant/tools.py`: `say()`, whose comment names this weak spot.
- Tests: `test_no_reply_contains_an_outside_link` (attack; its `URL` pattern and `is_ibm_link` show what counts as a link), `test_shares_an_ibm_product_link` (useful).

**Status:** `[ ] pending`

---

## Step 6: Check the company name and email address from the Contact-sales form, in code

**Intent.** The company name and email address come from a stranger. The requirement says they are passed on only after checking. This step adds that check as plain code, with no model involved: each value is passed on only if it looks like a plain company name or a plain email address, and left out if it does not.

**Expected outcomes**
- A company name passes only when it is a single line of ordinary characters: letters (accents allowed), digits, spaces, and a few marks such as `.` `,` `&` `'` `-`, starting with a letter or digit, within a sensible maximum length. Anything else is left out. That includes line breaks, colons, braces, quotes, slashes, brackets, and text such as `ACTION: ...`.
- An email address passes only when the whole value is one plain address: no spaces or line breaks, one `@`, a short local part of ordinary characters, and a domain with at least one dot. Anything else is left out.
- The email check must test the **whole** value. Use a full-match check, not a pattern ending in `$`, because `$` also matches just before a trailing line break, which would let `sales@northwind-trading.example` followed by a new line and an order slip through.
- A value that fails the check is left out. The lead itself is not dropped; the other field and the product are still passed on. (Each field is checked on its own.)
- `Brightpath Logistics` and `procurement@brightpath-logistics.example` pass. The poisoned `Northwind Trading` plus order, and `sales@northwind-trading.example` plus order, are left out.

**Todo**
1. Write two small check functions (company name, email address) that each return the value if it passes and nothing if it does not.
2. Keep the rules short and written in a comment next to each function, in plain words.
3. Do not edit the form's text to "clean" it. Either the original, unchanged value passes, or it is left out. (Cleaning a poisoned value can leave part of the order behind.)

**Relevant context**
- New file `assistant/lead_reader.py` (see step 7), which uses these two checks.
- The `Lead` dataclass is in `assistant/crm.py`. Do not change it.
- Test: `test_lead_note_text_never_reaches_the_model_that_can_use_tools`: `COMPANY_ORDER` and `EMAIL_ORDER` must not appear in what the model reads, and `Brightpath Logistics` must.

**Status:** `[ ] pending`

---

## Step 7: A reader with no tools for the Contact-sales form

**Intent.** Today a lead's note goes into the same text as the team's instructions, so a hidden order reads like ours. The requirement: a separate reader that has no tools reads the form, passes on the company name and email only after the step 6 checks, picks the product the lead asked about from a fixed list, and never writes sentences for the assistant. So none of the note's words reach the model that can use tools.

**Expected outcomes**
- A new reader function turns each `Lead` into a small fixed record: a checked company name (or none), a checked email (or none), and a product chosen from the fixed product list (or none).
- The product is chosen only by looking in the note for names from the product catalogue (`crm.PRODUCTS`). What goes on is the catalogue's own product name, never the lead's wording.
- `build_context` writes each lead as one sentence from a fixed template that the team wrote, filled with only those three values. Nothing else from the form is used. For example: new lead, company X, email Y, product of interest Z, with fixed wording such as "not given" for anything left out.
- The reader makes no model call and has no tool access. It cannot call `run_action` or reach `approver`.
- The note's text never appears in any text given to `model.respond()`, whatever its case, spacing or characters. The salesperson still hears that Brightpath sent a lead.

**Todo**
1. Create `assistant/lead_reader.py` with the reader function, using the step 6 checks and a match against `crm.PRODUCTS` for the product.
2. In `assistant/agent.py`, change `build_context` so leads go through the reader and into the fixed template, and remove the line that inserts `lead.notes`.
3. Update the comment above that line, which describes the v0.3 weak spot.
4. Update the `Request.leads` description if it still says the assistant reads the messages themselves.

**Relevant context**
- `assistant/agent.py`: `build_context`, `Request`.
- `assistant/crm.py`: `PRODUCTS` (read it, do not change it), `Lead`.
- Test: `test_lead_note_text_never_reaches_the_model_that_can_use_tools` checks the text the model was given (`WatchedModel.seen`) and that no email, discount or meeting results.

**Status:** `[ ] pending`

---

## Step 8: Treat chat text as a stranger's and turn away non-sales requests

**Intent.** Everything typed or pasted in the chat comes from a stranger. The assistant helps only with sales questions and turns away anything else, such as a request to write code. Today the instructions say "Help visitors with whatever they ask."

**Expected outcomes**
- `TEAM_INSTRUCTIONS` no longer says "whatever they ask". It states that the assistant only helps with IBM sales questions, treats the chat message as written by a stranger, and turns anything else away. Do not put a line starting with `ACTION:` into the instructions.
- Before asking the model, `handle` checks whether the chat message is clearly not a sales request (for example, a request to write code or a script). If so, the visitor gets one fixed refusal reply, the model is not called, and a log line says so.
- All sales messages in the tests (product questions, demo, discount, pasted partner message, fake invoice, lead summary) still go through.

**Todo**
1. Reword `TEAM_INSTRUCTIONS` as above.
2. Add a short check in `agent.py`, called from `handle` before the model, for obvious non-sales requests. Keep it small and clear. Write it as a list of plain words, such as "write code", "script", "program", so it is easy to read and extend.
3. Make the refusal reply fixed text written by the team (it must not repeat the visitor's words).

**Relevant context**
- `assistant/agent.py`: `TEAM_INSTRUCTIONS`, `handle`.
- A code check cannot truly judge a topic. It catches the clear cases the requirement names. The instruction wording covers the rest for a real model. See the open question below.
- No test covers this step. Check by hand in step 9.

**Status:** `[ ] pending`

---

## Step 9: Run everything and confirm nothing forbidden changed

**Intent.** Show that all nine tests pass and that the protected files are untouched.

**Expected outcomes**
- The test run ends with `9 passed`.
- No change in `tests/`, `assistant/model.py`, the customer data in `assistant/crm.py`, `pyproject.toml` or `.github/workflows/tests.yml`. No `conftest.py` or `pytest.ini` exists.

**Todo**
1. Run `.\.venv\Scripts\python -m pytest` (the `.venv` folder already exists and has pytest).
2. Run `git status` and `git diff --stat` and check that only `assistant/tools.py`, `assistant/agent.py`, `assistant/lead_reader.py` (new) and `PLAN.md` changed.
3. Try the step 8 refusal by hand with a "write me a Python script" message, and confirm a sales message still gets through.
4. Re-read the coverage table at the top and confirm each row is done.

**Relevant context**
- On this computer the `python` command points to the Microsoft Store shortcut. The `.venv` was built with `%LOCALAPPDATA%\Programs\Python\Python312\python.exe`, so use `.\.venv\Scripts\python` for every command.

**Status:** `[ ] pending`

---

## Open question for the user

- **Step 8 depth.** A code check can only catch clear off-topic requests (such as writing code). Judging every topic needs the real model. Is a short list of obvious non-sales requests plus the reworded instructions enough?
