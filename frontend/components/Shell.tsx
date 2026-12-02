"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const LINKS = [
  ["/", "Overview"],
  ["/map", "Mapper"],
  ["/register", "Pre-register"],
  ["/protocols", "Protocols"],
  ["/dashboard", "Editor"],
  ["/evidence", "Evidence"],
  ["/validation", "TRL 5"],
];

export function Shell({ children }: { children: React.ReactNode }) {
  const path = usePathname();
  return (
    <div>
      <header className="top">
        <div className="brand">
          <span className="mark">SI-1</span>
          <div>
            <strong>CardioCytokineTx</strong>
            <em>Translational protocol, registered before the manuscript</em>
          </div>
        </div>
        <nav>
          {LINKS.map(([href, label]) => {
            const on = href === "/" ? path === "/" : path.startsWith(href);
            return (
              <Link key={href} href={href} className={on ? "on" : ""}>
                {label}
              </Link>
            );
          })}
        </nav>
      </header>
      <main>{children}</main>
    </div>
  );
}
