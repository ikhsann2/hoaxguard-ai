import Link from "next/link";
import type { ReactNode } from "react";
import { LinkButton, Logo } from "./ui";

export function SiteNav() {
  return (
    <header className="bg-navy text-white">
      <div className="wrap flex items-center justify-between gap-4 py-4">
        <Link href="/" aria-label="HoaxGuard, beranda">
          <Logo light />
        </Link>
        <nav aria-label="Utama" className="flex items-center gap-6">
          <Link href="/#cara-kerja" className="hover:underline max-md:hidden">
            Cara kerja
          </Link>
          <Link href="/#fitur" className="hover:underline max-md:hidden">
            Fitur
          </Link>
          <Link href="/#harga" className="hover:underline max-md:hidden">
            Harga
          </Link>
          <Link href="/masuk" className="hover:underline">
            Masuk
          </Link>
          <LinkButton href="/daftar" look="light" className="max-sm:hidden">
            Buat akun
          </LinkButton>
        </nav>
      </div>
    </header>
  );
}

export function SiteFooter() {
  return (
    <footer className="bg-navy text-[#c8d6ea]">
      <div className="wrap flex flex-wrap items-start justify-between gap-8 py-10">
        <div>
          <Logo light />
          <p className="mt-2 max-w-[44ch] text-[0.95rem]">Kesimpulan HoaxGuard dibuat dari bukti yang bisa kamu buka sendiri, dan tetap bisa keliru. Periksa sumbernya.</p>
        </div>
        <nav aria-label="Kaki halaman" className="flex flex-wrap gap-x-8 gap-y-2">
          <Link href="/#faq" className="hover:underline">
            Pertanyaan umum
          </Link>
          <Link href="/privasi" className="hover:underline">
            Kebijakan privasi
          </Link>
          <Link href="/syarat" className="hover:underline">
            Syarat layanan
          </Link>
        </nav>
      </div>
    </footer>
  );
}

export function DocPage({ title, children }: { title: string; children: ReactNode }) {
  return (
    <>
      <SiteNav />
      <main className="wrap prose-doc py-14">
        <h1 className="mb-6 text-4xl font-bold tracking-tight">{title}</h1>
        {children}
      </main>
      <SiteFooter />
    </>
  );
}
