import { useCallback, useEffect, useRef, useState } from "react";
import Icon from "./components/found/Icons";
import { fetchDashboard, initials, moveMoney, payBill } from "./lib/dashboard";
import Banking from "./views/Banking";
import Cards from "./views/Cards";
import Transactions from "./views/Transactions";
import Invoices from "./views/Invoices";
import Payments from "./views/Payments";
import Contractors from "./views/Contractors";
import Taxes from "./views/Taxes";
import Reports from "./views/Reports";
import Toolkit from "./views/Toolkit";
import "./styles/app.css";

const NAV = [
  { id: "banking", label: "Banking", icon: "banking" },
  { id: "cards", label: "Cards", icon: "cards" },
  { id: "transactions", label: "Transactions", icon: "transactions" },
  { id: "invoices", label: "Invoices", icon: "invoices" },
  { id: "payments", label: "Payments", icon: "payments" },
  { id: "contractors", label: "Contractors", icon: "contractors" },
  { id: "taxes", label: "Taxes", icon: "taxes" },
  { id: "reports", label: "Reports", icon: "reports" },
  { id: "toolkit", label: "Toolkit", icon: "toolkit" },
];

const VIEWS = {
  banking: Banking,
  cards: Cards,
  transactions: Transactions,
  invoices: Invoices,
  payments: Payments,
  contractors: Contractors,
  taxes: Taxes,
  reports: Reports,
  toolkit: Toolkit,
};

export default function App() {
  const [state, setState] = useState({ status: "loading", data: null, error: "" });
  const [view, setView] = useState("banking");
  const [question, setQuestion] = useState("");
  const [toast, setToast] = useState(null);
  const toastTimer = useRef(null);

  const load = useCallback(async () => {
    const data = await fetchDashboard();
    setState({ status: "ready", data, error: "" });
    return data;
  }, []);

  const retry = useCallback(() => {
    setState({ status: "loading", data: null, error: "" });
    load().catch((error) => setState({ status: "error", data: null, error: error.message }));
  }, [load]);

  useEffect(() => {
    retry();
  }, [retry]);

  useEffect(() => () => {
    if (toastTimer.current) clearTimeout(toastTimer.current);
  }, []);

  const notify = useCallback((message) => {
    setToast(message);
    if (toastTimer.current) clearTimeout(toastTimer.current);
    toastTimer.current = setTimeout(() => setToast(null), 4000);
  }, []);

  const handleMove = async (from, to, amountMinor) => {
    await moveMoney(from, to, amountMinor);
    await load();
    notify("Money moved between your pockets.");
  };

  const handlePayBill = async (id) => {
    await payBill(id);
    await load();
    notify("Bill paid from your Primary pocket.");
  };

  const ask = (text) => {
    setQuestion(text);
    setView("toolkit");
  };

  const data = state.data;
  const View = VIEWS[view] ?? Banking;

  return (
    <div className="fb-shell">
      <aside className="fb-sidebar">
        <div className="fb-brand">
          <span className="fb-wordmark">butter</span>
          <span className="fb-brand-tag">Business banking</span>
        </div>
        <nav className="fb-nav" aria-label="Sections">
          {NAV.map((item) => (
            <button
              key={item.id}
              type="button"
              className={`fb-nav-item${view === item.id ? " is-active" : ""}`}
              onClick={() => setView(item.id)}
              aria-current={view === item.id ? "page" : undefined}
            >
              <Icon name={item.icon} size={18} />
              <span>{item.label}</span>
            </button>
          ))}
        </nav>
        <div className="fb-sidebar-foot">
          <p>
            Butter Bank is a financial technology project. This dashboard does not provide
            deposit accounts or payment services.
          </p>
        </div>
      </aside>

      <main className="fb-main">
        <header className="fb-topbar">
          <span className="fb-topbar-context">Money overview</span>
          <div className="fb-account">
            <span className="fb-avatar">{initials(data?.business?.owner || data?.business?.name || "B")}</span>
            <span className="fb-account-meta">
              <b>{data?.business?.name ?? "Your business"}</b>
              <small>{data?.business?.owner ?? ""}</small>
            </span>
            <Icon name="chevronDown" size={15} />
          </div>
        </header>

        <div className="fb-content">
          {state.status === "loading" && (
            <div className="fb-loading" role="status">Reading the ledger…</div>
          )}
          {state.status === "error" && (
            <div className="fb-loading" role="alert">
              <p>{state.error}</p>
              <button type="button" className="fb-btn" onClick={retry}>Try again</button>
            </div>
          )}
          {state.status === "ready" && data && (
            <View
              data={data}
              question={question}
              onAsk={ask}
              onMoveMoney={handleMove}
              onPayBill={handlePayBill}
              onNavigate={setView}
            />
          )}
        </div>
      </main>

      {toast && <div className="fb-toast" role="status">{toast}</div>}
    </div>
  );
}
