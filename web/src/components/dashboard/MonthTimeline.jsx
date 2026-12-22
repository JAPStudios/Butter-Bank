import { formatMoney } from "../../lib/dashboard";

export default function MonthTimeline({ months, selected, onSelect, currency }) {
  const current = months[selected] ?? months[months.length - 1];
  if (!current) return null;

  const delta = current.delta_pct;
  const direction = delta == null ? "" : delta < 0 ? "is-down" : "is-up";
  const arrow = delta == null ? "" : delta < 0 ? "\u25BC" : "\u25B2";

  const handleKey = (event, index) => {
    if (event.key === "ArrowRight" && index < months.length - 1) {
      event.preventDefault();
      onSelect(index + 1);
    }
    if (event.key === "ArrowLeft" && index > 0) {
      event.preventDefault();
      onSelect(index - 1);
    }
  };

  return (
    <div className="smd-timeline">
      <div className="smd-timeline-head">
        <div className="smd-timeline-readout" aria-live="polite">
          <span className="smd-ro-month">{current.label}</span>
          <span className="smd-ro-value">{formatMoney(current.net_worth_minor, currency)}</span>
          {delta != null && (
            <span className={`smd-ro-delta ${direction}`}>
              {arrow} {Math.abs(delta).toFixed(1)}%
            </span>
          )}
          <span className="smd-ro-note">
            {selected === months.length - 1 ? "current month" : ""}
          </span>
        </div>
      </div>

      <div className="smd-axis" role="tablist" aria-label="Net worth by month">
        {months.map((month, index) => (
          <button
            key={month.key}
            type="button"
            role="tab"
            aria-selected={index === selected}
            className={`smd-node${index === selected ? " is-selected" : ""}`}
            style={{ "--i": index }}
            onClick={() => onSelect(index)}
            onKeyDown={(event) => handleKey(event, index)}
          >
            <span className="smd-dot" aria-hidden="true" />
            <span className="smd-node-label">{month.short}</span>
          </button>
        ))}
      </div>
    </div>
  );
}
