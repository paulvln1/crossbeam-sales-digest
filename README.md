# Monday digest for Account Managers

Every Monday, Sam asks: **"Which of my accounts need me this week, why, and what should I do first?"**

This repo contains a Claude skill, `/digest`, that answers in one message. **SQL calculates and ranks. Claude explains the results and suggests the first action.** Claude reads four small result files, not the source tables. All sample data is fictional.

**Answer for 2026-11-16:** 5 real risks, 7 less urgent alerts and 5 customers with no alert. **First: check Halcyon's renewal quote.** Billing says 30 seats, but the CRM says 50. → [Sam's full answer](output/2026-11-16/sam_answer.md)

## Run it

You need Python 3 and Claude Code. Tested on macOS with Python 3.12. From the repo folder:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

**Ask Claude:** open this folder in Claude Code and type:

```
/digest Sam Ortega, 2026-11-16, in English
```

The defaults are today's date, the `data` folder and French. **Always give the date with a saved snapshot.** For next week, put the six files in a new folder and type `/digest Sam Ortega, 2026-11-23, folder next_week, in English`.

**Rebuild the results without Claude.** This one command uses the folder and date you choose:

```bash
.venv/bin/python run.py --data data --date 2026-11-16 --owner "Sam Ortega"
```

The results are saved in `output/<date>/`. `customer_overview.csv` is the clean table, with **one row per customer**.

**Run the tests** (they use the original files in `data/`, so keep them there):

```bash
.venv/bin/python tests/run_all.py
```

**In production,** Sam would upload [digest.zip](dist/digest.zip) in Claude's Skills settings and use Crossbeam's read-only SQL connector. **This setup and the Snowflake queries have not been tested.** The zip does not work with the CSV files alone. After changing the SQL or the skill, run `.venv/bin/python build_skill.py`.

## Main rules

All rules, and the SQL file for each one, are in [rules.md](.claude/skills/digest/rules.md).

- **Customers:** every active billing subscription stays in the table, even if a link is missing. Links found by domain must be confirmed by RevOps.
- **Seats:** billing gives the seats bought. Demand = accepted + pending invites + requests, without Crossbeam or automated accounts. The total before these exclusions is also shown.
- **Usage:** three alerts: stopped (14 days), falling (50% and at least 2 users over 3 full months) and never started (60 days). These limits are our choices, not proof that a customer will leave.
- **Priorities:** real risks come first, then less urgent alerts. In each part, renewals due in 30 days or less come first, followed by the highest ARR.
- **Unknown is never 0.** Calls and emails add context but never change the ranking.

## Who else could use it

**BD is first.** The tool already finds companies that use Crossbeam but are not in the CRM or billing. This week, it finds [Vantor Logistics](output/2026-11-16/bd_leads.csv). BD would need its own skill and ranking. [Recommendations](docs/recommendations.md) also covers RevOps and Support.

## What comes next

1. Test the queries on Snowflake, starting with the month columns. Stop the digest if the tables are out of date.
2. Create Snowflake views, so Claude sends four short queries instead of four of about 36,000–42,000 characters.
3. Send the digest automatically every Monday, then compare the alerts with real renewals to adjust the limits.

## Where to find everything

| What | Where |
|---|---|
| Skill and rules | [.claude/skills/digest](.claude/skills/digest) |
| SQL and results | [sql](sql), [output/2026-11-16](output/2026-11-16) |
| Architecture | [docs/architecture.md](docs/architecture.md) |
| Assistant test | [tests/assistant_questions.md](tests/assistant_questions.md) |
| Recommendations | [docs/recommendations.md](docs/recommendations.md) |
| Decision log | [docs/decision_log.md](docs/decision_log.md) |
| How AI was used | [docs/ai_usage.md](docs/ai_usage.md) |
