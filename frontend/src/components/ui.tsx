import { useMemo, useState, type PropsWithChildren, type ReactNode } from "react";

import { cls, statusTone } from "../lib/utils";

export function Icon({
  name,
  className,
}: {
  name:
    | "dashboard"
    | "book"
    | "users"
    | "room"
    | "groups"
    | "backlog"
    | "spark"
    | "results"
    | "search"
    | "bell"
    | "help"
    | "menu"
    | "logout"
    | "download"
    | "plus"
    | "close"
    | "clock"
    | "check"
    | "warning"
    | "filter"
    | "settings"
    | "upload"
    | "calendar";
  className?: string;
}) {
  const paths: Record<string, ReactNode> = {
    dashboard: <path d="M4 13h7V4H4v9Zm9 7h7V11h-7v9ZM4 20h7v-5H4v5Zm9-11h7V4h-7v5Z" />,
    book: <path d="M6 4h12a2 2 0 0 1 2 2v12.5a1.5 1.5 0 0 1-2.34 1.24L15 18H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2Z" />,
    users: <path d="M16 11a4 4 0 1 0-3.999-4A4 4 0 0 0 16 11ZM8 12a3 3 0 1 0-3-3 3 3 0 0 0 3 3Zm8 2c-2.67 0-8 1.34-8 4v2h16v-2c0-2.66-5.33-4-8-4ZM8 14c-.29 0-.62.02-.97.05C4.65 14.26 2 15.43 2 18v2h4v-2c0-1.45.8-2.72 2.16-3.67A8.2 8.2 0 0 0 8 14Z" />,
    room: <path d="M3 21V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2v16h-2v-2H5v2H3Zm2-4h14V5H5v12Zm3-7h2v2H8V10Zm0-4h2v2H8V6Zm6 4h2v2h-2V10Zm0-4h2v2h-2V6Z" />,
    groups: <path d="M12 5.5A3.5 3.5 0 1 0 8.5 9 3.5 3.5 0 0 0 12 5.5Zm7 1A3 3 0 1 0 16 9.5 3 3 0 0 0 19 6.5ZM2 18c0-2.5 4-4.5 6.5-4.5S15 15.5 15 18v2H2v-2Zm15 2v-2c0-1.1-.34-2.14-.97-3.04C18.1 15.17 22 16.9 22 20v0Z" />,
    backlog: <path d="M13 2 3 14h7l-1 8 10-12h-7l1-8Z" />,
    spark: <path d="m12 2 2.2 5.8L20 10l-5.8 2.2L12 18l-2.2-5.8L4 10l5.8-2.2L12 2Z" />,
    results: <path d="M4 4h16v4H4V4Zm0 6h10v4H4v-4Zm0 6h16v4H4v-4Zm12-6h4v4h-4v-4Z" />,
    search: <path d="m21 20.3-4.3-4.3a7 7 0 1 0-1.4 1.4l4.3 4.3 1.4-1.4ZM5 11a6 6 0 1 1 6 6 6 6 0 0 1-6-6Z" />,
    bell: <path d="M12 22a2.5 2.5 0 0 0 2.45-2h-4.9A2.5 2.5 0 0 0 12 22Zm7-6V11a7 7 0 1 0-14 0v5L3 18v1h18v-1l-2-2Z" />,
    help: <path d="M12 2a10 10 0 1 0 10 10A10 10 0 0 0 12 2Zm0 17a1.25 1.25 0 1 1 1.25-1.25A1.25 1.25 0 0 1 12 19Zm1.48-7.89-.65.44a1.7 1.7 0 0 0-.83 1.45v.5h-2v-.68a2.8 2.8 0 0 1 1.36-2.39l.9-.61a1.6 1.6 0 1 0-2.54-1.3H8A3.6 3.6 0 1 1 13.48 11.11Z" />,
    menu: <path d="M4 7h16v2H4V7Zm0 5h16v2H4v-2Zm0 5h16v2H4v-2Z" />,
    logout: <path d="M10 17v-3H3v-4h7V7l5 5-5 5Zm8 3h-6v-2h6V6h-6V4h6a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2Z" />,
    download: <path d="M5 20h14v-2H5v2Zm7-18v10.17l3.59-3.58L17 10l-5 5-5-5 1.41-1.41L11 12.17V2h1Z" />,
    plus: <path d="M19 11h-6V5h-2v6H5v2h6v6h2v-6h6v-2Z" />,
    close: <path d="m18.3 5.71-1.41-1.42L12 9.17 7.11 4.29 5.7 5.71 10.59 10.6 5.7 15.49l1.41 1.42L12 12.01l4.89 4.9 1.41-1.42-4.89-4.89 4.89-4.89Z" />,
    clock: <path d="M12 2a10 10 0 1 0 10 10A10 10 0 0 0 12 2Zm1 11h-6V11h4V6h2v7Z" />,
    check: <path d="M9 16.17 4.83 12l-1.42 1.41L9 19 21 7l-1.41-1.41L9 16.17Z" />,
    warning: <path d="M1 21h22L12 2 1 21Zm12-3h-2v-2h2v2Zm0-4h-2v-4h2v4Z" />,
    filter: <path d="M3 5h18v2H3V5Zm4 6h10v2H7v-2Zm3 6h4v2h-4v-2Z" />,
    settings: <path d="m19.14 12.94.04-.94-.04-.94 2.03-1.58-1.92-3.32-2.39.96a7.27 7.27 0 0 0-1.63-.95L14.96 2h-3.92l-.27 2.17c-.57.22-1.12.54-1.63.95l-2.39-.96-1.92 3.32 2.03 1.58-.04.94.04.94-2.03 1.58 1.92 3.32 2.39-.96c.51.41 1.06.73 1.63.95L11.04 22h3.92l.27-2.17c.57-.22 1.12-.54 1.63-.95l2.39.96 1.92-3.32-2.03-1.58ZM13 15h-2v-6h2v6Z" />,
    upload: <path d="M5 20h14v-2H5v2Zm7-18 5 5h-3v6h-4V7H7l5-5Z" />,
    calendar: <path d="M7 2h2v2h6V2h2v2h3a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h3V2Zm13 8H4v10h16V10Z" />,
  };

  return (
    <svg viewBox="0 0 24 24" aria-hidden="true" className={cls("icon", className)} fill="currentColor">
      {paths[name]}
    </svg>
  );
}

export function Button({
  children,
  tone = "primary",
  onClick,
  type = "button",
  icon,
  disabled,
  className,
  form,
}: {
  children: ReactNode;
  tone?: "primary" | "secondary" | "ghost" | "danger";
  onClick?: () => void;
  type?: "button" | "submit";
  icon?: ReactNode;
  disabled?: boolean;
  className?: string;
  form?: string;
}) {
  return (
    <button
      form={form}
      type={type}
      onClick={onClick}
      disabled={disabled}
      className={cls("btn", `btn-${tone}`, className)}
    >
      {icon}
      <span>{children}</span>
    </button>
  );
}

export function IconButton({
  icon,
  label,
  onClick,
  tone = "ghost",
}: {
  icon: ReactNode;
  label: string;
  onClick?: () => void;
  tone?: "ghost" | "secondary";
}) {
  return (
    <button
      type="button"
      className={cls("icon-button", tone === "secondary" && "icon-button-secondary")}
      onClick={onClick}
      title={label}
    >
      {icon}
    </button>
  );
}

export function Card({ children, className }: PropsWithChildren<{ className?: string }>) {
  return <section className={cls("card", className)}>{children}</section>;
}

export function Badge({ children, tone }: { children: ReactNode; tone?: ReturnType<typeof statusTone> }) {
  return <span className={cls("badge", `badge-${tone ?? "neutral"}`)}>{children}</span>;
}

export function StatCard({
  label,
  value,
  icon,
  hint,
}: {
  label: string;
  value: ReactNode;
  icon: ReactNode;
  hint?: ReactNode;
}) {
  return (
    <Card className="stat-card">
      <div className="stat-card-header">
        <span className="stat-card-label">{label}</span>
        <span className="stat-card-icon">{icon}</span>
      </div>
      <div className="stat-card-value">{value}</div>
      {hint ? <div className="stat-card-hint">{hint}</div> : null}
    </Card>
  );
}

export function PageHeader({
  title,
  description,
  actions,
}: {
  title: string;
  description: string;
  actions?: ReactNode;
}) {
  return (
    <header className="page-header">
      <div>
        <h1>{title}</h1>
        <p>{description}</p>
      </div>
      {actions ? <div className="page-header-actions">{actions}</div> : null}
    </header>
  );
}

export function Drawer({
  open,
  title,
  subtitle,
  onClose,
  children,
  footer,
}: PropsWithChildren<{
  open: boolean;
  title: string;
  subtitle?: string;
  onClose: () => void;
  footer?: ReactNode;
}>) {
  if (!open) {
    return null;
  }

  return (
    <div className="drawer-backdrop" onClick={onClose}>
      <aside className="drawer-panel" onClick={(event) => event.stopPropagation()}>
        <div className="drawer-header">
          <div>
            <h2>{title}</h2>
            {subtitle ? <p>{subtitle}</p> : null}
          </div>
          <IconButton icon={<Icon name="close" />} label="Close drawer" onClick={onClose} />
        </div>
        <div className="drawer-body">{children}</div>
        {footer ? <div className="drawer-footer">{footer}</div> : null}
      </aside>
    </div>
  );
}

export function EmptyState({
  title,
  description,
  action,
}: {
  title: string;
  description: string;
  action?: ReactNode;
}) {
  return (
    <Card className="empty-state">
      <div className="empty-state-illustration">
        <Icon name="results" />
      </div>
      <h3>{title}</h3>
      <p>{description}</p>
      {action}
    </Card>
  );
}

export function SearchableMultiSelect({
  label,
  options,
  value,
  onChange,
  placeholder = "Search items...",
}: {
  label: string;
  options: Array<{ value: string; label: string }>;
  value: string[];
  onChange: (value: string[]) => void;
  placeholder?: string;
}) {
  const [filter, setFilter] = useState("");
  const filtered = useMemo(
    () =>
      options.filter((option) =>
        option.label.toLowerCase().includes(filter.toLowerCase()),
      ),
    [filter, options],
  );

  function toggleOption(optionValue: string) {
    if (value.includes(optionValue)) {
      onChange(value.filter((item) => item !== optionValue));
      return;
    }
    onChange([...value, optionValue]);
  }

  return (
    <div className="field simple-list-select">
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline" }}>
        <label>{label}</label>
        <span style={{ fontSize: "0.75rem", color: "var(--color-ink-500)" }}>
          {value.length} selected
        </span>
      </div>

      <div className="list-select-container">
        <div className="search-field" style={{ marginBottom: "0.75rem" }}>
          <Icon name="search" />
          <input
            value={filter}
            onChange={(event) => setFilter(event.target.value)}
            placeholder={placeholder}
          />
        </div>

        <div className="simple-options-list">
          {filtered.length > 0 ? (
            filtered.map((option) => {
              const isSelected = value.includes(option.value);
              return (
                <button
                  key={option.value}
                  type="button"
                  onClick={() => toggleOption(option.value)}
                  className={cls("list-option-item", isSelected && "list-option-item-selected")}
                >
                  <div className="option-checkbox">
                    {isSelected && <Icon name="check" />}
                  </div>
                  <span>{option.label}</span>
                </button>
              );
            })
          ) : (
            <div className="multi-select-empty">No matching items</div>
          )}
        </div>
      </div>
    </div>
  );
}

export function SpinnerLabel({ children }: { children: ReactNode }) {
  return (
    <span className="spinner-label">
      <span className="spinner" />
      <span>{children}</span>
    </span>
  );
}

export function SegmentedControl<T extends string>({
  value,
  options,
  onChange,
}: {
  value: T;
  options: Array<{ label: string; value: T }>;
  onChange: (value: T) => void;
}) {
  return (
    <div className="segmented-control">
      {options.map((option) => (
        <button
          key={option.value}
          type="button"
          className={cls("segmented-option", value === option.value && "segmented-option-active")}
          onClick={() => onChange(option.value)}
        >
          {option.label}
        </button>
      ))}
    </div>
  );
}

export function ProgressStepper({
  steps,
}: {
  steps: Array<{ label: string; state: "done" | "active" | "pending" }>;
}) {
  return (
    <div className="progress-stepper">
      {steps.map((step, index) => (
        <div key={step.label} className="progress-step">
          <div className={cls("progress-dot", `progress-dot-${step.state}`)}>{index + 1}</div>
          <div className="progress-step-copy">
            <strong>{step.label}</strong>
            <span>{step.state}</span>
          </div>
        </div>
      ))}
    </div>
  );
}
