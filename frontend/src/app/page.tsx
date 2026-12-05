import Link from "next/link";

import { BackendStatus } from "@/components/BackendStatus";
import { button, quietButton } from "@/components/ui";

const capabilities = [
  { title: "Track expenses", body: "See where your money goes, by category and merchant." },
  { title: "Understand cash flow", body: "Income, spending and savings, month by month." },
  { title: "Ask in plain language", body: "Answers grounded in your own transaction records." },
];

export default function Home() {
  return (
    <main className="mx-auto flex w-full max-w-4xl flex-1 flex-col justify-center gap-12 px-6 py-24">
      <section className="flex flex-col gap-6">
        <BackendStatus />
        <h1 className="text-4xl font-semibold tracking-tight sm:text-5xl">
          Personal Finance AI
        </h1>
        <p className="text-xl text-foreground/70 sm:text-2xl">
          Your money, one intelligent assistant.
        </p>
        <nav className="flex flex-wrap items-center gap-3">
          <Link href="/register" className={button}>
            Create account
          </Link>
          <Link href="/login" className={quietButton}>
            Sign in
          </Link>
          <Link href="/guide" className="text-sm underline">
            User guide
          </Link>
        </nav>
      </section>

      <section className="grid gap-4 sm:grid-cols-3">
        {capabilities.map((item) => (
          <div
            key={item.title}
            className="rounded-2xl border border-black/10 p-5 dark:border-white/15"
          >
            <h2 className="font-medium">{item.title}</h2>
            <p className="mt-2 text-sm text-foreground/70">{item.body}</p>
          </div>
        ))}
      </section>

      <p className="text-sm text-foreground/50">Private beta · invite only</p>
    </main>
  );
}
