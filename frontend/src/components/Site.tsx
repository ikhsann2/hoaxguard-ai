import Link from "next/link";
import type { ReactNode } from "react";
import { LinkButton, Logo } from "./ui";

const nav = "bg-[linear-gradient(currentColor,currentColor)] bg-[length:0_2px] bg-[0_100%] bg-no-repeat py-1 font-semibold transition-[background-size] duration-300 hover:bg-[length:100%_2px]";

export function SiteNav() {
  return (
    <header className="bg-marker">
      <div className="wrap flex items-center justify-between gap-4 py-4">
        <Link href="/" aria-label="HoaxGuard, beranda">
          <Logo />
        </Link>
        <nav aria-label="Utama" className="flex items-center gap-6">
          <Link href="/#cara-kerja" className={`${nav} max-md:hidden`}>
            Cara kerja
          </Link>
          <Link href="/#fitur" className={`${nav} max-md:hidden`}>
            Fitur
          </Link>
          <Link href="/#harga" className={`${nav} max-md:hidden`}>
            Harga
          </Link>
          <Link href="/masuk" className={nav}>
            Masuk
          </Link>
          <LinkButton href="/daftar" className="max-sm:hidden [--fill:#fff]!">
            Buat akun
          </LinkButton>
        </nav>
      </div>
    </header>
  );
}

export function SiteFooter() {
  return (
    <footer className="on-dark overflow-hidden bg-ink text-white">
      <div className="wrap pt-14">
        <div className="flex flex-wrap items-start justify-between gap-8">
          <p className="max-w-[46ch]">Kesimpulan HoaxGuard dibuat dari bukti yang bisa kamu buka sendiri, dan tetap bisa keliru. Jadi, periksa juga sumbernya.</p>
          <nav aria-label="Kaki halaman" className="flex flex-wrap gap-x-8 gap-y-2">
            <Link href="/#faq" className={nav}>
              Pertanyaan umum
            </Link>
            <Link href="/privasi" className={nav}>
              Kebijakan privasi
            </Link>
            <Link href="/syarat" className={nav}>
              Syarat layanan
            </Link>
          </nav>
        </div>
        <p className="headline mt-12 -mb-[0.13em] text-[clamp(4.5rem,21.5vw,17.5rem)] leading-[0.8]! whitespace-nowrap text-marker select-none" aria-hidden="true">
          HoaxGuard
        </p>
      </div>
    </footer>
  );
}

export function DocPage({ title, children }: { title: string; children: ReactNode }) {
  return (
    <>
      <SiteNav />
      <main className="wrap prose-doc py-14">
        <h1 className="headline mb-6 text-6xl">{title}</h1>
        {children}
      </main>
      <SiteFooter />
    </>
  );
}
