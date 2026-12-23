import { useState } from "react";
import Icon from "../components/found/Icons";
import Modal from "../components/found/Modal";
import { Card, EmptyState, PageHead, Pill } from "../components/found/ui";
import { formatDateLong, formatDay, formatMoneyExact } from "../lib/dashboard";

export default function Payments({ data, onPayBill }) {
  const [confirm, setConfirm] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const dueBills = data.bills.filter((bill) => bill.status === "due");
  const paidBills = data.bills.filter((bill) => bill.status === "paid");
  const dueTotal = dueBills.reduce((sum, bill) => sum + bill.amount_minor, 0);
  const history = data.transactions.filter((item) => item.direction === "out").slice(0, 12);

  const pay = async () => {
    setBusy(true);
    setError("");
    try {
      await onPayBill(confirm.id);
      setConfirm(null);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      <PageHead
        title="Payments"
        subtitle="Money in and money out, minus the busywork. Bills pay straight from your Primary pocket."
      />

      <div className="fb-kpis">
        <Card className="fb-kpi">
          <span className="fb-label">Due now</span>
          <b>{formatMoneyExact(dueTotal, data.currency)}</b>
          <span className="fb-foot">{dueBills.length} bills scheduled</span>
        </Card>
        <Card className="fb-kpi">
          <span className="fb-label">Paid this period</span>
          <b>{formatMoneyExact(paidBills.reduce((sum, bill) => sum + bill.amount_minor, 0), data.currency)}</b>
          <span className="fb-foot">{paidBills.length} bills settled</span>
        </Card>
        <Card className="fb-kpi">
          <span className="fb-label">Primary available</span>
          <b>
            {formatMoneyExact(
              data.pockets.find((pocket) => pocket.key === "checking")?.balance_minor ?? 0,
              data.currency,
            )}
          </b>
          <span className="fb-foot">Source pocket for bill payments</span>
        </Card>
      </div>

      <Card title="Bills to pay" subtitle="Recurring vendors on your schedule" className="fb-mb">
        {data.bills.length ? (
          <ul className="fb-rows">
            {data.bills.map((bill) => (
              <li key={bill.id}>
                <div>
                  <span className="fb-strong">{bill.vendor}</span>
                  <span className="fb-row-sub">
                    {bill.category_label} · due {formatDateLong(bill.due)}
                  </span>
                </div>
                <div className="fb-right fb-inline">
                  <span className="fb-strong">{formatMoneyExact(bill.amount_minor, data.currency)}</span>
                  {bill.status === "paid" ? (
                    <Pill tone="paid">
                      <Icon name="check" size={12} /> Paid
                    </Pill>
                  ) : (
                    <button type="button" className="fb-btn is-dark is-sm" onClick={() => setConfirm(bill)}>
                      Pay bill
                    </button>
                  )}
                </div>
              </li>
            ))}
          </ul>
        ) : (
          <EmptyState>No bills scheduled.</EmptyState>
        )}
      </Card>

      <Card title="Payment history" subtitle="Recent money out">
        {history.length ? (
          <ul className="fb-activity">
            {history.map((item) => (
              <li key={item.id}>
                <span className="fb-activity-name">{item.description}</span>
                <span className="fb-muted">{formatDay(item.date)}</span>
                <span className="fb-amt is-out">
                  −{formatMoneyExact(item.amount_minor, data.currency)}
                </span>
              </li>
            ))}
          </ul>
        ) : (
          <EmptyState>No payments recorded yet.</EmptyState>
        )}
      </Card>

      {confirm && (
        <Modal
          title="Pay this bill?"
          subtitle={`${confirm.vendor} · ${formatMoneyExact(confirm.amount_minor, data.currency)}`}
          onClose={() => setConfirm(null)}
        >
          <p className="fb-modal-text">
            {formatMoneyExact(confirm.amount_minor, data.currency)} will leave your Primary pocket now and post
            to {confirm.category_label} in the ledger.
          </p>
          {error && <p className="fb-error" role="alert">{error}</p>}
          <div className="fb-modal-actions">
            <button type="button" className="fb-btn" onClick={() => setConfirm(null)}>Cancel</button>
            <button type="button" className="fb-btn is-dark" onClick={pay} disabled={busy}>
              {busy ? "Paying…" : "Pay bill"}
            </button>
          </div>
        </Modal>
      )}
    </>
  );
}
