import { formatDay, formatMoney } from "../../lib/dashboard";

export function RecentActivity({ items, currency }) {
  return (
    <div className="smd-panel smd-recent">
      <p className="smd-panel-title">
        RECENT ACTIVITY <span>{String(items.length).padStart(2, "0")}</span>
      </p>

      {items.length ? (
        <ul>
          {items.map((item, index) => (
            <li key={`${item.description}-${item.date}-${index}`}>
              <span className="smd-recent-name">{item.description}</span>
              <span className="smd-recent-date">{formatDay(item.date)}</span>
              <span
                className={`smd-recent-amt ${
                  item.direction === "in" ? "is-in" : item.direction === "out" ? "is-out" : "is-move"
                }`}
              >
                {item.direction === "in" ? "+" : item.direction === "out" ? "\u2212" : ""}
                {formatMoney(item.amount_minor, currency)}
              </span>
            </li>
          ))}
        </ul>
      ) : (
        <p className="smd-empty">No journal activity yet.</p>
      )}
    </div>
  );
}

export function AccountsPanel({ accounts, total, currency }) {
  return (
    <div className="smd-panel smd-accounts">
      <p className="smd-panel-title">
        ACCOUNTS <span>{formatMoney(total, currency)}</span>
      </p>

      {accounts.length ? (
        <ul>
          {accounts.map((account) => (
            <li key={account.type}>
              <span className="smd-acct-name">{account.name}</span>
              <span className={`smd-acct-bal${account.balance_minor < 0 ? " is-neg" : ""}`}>
                {account.balance_minor < 0 ? "\u2212" : ""}
                {formatMoney(Math.abs(account.balance_minor), currency)}
              </span>
            </li>
          ))}
        </ul>
      ) : (
        <p className="smd-empty">No accounts yet.</p>
      )}
    </div>
  );
}
