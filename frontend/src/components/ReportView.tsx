"use client";

import { ExternalLink } from "lucide-react";
import type { CSSProperties, ReactNode } from "react";
import { CLAIM, date, dateTime, IMAGE_VERDICT, ISSUE, KIND, LEVEL, safeUrl, STATUS, STRENGTH } from "@/lib/format";
import type { Claim, Report, Source, Trail } from "@/lib/types";
import { WhenSeen } from "./motion";
import { Stamp } from "./ui";

const HL: Record<Claim["status"], string> = { SUPPORTED: "#c4ecd2", CONTRADICTED: "#fbcfc8", MISLEADING: "#ffdf9e", CONFLICTING: "#e5d3f7", INSUFFICIENT: "#e1e8df" };

function Meter({ filled, of }: { filled: number; of: number }) {
  return (
    <span className="mt-2 flex gap-1" aria-hidden="true">
      {Array.from({ length: of }, (_, i) => (
        <i key={i} className="h-2.5 grow overflow-hidden rounded-[1px] bg-line">
          {i < filled && <i className="grow-x block h-full bg-ink" style={{ "--d": `${0.7 + i * 0.12}s` } as CSSProperties} />}
        </i>
      ))}
    </span>
  );
}

function Section({ title, children, id }: { title: string; children: ReactNode; id?: string }) {
  return (
    <section className="mt-14" id={id}>
      <h2 className="headline mb-5 text-4xl">{title}</h2>
      {children}
    </section>
  );
}

function SourceLink({ s, children }: { s: { url: string; title: string }; children?: ReactNode }) {
  const href = safeUrl(s.url);
  const inner = children ?? s.title;
  if (!href) return <span className="font-semibold">{inner}</span>;
  return (
    <a href={href} target="_blank" rel="noopener noreferrer nofollow" className="link">
      {inner} <ExternalLink size={14} className="inline align-[-1px]" aria-label="buka di tab baru" />
    </a>
  );
}

const VOTE = { SUPPORT: ["Mendukung", "text-ok"], CONTRADICT: ["Membantah", "text-bad"], NEUTRAL: ["Tidak menjawab", "text-slate"] } as const;

function Vote({ v }: { v: keyof typeof VOTE | null | undefined }) {
  return v ? <span className={`font-semibold ${VOTE[v][1]}`}>{VOTE[v][0]}</span> : <span className="text-slate">Tidak ikut</span>;
}

/** Memperlihatkan suara tiap model per sumber, sebelum digabung menjadi satu kesimpulan. */
function TrailTable({ trail, sources }: { trail: Trail[]; sources: Map<string, Source> }) {
  return (
    <details className="mt-4">
      <summary className="font-semibold text-pen">Lihat jejak penalaran ({trail.length} sumber)</summary>
      <p className="mt-2 max-w-[70ch] text-[0.95rem] text-soft">
        Setiap sumber dinilai terpisah oleh model bahasa (Gemini atau Claude) dan model penalaran mDeBERTa. Bila keduanya bertentangan, sumbernya tidak dihitung.
      </p>
      <ul className="mt-3 divide-y divide-line border-y border-line">
        {trail.map((t) => {
          const s = sources.get(t.source_id);
          return (
            <li key={t.source_id} className="py-3 text-[0.95rem]">
              <p className="[overflow-wrap:anywhere]">{s?.publisher}: {s?.title}</p>
              <dl className="mt-1 flex flex-wrap gap-x-6 gap-y-1">
                {t.factcheck ? (
                  <div className="flex gap-1.5"><dt className="text-slate">Pemeriksa fakta</dt><dd><Vote v={t.factcheck} /></dd></div>
                ) : (
                  <>
                    <div className="flex gap-1.5"><dt className="text-slate">Model bahasa</dt><dd><Vote v={t.llm} /></dd></div>
                    <div className="flex gap-1.5"><dt className="text-slate">mDeBERTa</dt><dd><Vote v={t.nli} /></dd></div>
                  </>
                )}
                <div className="flex gap-1.5"><dt className="text-slate">Dihitung sebagai</dt><dd><Vote v={t.final} /></dd></div>
              </dl>
              {t.note && <p className="mt-1 text-sm text-slate">{t.note}</p>}
            </li>
          );
        })}
      </ul>
    </details>
  );
}

function ClaimBlock({ c, sources, trail }: { c: Claim; sources: Map<string, Source>; trail?: Trail[] }) {
  const decisive = c.evidence.filter((e) => e.stance !== "NEUTRAL");
  const neutral = c.evidence.length - decisive.length;
  return (
    <li>
      <WhenSeen as="p" className="font-news text-[1.6rem] leading-snug [overflow-wrap:anywhere]">
        <span className="hl" style={{ "--hl": HL[c.status] } as CSSProperties}>“{c.claim}”</span>
      </WhenSeen>
      <p className="mt-2">
        <strong className={CLAIM[c.status].text}>{CLAIM[c.status].label}.</strong> {c.explanation}
        {c.central && <span className="text-slate"> Ini klaim utama.</span>}
      </p>
      {decisive.length > 0 && (
        <ul className="mt-4 space-y-4">
          {decisive.map((e) => {
            const s = sources.get(e.source_id);
            if (!s) return null;
            return (
              <li key={e.source_id} className="border-l-2 border-ink pl-5">
                <p>
                  <span className={`font-semibold ${e.stance === "SUPPORT" ? "text-ok" : "text-bad"}`}>{e.stance === "SUPPORT" ? "Mendukung" : "Membantah"}</span>, {s.publisher}
                </p>
                {e.quote && <blockquote className="mt-1 font-news text-lg">“{e.quote}”</blockquote>}
                <p className="mt-1 text-[0.95rem]">{e.explanation}</p>
                <p className="mt-1 text-[0.95rem] [overflow-wrap:anywhere]">
                  <SourceLink s={s} />
                </p>
              </li>
            );
          })}
        </ul>
      )}
      {neutral > 0 && <p className="mt-2 text-sm text-slate">{neutral} sumber lain membahas topik terkait tanpa mendukung atau membantah.</p>}
      {!!trail?.length && <TrailTable trail={trail} sources={sources} />}
    </li>
  );
}

/** Tampilan laporan, dipakai di halaman hasil dan halaman yang dibagikan. */
export function ReportView({ r, actions }: { r: Report; actions?: ReactNode }) {
  const st = r.verification_status!;
  const sources = new Map(r.sources.map((s) => [s.id, s]));
  const checks = r.completeness.checks ?? [];
  const ok = checks.filter((c) => c.state === "ok").length;
  const ctx = r.context;
  return (
    <article>
      <p className="text-slate">
        {KIND[r.kind]}, diperiksa {dateTime(r.finished_at)}
      </p>
      <h1 className="mt-2 max-w-[24ch] font-news text-4xl leading-tight font-medium [overflow-wrap:anywhere] sm:text-5xl">{r.title}</h1>
      {safeUrl(r.submitted_url) && (
        <p className="mt-2 [overflow-wrap:anywhere]">
          <SourceLink s={{ url: r.submitted_url, title: r.submitted_url }} />
        </p>
      )}

      <div className="thud torn mt-7 bg-tint" style={{ "--d": "0.3s" } as CSSProperties}>
        <div className="px-5 pt-8 sm:px-8 sm:pt-10">
          <div className="slam w-fit origin-left" style={{ "--d": "0.3s" } as CSSProperties}>
            <Stamp status={st} className="text-[clamp(2.3rem,9vw,5rem)]" />
          </div>
          <p className={`mt-6 text-xl font-bold ${STATUS[st].text}`}>{STATUS[st].label}</p>
          <p className="mt-1 max-w-[68ch] pb-7 text-lg [overflow-wrap:anywhere]">{r.summary}</p>
        </div>
        <dl className="grid border-t-2 border-dashed border-ink/40 pb-3 sm:grid-cols-3">
          <div className="px-5 py-4 sm:px-7">
            <dt className="text-sm text-slate">Kekuatan bukti</dt>
            <dd className="font-semibold">
              {STRENGTH[r.evidence_strength ?? "NONE"]}
              <Meter filled={["NONE", "WEAK", "MEDIUM", "STRONG"].indexOf(r.evidence_strength ?? "NONE")} of={3} />
            </dd>
          </div>
          <div className="px-5 py-4 sm:px-7">
            <dt className="text-sm text-slate">Keyakinan sistem</dt>
            <dd className="font-semibold">
              {r.confidence_calibrated ? `${r.confidence_score}%` : LEVEL[r.confidence_level ?? "LOW"]}
              <span className="mt-0.5 block text-sm font-normal text-slate">{r.confidence_calibrated ? "Sudah dikalibrasi dari peninjauan manusia" : "Belum dikalibrasi, jadi tanpa persentase"}</span>
            </dd>
          </div>
          <div className="px-5 py-4 sm:px-7">
            <dt className="text-sm text-slate">Kelengkapan riset</dt>
            <dd className="font-semibold">
              {ok} dari {checks.length} layanan
              <Meter filled={ok} of={checks.length} />
            </dd>
          </div>
        </dl>
      </div>
      {actions}

      <Section title="Klaim yang diperiksa">
        <ol className="space-y-10">
          {r.claims.map((c, i) => (
            <ClaimBlock key={i} c={c} sources={sources} trail={ctx.reasoning?.[i]} />
          ))}
        </ol>
      </Section>

      {r.image && (
        <Section title="Pemeriksaan gambar">
          <p className="text-lg font-semibold">{IMAGE_VERDICT[r.image.verdict]}</p>
          <p className="mt-1 max-w-[70ch]">{r.image.explanation}</p>
          {r.image.description && <p className="mt-3 max-w-[70ch] text-slate">Isi gambar: {r.image.description}</p>}
          {r.image.ocr_text && (
            <details className="mt-3">
              <summary className="font-semibold text-pen">Teks yang terbaca di gambar</summary>
              <p className="mt-2 rounded-md bg-tint px-4 py-3 font-news text-lg whitespace-pre-wrap">{r.image.ocr_text}</p>
            </details>
          )}
          {r.image.web_matches.length > 0 && (
            <ul className="mt-4 space-y-2">
              {r.image.web_matches.map((m) => (
                <li key={m.url} className="[overflow-wrap:anywhere]">
                  <SourceLink s={{ url: m.url, title: m.title || m.domain }} />
                  <span className="text-slate"> {m.domain}, terbit {date(m.published_at)}</span>
                </li>
              ))}
            </ul>
          )}
        </Section>
      )}

      <div className="grid gap-x-14 lg:grid-cols-2">
        <Section title="Alasan kesimpulan">
          <ul className="space-y-2">
            {r.reasons.map((x) => (
              <li key={x}>{x}</li>
            ))}
          </ul>
        </Section>
        <Section title="Waktu dan konteks">
          <dl className="grid grid-cols-[auto_1fr] gap-x-5 gap-y-2">
            <dt className="text-slate">Waktu diklaim</dt>
            <dd>{ctx.claimed_dates?.join(", ") || "tidak disebut"}</dd>
            <dt className="text-slate">Tempat diklaim</dt>
            <dd>{ctx.claimed_places?.join(", ") || "tidak disebut"}</dd>
            <dt className="text-slate">Sumber tertua</dt>
            <dd>{date(ctx.oldest_source)}</dd>
            <dt className="text-slate">Sumber terbaru</dt>
            <dd>{date(ctx.newest_source)}</dd>
            {!!ctx.issues?.length && (
              <>
                <dt className="text-slate">Perbedaan</dt>
                <dd className="font-semibold text-warn">{ctx.issues.map((i) => ISSUE[i] ?? i).join(", ")}</dd>
              </>
            )}
            {ctx.article && (
              <>
                <dt className="text-slate">Penerbit artikel</dt>
                <dd>
                  {ctx.article.publisher} ({ctx.article.tier}), terbit {date(ctx.article.published_at)}
                </dd>
              </>
            )}
          </dl>
        </Section>
      </div>

      <Section title="Sumber referensi" id="sumber">
        {r.sources.length === 0 ? (
          <p>Tidak ada sumber relevan yang ditemukan. Itu bukan bukti bahwa beritanya salah.</p>
        ) : (
          <ul className="divide-y divide-line border-y-2 border-ink">
            {r.sources.map((s) => (
              <li key={s.id} className="py-4 [overflow-wrap:anywhere]">
                <SourceLink s={s} />
                <p className="mt-1 text-[0.95rem]">
                  {s.publisher}. {s.credibility.label}. {s.rating && <strong>Penilaian: {s.rating}.</strong>} {s.credibility.cites_primary?.length ? `Merujuk ${s.credibility.cites_primary.join(", ")}.` : ""}
                </p>
                <p className="text-sm text-slate">
                  Terbit {date(s.published_at)}. Diakses {date(s.accessed_at)}. {s.relevance}
                </p>
              </li>
            ))}
          </ul>
        )}
      </Section>

      {!!ctx.social?.length && (
        <Section title="Peredaran di media sosial">
          <p className="mb-3 text-slate">Petunjuk bahwa informasinya beredar. Tidak dihitung sebagai bukti.</p>
          <ul className="space-y-2">
            {ctx.social.map((s) => (
              <li key={s.url} className="[overflow-wrap:anywhere]">
                <SourceLink s={s} /> <span className="text-slate">{s.account}, {date(s.published_at)}</span>
              </li>
            ))}
          </ul>
        </Section>
      )}

      <div className="mt-14 bg-marker px-6 py-7 sm:px-8">
        <h2 className="headline text-4xl">Saran untuk pembaca</h2>
        <p className="mt-2 max-w-[60ch] text-xl leading-snug">{r.recommendation}</p>
      </div>

      {r.limitations.length > 0 && (
        <Section title="Keterbatasan pemeriksaan ini">
          <ul className="list-disc space-y-1.5 pl-5 text-soft">
            {r.limitations.map((x) => (
              <li key={x}>{x}</li>
            ))}
          </ul>
        </Section>
      )}
    </article>
  );
}
