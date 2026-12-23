import Icon from "../components/found/Icons";
import { Card, EmptyState, PageHead, Pill } from "../components/found/ui";
import { formatDateLong, formatMoneyExact } from "../lib/dashboard";

export default function Contractors({ data }) {
  const totalPaid = data.contractors.reduce((sum, person) => sum + person.paid_minor, 0);
  const payments = data.contractors.reduce((sum, person) => sum + person.payments, 0);

  return (
    <>
      <PageHead
        title="Contractors"
        subtitle="Free contractor management: pay your team, collect W-9s and e-file 1099-NECs."
      />

      <div className="fb-kpis">
        <Card className="fb-kpi">
          <span className="fb-label">Paid to contractors</span>
          <b>{formatMoneyExact(totalPaid, data.currency)}</b>
          <span className="fb-foot">{payments} payments</span>
        </Card>
        <Card className="fb-kpi">
          <span className="fb-label">Contractors</span>
          <b>{data.contractors.length}</b>
          <span className="fb-foot">Active this year</span>
        </Card>
        <Card className="fb-kpi">
          <span className="fb-label">W-9s on file</span>
          <b>{data.contractors.filter((person) => person.w9_on_file).length}</b>
          <span className="fb-foot">Ready for 1099 season</span>
        </Card>
      </div>

      <section className="fb-card fb-card--flush">
        {data.contractors.length ? (
          <table className="fb-table">
            <thead>
              <tr>
                <th>Contractor</th>
                <th>Payments</th>
                <th>Last paid</th>
                <th>W-9</th>
                <th className="is-right">Total paid</th>
              </tr>
            </thead>
            <tbody>
              {data.contractors.map((person) => (
                <tr key={person.name}>
                  <td>
                    <span className="fb-avatar">{person.name.slice(0, 1)}</span>
                    <span className="fb-strong">{person.name}</span>
                  </td>
                  <td className="fb-muted">{person.payments}</td>
                  <td className="fb-muted">{formatDateLong(person.last_paid)}</td>
                  <td>
                    <Pill tone={person.w9_on_file ? "paid" : "warm"}>
                      {person.w9_on_file ? (
                        <>
                          <Icon name="check" size={12} /> On file
                        </>
                      ) : (
                        "Missing"
                      )}
                    </Pill>
                  </td>
                  <td className="is-right fb-strong">
                    {formatMoneyExact(person.paid_minor, data.currency)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        ) : (
          <EmptyState>No contractor payments recorded yet.</EmptyState>
        )}
      </section>
    </>
  );
}
