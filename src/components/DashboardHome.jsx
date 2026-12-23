import { useEffect, useState } from "react";
import { fetchDashboard, formatDay } from "../lib/dashboard";
import MonthTimeline from "./dashboard/MonthTimeline";
import KpiTiles from "./dashboard/KpiTiles";
import SpendingDonut from "./dashboard/SpendingDonut";
import NetWorthTrend from "./dashboard/NetWorthTrend";
import MonthSummary from "./dashboard/MonthSummary";
import { AccountsPanel, RecentActivity } from "./dashboard/SidePanels";
import "./dashboard.css";

export default function DashboardHome() {
  const [state, setState] = useState({ status: "loading", data: null, error: "" });
  const [selected, setSelected] = useState(0);

  useEffect(() => {
    let active = true;
    fetchDashboard()
      .then((data) => {
        if (!active) return;
        setState({ status: "ready", data, error: "" });
        setSelected(Math.max(0, data.months.length - 1));
      })
      .catch((error) => {
        if (active) setState({ status: "error", data: null, error: error.message });
      });
    return () => {
      active = false;
    };
  }, []);

  const data = state.data;
  const months = data?.months ?? [];
  const month = data?.has_activity
    ? (months[selected] ?? months[months.length - 1] ?? null)
    : null;

  return (
    <section className="smd-section">
      <div className="smd-sheet">
        <header className="smd-head">
          <p className="smd-eyebrow">butter bank</p>
          <div className="smd-head-row">
            <h1 className="smd-code">
              {month ? month.short + "-" + month.key.slice(2, 4) : "—"}
            </h1>
            <div className="smd-head-right">MONEY OVERVIEW</div>
          </div>
        </header>

        <div className="smd-frame">
          {state.status === "loading" && (
            <p className="smd-status" role="status">Reading the ledger…</p>
          )}
          {state.status === "error" && (
            <p className="smd-status smd-status--error" role="alert">{state.error}</p>
          )}
          {state.status === "ready" && !data.has_activity && (
            <p className="smd-status" role="status">No ledger activity is available for this account yet.</p>
          )}

          {month && (
            <>
              <div className="smd-serial">
                <div className="smd-serial-field">
                  <span className="smd-serial-label">DATE</span>
                  <span className="smd-serial-value">{month.label}</span>
                </div>
                <div className="smd-serial-field">
                  <span className="smd-serial-label">CURRENCY</span>
                  <span className="smd-serial-value">{data.currency}</span>
                </div>
                <div className="smd-serial-field">
                  <span className="smd-serial-label">UPDATED</span>
                  <span className="smd-serial-value">{formatDay(data.as_of)}</span>
                </div>
              </div>

              <MonthTimeline
                months={months}
                selected={selected}
                onSelect={setSelected}
                currency={data.currency}
              />

              <div className="smd-grid">
                <div className="smd-col smd-col--main">
                  <KpiTiles
                    month={month}
                    currency={data.currency}
                    isCurrent={selected === months.length - 1}
                  />
                  <SpendingDonut month={month} currency={data.currency} />
                  <NetWorthTrend
                    months={months}
                    selected={selected}
                    onSelect={setSelected}
                    currency={data.currency}
                  />
                </div>

                <div className="smd-col smd-col--side">
                  <RecentActivity items={data.recent} currency={data.currency} />
                  <AccountsPanel
                    accounts={data.accounts}
                    total={month.net_worth_minor}
                    currency={data.currency}
                  />
                  <MonthSummary month={month} currency={data.currency} />
                </div>
              </div>
            </>
          )}
        </div>
      </div>
    </section>
  );
}
