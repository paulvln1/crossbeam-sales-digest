# Rules

This is the only rules file. Each rule names the SQL file that applies it, in the project's `sql/` folder. The skill's queries in `queries/` are generated from those files.

**Where each rule comes from:**
- **Brief** = given by Crossbeam.
- **Our choice** = a decision we made where the brief gives no rule.

## For every rule

- Start from every active billing subscription (**Brief**: this defines a customer). No customer is removed, even if a link or value is missing.
- Never change the source data. Only RevOps merges or relinks records (**Brief**).
- Unknown is never 0.
- The snapshot date is given for each run. It is not stored in the rules.
- The lists and thresholds in the `00_*.sql` files can be changed there. Other limits are in the SQL file named by the rule.

## 1. Link a subscription to its CRM account
`01_link_subscription_to_account.sql`, `00_public_domains.sql` (**Our choice**)

1. Use the billing id if it leads to a live Customer account. If the domains differ, keep the link and flag it.
2. If the id is empty or unknown, compare the billing domain with the websites and contact email domains of live Customer accounts. Ignore public domains, such as gmail.com, and accounts already linked by a valid id.
3. One match gives a **provisional** link that RevOps must confirm. With no match or several, do not choose.
4. If the id leads to a deleted or non-Customer account, flag it and do not look for another account.
5. Flag an account shared by several subscriptions.

## 2. Link a customer to its org
`02_link_subscription_to_org.sql`, `03_list_other_orgs.sql` (**Our choice**)

1. Use the CRM org id if that org is verified and not dormant. If the domains differ, keep the link and flag it.
2. Otherwise, use the website or billing domain to look for a verified org that is not dormant. If no CRM account is linked, use only the billing domain. Ignore public domains and orgs already linked by a usable id.
3. One match gives a **provisional** link. With no match or several, do not choose a new org. A verified but dormant org is kept and flagged if it has no clear replacement.
4. If the account link is provisional, so is the org link. Low usage never changes a link.
5. Show other orgs on the same domain separately. **Never add their users to the main org.** Flag an org shared by several subscriptions.

## 3. Seats
`04_classify_users.sql`, `05_seat_demand.sql`, `00_internal_domains.sql`, `00_technical_words.sql`

1. Seats bought and price come from billing. Seat demand = accepted + pending invites + seat requests (**Brief**).
2. Do not count users with a Crossbeam email domain. Do not count an automated account if **both** its name and the exact part of its email before the @ contain a technical word, such as "integration". With only one of these signs, or a login every day, count the account and flag it (**Our choice**).
3. Always show the total before these exclusions. Check whether the excluded accounts use seats before sending a quote.
4. Also show the gap if seats were taken back from people with no login in 90 days. Missing login data does not mean inactive.
5. The extra ARR uses today's average price per seat. It is a rough estimate, not a quote.
6. If there is no org or user data, demand is unknown. If an org is shared, do not calculate a gap. Flag duplicate emails. Flag unknown statuses and do not count them.

## 4. Renewal date
`06_renewal_dates.sql`

1. The renewal window is the 90 days before the renewal date (**Brief**). We include day 0 and day 90.
2. Use the billing date and compare it with the CRM date. This is an assumption: the billing period may not end on the same day as the contract (**Our choice**).
3. If the dates differ, keep the billing date, show both and flag them to RevOps. Alert Sam if **either** date is in the window.
4. If the billing date is missing, use the CRM date as **provisional**. If both are missing, the date is unknown.
5. If the date has passed but the subscription is active, keep the customer, alert Sam and flag it to RevOps.
6. Days 91 to 97 are only shown as "enters the window within 7 days". This is not an alert.

## 5. Usage
`07_usage_signals.sql`, `00_usage_thresholds.sql` (**Our choice**: there is no official definition of low usage)

| Alert | When |
|---|---|
| **Stopped** | People have logged in before, but nobody has for at least **14 days** |
| **Falling** | Monthly active users fell by at least **50%**, and by at least **2 users**, between the first and last of the latest 3 full months |
| **Never started** | Nobody has ever logged in, and the org is at least **60 days** old |

- A customer can have several alerts. An alert is a warning sign, not proof that they will leave.
- Login checks count only people with accepted seats, after the rule 3 exclusions. Monthly active users come straight from the product and may include excluded accounts. Never compare the two.
- Ignore a month that is not finished: it could look like a drop.
- If needed data is missing or contradictory, the alert is unknown unless other data gives a clear answer.

## 6. Contacts
`08_classify_contacts.sql`, `09_contact_coverage.sql`, `10_contact_leads.sql`

1. Never contact someone who left or whose email bounced. Each customer needs at least 2 active contacts (**Brief**).
2. If any CRM record says a person left, do not contact them. If an email or left status is missing, do not count that contact (**Our choice**).
3. Count people, not records. Records are one person if they share an email. They are also one person if their names are similar **and** the product confirms the match. Keep every email and flag the duplicate to RevOps. If the match is not confirmed, count 2 people and flag it (**Our choice**).
4. If an active contact's email domain differs from both the billing and org domains, still count the person but confirm the address first. If there is no org domain, compare only with billing. This does not catch a new address on the same domain (**Our choice**).
5. If a customer has fewer than 2 active contacts, show product admins who are not CRM contacts as **leads to check**. Include admins who have never logged in. **Never count leads as contacts.** Do not suggest anyone whose email bounced or is marked as left, or who has the same name as a contact who left that customer (**Our choice**).
6. Flag contacts whose email is also on another live CRM account (**Our choice**).

## 7. Priorities
`12_customer_overview.sql` (one row per customer), `13_weekly_priorities.sql`, `14_renewal_usage.sql` (**Our choice**)

**Part 1: real risks.** A customer is in part 1 if at least one of these is true:
- It has a renewal alert **and** another problem: a usage alert, fewer than 2 active contacts, different CRM and billing values (seats or ARR), or a renewal date that is overdue or must be confirmed.
- Usage has stopped.
- It has no active contact.

**Part 2: less urgent.** Any other alert, including a setup alert (rule 8), different CRM and billing values, or more seats needed than bought.

**Part 0: no alert.** This does not prove that everything is fine. Missing data is flagged.

**Order in each part:**
1. Renewals in **30 days or less** and overdue renewals, starting with the most overdue, then the closest.
2. Everyone else, from highest to lowest ARR. Ties are sorted by id, so the order is always the same.

If the CRM date is also in the window and is sooner, it is used for the order. The date shown does not change. Each account owner has their own ranking. App usage is shown for every customer with a renewal alert, but does not change the order.

A renewal in 30 days or less with no other problem stays in part 2, at the top with the other urgent renewals.

## 8. Setup
`11_setup_alerts.sql`, `00_setup_thresholds.sql` (**Our choice**)

- **No data source:** at least 1 partner is connected, but no data source is, and the org is at least **60 days** old.
- **No linked org:** the contract started at least **30 days** ago, but no org is linked. An org may still exist, so RevOps must check. The contract date comes from the CRM and may be out of date. It is not used if several subscriptions share the account.
- A setup alert does not count as "another problem" for part 1.

## 9. Calls, emails and handoffs
`15_digest_customers.sql`, `16_digest_contacts.sql`, `17_digest_activity.sql`, `18_digest_handoffs.sql` (**Our choice**)

1. Calls and emails explain the numbers. **They never change a number, part or order.**
2. Match them by account id. If the account is missing or is not one of our customers, use the contact email, but only if it belongs to one customer.
3. Show the latest 5 for each customer, up to 365 days old in parts 1 and 2, and up to 60 days old in part 0.
4. Hide the emails of CRM contacts who left, bounced or have missing data.
5. Flag these to RevOps: links to confirm, shared accounts or orgs, other orgs, different CRM and billing values, date problems, contact problems and calls without an account. Flag to BD any outbound email from the last 30 days sent to a customer contact but logged on another account.

## 10. Leads for BD
`19_bd_leads.sql` (**Our choice**)

This separate list is not part of Sam's digest.

1. Show verified, non-dormant orgs with at least 1 monthly active user in the latest full month.
2. Leave out an org if its id is on a live CRM account or it is a customer's main org. Also leave it out if its domain is in billing (any status), or in a live CRM account or its contacts. Public and Crossbeam domains are left out too.
3. Missing domain, dormant status or latest usage is unknown, so the org is left out. A deleted CRM record does not rule out a lead.
4. A lead shows product usage, not a wish to buy. The query finds only exact domain matches, so BD must check for other names or domains before contacting anyone.
