# User guide

Personal Finance AI shows where your money goes, using the statements you upload.

This is an early beta. You cannot yet add expenses by hand, group trips, track recurring expenses or investment values, and there is no AI assistant, WhatsApp, PDF upload or budgets.

## 1. Create an account

Choose **Create an account**, enter your email and a password of at least 10 characters. There is no password reset yet, so keep the password somewhere safe.

## 2. Download your statement

In your bank's website or app, download the statement as **Excel (.xlsx or .xls)** or **CSV**. The file needs:

- a date column, with the day before the month (05/11/2026 is 5 November)
- a description or narration column
- either separate **withdrawal** and **deposit** columns, or one **amount** column with minus signs, Dr/Cr, or a type column

PDFs do not work. Password-protected files must be saved without the password first. Some banks put a web page inside an `.xls` file; if yours is rejected, open it in Excel and save it as `.xlsx`.

To try the app without real data, download the sample statement from the upload window.

## 3. Upload it

Choose **Upload statement**, pick the file, say whether it is from a **bank account** or a **credit card**, then **Import**. A statement can cover one month, a year or everything to date; the dates are read from the file.

The app tells you how many rows were:

- **imported**: new transactions
- **already imported**: skipped, so uploading the same or an overlapping statement does not count anything twice
- **not readable**: listed with the row number and the reason

All bank statements go into one list. If two different banks have rows with the same date, amount, description and reference, only one is counted.

Your file is read once and not stored. The transactions in it are saved. **Never enter a PIN, OTP or banking password.**

## 4. Read your dashboard

Look at one **month**, a **financial year** (April to March) or **all time**.

- **Overview** starts with the month's **salary** and splits it into **Spent**, **Invested** and **Left over** (salary minus spending minus investments). **Saved** is salary minus spending.
- Salary is what your statement shows as salary in that month. If it shows none, the monthly in-hand salary you add with **Add salary** is used. If your salary is not recognised, open **Transactions**, choose **Credit**, and set that payment's category to **Salary**.
- Paid at month end? Under **Salary settings**, tick **Paid at month end, for the next month**: salary received from the 20th onwards then counts for the following month, so pay received at the end of November is December's salary.
- Set **Stays the same until** to see the salary expected in the coming months. After that month the entered amount is no longer used. Months where your statement shows a salary always use the statement.
- **Where it was spent** lists each category with its share of salary. Select one to see its payments.
- **Each month against salary** compares months; select a month to open it.
- **Savings in bank now** is your latest balance: read from your statement if it has a balance column (upload it again if you imported it before this feature), or entered by you. With several banks, enter the total yourself.
- **Add expense** records spending that is not in a statement, such as cash. Choose how you paid; leave the category blank for a suggestion.
- Cash taken out at an ATM already counts as spending. Tick **From cash I took out at an ATM** and the entry is listed but not counted again.
- If an expense you added later appears in an uploaded statement, you are asked to **merge** them so it is counted once. The statement row keeps your category and note.
- **Sort them by payee** (on Overview, when some transactions have no category) lists uncategorised payees biggest first. One choice sorts every transaction from that payee, now and in later uploads. **Suggest categories with AI** proposes a category for each; nothing is saved until you accept, and the payee descriptions shown are sent to Claude.
- **Where your salary went** on Overview shows the salary splitting into its biggest spending categories, investments and what was left over.
- **Ask** answers questions about your own money in plain language, for example how much of a month's salary was left over. Each answer lists the lookups it is based on, and any amount that could not be matched to your records is flagged.
- The assistant needs an Anthropic account to work. Your question and the matching figures and transaction descriptions are sent to Claude to write the answer. **Clear conversation** deletes what is stored.
- **Transactions** holds the full list, and **Manage** holds uploads, categories and remembered payees.
- **Month by month** chart. Select a month to open it, or choose **Show as table**.
- **Where it went**: bank and cash against credit card, and spending by category. Select a category to list its transactions.
- **All activity**: one list you can search, or divide into **Everything**, **Needs category**, **Credit card**, **Investments** and **Income**. Narrow any of these to **Debit** (money out) or **Credit** (money in)

Card purchases count as spending. Paying the card bill does not count again.

## 5. Categories

The app guesses a category from the description. It will sometimes be wrong or leave a transaction **Uncategorised**. Open **Needs category** and pick one from the list under the transaction; the totals update straight away.

With **Remember my choice for the same payee** ticked, the same category goes to that payee's other payments (money in and out are kept apart) that you have not set by hand, and to future uploads. A payee is recognised by UPI ID, or otherwise by the words in the description. To stop, forget the payee under **Manage**.

How categories count:

| Kind | Effect |
|---|---|
| Spending | Counts as spending. On money coming in, it is treated as a refund and lowers spending. |
| Income | Counts as income. |
| Transfers | Counts as neither. |

**Move money between your own accounts, credit card bill payments and investments into a transfer category.** Otherwise they are counted as spending or income. For example, paying a card bill and also uploading the card statement would count the same purchases twice.

Use the **Investments** category for money you invest, so it is counted as invested.

To add your own categories, open **Manage** at the bottom of the dashboard.

## 6. Undo an upload

Picked the wrong file or type? Open **Manage**, choose **Undo** next to the file under **Recent uploads**, then upload it again. The 20 most recent uploads are listed.

Undo deletes the transactions that upload added, including category changes you made to them. If a later statement overlapped it, upload that later statement again to bring back the shared rows.

## 7. Compare with your statement

Before relying on a total, check a few transactions against your bank statement.
