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

/** A financial year runs April to March and is named by its starting year. */
export function financialYearOf(month: string): number {
  const [year, number] = month.split("-").map(Number);
  return number >= 4 ? year : year - 1;
}

export function financialYearMonths(year: number): string[] {
  return [4, 5, 6, 7, 8, 9, 10, 11, 12, 1, 2, 3].map(
    (number) => `${number >= 4 ? year : year + 1}-${String(number).padStart(2, "0")}`,
  );
}

/** 2026 -> "FY 2026–27" */
export function financialYearLabel(year: number): string {
  return `FY ${year}–${String(year + 1).slice(2)}`;
}

const CHANNEL = /^(upi|imps|neft|rtgs|ach|nach|pos|ecom|mmt|bil|inb)\b/i;
const JARGON = /^(upi|imps|neft|rtgs|ach|nach|pos|ecom|mmt|bil|inb|dr|cr|p2a|p2m|p2p|pay|payment)$/i;

/**
 * A readable name for a bank narration such as "UPI-RAVI SAMPLE-RAVI@BANK-1234".
 * For display only: the full description is kept and shown beside it.
 */
export function payeeTitle(description: string): string {
  let name = description.trim();
  if (CHANNEL.test(name)) {
    const part = name
      .split(/[-/]/)
      .map((piece) => piece.trim())
      .find((p) => /[a-z]{3}/i.test(p) && !p.includes("@") && !JARGON.test(p) && !/\d{5}/.test(p));
    if (part) name = part;
  }
  return name === name.toUpperCase()
    ? name.toLowerCase().replace(/\b[a-z]/g, (letter) => letter.toUpperCase())
    : name;
}
