import { formatMoney, formatPercent } from "../../lib/dashboard";

export default function MonthSummary({ month, currency }) {
  const saved = month.saved_minor;

  return (
    <div className="smd-footer">
      <div className="smd-table-wrap">
        <table className="smd-table">
          <tbody>
            <tr>
              <th>INCOME</th>
              <td>{formatMoney(month.income_minor, currency)}</td>
            </tr>
            <tr>
              <th>SPEND</th>
              <td>{formatMoney(month.spend_minor, currency)}</td>
            </tr>
            <tr>
              <th>PERIOD</th>
              <td>
                {month.label} &middot; {month.days} days
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <div className="smd-stamp">
        <span className="smd-stamp-title">NET SAVED &middot; {month.short}</span>
        <div className="smd-stamp-body">
          <span
            className="smd-stamp-big"
            style={{ color: saved >= 0 ? "var(--smd-blue)" : "var(--smd-red)" }}
          >
            {saved >= 0 ? "+" : "\u2212"}
            {formatMoney(Math.abs(saved), currency)}
          </span>
          <span className="smd-stamp-num">{formatPercent(month.savings_rate_pct)}</span>
        </div>
      </div>
    </div>
  );
}
