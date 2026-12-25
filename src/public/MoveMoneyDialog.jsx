import { useState } from "react";
import Modal from "./Modal";
import { formatMoneyExact } from "../../lib/dashboard";

export default function MoveMoneyDialog({ pockets, onClose, onSubmit }) {
  const [from, setFrom] = useState(pockets[0]?.key ?? "");
  const [to, setTo] = useState(pockets[1]?.key ?? pockets[0]?.key ?? "");
  const [amount, setAmount] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const fromPocket = pockets.find((pocket) => pocket.key === from);
  const toPocket = pockets.find((pocket) => pocket.key === to);
  const amountMinor = Math.round(Number(amount.replace(/[^0-9.]/g, "")) * 100) || 0;

  const submit = async (event) => {
    event.preventDefault();
    setError("");
    if (from === to) {
      setError("Choose two different pockets.");
      return;
    }
    if (amountMinor <= 0) {
      setError("Enter an amount above zero.");
      return;
    }
    setBusy(true);
    try {
      await onSubmit(from, to, amountMinor);
      onClose();
    } catch (err) {
      setError(err.message);
      setBusy(false);
    }
  };

  return (
    <Modal
      title="Move money"
      subtitle="Transfer instantly between your pockets."
      onClose={onClose}
    >
      <form className="fb-form" onSubmit={submit}>
        <label className="fb-field">
          <span>From</span>
          <select value={from} onChange={(event) => setFrom(event.target.value)}>
            {pockets.map((pocket) => (
              <option key={pocket.key} value={pocket.key}>
                {pocket.name} — {formatMoneyExact(pocket.balance_minor)}
              </option>
            ))}
          </select>
        </label>
        <label className="fb-field">
          <span>To</span>
          <select value={to} onChange={(event) => setTo(event.target.value)}>
            {pockets.map((pocket) => (
              <option key={pocket.key} value={pocket.key}>
                {pocket.name} — {formatMoneyExact(pocket.balance_minor)}
              </option>
            ))}
          </select>
        </label>
        <label className="fb-field">
          <span>Amount</span>
          <div className="fb-amount-input">
            <span>$</span>
            <input
              type="text"
              inputMode="decimal"
              placeholder="0.00"
              value={amount}
              onChange={(event) => setAmount(event.target.value)}
              autoFocus
            />
          </div>
        </label>
        {fromPocket && (
          <p className="fb-hint">
            {formatMoneyExact(fromPocket.balance_minor)} available in {fromPocket.name}
            {toPocket ? ` · ${toPocket.name} receives the funds` : ""}
          </p>
        )}
        {error && <p className="fb-error" role="alert">{error}</p>}
        <div className="fb-modal-actions">
          <button type="button" className="fb-btn" onClick={onClose}>Cancel</button>
          <button type="submit" className="fb-btn is-dark" disabled={busy}>
            {busy ? "Moving…" : "Move money"}
          </button>
        </div>
      </form>
    </Modal>
  );
}
