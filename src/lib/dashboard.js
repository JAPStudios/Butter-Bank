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
  if (typeof value !== "string" || !/^\d{4}-\d{2}-\d{2}$/.test(value)) {
    return false;
  }
  const parsed = new Date(value + "T00:00:00.000Z");
  return !Number.isNaN(parsed.getTime()) && parsed.toISOString().slice(0, 10) === value;
}

const DIRECTIONS = ["in", "out", "transfer"];

function list(value) {
  return Array.isArray(value) ? value : [];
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
      || !DIRECTIONS.includes(item.direction)) invalid();
  }

  for (const key of ["net_worth_minor", "income_minor", "spend_minor", "saved_minor"]) {
    if (!isInteger(data.totals[key])) invalid();
  }
  if (!Number.isFinite(data.totals.savings_rate_pct)) invalid();

  // The Found-style sections are optional so an older API still renders the
  // overview; each list drops entries it cannot trust instead of failing.
  const pockets = list(data.pockets).filter((pocket) => isRecord(pocket)
    && isText(pocket.key) && isText(pocket.name)
    && isText(pocket.mask) && isText(pocket.routing)
    && isInteger(pocket.balance_minor));
  const transactions = list(data.transactions).filter((item) => isRecord(item)
    && isText(item.description) && isIsoDate(item.date)
    && isInteger(item.amount_minor) && DIRECTIONS.includes(item.direction));
  const invoices = list(data.invoices).filter((invoice) => isRecord(invoice)
    && isText(invoice.number) && isText(invoice.client)
    && isInteger(invoice.amount_minor) && isIsoDate(invoice.issued)
    && isIsoDate(invoice.due) && isText(invoice.status));
  const bills = list(data.bills).filter((bill) => isRecord(bill)
    && isText(bill.id) && isText(bill.vendor)
    && isInteger(bill.amount_minor) && isIsoDate(bill.due)
    && (bill.status === "due" || bill.status === "paid"));
  const contractors = list(data.contractors).filter((item) => isRecord(item)
    && isText(item.name) && isInteger(item.paid_minor)
    && isInteger(item.payments) && isIsoDate(item.last_paid));
  const cards = list(data.cards).filter((card) => isRecord(card)
    && isText(card.id) && isText(card.name) && isText(card.mask));
  const tax = isRecord(data.tax) && isInteger(data.tax.estimate_minor)
    ? data.tax
    : { rate_pct: 25, estimate_minor: 0, set_aside_minor: 0, profit_minor: 0, income_minor: 0, deductible_minor: 0 };

  return {
    ...data,
    business: isRecord(data.business) && isText(data.business.name)
      ? data.business
      : { name: "Your business", owner: "" },
    pockets,
    transactions,
    invoices,
    bills,
    contractors,
    cards,
    tax,
  };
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

async function postJson(path, body) {
  const response = await fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json", Accept: "application/json" },
    body: JSON.stringify(body),
  });
  if (!response.ok) {
    if (response.status === 409) {
      throw new Error("That pocket doesn't have enough money for this move.");
    }
    throw new Error("The ledger could not complete that (" + response.status + ").");
  }
  return response.json();
}

/** Move money between two pockets; amounts are integer minor units. */
export function moveMoney(from, to, amountMinor) {
  return postJson("/api/transfer", { from, to, amount_minor: amountMinor });
}

/** Pay one scheduled bill from the Primary pocket. */
export function payBill(id) {
  return postJson("/api/bills/pay", { id });
}

const moneyFormatters = new Map();

function moneyFormatter(currency, digits) {
  const key = currency + ":" + digits;
  if (!moneyFormatters.has(key)) {
    moneyFormatters.set(
      key,
      new Intl.NumberFormat("en-US", {
        style: "currency",
        currency,
        maximumFractionDigits: digits,
        minimumFractionDigits: digits,
      }),
    );
  }
  return moneyFormatters.get(key);
}

/** Ledger amounts are integer minor units (cents); the sheet shows whole units. */
export function formatMoney(minor, currency = FALLBACK_CURRENCY) {
  const value = Number(minor) || 0;
  const roundedMagnitude = Math.round(Math.abs(value) / 100);
  const rounded = roundedMagnitude === 0 ? 0 : Math.sign(value) * roundedMagnitude;
  return moneyFormatter(currency, 0).format(rounded);
}

/** Cents-precise money, the way the banking app shows every balance. */
export function formatMoneyExact(minor, currency = FALLBACK_CURRENCY) {
  const value = Number(minor) || 0;
  return moneyFormatter(currency, 2).format(value / 100);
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

export function formatDateLong(iso) {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return String(iso);
  return date.toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" });
}

export function formatRouting(routing) {
  const digits = String(routing || "").replace(/\D/g, "");
  if (digits.length !== 9) return String(routing || "");
  return digits.slice(0, 3) + " " + digits.slice(3, 6) + " " + digits.slice(6);
}

export function initials(name) {
  return String(name || "")
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0].toUpperCase())
    .join("");
}
