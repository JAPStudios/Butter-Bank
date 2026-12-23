import { Card, PageHead } from "../components/found/ui";
import { formatMoneyExact } from "../lib/dashboard";

export default function Taxes({ data }) {
  const tax = data.tax;
  const remaining = Math.max(0, tax.estimate_minor - tax.set_aside_minor);
  const covered = tax.estimate_minor > 0
    ? Math.min(100, Math.round((tax.set_aside_minor / tax.estimate_minor) * 100))
    : 100;

  return (
    <>
      <PageHead
        title="Taxes"
        subtitle="Real-time tax estimates and write-off tracking, updated as money moves."
      />

      <div className="fb-grid">
        <Card
          title="Estimated taxes"
          subtitle={`${tax.rate_pct}% of profit over the last 12 months`}
          className="fb-col-7"
        >
          <p className="fb-hero">{formatMoneyExact(tax.estimate_minor, data.currency)}</p>
          <div className="fb-meter is-warm" role="img" aria-label={`${covered}% set aside`}>
            <span style={{ width: `${covered}%` }} />
          </div>
          <p className="fb-foot">
            {formatMoneyExact(tax.set_aside_minor, data.currency)} set aside ·{" "}
            {formatMoneyExact(remaining, data.currency)} still to cover
          </p>
        </Card>

        <Card title="Schedule C snapshot" className="fb-col-5">
          <table className="fb-plain">
            <tbody>
              <tr>
                <th>Gross income</th>
                <td>{formatMoneyExact(tax.income_minor, data.currency)}</td>
              </tr>
              <tr>
                <th>Deductible expenses</th>
                <td>{formatMoneyExact(tax.deductible_minor, data.currency)}</td>
              </tr>
              <tr>
                <th>Net profit</th>
                <td className="fb-strong">{formatMoneyExact(tax.profit_minor, data.currency)}</td>
              </tr>
              <tr>
                <th>Estimated tax</th>
                <td>{formatMoneyExact(tax.estimate_minor, data.currency)}</td>
              </tr>
            </tbody>
          </table>
        </Card>
      </div>

      <Card title="Write-offs by category" subtitle="Everything the ledger already tracks as deductible">
        <ul className="fb-bars">
          {[...data.months[data.months.length - 1].categories]
            .filter((category) => category.spend_minor > 0)
            .sort((a, b) => b.spend_minor - a.spend_minor)
            .map((category) => {
              const monthSpend = data.months[data.months.length - 1].spend_minor || 1;
              return (
                <li key={category.key}>
                  <span className="fb-bar-label">{category.label}</span>
                  <span className="fb-bar">
                    <span
                      className={`fb-bar-fill is-${category.key}`}
                      style={{ width: `${Math.round((category.spend_minor / monthSpend) * 100)}%` }}
                    />
                  </span>
                  <span className="fb-bar-amount">{formatMoneyExact(category.spend_minor, data.currency)}</span>
                </li>
              );
            })}
        </ul>
        <p className="fb-foot">
          Butter doesn&rsquo;t provide legal or tax advice. Estimates use {tax.rate_pct}% of profit from your
          own ledger.
        </p>
      </Card>
    </>
  );
}
