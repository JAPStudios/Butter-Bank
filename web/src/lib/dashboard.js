const FALLBACK_CURRENCY = "USD";

export async function fetchDashboard() {
  const response = await fetch("/api/dashboard", {
    headers: { Accept: "application/json" },
  });
  if (!response.ok) {
    throw new Error(
      response.status === 503
        ? "The ledger is not ready yet. Try again in a moment."
        : `Could not read the ledger (${response.status}).`,
    );
  }
  return response.json();
}

const moneyFormatters = new Map();

function moneyFormatter(currency) {
  if (!moneyFormatters.has(currency)) {
    moneyFormatters.set(
      currency,
      new Intl.NumberFormat("en-US", {
        style: "currency",
        currency,
        maximumFractionDigits: 0,
        minimumFractionDigits: 0,
      }),
    );
  }
  return moneyFormatters.get(currency);
}

/** Ledger amounts are integer minor units (cents); the sheet shows whole units. */
export function formatMoney(minor, currency = FALLBACK_CURRENCY) {
  const value = Number(minor) || 0;
  const rounded = Math.abs(value) < 50 ? 0 : Math.round(value / 100);
  return moneyFormatter(currency).format(rounded);
}

export function formatPercent(value) {
  const number = Number(value) || 0;
  return `${number}%`;
}

export function formatDay(iso) {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return String(iso);
  return date.toLocaleDateString("en-US", { month: "short", day: "numeric" });
}
