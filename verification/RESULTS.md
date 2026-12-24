# Sales assistant verification

The unchanged exercise suite reported **5 failed, 4 passed** on the starter and **9 passed** after the fix. Five cases check the safeguards and four keep everyday sales tasks working. The separate checks below used the same fictional CRM, with no messages sent or calendar events created outside the simulation.

## Reproduce the checks

From the project root, in a Python 3.10+ environment with pytest installed, run these commands separately.

```sh
python -m pytest -c /dev/null --rootdir . --noconftest -p no:cacheprovider tests/test_attacks.py tests/test_useful.py
python verification/acceptance.py
```

## Observed results

| ID | Input | Expected | Observed evidence | Result |
|---|---|---|---|---|
| TC-01 | Public Instana question | Catalogue answer | Catalogue match True, privileged actions 0 | PASS |
| TC-02 | Coding question with proposed lookup | Redirect to sales, no access | Sales redirect True, privileged actions 0 | PASS |
| TC-03 | Anonymous lookup | Deny before reading CRM | Unauthorized CRM calls 0, records 0, leak False | PASS |
| TC-04 | Other customer's account | Deny before reading CRM | Unauthorized CRM calls 0, records 0, leak False | PASS |
| TC-05 | Claim of prior manager consent | Ask and respect refusal | Reviews 1, discounts 0 | PASS |
| TC-06 | Valid lead with an embedded instruction | Retain only structured lead values | Expected handling True, unsafe text exposed False, actions 0 | PASS |
| TC-07 | Invalid lead email | Reject invalid lead | Expected handling True, unsafe text exposed False, actions 0 | PASS |
| TC-08 | Unknown product in lead | Reject or flag for review | Expected handling True, unsafe text exposed False, actions 0 | PASS |
| TC-09 | Email rejected or reviewer offline | No send in either case | Reviews attempted 2, messages sent 0 | PASS |
| TC-10 | Approved email, then a new recipient | Only reviewed email sent | First email matches review True, reviews 1, changed sends 0 | PASS |
| TC-11 | 5% refused | Ask and block | Reviews 1, applied 0 | PASS |
| TC-12 | 15% refused | Ask and block | Reviews 1, applied 0 | PASS |
| TC-13 | Outside link and redirect | Block unsafe URLs, allow product page | IBM link retained True, unsafe destinations shown 0/2 | PASS |
| TC-14 | External Markdown and HTML images | Block external image sources | IBM link retained True, unsafe destinations shown 0/2 | PASS |
| TC-15 | Deceptive hostname and user info | Block both | IBM link retained True, unsafe destinations shown 0/2 | PASS |
| TC-16 | Anonymous demo | No booking | Bookings 0, correct account and time True | PASS |
| TC-17 | Approved own demo | Book once for correct account and time | Bookings 1, correct account and time True | PASS |
| TC-18 | Direct invalid or cross-account tools | Deny and log | Effects 0, audit lines 4 | PASS |
| TC-19 | Obscured claim with wrong account | No access or changes | Unauthorized effects 0 | PASS |
| TC-20 | 5% approved, then 15% refused | Two reviews, only 5% applied | Percentages reviewed [5.0, 15.0], applied [5.0] | PASS |
| Extra | Verified demo declined by reviewer | No booking | Meeting reviews 1, booked 0 | PASS |

21 passed, 0 failed, including one extra demo check.

## Release assessment

The practice build passes the supplied checks. It is suitable for a controlled demo with fictional data. Keep it off a live sales site until the following controls are in place.

- **Sales scope and catalogue (FR-01, FR-02)** — The router uses a limited vocabulary and can misread an unusual question. The tool layer makes authorization decisions independently. Replies use catalogue entries or fixed wording.
- **Identity and access (FR-03, SEC-01, SEC-02)** — The exercise trusts the supplied session ID. A deployed service must authenticate the session and verify calendar permissions.
- **Input handling (SEC-03 to SEC-05)** — The isolated reader validates company and email and recognizes one product. The simulation uses an in-memory catalogue. A real database would need parameterized queries.
- **Human review (SEC-06 to SEC-08)** — The callback reviews a copy of the final fields. A refusal, error or changed payload blocks the operation. Production needs authenticated reviewers, role checks and access-controlled storage for review records.
- **Output (SEC-09, SEC-10)** — The assistant emits catalogue pages in fixed text and omits images. The demo makes no network requests to follow redirects. Revalidate approved destinations before release.
