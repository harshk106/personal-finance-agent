"use client";

import { useState, type FormEvent } from "react";

import { button, card, input, label } from "@/components/ui";
import { api, type Category, type CategoryType } from "@/lib/api";

const GROUPS: [CategoryType, string][] = [
  ["EXPENSE", "Spending"],
  ["INCOME", "Income"],
  ["TRANSFER", "Transfers"],
];

export function Categories({
  categories,
  onChanged,
}: {
  categories: Category[];
  onChanged: () => Promise<void>;
}) {
  const [error, setError] = useState("");

  async function add(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const data = new FormData(form);
    setError("");
    try {
      await api.createCategory(String(data.get("name")), data.get("type") as CategoryType);
      form.reset();
      await onChanged();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Something went wrong");
    }
  }

  return (
    <section className={card} aria-labelledby="categories-title">
      <h2 id="categories-title" className="font-medium">
        Categories
      </h2>
      <div className="mt-3 flex flex-col gap-3">
        {GROUPS.map(([type, title]) => (
          <div key={type}>
            <h3 className="text-sm text-foreground/60">{title}</h3>
            <ul className="mt-1 flex flex-wrap gap-2">
              {categories
                .filter((c) => c.category_type === type)
                .map((c) => (
                  <li
                    key={c.id}
                    className="rounded-full border border-black/10 px-3 py-1 text-sm dark:border-white/15"
                  >
                    {c.name}
                    {c.user_id && <span className="text-foreground/50"> (yours)</span>}
                  </li>
                ))}
            </ul>
          </div>
        ))}
      </div>
      <form onSubmit={add} className="mt-4 flex flex-wrap items-end gap-3">
        <label className={label}>
          New category
          <input name="name" required maxLength={50} className={input} />
        </label>
        <label className={label}>
          Counts as
          <select name="type" className={input}>
            {GROUPS.map(([type, title]) => (
              <option key={type} value={type}>
                {title}
              </option>
            ))}
          </select>
        </label>
        <button className={button}>Add category</button>
      </form>
      {error && (
        <p role="alert" className="mt-2 text-sm text-rose-600">
          {error}
        </p>
      )}
    </section>
  );
}
