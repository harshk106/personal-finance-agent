import type { Metadata } from "next";
import Link from "next/link";

export const metadata: Metadata = { title: "User guide · Personal Finance AI" };

// Keep in step with docs/USER_GUIDE.md.
const SECTIONS = [
  {
    title: "1. Create an account",
    points: [
      "Enter your email and a password of at least 10 characters.",
      "There is no password reset yet, so keep the password somewhere safe.",
    ],
  },
  {
    title: "2. Prepare your statement",
    points: [
      "Download it from your bank as Excel (.xlsx or .xls) or CSV.",
      "It needs a date column (day before month), a description column, and either withdrawal and deposit columns or one amount column with minus signs, Dr/Cr or a type column.",
      "PDF does not work, and files must not be password protected. If an .xls file is rejected, open it in Excel and save it as .xlsx.",
    ],
  },
  {
    title: "3. Upload it",
    points: [
      "Choose Upload statement, pick the file, say whether it is from a bank account or a credit card, then Import.",
      "A statement can cover one month, a year or everything to date. Uploading the same or an overlapping statement does not count anything twice.",
      "All bank statements go into one list. If two different banks have rows with the same date, amount, description and reference, only one is counted.",
      "Rows that cannot be read are listed with their row number and the reason.",
      "Your file is read once and not stored. The transactions in it are saved. Never enter a PIN, OTP or banking password.",
    ],
  },
  {
    title: "4. Read your dashboard",
    points: [
      "Look at one month, a financial year (April to March) or all time.",
      "Overview starts with the month's salary and splits it into Spent, Invested and Left over. Saved is salary minus spending.",
      "Salary is what your statement shows as salary in that month. If it shows none, the monthly in-hand salary you add is used.",
      "Paid at month end? In Salary settings, tick Paid at month end, for the next month: salary received from the 20th onwards then counts for the following month.",
      "Set Stays the same until to see the salary expected in the coming months. After that month the entered amount is no longer used.",
      "Where it was spent lists each category with its share of salary. Select one to see its payments.",
      "Each month against salary compares months; select a month to open it. Savings in bank now is your latest balance, from your statement or entered by you.",
      "Add expense records spending that is not in a statement, such as cash or a payment you want to note straight away. Choose how you paid; a category is suggested if you leave it blank.",
      "Cash taken out at an ATM is already counted as spending. Tick From cash I took out at an ATM and the entry is listed but not counted again.",
      "If an expense you added later appears in an uploaded statement, you are asked to merge them so it is counted once. The statement row keeps your category and note.",
      "Sort them by payee, on Overview when some transactions have no category, lists uncategorised payees biggest first. One choice sorts every transaction from that payee, now and in later uploads. Suggest categories with AI proposes one for each; nothing is saved until you accept, and the payee descriptions shown are sent to Claude.",
      "Where your salary went, on Overview, shows the salary splitting into its biggest spending categories, investments and what was left over.",
      "Ask answers questions about your own money in plain language, such as how much of a month's salary was left over. Each answer lists the lookups it is based on, and any amount that could not be matched to your records is flagged.",
      "The assistant needs an Anthropic account to work: your question and the matching figures and transaction descriptions are sent to Claude to write the answer. Clear conversation deletes what is stored.",
      "Use Transactions to search and sort payments (Added by you shows your own entries, which you can delete), and Manage for uploads, categories and remembered payees.",
      "Select a month in the chart to open it, or a category under Where it went to list its transactions.",
      "Transactions is one list that you can search, or divide into Everything, Needs category, Credit card, Investments and Income.",
      "Narrow any of these to Debit (money out) or Credit (money in).",
      "Card purchases count as spending. Paying the card bill does not count again.",
    ],
  },
  {
    title: "5. Fix categories",
    points: [
      "The app guesses a category from the description. Open Needs category and pick one from the list under a transaction; totals update straight away.",
      "With Remember my choice ticked, the same payee gets that category on their other payments you have not set by hand, and on future uploads. Manage remembered payees at the bottom.",
      "A spending category on money coming in is treated as a refund and lowers spending.",
      "Put transfers between your own accounts and card bill payments in a transfer category, so they are counted as neither income nor spending.",
      "Use the Investments category for money you invest, so it is counted as invested.",
    ],
  },
  {
    title: "6. Manage uploads and categories",
    points: [
      "Open Manage at the bottom of the dashboard to add your own categories.",
      "Picked the wrong file or type? Choose Undo next to it under Recent uploads (the 20 most recent are listed), then upload it again.",
      "Undo deletes the transactions that upload added, including category changes you made to them. If a later statement overlapped it, upload that later one again to bring back the shared rows.",
    ],
  },
  {
    title: "Not available yet",
    points: ["Adding expenses by hand, trips, recurring expenses, investment values, AI assistant, WhatsApp, PDF upload, budgets and password reset."],
  },
];

export default function GuidePage() {
  return (
    <main className="mx-auto flex w-full max-w-2xl flex-col gap-6 px-6 py-12">
      <nav className="flex gap-4 text-sm underline">
        <Link href="/">Home</Link>
        <Link href="/dashboard">Dashboard</Link>
      </nav>
      <h1 className="text-3xl font-semibold">User guide</h1>
      <p className="text-foreground/70">
        Check a few transactions against your bank statement before relying on a total.
      </p>
      {SECTIONS.map((section) => (
        <section key={section.title}>
          <h2 className="font-medium">{section.title}</h2>
          <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-foreground/80">
            {section.points.map((point) => (
              <li key={point}>{point}</li>
            ))}
          </ul>
        </section>
      ))}
    </main>
  );
}
