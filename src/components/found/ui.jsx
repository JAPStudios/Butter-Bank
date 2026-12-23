export function PageHead({ title, subtitle, children }) {
  return (
    <header className="fb-page-head">
      <div>
        <h1 className="fb-h1">{title}</h1>
        {subtitle && <p className="fb-page-sub">{subtitle}</p>}
      </div>
      {children && <div className="fb-page-actions">{children}</div>}
    </header>
  );
}

export function Card({ title, subtitle, action, className = "", children }) {
  return (
    <section className={`fb-card ${className}`}>
      {(title || action) && (
        <div className="fb-card-head">
          <div>
            {title && <h2>{title}</h2>}
            {subtitle && <p className="fb-card-sub">{subtitle}</p>}
          </div>
          {action}
        </div>
      )}
      {children}
    </section>
  );
}

export function EmptyState({ children }) {
  return <p className="fb-empty">{children}</p>;
}

export function Pill({ tone = "neutral", children }) {
  return <span className={`fb-pill is-${tone}`}>{children}</span>;
}
