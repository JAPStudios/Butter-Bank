import Icon from "../components/found/Icons";
import { Card, EmptyState, PageHead, Pill } from "../components/found/ui";
import { formatDay, formatMoneyExact } from "../lib/dashboard";

function CardVisual({ card }) {
  const isCredit = card.id === "card-credit";
  return (
    <div className={`fb-cardviz${isCredit ? " is-credit" : ""}`}>
      <div className="fb-cardviz-top">
        <span className="fb-cardviz-brand">butter</span>
        <span className="fb-cardviz-kind">{card.kind}</span>
      </div>
      <div className="fb-cardviz-chip" aria-hidden="true" />
      <div className="fb-cardviz-bottom">
        <div>
          <span className="fb-cardviz-label">{card.name}</span>
          <span className="fb-cardviz-number">•••• •••• {card.mask}</span>
        </div>
        <div className="fb-cardviz-holder">
          <span>{isCredit ? "Credit" : "Debit"}</span>
          <span className="fb-cardviz-mark" aria-hidden="true">
            <i /><i />
          </span>
        </div>
      </div>
    </div>
  );
}

export default function Cards({ data }) {
  const purchases = data.transactions.filter((item) => item.pocket === "Credit card");

  return (
    <>
      <PageHead
        title="Cards"
        subtitle="Debit and credit cards for you and your team, spendable from any pocket."
      />

      {data.cards.length ? (
        <>
          <div className="fb-cardgrid">
            {data.cards.map((card) => (
              <CardVisual key={card.id} card={card} />
            ))}
          </div>

          <div className="fb-grid">
            <Card title="Card details" className="fb-col-5">
              <ul className="fb-rows">
                {data.cards.map((card) => (
                  <li key={card.id}>
                    <div>
                      <span className="fb-strong">{card.name}</span>
                      <span className="fb-row-sub">{card.pocket} · {card.kind}</span>
                    </div>
                    <div className="fb-right">
                      {Number.isSafeInteger(card.limit_minor) && card.limit_minor > 0 ? (
                        <>
                          <span className="fb-strong">
                            {formatMoneyExact(card.spent_minor ?? 0, data.currency)} of{" "}
                            {formatMoneyExact(card.limit_minor, data.currency)}
                          </span>
                          <span className="fb-meter is-tight">
                            <span
                              style={{
                                width: `${Math.max(0, Math.min(100, Math.round(((card.spent_minor ?? 0) / card.limit_minor) * 100)))}%`,
                              }}
                            />
                          </span>
                        </>
                      ) : card.limit_minor == null ? (
                        <Pill tone="sage">
                          <Icon name="check" size={12} /> Active
                        </Pill>
                      ) : (
                        <span className="fb-muted" role="status">Limit unavailable</span>
                      )}
                    </div>
                  </li>
                ))}
              </ul>
              <p className="fb-foot">
                Cards are issued against your pockets; spending shows up in Transactions as it posts.
              </p>
            </Card>

            <Card
              title="Card purchases"
              subtitle="Posted to the credit card this period"
              className="fb-col-7"
            >
              {purchases.length ? (
                <ul className="fb-activity">
                  {purchases.map((item) => (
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
                <EmptyState>No card purchases recorded yet.</EmptyState>
              )}
            </Card>
          </div>
        </>
      ) : (
        <EmptyState>No cards are issued for this account yet.</EmptyState>
      )}
    </>
  );
}
