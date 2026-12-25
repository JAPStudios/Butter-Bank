import { useMemo, useState } from "react";
import Icon from "../components/found/Icons";
import { EmptyState, PageHead, Pill } from "../components/found/ui";
import { formatDay, formatMoneyExact } from "../lib/dashboard";

const DIRECTION_SIGN = { in: "+", out: "−", transfer: "" };

export default function Transactions({ data }) {
  const [query, setQuery] = useState("");
  const [category, setCategory] = useState("all");

  const categories = useMemo(() => {
    const map = new Map();
    data.transactions.forEach((item) => {
      if (item.category) map.set(item.category, item.category_label);
    });
    return [...map.entries()].sort((a, b) => a[1].localeCompare(b[1]));
  }, [data.transactions]);

  const rows = useMemo(() => {
    const needle = query.trim().toLowerCase();
    return data.transactions.filter((item) => {
      const matchesCategory = category === "all" || item.category === category;
      const matchesQuery = !needle
        || item.description.toLowerCase().includes(needle)
        || item.category_label.toLowerCase().includes(needle)
        || item.pocket.toLowerCase().includes(needle);
      return matchesCategory && matchesQuery;
    });
  }, [data.transactions, query, category]);

  return (
    <>
      <PageHead
        title="Transactions"
        subtitle={`${data.transactions.length} postings from the ledger, newest first`}
      />

      <div className="fb-toolbar">
        <label className="fb-search">
          <Icon name="search" size={16} />
          <input
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="Search vendors, pockets or categories"
            aria-label="Search transactions"
          />
        </label>
        <div className="fb-filters" role="group" aria-label="Filter by category">
          <button
            type="button"
            className={category === "all" ? "is-active" : ""}
            onClick={() => setCategory("all")}
          >
            All
          </button>
          {categories.map(([key, label]) => (
            <button
              key={key}
              type="button"
              className={category === key ? "is-active" : ""}
              onClick={() => setCategory(key)}
            >
              {label}
            </button>
          ))}
        </div>
      </div>

      <section className="fb-card fb-card--flush">
        {rows.length ? (
          <table className="fb-table">
            <thead>
              <tr>
                <th>Description</th>
                <th>Category</th>
                <th>Pocket</th>
                <th>Date</th>
                <th className="is-right">Amount</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((item) => (
                <tr key={item.id}>
                  <td>
                    <span className="fb-strong">{item.description}</span>
                    {item.destination && (
                      <span className="fb-row-sub">{item.pocket} → {item.destination}</span>
                    )}
                  </td>
                  <td>
                    <Pill tone={item.category ? "sage" : "neutral"}>{item.category_label}</Pill>
                  </td>
                  <td className="fb-muted">{item.pocket || "—"}</td>
                  <td className="fb-muted">{formatDay(item.date)}</td>
                  <td className={`is-right fb-strong fb-amt is-${item.direction}`}>
                    {DIRECTION_SIGN[item.direction]}
                    {formatMoneyExact(item.amount_minor, data.currency)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        ) : (
          <EmptyState>No transactions match that search.</EmptyState>
        )}
        <p className="fb-table-foot">
          Showing {rows.length} of {data.transactions.length} transactions
        </p>
      </section>
    </>
  );
}
