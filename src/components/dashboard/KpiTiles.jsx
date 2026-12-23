import { formatMoney, formatPercent } from "../../lib/dashboard";

/**
 * Each digit is a vertical reel that rolls to its value on mount; the reel
 * rests on the real figure so a paused or reduced-motion render is correct.
 */
function Odometer({ text }) {
  return (
    <span className="smd-odo" aria-hidden="true">
      {[...text].map((char, index) =>
        /\d/.test(char) ? (
          <span className="smd-odo-reel" key={`${index}-${char}`}>
            <span
              className="smd-odo-strip"
              style={{ "--land": Number(char) + 10, "--delay": `${index * 80}ms` }}
            >
              {Array.from({ length: 20 }, (_, slot) => (
                <span className="smd-odo-d" key={slot}>
                  {slot % 10}
                </span>
              ))}
            </span>
          </span>
        ) : (
          <span className="smd-odo-static" key={`${index}-${char}`}>
            {char}
          </span>
        ),
      )}
    </span>
  );
}

function KpiValue({ text }) {
  return (
    <>
      <span className="sr-only">{text}</span>
      <Odometer text={text} key={text} />
    </>
  );
}

export default function KpiTiles({ month, currency, isCurrent }) {
  const delta = month.delta_pct;
  const deltaClass = delta != null && delta < 0 ? "" : "is-up";
  const deltaText =
    delta == null
      ? "no prior month"
      : `${delta < 0 ? "\u25BC" : "\u25B2"} ${Math.abs(delta).toFixed(1)}% this month`;

  return (
    <div className="smd-kpis">
      <div className="smd-kpi smd-kpi--nw">
        <p className="smd-kpi-label">Net worth</p>
        <div className="smd-kpi-value">
          <KpiValue text={formatMoney(month.net_worth_minor, currency)} />
        </div>
        <p className={`smd-kpi-delta ${deltaClass}`}>{deltaText}</p>
      </div>

      <div className="smd-kpi smd-kpi--spend">
        <p className="smd-kpi-label">{isCurrent ? "Spend MTD" : "Spend"}</p>
        <div className="smd-kpi-value">
          <KpiValue text={formatMoney(month.spend_minor, currency)} />
        </div>
        <p className="smd-kpi-delta">of {formatMoney(month.income_minor, currency)} income</p>
      </div>

      <div className="smd-kpi smd-kpi--save">
        <p className="smd-kpi-label">Savings</p>
        <div className="smd-kpi-value">
          <KpiValue text={formatPercent(month.savings_rate_pct)} />
        </div>
        <p className="smd-kpi-delta">of monthly income</p>
      </div>
    </div>
  );
}
