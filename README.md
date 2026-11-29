# Monday digest for Account Managers

Every Monday, Sam asks: **"Which of my accounts need me this week, why, and what should I do first?"** The `/digest` Claude skill answers. **SQL calculates and ranks. Claude explains and suggests the first action**, using four small result files, not the source tables. All sample data is fictional.

**Answer for 2026-11-16:** 5 real risks, 7 less urgent alerts, 5 customers with no alert. **First: check Halcyon's renewal quote** (billing has 30 seats, the CRM has 50). → [Sam's full answer](output/2026-11-16/sam_answer.md)

## Run it

You need Python 3 and Claude Code (tested on macOS, Python 3.12). From this folder:

```bash
python3 -m venv .venv && .venv/bin/python -m pip install -r requirements.txt
.venv/bin/python run.py --data data --date 2026-11-16 --owner "Sam Ortega"   # rebuild everything
.venv/bin/python tests/run_all.py                                            # keep the original files in data/
```

Results are saved in `output/<date>/`. `customer_overview.csv` has **one row per customer**. To get Sam's answer, open this folder in Claude Code and type:

```
/digest Sam Ortega, 2026-11-16, in English
```

**Next week:** put the six files in a new folder, then type `/digest Sam Ortega, 2026-11-23, folder next_week, in English`. The defaults are today's date, `data` and French, so **always give the date with a saved snapshot**.

**Take action:** if Claude can publish pages, it creates a private page with an action under each customer: a Gmail draft, a message for another team, or both. Required checks come first, and **the page cannot send or read emails**. Otherwise, Sam can ask in the chat, where these limits are only instructions. *Buttons, checks and errors were tested with a fake Gmail. Creating a draft also worked with real Gmail.* Using real customer data on claude.ai needs approval.

**In production (not tested):** Sam uploads [digest.zip](dist/digest.zip) in Claude's Skills settings and uses the read-only SQL connector. The zip does not work with CSV files alone. After changing the SQL or skill, run `.venv/bin/python build_skill.py`.

## Main rules ([all rules and their SQL](.claude/skills/digest/rules.md))

- **Customers:** keep every active subscription. RevOps confirms links found by domain.
- **Seats:** billing gives seats bought. Demand = accepted + pending invites + requests, without Crossbeam or automated accounts. We also show the total before exclusions.
- **Usage:** stopped (14 days), falling (50% and at least 2 users over 3 full months) or never started (60 days). These limits are our choices, not proof that a customer will leave.
- **Order:** real risks, then less urgent alerts. In each part: renewals due in 30 days or less, then highest ARR.
- **Unknown is never 0.** Calls and emails never change the ranking.

## Who else could use it, and what comes next

**BD first:** a separate list already finds active companies missing from the CRM and billing, such as [Vantor Logistics](output/2026-11-16/bd_leads.csv). BD still needs its own skill and ranking. RevOps and Support are covered in the [recommendations](docs/recommendations.md).

**Next:** (1) test on Snowflake, control who can see what, and stop if data is out of date; (2) replace the four long queries with views; (3) run every Monday and compare alerts with real renewals.

**More:** [skill](.claude/skills/digest) · [SQL](sql) · [results](output/2026-11-16) · [architecture](docs/architecture.md) · [test questions](tests/assistant_questions.md) · [decision log](docs/decision_log.md) · [how AI was used](docs/ai_usage.md)
