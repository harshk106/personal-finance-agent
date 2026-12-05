/** A decorative initial, so rows can be told apart at a glance. */
export function Avatar({ name }: { name: string }) {
  return (
    <span
      aria-hidden="true"
      className="flex h-9 w-9 flex-none items-center justify-center rounded-full bg-accent-soft text-sm font-bold text-accent-text"
    >
      {name.match(/[a-z0-9]/i)?.[0]?.toUpperCase() ?? "?"}
    </span>
  );
}
