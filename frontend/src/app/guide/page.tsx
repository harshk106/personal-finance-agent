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
    title: "2. Add a bank account or card",
    points: [
      "On the dashboard, give the account a name and choose its type. Pick Credit card for card statements.",
      "You may add the last 4 digits. Never enter your full account number, PIN, OTP or banking password.",
    ],
  },
  {
    title: "3. Prepare your statement",
    points: [
      "Download it from your bank as Excel (.xlsx) or CSV.",
      "It needs a date column (day before month), a description column, and either withdrawal and deposit columns or one amount column with minus signs, Dr/Cr or a type column.",
      "PDF and old .xls files do not work. Save .xls files as .xlsx, without a password.",
    ],
  },
  {
    title: "4. Upload it",
    points: [
      "Choose the right account and the file, then Upload.",
      "Picked the wrong account? Choose Undo next to the file under Recent uploads (the 20 most recent are listed), then upload it again.",
      "Undo deletes the transactions that upload added, including category changes you made to them. If a later statement overlapped it, upload that later one again to bring back the shared rows.",
      "Uploading the same or an overlapping statement does not count anything twice.",
      "Rows that cannot be read are listed with their row number and the reason.",
      "Your file is read once and not stored. The transactions in it are saved.",
    ],
  },
  {
    title: "5. Read your dashboard",
    points: [
      "Pick a month to see income, spending and savings (income minus spending).",
      "Charts show income against spending by month, and spending by category.",
    ],
  },
  {
    title: "6. Fix categories",
    points: [
      "The app guesses a category from the description. Change any that are wrong, and totals update straight away.",
      "A spending category on money coming in is treated as a refund and lowers spending.",
      "Put transfers between your own accounts, card bill payments and investments in a transfer category, so they are counted as neither income nor spending.",
      "You can add your own categories at the bottom of the dashboard.",
    ],
  },
  {
    title: "Not available yet",
    points: ["AI assistant, WhatsApp, PDF upload, budgets and password reset."],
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
