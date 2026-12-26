"use client";

import {
  BarChart3, CreditCard, FileText, Flag, History, Image as ImageIcon, KeyRound, LayoutDashboard, Link2, LogOut, Menu, Package, Scale, Search, Settings, ShieldCheck, Users,
  Wallet, X,
} from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { createContext, Suspense, useContext, useEffect, useState, type ReactNode } from "react";
import { api, ApiError, useApi } from "@/lib/api";
import { date } from "@/lib/format";
import type { Profile, Usage } from "@/lib/types";
import { Button, LinkButton, Loading, Logo, Notice } from "./ui";

type Session = { profile: Profile; usage: Usage; refresh: () => void };
const Ctx = createContext<Session | null>(null);
export const useSession = () => useContext(Ctx)!;

const USER_NAV = [
  ["/app", "Dashboard", LayoutDashboard],
  ["/app/verifikasi?mode=teks", "Verifikasi Berita", Search],
  ["/app/verifikasi?mode=gambar", "Verifikasi Gambar", ImageIcon],
  ["/app/verifikasi?mode=url", "Verifikasi URL", Link2],
  ["/app/riwayat", "Riwayat Analisis", History],
  ["/app/laporan", "Laporan Saya", FileText],
  ["/app/langganan", "Langganan", CreditCard],
  ["/app/akun", "Pengaturan Akun", Settings],
] as const;
const ADMIN_NAV = [
  ["/admin", "Ringkasan", BarChart3],
  ["/admin/pengguna", "Pengguna", Users],
  ["/admin/paket", "Paket dan harga", Package],
  ["/admin/transaksi", "Transaksi", Wallet],
  ["/admin/layanan", "Layanan dan API key", KeyRound],
  ["/admin/kualitas", "Kualitas hasil", Scale],
  ["/admin/pengaduan", "Pengaduan", Flag],
] as const;

function NavList({ admin, isAdmin, close }: { admin: boolean; isAdmin: boolean; close: () => void }) {
  const path = usePathname();
  const mode = useSearchParams().get("mode") ?? "teks";
  const router = useRouter();
  const row = "group relative isolate flex min-h-11 items-center gap-3 px-3 py-2 font-semibold";
  const swipe = "absolute inset-y-1 inset-x-0 -z-10 origin-left -skew-x-6 rounded-sm bg-marker transition-transform duration-300 ease-(--ease-slide)";
  return (
    <nav aria-label={admin ? "Admin" : "Dashboard"} className="flex grow flex-col gap-0.5">
      {(admin ? ADMIN_NAV : USER_NAV).map(([href, label, Icon]) => {
        const [p, q] = href.split("?mode=");
        const on = q ? path === p && mode === q : path === p;
        return (
          <Link key={href} href={href} onClick={close} aria-current={on ? "page" : undefined} className={row}>
            <span className={`${swipe} ${on ? "scale-x-100" : "scale-x-0 opacity-50 group-hover:scale-x-100"}`} aria-hidden="true" />
            <Icon size={20} aria-hidden="true" className="transition-transform duration-300 group-hover:-rotate-8" /> {label}
          </Link>
        );
      })}
      <div className="mt-auto flex flex-col gap-0.5 border-t-2 border-ink/15 pt-3">
        {isAdmin && (
          <Link href={admin ? "/app" : "/admin"} onClick={close} className={row}>
            <span className={`${swipe} scale-x-0 opacity-50 group-hover:scale-x-100`} aria-hidden="true" />
            <ShieldCheck size={20} aria-hidden="true" /> {admin ? "Kembali ke dashboard" : "Halaman admin"}
          </Link>
        )}
        <button
          type="button"
          className={`${row} text-left`}
          onClick={async () => {
            await api("/auth/logout", { method: "POST" }).catch(() => null);
            router.push("/masuk");
          }}
        >
          <span className={`${swipe} scale-x-0 opacity-50 group-hover:scale-x-100`} aria-hidden="true" />
          <LogOut size={20} aria-hidden="true" /> Keluar
        </button>
      </div>
    </nav>
  );
}

function VerifyBanner() {
  const [link, setLink] = useState<string | null>(null);
  const [msg, setMsg] = useState("");
  useEffect(() => setLink(sessionStorage.getItem("hg_dev_link")), []);
  return (
    <div className="mb-8">
      <Notice tone="warn">
        <p className="font-semibold">Verifikasi email kamu untuk mulai menganalisis.</p>
        <p className="mb-3">
          {link ? "Mode lokal: pengiriman email belum diatur, jadi kamu bisa memverifikasi langsung dari sini." : msg || "Buka tautan yang kami kirim ke emailmu."}
        </p>
        {link ? (
          <LinkButton href={link}>Buka tautan verifikasi</LinkButton>
        ) : (
          <Button
            look="outline"
            onClick={async () => {
              try {
                const r = await api<{ dev_link?: string }>("/auth/resend-verification", { method: "POST" });
                if (r.dev_link) setLink(r.dev_link);
                else setMsg("Tautan baru sudah dikirim. Periksa juga folder spam.");
              } catch (e) {
                setMsg((e as ApiError).message);
              }
            }}
          >
            Kirim ulang tautan
          </Button>
        )}
      </Notice>
    </div>
  );
}

function EndingBanner({ usage }: { usage: Usage }) {
  const left = usage.ends_at ? (new Date(usage.ends_at).getTime() - Date.now()) / 86_400_000 : 99;
  if (left > 2) return null;
  return (
    <div className="mb-8">
      <Notice>
        {usage.plan_name} berakhir pada {date(usage.ends_at)}. Tidak ada penagihan otomatis.{" "}
        <Link href="/app/langganan" className="link">
          Lihat paket
        </Link>
      </Notice>
    </div>
  );
}

export function Shell({ admin = false, children }: { admin?: boolean; children: ReactNode }) {
  const router = useRouter();
  const path = usePathname();
  const [open, setOpen] = useState(false);
  const p = useApi<Profile>("/user/profile");
  const u = useApi<Usage>("/user/usage");
  const signedOut = p.error?.status === 401;
  useEffect(() => {
    if (signedOut) router.replace(`/masuk?lanjut=${encodeURIComponent(path + location.search)}`);
  }, [signedOut, router, path]);

  const error = (p.error ?? u.error) as ApiError | null;
  const ready = p.data && u.data;
  return (
    <div className="min-h-dvh lg:grid lg:grid-cols-[268px_1fr]">
      <aside className="border-line bg-tint max-lg:border-b-2 lg:sticky lg:top-0 lg:flex lg:h-dvh lg:flex-col lg:overflow-y-auto lg:px-4 lg:py-6">
        <div className="flex items-center justify-between px-5 py-3 lg:px-3 lg:pt-0 lg:pb-7">
          <Link href="/" aria-label="HoaxGuard, beranda">
            <Logo />
          </Link>
          <button type="button" className="grid size-11 place-items-center lg:hidden" aria-expanded={open} aria-label={open ? "Tutup menu" : "Buka menu"} onClick={() => setOpen(!open)}>
            {open ? <X /> : <Menu />}
          </button>
        </div>
        <div className={`${open ? "flex" : "hidden"} grow flex-col px-3 pb-4 lg:flex lg:px-0 lg:pb-0`}>
          <Suspense>
            <NavList admin={admin} isAdmin={p.data?.role === "admin"} close={() => setOpen(false)} />
          </Suspense>
        </div>
      </aside>
      <main className="min-w-0 px-5 py-8 sm:px-10 lg:py-10">
        <div className="mx-auto max-w-[1080px]">
          {ready ? (
            admin && p.data!.role !== "admin" ? (
              <Notice tone="error">Halaman ini hanya untuk admin.</Notice>
            ) : (
              <Ctx value={{ profile: p.data!, usage: u.data!, refresh: () => (p.reload(), u.reload()) }}>
                {!p.data!.email_verified && <VerifyBanner />}
                {!admin && <EndingBanner usage={u.data!} />}
                {children}
              </Ctx>
            )
          ) : error && !signedOut ? (
            <Notice tone="error">{error.message}</Notice>
          ) : (
            <Loading />
          )}
        </div>
      </main>
    </div>
  );
}
