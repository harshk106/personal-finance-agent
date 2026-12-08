"use client";

import Link from "next/link";
import { useState, type FormEvent } from "react";

import { button, input, label } from "@/components/ui";
import { api } from "@/lib/api";

export function AuthForm({ mode }: { mode: "login" | "register" }) {
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const registering = mode === "register";

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const field = (name: string) => String(data.get(name) ?? "");
    setBusy(true);
    setError("");
    try {
      if (registering) {
        await api.register(
          field("email"),
          field("password"),
          field("name"),
          field("invite"),
        );
      } else {
        await api.logIn(field("email"), field("password"));
      }
      // A full page load, so nothing from an earlier session stays in memory.
      // eslint-disable-next-line @next/next/no-location-assign-relative-destination
      window.location.assign("/dashboard");
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Something went wrong");
      setBusy(false);
    }
  }

  return (
    <main className="mx-auto flex w-full max-w-sm flex-1 flex-col justify-center gap-6 px-6 py-16">
      <h1 className="text-2xl font-semibold">{registering ? "Create account" : "Sign in"}</h1>
      <form onSubmit={submit} className="flex flex-col gap-4">
        {registering && (
          <label className={label}>
            Name (optional)
            <input name="name" autoComplete="name" maxLength={200} className={input} />
          </label>
        )}
        {registering && (
          <label className={label}>
            Invite code (if you were given one)
            <input
              name="invite"
              autoComplete="off"
              autoCapitalize="none"
              maxLength={200}
              className={input}
            />
          </label>
        )}
        <label className={label}>
          Email
          <input name="email" type="email" required autoComplete="email" className={input} />
        </label>
        <label className={label}>
          Password{registering && " (at least 10 characters)"}
          <input
            name="password"
            type="password"
            required
            minLength={registering ? 10 : 1}
            maxLength={128}
            autoComplete={registering ? "new-password" : "current-password"}
            className={input}
          />
        </label>
        {error && (
          <p role="alert" className="text-sm text-rose-600">
            {error}
          </p>
        )}
        <button className={button} disabled={busy}>
          {busy ? "Please wait…" : registering ? "Create account" : "Sign in"}
        </button>
      </form>
      <p className="text-sm text-foreground/70">
        {registering ? "Already registered? " : "New here? "}
        <Link href={registering ? "/login" : "/register"} className="underline">
          {registering ? "Sign in" : "Create an account"}
        </Link>
        {" · "}
        <Link href="/guide" className="underline">
          User guide
        </Link>
      </p>
    </main>
  );
}
