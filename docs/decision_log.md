# Decision log

## 1. Arbor: two CRM records, but one person

The obvious answer was to count Priya Nair and "P. Nair" as two active contacts. Arbor would then seem to meet the two-contact rule. But in the product, P. Nair's email belongs to Priya Nair, so they are very likely the same person. A call note also says Priya is the only person driving the program (ACT-0017). The AI suggested counting either one person or two. I chose to count one, **keep both emails and alert RevOps**. The assistant now flags that Arbor needs a second contact, and only RevOps can merge the records.

## 2. Corvid: a good 30-day number hid a problem

The obvious answer was that Corvid Retail Group was healthy: 28 of 34 people had been active in the last 30 days. But nobody had logged in for 23 days. The 30-day total still counted activity from before the stop, and the CRM's flag only starts after 45 days. I asked the AI to test different limits, then chose three separate usage alerts. For stopped usage, I agreed with its 14-day suggestion. A 30-day limit would have missed Corvid. We still do not know why logins stopped, and one snapshot cannot prove that 14 days is the best limit.

## 3. Setup problems: the AI's first ranking missed three customers

The AI's first ranking did not check for missing data sources or orgs. It left out Gantry, Pinecrest and Fenwick, even though all three seemed to have setup problems. **The AI found this mistake when it reviewed its results** and suggested a new setup alert. I accepted the alert and its limits: 60 days for a missing data source and 30 days for a missing org. If setup is the only problem, the customer stays in the less urgent part. For Pinecrest, Support must check because the customer says its CRM is connected. For Fenwick, RevOps must check because an org may exist without being linked.
