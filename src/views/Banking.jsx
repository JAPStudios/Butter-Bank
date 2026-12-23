import { Fragment, useState } from "react";
import Icon from "../components/found/Icons";
import MoveMoneyDialog from "../components/found/MoveMoneyDialog";
import { Card, EmptyState } from "../components/found/ui";
import { formatDay, formatMoneyExact, formatRouting } from "../lib/dashboard";

const DIRECTION_SIGN = { in: "+", out: "−", transfer: "" };

export default function Banking({ data, onAsk, onMoveMoney, onNavigate }) {
  const [task, setTask] = useState("");
  const [expanded, setExpanded] = useState(null);
  const [managing, setManaging] = useState(false);
  const [moveOpen, setMoveOpen] = useState(false);

  const month = data.months[data.months.length - 1];
  const total = data.pockets.reduce((sum, pocket) => sum + pocket.balance_minor, 0);
  const categories = [...month.categories]
    .filter((category) => category.spend_minor > 0)
    .sort((a, b) => b.spend_minor - a.spend_minor);
  const spendMax = categories[0]?.spend_minor || 1;
  const savingsPct = Math.max(0, Math.min(100, month.savings_rate_pct));
  const setAsidePct = data.tax.estimate_minor > 0
    ? Math.min(100, Math.round((data.tax.set_aside_minor / data.tax.estimate_minor) * 100))
    : 100;

  const submitTask = (event) => {
    event.preventDefault();
    if (!task.trim()) return;
    onAsk(task.trim());
    setTask("");
  };

  return (
    <>
      <h1 className="fb-h1">Let&rsquo;s get to work</h1>

      <form className="fb-task" onSubmit={submitTask}>
        <Icon name="search" size={17} />
        <input
          value={task}
          onChange={(event) => setTask(event.target.value)}
          placeholder="Start a task or ask anything about your business"
          aria-label="Start a task or ask anything about your business"
        />
        <button className="fb-task-send" type="submit" aria-label="Ask">
          <Icon name="arrowUp" size={16} />
        </button>
      </form>

      <div className="fb-quick">
        <button type="button" className="fb-chip" onClick={() => onNavigate("payments")}>
          <Icon name="invoices" size={16} />Pay a bill
        </button>
        <button type="button" className="fb-chip" onClick={() => setMoveOpen(true)}>
          <Icon name="payments" size={16} />Move money
        </button>
        <button type="button" className="fb-chip" onClick={() => onNavigate("invoices")}>
          <Icon name="transactions" size={16} />View invoices
        </button>
        <button type="button" className="fb-chip" onClick={() => onNavigate("transactions")}>
          <Icon name="reports" size={16} />Review transactions
        </button>
      </div>

      <section className="fb-card fb-balance">
        <div className="fb-balance-head">
          <div>
            <p className="fb-label">Total balance</p>
            <p className="fb-balance-amount">{formatMoneyExact(total, data.currency)}</p>
          </div>
          <div className="fb-balance-actions">
            <button
              type="button"
              className={`fb-btn${managing ? " is-active" : ""}`}
              onClick={() => setManaging((value) => !value)}
              aria-pressed={managing}
            >
              <Icon name="toolkit" size={15} />Manage pockets
            </button>
            <button type="button" className="fb-btn" onClick={() => setMoveOpen(true)}>
              <Icon name="payments" size={15} />Move money
            </button>
            <button type="button" className="fb-btn is-dark" onClick={() => onNavigate("payments")}>
              <Icon name="plus" size={15} />Pay a bill
            </button>
          </div>
        </div>

        <div className="fb-pockets-wrap">
          <table className="fb-pockets">
            <thead>
              <tr>
                <th>Pocket</th>
                <th>Account number</th>
                <th className="fb-routing">Routing number</th>
                <th className="is-right">Amount</th>
                <th aria-label="Expand" />
              </tr>
            </thead>
            <tbody>
              {data.pockets.map((pocket) => {
                const isOpen = expanded === pocket.key;
                const pocketActivity = data.transactions
                  .filter((item) => item.pocket === pocket.name)
                  .slice(0, 4);
                const share = total ? Math.round((Math.abs(pocket.balance_minor) / Math.abs(total)) * 100) : 0;
                return (
                  <Fragment key={pocket.key}>
                    <tr className={isOpen ? "is-open" : ""}>
                      <td>
                        <button
                          type="button"
                          className="fb-pocket-name"
                          onClick={() => setExpanded(isOpen ? null : pocket.key)}
                          aria-expanded={isOpen}
                        >
                          <span className={`fb-pocket-dot is-${pocket.key}`} />
                          {pocket.name}
                        </button>
                        {managing && (
                          <span className="fb-pocket-share" aria-label={`${share}% of balance`}>
                            <span style={{ width: `${share}%` }} />
                          </span>
                        )}
                      </td>
                      <td className="fb-mono">•••• •••• {pocket.mask}</td>
                      <td className="fb-mono fb-routing">{formatRouting(pocket.routing)}</td>
                      <td className="is-right fb-strong">
                        {formatMoneyExact(pocket.balance_minor, data.currency)}
                      </td>
                      <td className="fb-chevron">
                        <button
                          type="button"
                          className="fb-icon-btn"
                          onClick={() => setExpanded(isOpen ? null : pocket.key)}
                          aria-label={`${isOpen ? "Hide" : "Show"} ${pocket.name} activity`}
                        >
                          <Icon name={isOpen ? "chevronDown" : "chevronRight"} size={16} />
                        </button>
                      </td>
                    </tr>
                    {isOpen && (
                      <tr className="fb-pocket-detail">
                        <td colSpan={5}>
                          {pocketActivity.length ? (
                            <ul className="fb-mini-list">
                              {pocketActivity.map((item) => (
                                <li key={item.id}>
                                  <span>{item.description}</span>
                                  <span className="fb-muted">{formatDay(item.date)}</span>
                                  <span className={`fb-amt is-${item.direction}`}>
                                    {DIRECTION_SIGN[item.direction]}
                                    {formatMoneyExact(item.amount_minor, data.currency)}
                                  </span>
                                </li>
                              ))}
                            </ul>
                          ) : (
                            <EmptyState>No activity in this pocket yet.</EmptyState>
                          )}
                          <button type="button" className="fb-link" onClick={() => onNavigate("transactions")}>
                            View all transactions
                          </button>
                        </td>
                      </tr>
                    )}
                  </Fragment>
                );
              })}
            </tbody>
          </table>
        </div>
      </section>

      <div className="fb-grid">
        <Card
          title="This month"
          subtitle={`${month.label} · updated ${formatDay(data.as_of)}`}
          className="fb-col-7"
          action={
            <button type="button" className="fb-link" onClick={() => onNavigate("reports")}>
              Reports
            </button>
          }
        >
          <div className="fb-stats">
            <div>
              <span className="fb-label">Money in</span>
              <b className="is-pos">{formatMoneyExact(month.income_minor, data.currency)}</b>
            </div>
            <div>
              <span className="fb-label">Money out</span>
              <b>{formatMoneyExact(month.spend_minor, data.currency)}</b>
            </div>
            <div>
              <span className="fb-label">Net saved</span>
              <b className={month.saved_minor >= 0 ? "is-pos" : "is-neg"}>
                {formatMoneyExact(month.saved_minor, data.currency)}
              </b>
            </div>
          </div>
          <div className="fb-meter" role="img" aria-label={`Savings rate ${month.savings_rate_pct}%`}>
            <span style={{ width: `${savingsPct}%` }} />
          </div>
          <p className="fb-foot">Savings rate {month.savings_rate_pct}% of income</p>
        </Card>

        <Card
          title="Tax set-aside"
          subtitle={`${data.tax.rate_pct}% of profit`}
          className="fb-col-5"
          action={
            <button type="button" className="fb-link" onClick={() => onNavigate("taxes")}>
              Review
            </button>
          }
        >
          <p className="fb-big">{formatMoneyExact(data.tax.estimate_minor, data.currency)}</p>
          <p className="fb-foot">estimated on {formatMoneyExact(data.tax.profit_minor, data.currency)} profit</p>
          <div className="fb-meter is-warm" role="img" aria-label={`${setAsidePct}% set aside`}>
            <span style={{ width: `${setAsidePct}%` }} />
          </div>
          <p className="fb-foot">
            {formatMoneyExact(data.tax.set_aside_minor, data.currency)} set aside in Taxes
          </p>
        </Card>

        <Card
          title="Spending"
          subtitle={month.label}
          className="fb-col-7"
          action={<span className="fb-strong">{formatMoneyExact(month.spend_minor, data.currency)}</span>}
        >
          {categories.length ? (
            <ul className="fb-bars">
              {categories.map((category) => (
                <li key={category.key}>
                  <span className="fb-bar-label">{category.label}</span>
                  <span className="fb-bar">
                    <span
                      className={`fb-bar-fill is-${category.key}`}
                      style={{ width: `${Math.round((category.spend_minor / spendMax) * 100)}%` }}
                    />
                  </span>
                  <span className="fb-bar-amount">{formatMoneyExact(category.spend_minor, data.currency)}</span>
                </li>
              ))}
            </ul>
          ) : (
            <EmptyState>No spending recorded for {month.label}.</EmptyState>
          )}
        </Card>

        <Card
          title="Recent activity"
          className="fb-col-5"
          action={
            <button type="button" className="fb-link" onClick={() => onNavigate("transactions")}>
              All
            </button>
          }
        >
          {data.recent.length ? (
            <ul className="fb-activity">
              {data.recent.map((item, index) => (
                <li key={`${item.description}-${item.date}-${index}`}>
                  <span className="fb-activity-name">{item.description}</span>
                  <span className="fb-muted">{formatDay(item.date)}</span>
                  <span className={`fb-amt is-${item.direction}`}>
                    {DIRECTION_SIGN[item.direction]}
                    {formatMoneyExact(item.amount_minor, data.currency)}
                  </span>
                </li>
              ))}
            </ul>
          ) : (
            <EmptyState>No journal activity yet.</EmptyState>
          )}
        </Card>
      </div>

      {moveOpen && (
        <MoveMoneyDialog
          pockets={data.pockets}
          onClose={() => setMoveOpen(false)}
          onSubmit={onMoveMoney}
        />
      )}
    </>
  );
}
