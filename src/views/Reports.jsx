import { useState } from "react";
import Icon from "../components/found/Icons";
import { Card, EmptyState, PageHead } from "../components/found/ui";
import { formatMoneyExact } from "../lib/dashboard";

export default function Reports({ data }) {
  const [selected, setSelected] = useState(data.months.length - 1);
  const month = data.months[selected];
  const max = Math.max(...data.months.map((item) => Math.max(item.income_minor, item.spend_minor)), 1);
  const categories = [...month.categories]
    .filter((category) => category.spend_minor > 0)
    .sort((a, b) => b.spend_minor - a.spend_minor);

  return (
    <>
      <PageHead
        title="Reports"
        subtitle="Profit and loss, income and expenses — updated as money moves."
      >
        <label className="fb-select">
          <Icon name="calendar" size={15} />
          <select
            value={selected}
            onChange={(event) => setSelected(Number(event.target.value))}
            aria-label="Report month"
          >
            {data.months.map((item, index) => (
              <option key={item.key} value={index}>{item.label}</option>
            ))}
          </select>
        </label>
      </PageHead>

      <div className="fb-kpis">
        <Card className="fb-kpi">
          <span className="fb-label">Income</span>
          <b className="is-pos">{formatMoneyExact(month.income_minor, data.currency)}</b>
          <span className="fb-foot">{month.label}</span>
        </Card>
        <Card className="fb-kpi">
          <span className="fb-label">Expenses</span>
          <b>{formatMoneyExact(month.spend_minor, data.currency)}</b>
          <span className="fb-foot">{categories.length} categories</span>
        </Card>
        <Card className="fb-kpi">
          <span className="fb-label">Net profit</span>
          <b className={month.saved_minor >= 0 ? "is-pos" : "is-neg"}>
            {formatMoneyExact(month.saved_minor, data.currency)}
          </b>
          <span className="fb-foot">{month.savings_rate_pct}% savings rate</span>
        </Card>
      </div>

      <Card title="Income and expenses" subtitle="Last 12 months" className="fb-mb">
        <div className="fb-chart" role="img" aria-label="Income and expenses by month">
          {data.months.map((item, index) => (
            <button
              key={item.key}
              type="button"
              className={`fb-chart-col${index === selected ? " is-active" : ""}`}
              onClick={() => setSelected(index)}
              aria-label={`${item.label}: in ${formatMoneyExact(item.income_minor, data.currency)}, out ${formatMoneyExact(item.spend_minor, data.currency)}`}
            >
              <span className="fb-chart-bars">
                <span
                  className="fb-chart-bar is-in"
                  style={{ height: `${Math.max(2, Math.round((item.income_minor / max) * 100))}%` }}
                />
                <span
                  className="fb-chart-bar is-out"
                  style={{ height: `${Math.max(2, Math.round((item.spend_minor / max) * 100))}%` }}
                />
              </span>
              <span className="fb-chart-label">{item.short}</span>
            </button>
          ))}
        </div>
        <div className="fb-legend">
          <span><i className="is-in" /> Money in</span>
          <span><i className="is-out" /> Money out</span>
        </div>
      </Card>

      <section className="fb-card fb-card--flush">
        <div className="fb-card-head fb-card-head--pad">
          <div>
            <h2>Profit &amp; loss</h2>
            <p className="fb-card-sub">{month.label} · {month.days} days</p>
          </div>
          <span className="fb-strong">{formatMoneyExact(month.saved_minor, data.currency)} net</span>
        </div>
        {categories.length ? (
          <table className="fb-table">
            <thead>
              <tr>
                <th>Category</th>
                <th>Share of spend</th>
                <th className="is-right">Amount</th>
              </tr>
            </thead>
            <tbody>
              {categories.map((category) => (
                <tr key={category.key}>
                  <td className="fb-strong">{category.label}</td>
                  <td>
                    <span className="fb-bar">
                      <span
                        className={`fb-bar-fill is-${category.key}`}
                        style={{ width: `${Math.round((category.spend_minor / (month.spend_minor || 1)) * 100)}%` }}
                      />
                    </span>
                  </td>
                  <td className="is-right fb-strong">
                    {formatMoneyExact(category.spend_minor, data.currency)}
                  </td>
                </tr>
              ))}
              <tr className="is-total">
                <td>Total expenses</td>
                <td />
                <td className="is-right">{formatMoneyExact(month.spend_minor, data.currency)}</td>
              </tr>
            </tbody>
          </table>
        ) : (
          <EmptyState>No expenses recorded for {month.label}.</EmptyState>
        )}
      </section>
    </>
  );
}
