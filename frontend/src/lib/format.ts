import type { ClaimStatus, Report, Status } from "./types";

export const STATUS: Record<Status, { label: string; tone: string; text: string }> = {
  TRUE: { label: "Terbukti benar", tone: "bg-ok", text: "text-ok" },
  FALSE: { label: "Terbukti salah / hoaks", tone: "bg-bad", text: "text-bad" },
  MISLEADING: { label: "Menyesatkan", tone: "bg-warn", text: "text-warn" },
  UNVERIFIED: { label: "Belum terverifikasi", tone: "bg-slate", text: "text-slate" },
  MIXED: { label: "Campuran", tone: "bg-mixed", text: "text-mixed" },
};
export const CLAIM: Record<ClaimStatus, { label: string; text: string; bar: string }> = {
  SUPPORTED: { label: "Didukung bukti", text: "text-ok", bar: "border-ok" },
  CONTRADICTED: { label: "Dibantah bukti", text: "text-bad", bar: "border-bad" },
  MISLEADING: { label: "Konteks tidak sesuai", text: "text-warn", bar: "border-warn" },
  CONFLICTING: { label: "Bukti berselisih", text: "text-mixed", bar: "border-mixed" },
  INSUFFICIENT: { label: "Bukti belum cukup", text: "text-slate", bar: "border-[#9fb0c8]" },
};
export const STRENGTH = { NONE: "Belum ada", WEAK: "Lemah", MEDIUM: "Sedang", STRONG: "Kuat" } as const;
export const LEVEL = { LOW: "Rendah", MEDIUM: "Sedang", HIGH: "Tinggi" } as const;
export const KIND = { text: "Teks", image: "Gambar", url: "URL" } as const;
export const IMAGE_VERDICT = {
  AUTHENTIC_CONTEXT_OK: "Gambar autentik dan konteksnya sesuai",
  AUTHENTIC_WRONG_CONTEXT: "Gambar autentik, tetapi konteksnya salah",
  LIKELY_MANIPULATED: "Gambar kemungkinan dimanipulasi",
  UNVERIFIED: "Gambar belum dapat diverifikasi",
} as const;
export const ISSUE: Record<string, string> = { TIME: "waktu", PLACE: "tempat", EVENT: "peristiwa atau penyajian" };

const TZ = "Asia/Jakarta";
export const date = (iso: string | null | undefined) =>
  iso ? new Date(iso).toLocaleDateString("id-ID", { day: "numeric", month: "long", year: "numeric", timeZone: TZ }) : "tidak diketahui";
export const dateTime = (iso: string | null | undefined) =>
  iso ? `${new Date(iso).toLocaleString("id-ID", { day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit", timeZone: TZ })} WIB` : "";
export const rupiah = (n: number) => `Rp${n.toLocaleString("id-ID")}`;
export const percent = (v: number | null | undefined) => (v == null ? "belum ada" : `${(v * 100).toLocaleString("id-ID", { maximumFractionDigits: 1 })}%`);

/** Hanya tautan web biasa yang boleh diklik; sumber berasal dari luar. */
export const safeUrl = (u: string) => (/^https?:\/\//i.test(u) ? u : undefined);

export function asText(r: Report): string {
  const lines = [r.title, `Status: ${r.verification_status ? STATUS[r.verification_status].label : ""}`, "", r.summary, ""];
  r.claims.forEach((c, i) => lines.push(`${i + 1}. ${c.claim}`, `   ${CLAIM[c.status].label}. ${c.explanation}`));
  if (r.sources.length) lines.push("", "Sumber:", ...r.sources.map((s) => `- ${s.title} (${s.publisher}), ${s.url}`));
  lines.push("", r.recommendation);
  return lines.join("\n");
}
