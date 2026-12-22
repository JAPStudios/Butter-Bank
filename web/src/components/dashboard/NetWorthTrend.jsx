import { formatMoney } from "../../lib/dashboard";

const HAIRLINES = 97;

export default function NetWorthTrend({ months, selected, onSelect, currency }) {
  const values = months.map((month) => month.net_worth_minor);
  const min = Math.min(...values);
  const max = Math.max(...values);

  const scaleY = (value) => {
    const ratio = max === min ? 0.5 : (value - min) / (max - min);
    return 100 - (0.18 + ratio * 0.72) * 100;
  };

  const sample = (position) => {
    const lower = Math.floor(position);
    const upper = Math.min(values.length - 1, lower + 1);
    const weight = position - lower;
    return values[lower] + (values[upper] - values[lower]) * weight;
  };

  const lines = Array.from({ length: HAIRLINES }, (_, index) => {
    const x = (index / (HAIRLINES - 1)) * 100;
    const y = scaleY(sample((index / (HAIRLINES - 1)) * (values.length - 1)));
    return { x, y, delay: index * 8 };
  });

  const selectedX = values.length > 1 ? (selected / (values.length - 1)) * 100 : 50;
  const selectedY = scaleY(values[selected] ?? 0);

  const pickNearest = (event) => {
    const bounds = event.currentTarget.getBoundingClientRect();
    if (!bounds.width || months.length < 2) return;
    const ratio = (event.clientX - bounds.left) / bounds.width;
    const index = Math.round(ratio * (months.length - 1));
    onSelect(Math.max(0, Math.min(months.length - 1, index)));
  };

  return (
    <div className="smd-panel smd-panel--flow">
      <p className="smd-panel-title">
        NET WORTH TREND <span>{formatMoney(months[selected]?.net_worth_minor ?? 0, currency)}</span>
      </p>

      <div className="smd-ridge" onClick={pickNearest}>
        <div className="smd-ridge-chart">
          <svg
            className="smd-ridge-svg"
            viewBox="0 0 100 100"
            preserveAspectRatio="none"
            aria-hidden="true"
          >
            {lines.map((line, index) => (
              <line
                key={index}
                className="smd-ridge-line"
                x1={line.x}
                x2={line.x}
                y1={100}
                y2={line.y}
                style={{ animationDelay: `${line.delay}ms` }}
              />
            ))}
            <line
              className="smd-ridge-accent"
              x1={selectedX}
              x2={selectedX}
              y1={100}
              y2={selectedY}
            />
          </svg>
          <span
            className="smd-ridge-dot"
            style={{ left: `${selectedX}%`, top: `${selectedY}%` }}
          />
        </div>

        <div className="smd-ridge-labels">
          {months.map((month, index) => (
            <button
              key={month.key}
              type="button"
              className={`smd-ridge-label${index === selected ? " is-selected" : ""}`}
              onClick={(event) => {
                event.stopPropagation();
                onSelect(index);
              }}
            >
              {month.short}
            </button>
          ))}
        </div>
      </div>
    </div>
  );
}
