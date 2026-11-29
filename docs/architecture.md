# Architecture

```mermaid
flowchart LR
    A["Data<br/>6 CSV files (local)<br/>or Snowflake tables (production)"] --> B["Rules in SQL<br/>link, count, flag, rank"]
    R["rules.md<br/>the same rules in plain language"] -.-> B
    B --> C["4 small results<br/>customers, contacts,<br/>activity, handoffs"]
    C --> D["Skill: /digest<br/>explain and suggest"]
    R -.-> D
    D --> P["Private page<br/>one action under each customer"]
    C -- "numbers, recipients, checks" --> P
    P --> E["Sam decides and acts"]
    E -- "click, after any checks" --> G["Gmail draft<br/>checked and sent by Sam"]
    B --> F["Separate list for BD"]
```

| Layer | What it contains | Why |
|---|---|---|
| **Data** | Facts from the CRM, billing and product. They are never changed. | Each fact has a clear source. |
| **Rules (SQL)** | Links, counts, alerts and ranking. Limits such as "14 days" are written here, not in the prompt. `rules.md` explains them. | The same data gives the same numbers and order. Each rule can be read and tested. |
| **Skill** | How to run the queries, the message format, the first action for each reason, and the limits on contacts, quotes and Gmail drafts. | Claude explains the results, but is told not to calculate or re-rank them. |
| **Page** | A fixed page and a script that adds the numbers and recipients. The script refuses contacts that are not allowed and adds the required checks it can find in the data, such as checking Halcyon's quote. If a link must be confirmed and could affect the email, RevOps must confirm it first. Claude adds any others. | Claude cannot choose another recipient or remove the script's checks. The page's only Gmail permission is to create a draft. |
| **Person** | Sam chooses what to do. RevOps corrects records. | The page creates a draft only when Sam clicks. It cannot send emails or change records. |

## Which source we trust

| Fact | Source | What to watch for |
|---|---|---|
| Customers, price and seats bought | Billing | The CRM may not include later changes (Halcyon). |
| Renewal date | Billing, compared with the CRM | The end of the billing period may not be the end of the contract. |
| Account owner | CRM | It may be missing, so customers with no owner stay visible. |
| Usage, partners and seat demand | Product | The CRM may link to an old org (Marlowe). Another org on the same domain is shown separately (Quillon). |
| Contacts | CRM, checked against emails and the product | There may be bounced emails (Sable) or duplicates (Arbor). Product admins are only leads. |
| Context | Calls and emails | They can explain a number, but never change it. |

## Local and production

- **Local:** `run.py` loads the six files into DuckDB, runs the numbered SQL files and saves the results. The folder and date are inputs.
- **Production (designed, not tested on Snowflake):** `build_skill.py` turns the same rules into four read-only queries. No CSV export is needed. DuckDB tests show the same results as the local command for 2026-11-16 and 2026-11-23, but using DuckDB's month-column query. The Snowflake version is different and has never been run.
- **No document search (RAG):** the answer needs exact numbers. SQL also selects the few relevant calls and emails.

**Limits:** the skill tells Claude not to change the SQL, numbers or order, but nothing technically blocks it. **The page is different:** it has permission only to create Gmail drafts, so it cannot send or read emails. If Sam uses the chat instead, this limit is only an instruction to Claude. The script blocks some internal information in emails, such as ids and amounts, but Sam must still read every draft. **The account owner's name only filters the results. It does not control access:** someone could enter another name. In production, Snowflake must limit what each person can see. The local command warns if the data looks out of date. The Snowflake queries do not check this yet.
