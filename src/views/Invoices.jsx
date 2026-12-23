import { Card, EmptyState, PageHead, Pill } from "../components/found/ui";
import { formatDateLong, formatMoneyExact } from "../lib/dashboard";

export default function Invoices({ data }) {
  const paidTotal = data.invoices.reduce((sum, invoice) => sum + invoice.amount_minor, 0);
  const outstanding = data.invoices
    .filter((invoice) => invoice.status !== "paid")
    .reduce((sum, invoice) => sum + invoice.amount_minor, 0);
  const average = data.invoices.length ? Math.round(paidTotal / data.invoices.length) : 0;

  return (
    <>
      <PageHead
        title="Invoices"
        subtitle="Unlimited invoices with custom templates, paid straight into your Primary pocket."
      />

      <div className="fb-kpis">
        <Card className="fb-kpi">
          <span className="fb-label">Paid</span>
          <b>{formatMoneyExact(paidTotal, data.currency)}</b>
          <span className="fb-foot">{data.invoices.length} invoices</span>
        </Card>
        <Card className="fb-kpi">
          <span className="fb-label">Outstanding</span>
          <b>{formatMoneyExact(outstanding, data.currency)}</b>
          <span className="fb-foot">Nothing overdue</span>
        </Card>
        <Card className="fb-kpi">
          <span className="fb-label">Average invoice</span>
          <b>{formatMoneyExact(average, data.currency)}</b>
          <span className="fb-foot">Net 30 terms</span>
        </Card>
      </div>

      <section className="fb-card fb-card--flush">
        {data.invoices.length ? (
          <table className="fb-table">
            <thead>
              <tr>
                <th>Invoice</th>
                <th>Client</th>
                <th>Issued</th>
                <th>Due</th>
                <th>Status</th>
                <th className="is-right">Amount</th>
              </tr>
            </thead>
            <tbody>
              {data.invoices.map((invoice) => (
                <tr key={`${invoice.number}-${invoice.issued}`}>
                  <td className="fb-strong">#{invoice.number}</td>
                  <td>{invoice.client}</td>
                  <td className="fb-muted">{formatDateLong(invoice.issued)}</td>
                  <td className="fb-muted">{formatDateLong(invoice.due)}</td>
                  <td>
                    <Pill tone={invoice.status === "paid" ? "paid" : "warm"}>
                      {invoice.status === "paid" ? "Paid" : "Due"}
                    </Pill>
                  </td>
                  <td className="is-right fb-strong">
                    {formatMoneyExact(invoice.amount_minor, data.currency)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        ) : (
          <EmptyState>No invoices yet. Invoice payments appear here as they land.</EmptyState>
        )}
      </section>
    </>
  );
}
