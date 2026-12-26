import type { Metadata, Viewport } from "next";
import type { ReactNode } from "react";
import "./globals.css";

export const metadata: Metadata = {
  title: { default: "HoaxGuard AI, periksa berita sebelum percaya", template: "%s | HoaxGuard AI" },
  description: "Periksa teks, gambar, dan tautan berita dengan riset multi-sumber. Setiap kesimpulan disertai bukti yang bisa dibuka.",
};
export const viewport: Viewport = { themeColor: "#ffd23f" };

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="id" data-scroll-behavior="smooth">
      <body>{children}</body>
    </html>
  );
}
