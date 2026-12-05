const rupees = new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR" });
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
  "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

/** Formats a decimal string without converting it to a floating point number first. */
export function money(value: string): string {
  return rupees.format(value as Intl.StringNumericLiteral);
}

/** "2026-11" -> "Nov 2026" */
export function monthLabel(month: string): string {
  const [year, number] = month.split("-");
  return `${MONTHS[Number(number) - 1]} ${year}`;
}

/** "2026-11-05" -> "5 Nov" */
export function dayLabel(date: string): string {
  const [, number, day] = date.split("-");
  return `${Number(day)} ${MONTHS[Number(number) - 1]}`;
}
