import type { Metadata } from "next";
import { Shell } from "../components/Shell";
import "./globals.css";

export const metadata: Metadata = {
  title: "CardioCytokineTx",
  description: "Pre-register a cytokine-to-clinic protocol for cardiovascular special-issue research.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <Shell>{children}</Shell>
      </body>
    </html>
  );
}
