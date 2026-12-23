import assert from "node:assert/strict";
import test from "node:test";

import { fetchDashboard, formatMoney } from "../src/lib/dashboard.js";

test("formatMoney rounds negative and positive minor units symmetrically", () => {
  assert.equal(formatMoney(50), "$1");
  assert.equal(formatMoney(-50), "-$1");
  assert.equal(formatMoney(49), "$0");
  assert.equal(formatMoney(-49), "$0");
});

test("fetchDashboard rejects impossible ISO calendar dates", async () => {
  const originalFetch = globalThis.fetch;
  const months = Array.from({ length: 12 }, (_, index) => ({
    key: `2026-${String(index + 1).padStart(2, "0")}`,
    short: "JAN",
    label: "JAN 2026",
    days: 31,
    net_worth_minor: 0,
    delta_pct: null,
    income_minor: 0,
    spend_minor: 0,
    saved_minor: 0,
    savings_rate_pct: 0,
    categories: [],
  }));
  const payload = {
    has_activity: false,
    currency: "USD",
    decimals: 2,
    as_of: "2026-12-23T00:00:00.000Z",
    months,
    accounts: [],
    recent: [{
      description: "Invalid date fixture",
      date: "2026-02-31",
      amount_minor: 100,
      direction: "out",
    }],
    totals: {
      net_worth_minor: 0,
      income_minor: 0,
      spend_minor: 0,
      saved_minor: 0,
      savings_rate_pct: 0,
    },
  };
  globalThis.fetch = async () => ({
    ok: true,
    json: async () => payload,
  });
  try {
    await assert.rejects(fetchDashboard(), /invalid dashboard response/);
  } finally {
    globalThis.fetch = originalFetch;
  }
});
