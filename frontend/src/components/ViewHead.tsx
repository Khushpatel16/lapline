import type { ReactNode } from "react";

export function ViewHead({
  eyebrow,
  title,
  children,
}: {
  eyebrow: string;
  title: string;
  children?: ReactNode;
}) {
  return (
    <header className="view__head">
      <p className="view__eyebrow">{eyebrow}</p>
      <h2>{title}</h2>
      {children && <p className="view__sub">{children}</p>}
    </header>
  );
}
