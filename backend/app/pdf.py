"""Laporan verifikasi dan invoice dalam PDF."""
import io
from datetime import datetime, timedelta
from xml.sax.saxutils import escape

from reportlab.lib.colors import HexColor, white
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import HRFlowable, KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

NAVY, BLUE, GREY = HexColor("#0B1F3F"), HexColor("#1D5BBF"), HexColor("#51617A")
STATUS = {
    "TRUE": ("Terbukti benar", "#0F7B5F"), "FALSE": ("Terbukti salah / hoaks", "#B3261E"), "MISLEADING": ("Menyesatkan", "#A65300"),
    "UNVERIFIED": ("Belum terverifikasi", "#51617A"), "MIXED": ("Campuran", "#6B4BA3"),
}
CLAIM = {"SUPPORTED": "Didukung bukti", "CONTRADICTED": "Dibantah bukti", "MISLEADING": "Konteks tidak sesuai", "CONFLICTING": "Bukti berselisih", "INSUFFICIENT": "Bukti belum cukup"}
STRENGTH = {"NONE": "Belum ada", "WEAK": "Lemah", "MEDIUM": "Sedang", "STRONG": "Kuat"}
LEVEL = {"LOW": "Rendah", "MEDIUM": "Sedang", "HIGH": "Tinggi"}

body = ParagraphStyle("body", fontName="Helvetica", fontSize=10.5, leading=15, textColor=NAVY)
small = ParagraphStyle("small", parent=body, fontSize=9, leading=12.5, textColor=GREY)
h1 = ParagraphStyle("h1", parent=body, fontName="Helvetica-Bold", fontSize=18, leading=23)
h2 = ParagraphStyle("h2", parent=body, fontName="Helvetica-Bold", fontSize=12.5, leading=17, spaceBefore=12, spaceAfter=5)


def _latin(s: str) -> str:
    """Font bawaan PDF hanya mendukung Latin-1."""
    for a, b in (("“", '"'), ("”", '"'), ("‘", "'"), ("’", "'"), ("–", "-"), ("—", "-"), ("…", "...")):
        s = s.replace(a, b)
    return escape(s.encode("latin-1", "ignore").decode("latin-1"))


def _p(s: str, style=body) -> Paragraph:
    return Paragraph(_latin(s), style)


def wib(iso: str | None, clock: bool = False) -> str:
    if not iso:
        return "tidak diketahui"
    d = datetime.fromisoformat(iso.rstrip("Z")) + timedelta(hours=7)
    return d.strftime("%d-%m-%Y %H:%M WIB" if clock else "%d-%m-%Y")


def _doc(buf: io.BytesIO, title: str, foot: str) -> SimpleDocTemplate:
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm, topMargin=20 * mm, bottomMargin=20 * mm, title=title, author="HoaxGuard AI")

    def footer(c, d):
        c.setFont("Helvetica", 8)
        c.setFillColor(GREY)
        c.drawString(20 * mm, 12 * mm, foot)
        c.drawRightString(190 * mm, 12 * mm, f"Halaman {d.page}")

    doc.footer = footer
    return doc


def report_pdf(r: dict) -> bytes:
    buf = io.BytesIO()
    doc = _doc(buf, "Laporan verifikasi HoaxGuard", f"HoaxGuard AI, laporan {r['id'][:8]}")
    label, color = STATUS[r["verification_status"]]
    badge = Table([[Paragraph(label, ParagraphStyle("b", parent=body, fontName="Helvetica-Bold", fontSize=12, textColor=white))]], colWidths=[170 * mm])
    badge.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), HexColor(color)), ("TOPPADDING", (0, 0), (-1, -1), 7), ("BOTTOMPADDING", (0, 0), (-1, -1), 9), ("LEFTPADDING", (0, 0), (-1, -1), 10)]))
    conf = f"{r['confidence_score']}% (terkalibrasi)" if r["confidence_calibrated"] else f"{LEVEL[r['confidence_level']]} (belum dikalibrasi, bukan persentase)"
    c = r["completeness"]
    ok = sum(x["state"] == "ok" for x in c.get("checks", []))
    flow = [
        _p("Laporan verifikasi", small), _p(r["title"], h1), Spacer(1, 6), badge, Spacer(1, 8), _p(r["summary"]), Spacer(1, 8),
        _p(f"Kekuatan bukti: {STRENGTH[r['evidence_strength']]}. Keyakinan sistem: {conf}. Kelengkapan riset: {ok} dari {len(c.get('checks', []))} layanan menjawab. Diperiksa {wib(r['finished_at'], True)}.", small),
        _p("Alasan kesimpulan", h2), *[_p("- " + x) for x in r["reasons"]],
        _p("Klaim yang diperiksa", h2),
    ]
    by_id = {s["id"]: s for s in r["sources"]}
    for i, cl in enumerate(r["claims"], 1):
        block = [_p(f"{i}. {cl['claim']}"), _p(f"{CLAIM[cl['status']]}. {cl['explanation']}", small)]
        for e in cl["evidence"]:
            if e["stance"] != "NEUTRAL" and e["source_id"] in by_id:
                side = "Mendukung" if e["stance"] == "SUPPORT" else "Membantah"
                quote = f' "{e["quote"]}"' if e["quote"] else ""
                block.append(_p(f"{side}, {by_id[e['source_id']]['publisher']}: {e['explanation']}{quote}", small))
        flow += [KeepTogether(block), Spacer(1, 6)]
    if r["image"]:
        flow += [_p("Pemeriksaan gambar", h2), _p(r["image"]["explanation"])]
    flow += [_p("Sumber referensi", h2)]
    if not r["sources"]:
        flow.append(_p("Tidak ada sumber relevan yang ditemukan."))
    for s in r["sources"]:
        flow += [
            KeepTogether([
                _p(s["title"]),
                _p(f"{s['publisher']} ({s['credibility'].get('label', '')}). Terbit {wib(s['published_at'])}. Diakses {wib(s['accessed_at'])}.", small),
                Paragraph(f'<font color="#1D5BBF">{_latin(s["url"])}</font>', small) if not s["url"].startswith(("http://", "https://")) else
                Paragraph(f'<link href="{_latin(s["url"]).replace(chr(34), "%22")}" color="#1D5BBF">{_latin(s["url"])}</link>', small),
            ]),
            Spacer(1, 5),
        ]
    if r["limitations"]:
        flow += [_p("Keterbatasan", h2), *[_p("- " + x, small) for x in r["limitations"]]]
    flow += [_p("Saran", h2), _p(r["recommendation"])]
    doc.build(flow, onFirstPage=doc.footer, onLaterPages=doc.footer)
    return buf.getvalue()


def invoice_pdf(p, plan, user) -> bytes:
    buf = io.BytesIO()
    doc = _doc(buf, f"Invoice {p.invoice_no}", "HoaxGuard AI")
    status = {"paid": "Lunas", "pending": "Menunggu pembayaran", "failed": "Gagal", "expired": "Kedaluwarsa", "refunded": "Dikembalikan"}[p.status]
    amount = "Rp" + f"{p.amount:,}".replace(",", ".")
    rows = [["Keterangan", "Jumlah"], [_latin(f"Paket {plan.name}, {plan.duration_days or 30} hari"), amount], ["Total", amount]]
    t = Table(rows, colWidths=[120 * mm, 50 * mm])
    t.setStyle(TableStyle([
        ("FONT", (0, 0), (-1, -1), "Helvetica", 10.5), ("FONT", (0, 0), (-1, 0), "Helvetica-Bold", 10.5), ("FONT", (0, -1), (-1, -1), "Helvetica-Bold", 10.5),
        ("LINEBELOW", (0, 0), (-1, 0), 1, NAVY), ("LINEABOVE", (0, -1), (-1, -1), 0.5, GREY), ("ALIGN", (1, 0), (1, -1), "RIGHT"),
        ("TEXTCOLOR", (0, 0), (-1, -1), NAVY), ("BOTTOMPADDING", (0, 0), (-1, -1), 8), ("TOPPADDING", (0, 0), (-1, -1), 8),
    ]))
    doc.build([
        _p("Invoice", h1), _p(p.invoice_no, small), HRFlowable(width="100%", color=NAVY, spaceBefore=8, spaceAfter=10),
        _p(f"Kepada: {user.profile.full_name} ({user.email})"), _p(f"Tanggal: {wib(p.created_at.isoformat())}"), _p(f"Status: {status}"), Spacer(1, 14), t,
    ], onFirstPage=doc.footer, onLaterPages=doc.footer)
    return buf.getvalue()
