"use client";

import { useState } from "react";
import { useSession } from "@/components/Shell";
import { Button, Loading, Notice, PageHead } from "@/components/ui";
import { api, ApiError, download, useApi } from "@/lib/api";
import { date, rupiah } from "@/lib/format";
import type { Plan } from "@/lib/types";

type Payment = { id: string; invoice_no: string; amount: number; status: string; created_at: string; checkout_url: string };
const PAY = { paid: "Lunas", pending: "Menunggu pembayaran", failed: "Gagal", expired: "Kedaluwarsa", refunded: "Dikembalikan" } as Record<string, string>;

export default function Page() {
  const { usage, refresh, profile } = useSession();
  const plans = useApi<{ plans: Plan[]; payment_ready: boolean }>("/subscription/plans");
  const pays = useApi<Payment[]>("/subscription/payments");
  const [msg, setMsg] = useState<{ tone: "ok" | "error"; text: string } | null>(null);
  const [busy, setBusy] = useState(false);

  async function act(fn: () => Promise<string>) {
    setBusy(true);
    try {
      setMsg({ tone: "ok", text: await fn() });
      refresh();
    } catch (e) {
      setMsg({ tone: "error", text: (e as ApiError).message });
    } finally {
      setBusy(false);
    }
  }
  const premium = plans.data?.plans.find((p) => p.id === "premium");
  const trial = plans.data?.plans.find((p) => p.id === "trial");
  const paid = usage.status === "active";
  return (
    <>
      <PageHead title="Langganan" />
      {msg && (
        <div className="mb-6">
          <Notice tone={msg.tone}>{msg.text}</Notice>
        </div>
      )}
      <section className="rounded-md bg-ice p-6">
        <h2 className="text-xl font-bold">Paket {usage.plan_name}</h2>
        <p className="mt-1">
          {usage.used} dari {usage.quota} analisis terpakai. {usage.ends_at ? `Berlaku sampai ${date(usage.ends_at)}.` : "Tidak ada batas waktu."}
          {usage.cancel_at_period_end && " Langganan dihentikan dan tidak akan diperpanjang."}
        </p>
        {paid && !usage.cancel_at_period_end && (
          <Button look="quiet" className="mt-2" busy={busy} onClick={() => act(async () => (await api("/subscription/cancel", { method: "POST" }), `Langganan dihentikan. Akses Premium tetap berlaku sampai ${date(usage.ends_at)}.`))}>
            Hentikan langganan
          </Button>
        )}
      </section>

      {!plans.data ? (
        plans.error ? <Notice tone="error">{plans.error.message}</Notice> : <Loading />
      ) : (
        <div className="mt-10 grid gap-10 md:grid-cols-2">
          {trial && usage.trial_available && (
            <section>
              <h2 className="text-xl font-bold">{trial.name}</h2>
              <p className="mt-1 mb-4">{trial.description} Berakhir sendiri tanpa penagihan.</p>
              <Button busy={busy} disabled={!profile.email_verified} onClick={() => act(async () => `Uji coba aktif sampai ${date((await api<{ ends_at: string }>("/subscription/trial", { method: "POST" })).ends_at)}.`)}>
                Mulai uji coba {trial.duration_days} hari
              </Button>
            </section>
          )}
          {premium && (
            <section>
              <h2 className="text-xl font-bold">
                {premium.name}, {rupiah(premium.price_idr)} per {premium.duration_days} hari
              </h2>
              <ul className="mt-2 mb-4 list-disc pl-5">
                {premium.features.map((f) => (
                  <li key={f}>{f}</li>
                ))}
              </ul>
              {plans.data.payment_ready ? (
                <Button
                  look="dark"
                  busy={busy}
                  onClick={() =>
                    act(async () => {
                      location.href = (await api<{ checkout_url: string }>("/subscription/checkout", { body: { plan_id: "premium" } })).checkout_url;
                      return "Membuka halaman pembayaran.";
                    })
                  }
                >
                  {paid ? "Perpanjang Premium" : "Bayar Premium"}
                </Button>
              ) : (
                <Notice>Pembayaran belum diaktifkan. Admin perlu mengisi key Midtrans atau Xendit.</Notice>
              )}
            </section>
          )}
        </div>
      )}

      <h2 className="mt-14 mb-3 text-xl font-bold">Riwayat pembayaran</h2>
      {pays.data?.length ? (
        <ul className="divide-y divide-line border-y border-line">
          {pays.data.map((p) => (
            <li key={p.id} className="flex flex-wrap items-center justify-between gap-x-6 gap-y-1 py-3">
              <span>
                {p.invoice_no}
                <span className="block text-sm text-slate">{date(p.created_at)}</span>
              </span>
              <span className="tabular-nums">{rupiah(p.amount)}</span>
              <span className="font-semibold">{PAY[p.status]}</span>
              <span className="flex gap-5">
                {p.checkout_url && (
                  <a href={p.checkout_url} className="inline-flex min-h-11 items-center font-semibold text-blue underline underline-offset-4">
                    Bayar
                  </a>
                )}
                <Button look="quiet" onClick={() => act(async () => (await download(`/subscription/payments/${p.id}/invoice`, `${p.invoice_no.replaceAll("/", "-")}.pdf`), "Invoice diunduh."))}>
                  Unduh invoice
                </Button>
              </span>
            </li>
          ))}
        </ul>
      ) : (
        <p className="text-slate">Belum ada pembayaran.</p>
      )}
    </>
  );
}
