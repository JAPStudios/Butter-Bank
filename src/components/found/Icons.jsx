const ICONS = {
  banking: (
    <>
      <path d="M3 9.5 12 4l9 5.5" />
      <path d="M5.5 10.5v7M9.5 10.5v7M14.5 10.5v7M18.5 10.5v7" />
      <path d="M3 20h18" />
    </>
  ),
  cards: (
    <>
      <rect x="3" y="6" width="18" height="12" rx="2.5" />
      <path d="M3 10.5h18" />
      <path d="M6.5 14.5h3" />
    </>
  ),
  transactions: (
    <>
      <path d="M6 3.5h12v17l-3-2-3 2-3-2-3 2Z" />
      <path d="M9.5 8.5h5M9.5 12.5h5" />
    </>
  ),
  invoices: (
    <>
      <path d="M7 3.5h7l4 4v13H7Z" />
      <path d="M14 3.5v4h4" />
      <path d="M10 12.5h5M10 16h5" />
    </>
  ),
  payments: (
    <>
      <path d="M4 8h13l-3.5-3.5" />
      <path d="M20 16H7l3.5 3.5" />
    </>
  ),
  contractors: (
    <>
      <circle cx="9.5" cy="8.5" r="3" />
      <path d="M3.5 19c0-3.1 2.7-5.2 6-5.2s6 2.1 6 5.2" />
      <path d="M16 6a3 3 0 0 1 0 5" />
      <path d="M17.5 19c0-1.9-.6-3.4-1.7-4.4" />
    </>
  ),
  taxes: (
    <>
      <path d="M6.5 17.5 17.5 6.5" />
      <circle cx="8.5" cy="8.5" r="2.2" />
      <circle cx="15.5" cy="15.5" r="2.2" />
    </>
  ),
  reports: (
    <>
      <path d="M4 4v16h16" />
      <path d="M8.5 16v-4M13 16V8M17.5 16v-6" />
    </>
  ),
  toolkit: (
    <>
      <rect x="4" y="4" width="6.5" height="6.5" rx="1.6" />
      <rect x="13.5" y="4" width="6.5" height="6.5" rx="1.6" />
      <rect x="4" y="13.5" width="6.5" height="6.5" rx="1.6" />
      <rect x="13.5" y="13.5" width="6.5" height="6.5" rx="1.6" />
    </>
  ),
  plus: <path d="M12 5v14M5 12h14" />,
  search: (
    <>
      <circle cx="11" cy="11" r="6" />
      <path d="m16 16 4 4" />
    </>
  ),
  chevronRight: <path d="m9.5 6 6 6-6 6" />,
  chevronDown: <path d="m6 9.5 6 6 6-6" />,
  arrowUp: <path d="M12 19V5M6 11l6-6 6 6" />,
  calendar: (
    <>
      <rect x="4" y="5" width="16" height="15" rx="2.4" />
      <path d="M4 9.5h16M9 3v4M15 3v4" />
    </>
  ),
  sparkle: (
    <path d="M12 3.5 13.7 9l5.5 1.8-5.5 1.8L12 18.2l-1.7-5.6L4.8 10.8 10.3 9Z" />
  ),
  check: <path d="m5 12.5 4.5 4.5L19 7.5" />,
  upload: (
    <>
      <path d="M12 16V4M7.5 8.5 12 4l4.5 4.5" />
      <path d="M5 20h14" />
    </>
  ),
  lock: (
    <>
      <rect x="5" y="10" width="14" height="10" rx="2.4" />
      <path d="M8.5 10V8a3.5 3.5 0 0 1 7 0v2" />
    </>
  ),
  close: <path d="m6 6 12 12M18 6 6 18" />,
};

export default function Icon({ name, size = 18, className }) {
  return (
    <svg
      className={className}
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.6"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      focusable="false"
    >
      {ICONS[name] || ICONS.toolkit}
    </svg>
  );
}
