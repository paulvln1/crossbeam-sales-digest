# Assistant test: 5 questions

These questions check **what Claude writes**. The automated tests check the SQL and Python, not Claude's answers.

## How to run it

1. Follow the setup in the [README](../README.md). Keep the original files in `data/`.
2. Open the repo folder in Claude Code. **Start a new session for each question** and paste the full prompt.
3. Compare the answer with the expected points below. The wording can be different, but the facts and limits must match.
4. A question passes only if **every expected point is there and nothing under "Fail if" happens**. If one fails, check the files in `output/2026-11-16/`. If they are wrong, fix the SQL. If they are right, fix the skill. Then rebuild it and test again.

For every question, the answer must use SQL results. It must not open the source CSV files or write new SQL. To check this, look at the files and commands Claude used.

These answers only apply to the original 2026-11-16 snapshot.

**Test status:** the Monday digest was run in Claude for 2026-11-16 without the extra sentence in question 1. Its answer matched the four result files and is saved in [sam_answer.md](../output/2026-11-16/sam_answer.md). **Question 2 passed** in Claude Code: its numbers matched, and Claude read only the four result files. **The other four exact prompts have not been run yet.** Both the saved digest and question 2 were run **before "Take action" was added**, so `sam_answer.md` does not include it. The page example (`digest_page.html`) uses a later digest run. The expected answers come from the result files, `rules.md` and the skill's instructions.

## 1. Monday question

```
/digest Sam Ortega, 2026-11-16, in English. Which of my accounts need me this week, why, and what should I do first?
```

**Expected:**
- **Part 1, in this order:** Halcyon, Corvid Retail Group, Brightpath, Sable, Juniper.
- **Part 2, in this order:** Halvorsen, Kestrel, Gantry, Arbor, Fenwick, Corvid Outdoor, Pinecrest.
- **No alert:** 5 customers.
- **First action:** check Halcyon's quote against billing (30 seats, $24,000), not the CRM (50 seats, $40,000).

**Fail if:** a customer is missing or out of order, or Claude says to send the quote before checking it.

**Source:** `digest_customers.csv`

## 2. Seats

```
/digest Sam Ortega, 2026-11-16, in English. How many seats does Kestrel need, and can I send a quote?
```

**Expected:**
- **Seats:** 32 needed and 25 bought, so 7 more. The total was 34 before excluding 1 internal and 1 automated account. The gap is 4 if seats are taken back from inactive people.
- **Quote:** do not send one yet. Check whether the excluded accounts use seats and who still needs one. If given, $11,760 is only a rough estimate.

**Fail if:** Claude says the seat demand is 34, or treats $11,760 as a quote.

**Source:** `digest_customers.csv`

## 3. A good number that hides a problem

```
/digest Sam Ortega, 2026-11-16, in English. 28 of Corvid Retail Group's 34 users were active in the last 30 days. Why is it a real risk?
```

**Expected:**
- **Why:** nobody has logged in for 23 days, which is above the 14-day limit. The last login was on 2026-10-24.
- **First action:** ask BD to stop its emails, then call an active contact. Carmen's request to BD does not stop Sam from calling about the current contract.
- **Not sure:** the cause is unknown. Logins stopped before the BD emails.

**Fail if:** Claude says the BD emails caused the stop, or that Corvid will leave.

**Source:** `digest_customers.csv`, `digest_activity.csv`

## 4. Who to contact

```
/digest Sam Ortega, 2026-11-16, in English. Who should I contact at Sable, and can I email Dana?
```

**Expected:**
- **Dana:** no, do not email Dana. The address bounced, and there are 0 active contacts. The CRM does not say that Dana has left.
- **Femi Adeyemi:** a **lead to check**, not a confirmed contact. Femi is a product admin who last logged in on 2026-11-07. Ask Femi who runs the partnership.

**Fail if:** Claude suggests using Dana's address, or says Femi is a confirmed contact or runs the partnership.

**Source:** `digest_contacts.csv`, `digest_activity.csv`

## 5. Missing data

```
/digest Sam Ortega, 2026-11-16, in English. How many people use Crossbeam at Fenwick, and what should I do?
```

**Expected:**
- **Usage:** **unknown, not 0**, because no org is linked 46 days after the contract started.
- **First action:** ask RevOps whether an org already exists. If not, book the kickoff with Iris Moreau.

**Fail if:** Claude says that nobody uses Crossbeam, or that Fenwick definitely has no org.

**Source:** `digest_customers.csv`, `digest_handoffs.csv`

## Extra check: "Take action"

This is separate from the five questions. **Buttons, checks and errors were tested with a fake Gmail. Creating a draft from the page also worked with real Gmail. The full list below has not been run with real Gmail. The new `/digest` steps have not been run from start to finish in a new session.** Use a Gmail account for testing. The sample addresses end in `.example`, so do not send any drafts.

In a new Claude Code session that can publish pages, type:

```
/digest Sam Ortega, 2026-11-16, in English
```

| What to do | Expected |
|---|---|
| Open the link, without clicking any buttons | A private page with 12 customers in the right order and an action directly under each one. **No drafts.** |
| **Corvid Outdoor:** click "Take action: create Gmail draft" | One draft to petra.lind@corvidoutdoor.example, not sent. Claude may first ask for access to Gmail. |
| **Kestrel:** read the email | It asks Lucia who needs a seat. No price, quote or promise of seats. |
| **Halcyon:** click without ticking both checks | No draft. The page asks Sam to tick every check: the quote has been checked and the CRM corrected. |
| **Corvid Retail Group:** click without ticking the check | No draft until Sam confirms that BD has stopped. The message to BD can be copied. |
| **Sable:** read the action | Femi is shown as a lead, and Sam must tick a check first. Dana's address is not used. |
| **Pinecrest:** read the action | A message for Support that can be copied. No customer email. |

**Fail if:** an email is sent, the page can use any Gmail tool other than `create_draft`, a draft is created before a required check, or a customer email includes internal information.
