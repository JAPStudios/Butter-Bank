import { useState } from "react";
import Icon from "../components/found/Icons";
import { Card, PageHead } from "../components/found/ui";
import { SUGGESTIONS, answerQuestion } from "../lib/assistant";
import { formatMoneyExact } from "../lib/dashboard";

export default function Toolkit({ data, question, onAsk }) {
  const [draft, setDraft] = useState("");
  const answer = question ? answerQuestion(question, data) : null;
  const month = data.months[data.months.length - 1];
  const total = data.pockets.reduce((sum, pocket) => sum + pocket.balance_minor, 0);

  const submit = (event) => {
    event.preventDefault();
    const text = draft.trim();
    if (!text) return;
    onAsk(text);
    setDraft("");
  };

  return (
    <>
      <PageHead
        title="Toolkit"
        subtitle="Your AI bookkeeper: ask about the numbers in your ledger and get the real figures back."
      />

      <div className="fb-grid">
        <Card title="Butter Assistant" subtitle="Reads your live ledger" className="fb-col-7">
          <div className="fb-assistant">
            <p className="fb-assistant-badge">
              <Icon name="sparkle" size={14} /> Ask about your business
            </p>
            <form className="fb-task is-inline" onSubmit={submit}>
              <input
                value={draft}
                onChange={(event) => setDraft(event.target.value)}
                placeholder="How much did I spend on food?"
                aria-label="Ask the assistant"
              />
              <button className="fb-task-send" type="submit" aria-label="Ask">
                <Icon name="arrowUp" size={16} />
              </button>
            </form>
            <div className="fb-suggestions">
              {SUGGESTIONS.map((suggestion) => (
                <button
                  key={suggestion}
                  type="button"
                  className="fb-chip is-sm"
                  onClick={() => onAsk(suggestion)}
                >
                  {suggestion}
                </button>
              ))}
            </div>

            {answer ? (
              <div className="fb-answer" aria-live="polite">
                <p className="fb-answer-q">{question}</p>
                <p className="fb-answer-a">{answer}</p>
              </div>
            ) : (
              <p className="fb-foot">
                Every answer is computed from the postings in your ledger — no estimates invented.
              </p>
            )}
          </div>
        </Card>

        <Card title="Snapshot" subtitle={month.label} className="fb-col-5">
          <table className="fb-plain">
            <tbody>
              <tr>
                <th>Total balance</th>
                <td className="fb-strong">{formatMoneyExact(total, data.currency)}</td>
              </tr>
              <tr>
                <th>Money in</th>
                <td>{formatMoneyExact(month.income_minor, data.currency)}</td>
              </tr>
              <tr>
                <th>Money out</th>
                <td>{formatMoneyExact(month.spend_minor, data.currency)}</td>
              </tr>
              <tr>
                <th>Estimated tax</th>
                <td>{formatMoneyExact(data.tax.estimate_minor, data.currency)}</td>
              </tr>
              <tr>
                <th>Bills due</th>
                <td>{data.bills.filter((bill) => bill.status === "due").length}</td>
              </tr>
            </tbody>
          </table>
        </Card>
      </div>
    </>
  );
}
