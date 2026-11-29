# How I used AI

This is a summary, not a full export of the session. I used Claude Code, mostly in French. The prompts below are summarized in English.

## Who did what

- **Claude** explored the files, compared options, and wrote the SQL, Python, tests, skill and first drafts of the documents, including the decision log. It ran the tests and prepared the GitHub changes.
- **I** chose between the main options, asked for simpler explanations when something was unclear, and set the main limits and priorities. I also installed DuckDB, created the repo and ran `/digest` in Claude. Claude compared that answer with the query results.
- **Claude also made smaller choices** that I did not decide one by one, such as how to handle missing data, ties and shared accounts. The choices are in [rules.md](../.claude/skills/digest/rules.md). There, "Our choice" means a rule that did not come from the brief. It does not mean that I chose every detail.

## How we worked

For most data problems, we followed the same steps: **find the problem → look at the evidence → choose → write the SQL → test it → write it down**.

| Step | What I asked for | What I decided or changed |
|---|---|---|
| **Understand the data** | Go slowly and explain the files and their links simply | I asked for each cleaning step to become a rule that could be used again. |
| **Link the data** | Compare ways to link customers and handle old ids | I chose to use valid ids first, then a single domain match that RevOps must confirm. |
| **Count seats** | Check Kestrel's two unusual accounts | I chose to use 32 and still show the original total of 34. |
| **Renewals** | Explain which date to trust | I chose the billing date and a comparison with the CRM. |
| **Usage** | Test the limits and ask simple questions so I could choose | For falling usage, I chose **50%**. Claude suggested 30%. Both gave the same alerts for this snapshot. |
| **Contacts** | Explain three unclear questions again | For Arbor, I chose to count one person, keep both emails and alert RevOps. |
| **Priorities** | Compare different lists and orders | I asked for one message with two parts, plus app usage for customers with a renewal alert. I chose "30 days, then highest ARR". |
| **Setup** | Add the alert Claude suggested | I accepted the alert and its limits. |
| **Build the assistant** | Ask whether we needed RAG, then compare ways to build it | I first thought of a plugin with a custom MCP, then chose a `/digest` skill. I also asked for today's date, the `data` folder and French by default. |
| **Go from the digest to an email** | Add a "Take action" button for each customer that creates a draft in the connected Gmail | **This was my idea.** Claude had suggested blocking Gmail drafts. In the first version, all the buttons were at the end and only put text in the message box. **I tested it, found the problem and asked for a working button under each customer.** Claude then built a private page that creates the drafts, and added required checks and limits on recipients. |
| **Publish and document** | Put the project in a public repo, then write the README and remaining documents | I created the repo. I also asked Claude to hide my email in its history and write the remaining files. |

## How the work was checked

- **Automated tests** use the original files and edited copies. They cover the rules, the command and the read-only queries on DuckDB.
- **Deliberate mistakes** were added to a copy of the project to check that the tests would fail. They did. This was done before the latest tests were added.
- **Sam's answer** was compared with the four result files, and no errors were found. It names the people to contact but gives an email address only for Femi. It also leaves out Hanne's question about adding seats mid-term. Its wording was not changed. Only the formatting was restored, and a short introduction was removed.
- **Assistant questions:** question 2 (Kestrel) passed before "Take action" was added. The other four exact prompts have not been run.
- **Page:** it was tested in a browser with a fake Gmail: required checks, a double-click, errors and phone width. Its text comes from a new `/digest` run that I pasted. Claude prepared this page's emails and messages to other teams while building it.
- **Final challenge:** I gave Claude a product-scoping skill and asked it to challenge the project. Claude tested edited data for 2026-11-23. It found that the page could allow an email when a customer's CRM account still had to be confirmed. It added required checks for links, and tests for them. It also shortened the README and noted that the owner's name does not control access. This edited data is not the real file for next week.
- **Real Gmail:** I used the page to create a draft, and it worked. The checks and errors were tested only with the fake Gmail.
- **Not tested:** the full new `/digest` process in a new session, Snowflake, and installing the skill in another person's Claude.
