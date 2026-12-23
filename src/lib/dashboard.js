const FALLBACK_CURRENCY = "USD";

function isRecord(value) {
  return value !== null && typeof value === "object" && !Array.isArray(value);
}

function isText(value) {
  return typeof value === "string" && value.trim().length > 0;
}

function isInteger(value) {
  return Number.isSafeInteger(value);
}

function isFiniteOrNull(value) {
  return value === null || (typeof value === "number" && Number.isFinite(value));
}

function isIsoDate(value) {
  if (typeof value !== "string" || !/^\\d{4}-\\d{2}-\\d{2}$/.test(value)) {
    return false;
  }
  const parsed = new Date(value + "T00:00:00.000Z");
  return !Number.isNaN(parsed.getTime()) && parsed.toISOString().slice(0, 10) === value;
}

function validateDashboard(data) {
  const invalid = () => {
    throw new Error("The ledger returned an invalid dashboard response.");
  };
  if (!isRecord(data)
    || typeof data.has_activity !== "boolean"
    || !/^[A-Z]{3}$/.test(data.currency || "")
    || !isInteger(data.decimals) || data.decimals < 0 || data.decimals > 9
    || !isText(data.as_of) || Number.isNaN(Date.parse(data.as_of))
    || !Array.isArray(data.months) || data.months.length !== 12
    || !Array.isArray(data.accounts)
    || !Array.isArray(data.recent)
    || !isRecord(data.totals)) invalid();

  const monthKeys = new Set();
  for (const month of data.months) {
    if (!isRecord(month)
      || !/^\d{4}-(0[1-9]|1[0-2])$/.test(month.key || "")
      || monthKeys.has(month.key)
      || !isText(month.short) || !isText(month.label)
      || !isInteger(month.days) || month.days < 28 || month.days > 31
      || !isInteger(month.net_worth_minor)
      || !isFiniteOrNull(month.delta_pct)
      || !isInteger(month.income_minor)
      || !isInteger(month.spend_minor)
      || !isInteger(month.saved_minor)
      || !Number.isFinite(month.savings_rate_pct)
      || !Array.isArray(month.categories)) invalid();
    monthKeys.add(month.key);
    for (const category of month.categories) {
      if (!isRecord(category) || !isText(category.key)
        || !isText(category.label) || !isInteger(category.spend_minor)) invalid();
    }
  }

  for (const account of data.accounts) {
    if (!isRecord(account) || !isText(account.name)
      || !isText(account.type) || !isInteger(account.balance_minor)) invalid();
  }

  for (const item of data.recent) {
    if (!isRecord(item) || !isText(item.description)
      || !isIsoDate(item.date) || !isInteger(item.amount_minor)
      || item.amount_minor < 0
      || !["in", "out", "transfer"].includes(item.direction)) invalid();
  }

  for (const key of ["net_worth_minor", "income_minor", "spend_minor", "saved_minor"]) {
    if (!isInteger(data.totals[key])) invalid();
  }
  if (!Number.isFinite(data.totals.savings_rate_pct)) invalid();
  return data;
}

export async function fetchDashboard() {
  const response = await fetch("/api/dashboard", {
    headers: { Accept: "application/json" },
  });
  if (!response.ok) {
    throw new Error(
      response.status === 503
        ? "The ledger is not ready yet. Try again in a moment."
        : "Could not read the ledger (" + response.status + ").",
    );
  }
  let data;
  try {
    data = await response.json();
  } catch {
    throw new Error("The ledger returned an invalid dashboard response.");
  }
  return validateDashboard(data);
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
  const roundedMagnitude = Math.round(Math.abs(value) / 100);
  const rounded = roundedMagnitude === 0 ? 0 : Math.sign(value) * roundedMagnitude;
  return moneyFormatter(currency).format(rounded);
}

export function formatPercent(value) {
  const number = Number(value) || 0;
  return String(number) + "%";
}

export function formatDay(iso) {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return String(iso);
  return date.toLocaleDateString("en-US", { month: "short", day: "numeric" });
}
