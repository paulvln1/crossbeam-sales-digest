# Recommendations for 2026-11-16

The numbers come from the [query results](../output/2026-11-16/). Call and email details show their activity id.

## What Sam should do first

Sam's full list is in [the assistant's answer](../output/2026-11-16/sam_answer.md). These are the five real risks, in order:

1. **Halcyon ($24,000, renews in 14 days):** check the quote against billing: 30 seats, not 50. RevOps corrects the CRM before Sam sends the quote.
2. **Corvid Retail Group ($72,000):** ask BD to stop its emails, then call Carmen Velasco to ask what changed. Nobody has logged in for 23 days. We do not know why, but logins stopped before the BD emails.
3. **Brightpath ($36,000, renews in 34 days):** ask Gwen Ashby whether the program is still paused. Then prepare an honest value conversation with Rafael Ibarra before early December. Monthly active users fell 11 → 7 → 4.
4. **Sable ($30,000):** there is no active contact. Ask Femi Adeyemi, a lead to check, who runs the partnership. Never use Dana Okafor's bounced address.
5. **Juniper ($7,500, renews in 50 days):** nobody has ever logged in. Offer Eva Sorensen a launch session and ask for a second contact.

**Do not send a seat quote to Kestrel or Halvorsen yet.** Check who still needs a seat. For Kestrel, also check whether the two excluded accounts use seats.

## What to pass on

| Team | What to do |
|---|---|
| **BD** | **Today:** stop the emails to Carmen Velasco and Ian Whitlock at Corvid Retail Group, a current customer (ACT-0010, ACT-0011, ACT-0012). **Then:** look at Vantor Logistics (ORG-1030). It is not in the CRM or billing. Its monthly active users grew 4 → 7 → 9, and 5 of its 6 partners have overlaps. This shows usage, not a wish to buy. Check for other company names or domains first. |
| **RevOps** | **First:** correct Halcyon's CRM values. Then check the links for Marlowe (ORG-1041), Tessel (ACC-005, ORG-1005 and call ACT-0008) and Ostrava (ORG-1010). Find out whether Fenwick has an org and who owns Quillon's ORG-1031. Review the contacts at Arbor (possible merge of CON-1401 and CON-1402), Corvid (CON-0601 and CON-0602), Sable (CON-1301) and Tessel (CON-0501). |
| **Support** | Check Pinecrest's data source. The customer says its CRM is connected, but the product shows no data source (ACT-0020). |

RevOps could also review the CRM's 45-day login flag. It misses Juniper, where nobody has ever logged in. At 23 days, it is too early to catch Corvid.

## What to fix or build next

1. **Make it safe for production:** test Snowflake, starting with the month columns, and stop the digest if the tables are out of date. Ask how often each table is updated.
2. **Make it simpler:** ask the data team to create views, so Claude sends four short queries. This makes it faster and reduces the risk of copying a query incorrectly.
3. **Make it automatic:** send the digest every Monday. Sam still approves every action.
4. **Check the limits:** compare the alerts with real renewals, changes in usage and Sam's feedback. The limits are based on one small snapshot.

## Which other teams could use it

| Team | What they would ask | What would change |
|---|---|---|
| **BD (first choice)** | "Which active companies are new to us, and who should we *not* contact?" | **Built:** a [list of companies to check](../sql/19_bd_leads.sql). **To build:** a BD skill, a ranking, and a check that blocks emails to current customers. |
| **RevOps** | "Which links or records should we check first?" | Show every owner's customers, sort by impact and track what has been fixed. RevOps still approves every change. |
| **Support** | "Which customers may be stuck?" | Use the setup and usage alerts. Order them by setup problem instead of renewal date and ARR. |

## Why we added the BD list

Sam's digest already links customers across the CRM, billing and product. Using those links in reverse finds companies that use Crossbeam but are missing from the CRM and billing. This reuses most of the work, gives another team something useful and needs no new data. It stays separate, so it never changes Sam's priorities.

We also added automated tests, because a wrong link or number could send Sam to the wrong customer.
