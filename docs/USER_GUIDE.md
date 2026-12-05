# User guide

Personal Finance AI shows where your money goes, using the statements you upload.

This is an early beta. There is no AI assistant, WhatsApp, PDF upload or budgets yet.

## 1. Create an account

Choose **Create an account**, enter your email and a password of at least 10 characters. There is no password reset yet, so keep the password somewhere safe.

## 2. Add a bank account or card

On the dashboard, give the account a name and choose its type. You may add the last 4 digits to tell accounts apart. **Never enter your full account number, PIN, OTP or banking password.**

Pick **Credit card** for card statements. It changes how money coming in is read.

## 3. Download your statement

In your bank's website or app, download the statement as **Excel (.xlsx)** or **CSV**. The file needs:

- a date column, with the day before the month (05/11/2026 is 5 November)
- a description or narration column
- either separate **withdrawal** and **deposit** columns, or one **amount** column with minus signs, Dr/Cr, or a type column

Old `.xls` files and PDFs do not work. Open an `.xls` file in Excel and save it as `.xlsx`. Password-protected files must be saved without the password first.

To try the app without real data, download the sample statement from the upload box.

## 4. Upload it

Choose the account and the file, then **Upload**. The app tells you how many rows were:

- **imported**: new transactions
- **already imported**: skipped, so uploading the same or an overlapping statement does not count anything twice
- **not readable**: listed with the row number and the reason

Check that you picked the right account. If you picked the wrong one, choose **Undo** next to the file under **Recent uploads**, then upload it again. The 20 most recent uploads are listed.

Undo deletes the transactions that upload added, including category changes you made to them. If a later statement overlapped it, upload that later statement again to bring back the shared rows.

Your file is read once and not stored. The transactions in it are saved.

## 5. Read your dashboard

Pick a month to see:

- **Income, Spending and Savings** (income minus spending)
- **Income and spending by month**, as a chart. Select a month's bars to open it, or choose **Show as table**.
- **Spending by category** for that month
- every **transaction** in that month

## 6. Categories

The app guesses a category from the description. It will sometimes be wrong or leave a transaction **Uncategorised**. Change it in the list next to the transaction, and the totals update straight away.

How categories count:

| Kind | Effect |
|---|---|
| Spending | Counts as spending. On money coming in, it is treated as a refund and lowers spending. |
| Income | Counts as income. |
| Transfers | Counts as neither. |

**Move money between your own accounts, credit card bill payments and investments into a transfer category.** Otherwise they are counted as spending or income. For example, paying a card bill and also uploading the card statement would count the same purchases twice.

You can add your own categories at the bottom of the dashboard.

## 7. Compare with your statement

Before relying on a total, check a few transactions against your bank statement.
