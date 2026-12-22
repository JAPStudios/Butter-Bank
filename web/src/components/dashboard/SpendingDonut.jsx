import { useState } from "react";
import { formatMoney } from "../../lib/dashboard";

const SLICE_CLASS = {
  rent: "s-rent",
  food: "s-food",
  transport: "s-transport",
  fun: "s-fun",
  other: "s-other",
};

const SWATCH = {
  rent: "var(--smd-red)",
  food: "var(--smd-yellow)",
  transport: "var(--smd-blue)",
  fun: "var(--smd-graphite)",
  other: "var(--smd-line)",
};

export default function SpendingDonut({ month, currency }) {
  const [hovered, setHovered] = useState(null);
  const categories = month.categories ?? [];
  const total = month.spend_minor;

  let cumulative = 0;
  const slices = categories.map((category, index) => {
    const pct = total > 0 ? (category.spend_minor / total) * 100 : 0;
    const slice = { ...category, index, pct, offset: cumulative };
    cumulative += pct;
    return slice;
  });

  const active = hovered != null ? slices[hovered] : null;
  const share = (slice) => `${Math.round(slice.pct)}%`;

  return (
    <div className="smd-panel smd-panel--spend">
      <p className="smd-panel-title">
        SPENDING <span>{formatMoney(total, currency)}</span>
      </p>

      <div className="smd-donut-wrap" onMouseLeave={() => setHovered(null)}>
        <div className={`smd-donut${hovered != null ? " is-active" : ""}`}>
          <svg
            className="smd-donut-svg"
            viewBox="0 0 42 42"
            role="img"
            aria-label={`Spending by category: ${slices
              .filter((slice) => slice.pct > 0)
              .map((slice) => `${slice.label} ${share(slice)}`)
              .join(", ") || "no spending recorded"}`}
          >
            <circle className="smd-ring" cx="21" cy="21" r="15.915" />
            {slices
              .filter((slice) => slice.pct > 0)
              .map((slice) => (
                <circle
                  key={slice.key}
                  className={`smd-seg ${SLICE_CLASS[slice.key]}${
                    hovered === slice.index ? " is-hi" : ""
                  }`}
                  cx="21"
                  cy="21"
                  r="15.915"
                  strokeDasharray={`${slice.pct} ${100 - slice.pct}`}
                  strokeDashoffset={-slice.offset}
                  onMouseEnter={() => setHovered(slice.index)}
                />
              ))}
          </svg>
          <div className="smd-donut-center">
            <b>{formatMoney(active ? active.spend_minor : total, currency)}</b>
            <small>{active ? active.label.toUpperCase() : "TOTAL SPEND"}</small>
          </div>
        </div>

        {total > 0 ? (
          <ul className="smd-legend">
            {slices.map((slice) => (
              <li
                key={slice.key}
                className={hovered === slice.index ? "is-hi" : ""}
                data-pct={Math.round(slice.pct)}
                onMouseEnter={() => setHovered(slice.index)}
              >
                <span className="smd-swatch" style={{ background: SWATCH[slice.key] }} />
                <span className="smd-leg-name">{slice.label}</span>
                <span className="smd-bar">
                  <span
                    className="smd-bar-fill"
                    style={{ background: SWATCH[slice.key], width: `${slice.pct}%` }}
                  />
                </span>
                <span className="smd-leg-amt">{formatMoney(slice.spend_minor, currency)}</span>
              </li>
            ))}
          </ul>
        ) : (
          <p className="smd-empty">No spending recorded for {month.label}.</p>
        )}
      </div>
    </div>
  );
}
