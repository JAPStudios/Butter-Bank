import { formatMoneyExact } from "./dashboard";

const money = (minor) => formatMoneyExact(minor);

export const SUGGESTIONS = [
  "What's my balance?",
  "How much did I spend this month?",
  "What's my tax estimate?",
  "Which bills are due?",
  "Who have I paid this month?",
];

/**
 * Answer a business question from the ledger payload itself, so every figure
 * the assistant quotes matches what the rest of the app shows.
 */
export function answerQuestion(question, data) {
  const text = String(question || "").trim();
  const q = text.toLowerCase();
  const month = data.months[data.months.length - 1];
  const pockets = data.pockets;
  const total = pockets.reduce((sum, pocket) => sum + pocket.balance_minor, 0);
  const categories = [...month.categories].filter((item) => item.spend_minor > 0);
  const top = categories.slice().sort((a, b) => b.spend_minor - a.spend_minor)[0];
  const dueBills = data.bills.filter((bill) => bill.status === "due");
  const pocketList = pockets.map((pocket) => `${pocket.name} ${money(pocket.balance_minor)}`).join(", ");

  if (!text) {
    return "Ask me about your balance, spending, invoices, bills, contractors or taxes.";
  }

  if (/balance|pocket|cash|how much money/.test(q)) {
    return `Your total balance is ${money(total)} across ${pockets.length} pockets: ${pocketList}. This month you brought in ${money(month.income_minor)} and spent ${money(month.spend_minor)}.`;
  }

  if (/tax/.test(q)) {
    return `On ${money(data.tax.profit_minor)} of profit over the last 12 months, I estimate ${money(data.tax.estimate_minor)} in taxes at ${data.tax.rate_pct}%. You have ${money(data.tax.set_aside_minor)} set aside in the Taxes pocket.`;
  }

  if (/bill|due|owe/.test(q)) {
    if (!dueBills.length) return "No bills are due right now.";
    const list = dueBills
      .map((bill) => `${bill.vendor} ${money(bill.amount_minor)} due ${bill.due}`)
      .join("; ");
    return `${dueBills.length} bill${dueBills.length === 1 ? "" : "s"} to pay: ${list}. Open Payments to pay one from your Primary pocket.`;
  }

  if (/invoice|client/.test(q)) {
    const paid = data.invoices.reduce((sum, invoice) => sum + invoice.amount_minor, 0);
    const latest = data.invoices[0];
    return `You have ${data.invoices.length} paid invoices totalling ${money(paid)}${latest ? `; the latest is #${latest.number} for ${latest.client} at ${money(latest.amount_minor)}` : ""}.`;
  }

  if (/contractor/.test(q)) {
    if (!data.contractors.length) return "No contractor payments recorded yet.";
    const list = data.contractors
      .map((person) => `${person.name} ${money(person.paid_minor)} over ${person.payments} payments`)
      .join("; ");
    return `Contractor payments so far: ${list}. W-9s are on file for all of them.`;
  }

  if (/food|grocer|dining|coffee|restaurant/.test(q)) {
    const food = month.categories.find((category) => category.key === "food");
    if (!food || !food.spend_minor) return `No food spending recorded for ${month.label}.`;
    const share = month.spend_minor ? Math.round((food.spend_minor / month.spend_minor) * 100) : 0;
    return `You spent ${money(food.spend_minor)} on food in ${month.label}, ${share}% of your ${money(month.spend_minor)} total spend.`;
  }

  if (/spend|expense|spent|cost/.test(q)) {
    const breakdown = categories
      .sort((a, b) => b.spend_minor - a.spend_minor)
      .slice(0, 3)
      .map((category) => `${category.label} ${money(category.spend_minor)}`)
      .join(", ");
    return `You spent ${money(month.spend_minor)} in ${month.label}${top ? `, led by ${top.label} at ${money(top.spend_minor)}` : ""}. Largest categories: ${breakdown || "none yet"}.`;
  }

  if (/income|earn|revenue|made|profit|save/.test(q)) {
    return `In ${month.label} you brought in ${money(month.income_minor)}, spent ${money(month.spend_minor)}, and kept ${money(month.saved_minor)} — a ${month.savings_rate_pct}% savings rate.`;
  }

  if (/transaction|activity|recent|paid/.test(q)) {
    const latest = data.transactions.slice(0, 3)
      .map((item) => `${item.description} ${money(item.amount_minor)}`)
      .join("; ");
    return `Your latest activity: ${latest || "no transactions yet"}.`;
  }

  return `Here's where things stand: ${money(total)} across your pockets, ${money(month.income_minor)} in and ${money(month.spend_minor)} out in ${month.label}, and ${money(data.tax.estimate_minor)} estimated for taxes.`;
}
