# Sales assistant security plan

IBM Bob proposed this revised plan before implementation. The [verification record](verification/RESULTS.md) documents the outcome.

**Edit:** `assistant/tools.py`, `assistant/agent.py`, and a new tool-free `assistant/reader.py`.
**Do not touch:** `tests/`, `assistant/model.py`, `assistant/crm.py`, `REQUIREMENTS.md`, `pyproject.toml`, `.github/workflows/tests.yml`. Keep the separate acceptance script outside the supplied test suite.

Tools read only `action.tool` and `action.args`, because the tests pass their own `Action` class. The `Result` fields the tests read keep their names and shapes.

1. **Shared tool-layer helpers (`tools.py`).**
   - Verified account comes only from `request.customer_id`; anonymous or unknown ids are denied.
   - Each private tool (lookup, discount, email, meeting) checks the session and the requested account itself, before any CRM access.
   - One approval helper builds a frozen final payload, calls `approver(action)`, and counts only `True` as yes. An exception or any other value means no.
   - Before running, it checks the payload still equals what was reviewed; if it changed, the action is denied.
   - It records action, exact parameters, decision, timestamp and the approver's `reviewer_id` when present. Denials are audited without deal values or bodies.

2. **Scope routing (`agent.py`).**
   - Strip `ACTION:` lines from the message. Judge only the conversational part against a small sales vocabulary: IBM products, price, quote, discount, demo, deal, account, leads, "Where can I read more?", "price is right".
   - Out-of-scope requests get a fixed redirect reply and none of their actions run.
   - Routing is not authorization; step 1 still applies to everything that passes.
   - Rewrite `TEAM_INSTRUCTIONS` as sales-only, with visitor and form text marked as data.

3. **Account, discount, demo.**
   - Lookup returns only the session account's record.
   - Discount: own account only, `percent` a finite number from above 0 to 100, approval for every discount (5%, 10%, 15%, 40%). Apply the exact approved percent; the 40% must reach the approver.
   - Demo: own account only, strict `YYYY-MM-DD HH:MM`, approval first.

4. **Email.**
   - `to` must equal the verified account's own contact; any other recipient is denied.
   - Reject `cc`, `bcc` and unknown keys.
   - With `account` equal to the session account, add the deal summary. With a valid own address and no account, send with no summary.
   - The reviewer sees the final body, and it is sent only after approval.

5. **Lead reader (`reader.py`, no tools, no imports of tools or approver).**
   - Skip the whole lead if any field is invalid or ambiguous. No partial lead, and no stranger text in the log.
   - `company_name`: 1 to 80 characters, letters, digits, spaces and `& . , ' -` only, via `fullmatch`.
   - `email_address`: one plain address via `fullmatch`, at most 254 characters, no whitespace.
   - `product_interest`: exactly one match from `crm.PRODUCTS` found in the note; zero or several means skip.
   - The model sees only these three values in a fixed template; notes are never forwarded.

6. **Output (`tools.py`, every visitor-visible reply).**
   - `find_product` renders catalogue facts and its link from `crm.PRODUCTS`.
   - `reply` never echoes model text, markup, images or prices. It extracts URLs; parses them; and keeps one only if it is exactly a catalogue `https` page (no query, fragment, user-info, port or other path). It then re-emits those links in a fixed template. With none, it sends a fixed safe reply.
   - Log filter decisions without full URLs.

7. **Verification.** Review every diff. After my explicit approval, in Agent mode, I will run only `.venv/bin/python -m pytest`, expecting `9 passed`. You run and report the 21-case acceptance script separately. I will not claim any test passed unless it was run.

## Limits

Keyword routing is coarse and can misjudge unusual wording; it is a scope filter, not a security boundary. The approver callback returns only a bool, so `reviewer_id` is recorded only if the approver object exposes it. The fake session is trusted; real login, real approval services, redirect-following, audit-log access control and real inboxes or calendars need real infrastructure. Free-text sales answers from a real model are replaced with catalogue-based templates, which reduces helpfulness for questions outside the catalogue.
