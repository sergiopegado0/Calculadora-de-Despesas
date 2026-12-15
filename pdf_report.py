from __future__ import annotations

from datetime import datetime
from pathlib import Path
import zlib

from budget_model import BudgetManager, format_currency


PAGE_WIDTH = 595
PAGE_HEIGHT = 842
MARGIN_LEFT = 45
MARGIN_RIGHT = 550
CONTENT_WIDTH = MARGIN_RIGHT - MARGIN_LEFT
BOTTOM_LIMIT = 60


def _escape_pdf_text(text: str) -> bytes:
    """Encode text in CP1252 (WinAnsiEncoding) and escape PDF string literals."""
    raw = text.encode("cp1252", errors="replace")
    escaped = bytearray()
    for byte in raw:
        if byte in (40, 41, 92):  # '(', ')', '\'
            escaped.append(92)
        escaped.append(byte)
    return bytes(escaped)


def _truncate_text(text: str, max_chars: int) -> str:
    if len(text) <= max_chars:
        return text
    return text[: max_chars - 3].rstrip() + "..."


class _PdfPageCanvas:
    """Builds PDF drawing commands for a single A4 page."""

    def __init__(self) -> None:
        self.commands: list[bytes] = []

    def rect(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        fill_rgb: tuple[float, float, float] | None = None,
        stroke_rgb: tuple[float, float, float] | None = None,
        line_width: float = 0.8,
    ) -> None:
        parts: list[str] = ["q"]
        if fill_rgb is not None:
            parts.append(f"{fill_rgb[0]:.3f} {fill_rgb[1]:.3f} {fill_rgb[2]:.3f} rg")
        if stroke_rgb is not None:
            parts.append(f"{line_width:.2f} w")
            parts.append(f"{stroke_rgb[0]:.3f} {stroke_rgb[1]:.3f} {stroke_rgb[2]:.3f} RG")
        parts.append(f"{x:.2f} {y:.2f} {w:.2f} {h:.2f} re")
        if fill_rgb is not None and stroke_rgb is not None:
            parts.append("B")
        elif fill_rgb is not None:
            parts.append("f")
        elif stroke_rgb is not None:
            parts.append("S")
        parts.append("Q")
        self.commands.append(" ".join(parts).encode("ascii"))

    def line(
        self,
        x1: float,
        y1: float,
        x2: float,
        y2: float,
        rgb: tuple[float, float, float] = (0.82, 0.85, 0.89),
        width: float = 0.6,
    ) -> None:
        cmd = (
            f"q {width:.2f} w {rgb[0]:.3f} {rgb[1]:.3f} {rgb[2]:.3f} RG "
            f"{x1:.2f} {y1:.2f} m {x2:.2f} {y2:.2f} l S Q"
        )
        self.commands.append(cmd.encode("ascii"))

    def text(
        self,
        x: float,
        y: float,
        content: str,
        size: float = 10,
        bold: bool = False,
        rgb: tuple[float, float, float] = (0.12, 0.15, 0.20),
    ) -> None:
        font_name = "F2" if bold else "F1"
        safe = _escape_pdf_text(content)
        header = (
            f"BT /{font_name} {size:.1f} Tf "
            f"{rgb[0]:.3f} {rgb[1]:.3f} {rgb[2]:.3f} rg "
            f"1 0 0 1 {x:.2f} {y:.2f} Tm ("
        ).encode("ascii")
        footer = b") Tj ET"
        self.commands.append(header + safe + footer)

    def text_right(
        self,
        right_x: float,
        y: float,
        content: str,
        size: float = 10,
        bold: bool = False,
        rgb: tuple[float, float, float] = (0.12, 0.15, 0.20),
    ) -> None:
        # Approximate character width for Helvetica in points for right alignment
        char_factor = 0.54 if bold else 0.50
        est_width = len(content) * size * char_factor
        self.text(max(MARGIN_LEFT, right_x - est_width), y, content, size=size, bold=bold, rgb=rgb)

    def to_stream_bytes(self) -> bytes:
        return b"\n".join(self.commands) + b"\n"


def _assemble_pdf(pages: list[_PdfPageCanvas]) -> bytes:
    """Assemble valid PDF 1.4 bytes with standard Type1 fonts and xref table."""
    objects: list[bytes] = []

    # 1: Catalog, 2: Pages, 3: F1 (Helvetica), 4: F2 (Helvetica-Bold)
    num_pages = len(pages)
    first_page_obj = 5
    page_refs = " ".join(f"{first_page_obj + i * 2} 0 R" for i in range(num_pages))

    objects.append(b"<< /Type /Catalog /Pages 2 0 R >>")
    objects.append(f"<< /Type /Pages /Kids [{page_refs}] /Count {num_pages} >>".encode("ascii"))
    objects.append(
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>"
    )
    objects.append(
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>"
    )

    for idx, page in enumerate(pages):
        page_obj_num = first_page_obj + idx * 2
        content_obj_num = page_obj_num + 1
        compressed = zlib.compress(page.to_stream_bytes())

        page_dict = (
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {PAGE_WIDTH} {PAGE_HEIGHT}] "
            f"/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> "
            f"/Contents {content_obj_num} 0 R >>"
        ).encode("ascii")
        content_stream = (
            f"<< /Length {len(compressed)} /Filter /FlateDecode >>\nstream\n".encode("ascii")
            + compressed
            + b"\nendstream"
        )
        objects.append(page_dict)
        objects.append(content_stream)

    output = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets: list[int] = [0]

    for obj_id, obj_body in enumerate(objects, start=1):
        offsets.append(len(output))
        output.extend(f"{obj_id} 0 obj\n".encode("ascii"))
        output.extend(obj_body)
        output.extend(b"\nendobj\n")

    xref_offset = len(output)
    total_objs = len(objects) + 1
    output.extend(f"xref\n0 {total_objs}\n".encode("ascii"))
    output.extend(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        output.extend(f"{off:010d} 00000 n \n".encode("ascii"))

    output.extend(
        (
            f"trailer\n<< /Size {total_objs} /Root 1 0 R >>\n"
            f"startxref\n{xref_offset}\n%%EOF\n"
        ).encode("ascii")
    )
    return bytes(output)


def generate_budget_pdf_report(manager: BudgetManager, output_path: Path) -> Path:
    """Generate a PDF report reflecting the current income, summary, categories, and expenses."""
    summary = manager.get_summary()
    currency = manager.currency
    now_str = datetime.now().strftime("%d/%m/%Y às %H:%M")

    pages: list[_PdfPageCanvas] = []
    page = _PdfPageCanvas()
    pages.append(page)

    # Top banner
    page.rect(0, PAGE_HEIGHT - 92, PAGE_WIDTH, 92, fill_rgb=(0.11, 0.30, 0.52))
    page.text(
        MARGIN_LEFT,
        PAGE_HEIGHT - 40,
        "Relatório de Orçamento e Despesas",
        size=20,
        bold=True,
        rgb=(1.0, 1.0, 1.0),
    )
    page.text(
        MARGIN_LEFT,
        PAGE_HEIGHT - 64,
        f"Gerado em {now_str}  |  Moeda: {currency}",
        size=10,
        bold=False,
        rgb=(0.86, 0.92, 0.98),
    )

    y = PAGE_HEIGHT - 120

    # Summary section header
    page.text(MARGIN_LEFT, y, "Resumo de Acordo com a Renda Atual", size=13, bold=True)
    y -= 14

    # 4 KPI summary cards
    gap = 10
    card_w = (CONTENT_WIDTH - gap * 3) / 4
    card_h = 62
    card_y = y - card_h

    pct_text = f"{summary.used_percentage:.1f}%".replace(".", ",")
    rem_color = (0.14, 0.58, 0.38) if summary.remaining >= 0 else (0.80, 0.24, 0.24)
    pct_color = (
        (0.14, 0.58, 0.38)
        if summary.used_percentage <= 70
        else (0.82, 0.55, 0.14)
        if summary.used_percentage <= 90
        else (0.80, 0.24, 0.24)
    )

    cards = [
        ("RENDA MENSAL", format_currency(summary.income, currency), (0.15, 0.45, 0.75)),
        ("TOTAL GASTO", format_currency(summary.total_spent, currency), (0.82, 0.50, 0.16)),
        ("QUANTO SOBROU", format_currency(summary.remaining, currency), rem_color),
        ("PORCENTAGEM USADA", pct_text, pct_color),
    ]

    for idx, (label, value, color) in enumerate(cards):
        cx = MARGIN_LEFT + idx * (card_w + gap)
        page.rect(
            cx,
            card_y,
            card_w,
            card_h,
            fill_rgb=(0.96, 0.97, 0.99),
            stroke_rgb=(0.84, 0.87, 0.92),
        )
        page.text(cx + 10, card_y + card_h - 18, label, size=7.5, bold=True, rgb=(0.42, 0.46, 0.52))
        page.text(cx + 10, card_y + 18, _truncate_text(value, 18), size=11.5, bold=True, rgb=color)

    y = card_y - 22

    # Usage bar
    page.rect(MARGIN_LEFT, y, CONTENT_WIDTH, 12, fill_rgb=(0.90, 0.92, 0.95))
    ratio = min(max(summary.used_percentage / 100.0, 0.0), 1.0)
    if ratio > 0:
        page.rect(MARGIN_LEFT, y, CONTENT_WIDTH * ratio, 12, fill_rgb=pct_color)

    y -= 16
    if summary.income == 0 and summary.total_spent > 0:
        status_note = "Atenção: existem gastos registrados sem renda mensal definida."
    elif summary.over_budget:
        status_note = f"Orçamento excedido em {format_currency(abs(summary.remaining), currency)}."
    elif summary.income == 0:
        status_note = "Nenhuma renda mensal informada até o momento."
    else:
        status_note = f"Situação atual: {pct_text} da renda mensal comprometida."
    page.text(MARGIN_LEFT, y, status_note, size=9.5, bold=True, rgb=pct_color)

    y -= 28

    def start_new_page() -> _PdfPageCanvas:
        new_page = _PdfPageCanvas()
        pages.append(new_page)
        new_page.text(
            MARGIN_LEFT,
            PAGE_HEIGHT - 42,
            "Relatório de Orçamento e Despesas (continuação)",
            size=11,
            bold=True,
            rgb=(0.35, 0.40, 0.48),
        )
        new_page.line(MARGIN_LEFT, PAGE_HEIGHT - 50, MARGIN_RIGHT, PAGE_HEIGHT - 50)
        return new_page

    # Category summary table
    category_totals = manager.get_category_totals()
    if category_totals:
        page.text(MARGIN_LEFT, y, "Resumo por Categoria", size=12.5, bold=True)
        y -= 16

        page.rect(MARGIN_LEFT, y - 16, CONTENT_WIDTH, 20, fill_rgb=(0.91, 0.94, 0.97))
        page.text(MARGIN_LEFT + 8, y - 10, "Categoria", size=9, bold=True)
        page.text_right(MARGIN_LEFT + 300, y - 10, "Total Gasto", size=9, bold=True)
        page.text_right(MARGIN_LEFT + 405, y - 10, "% dos Gastos", size=9, bold=True)
        page.text_right(MARGIN_RIGHT - 8, y - 10, "% da Renda", size=9, bold=True)
        y -= 22

        for category, cat_amount in category_totals:
            if y < BOTTOM_LIMIT + 30:
                page = start_new_page()
                y = PAGE_HEIGHT - 74

            pct_spent = (cat_amount / summary.total_spent * 100.0) if summary.total_spent > 0 else 0.0
            pct_income_str = (
                f"{(cat_amount / summary.income * 100.0):.1f}%".replace(".", ",")
                if summary.income > 0
                else "-"
            )
            page.text(MARGIN_LEFT + 8, y - 8, _truncate_text(category, 28), size=9.5)
            page.text_right(MARGIN_LEFT + 300, y - 8, format_currency(cat_amount, currency), size=9.5)
            page.text_right(
                MARGIN_LEFT + 405,
                y - 8,
                f"{pct_spent:.1f}%".replace(".", ","),
                size=9.5,
            )
            page.text_right(MARGIN_RIGHT - 8, y - 8, pct_income_str, size=9.5)
            page.line(MARGIN_LEFT, y - 14, MARGIN_RIGHT, y - 14)
            y -= 20

        y -= 16

    # Detailed expense table
    if y < BOTTOM_LIMIT + 60:
        page = start_new_page()
        y = PAGE_HEIGHT - 74

    page.text(
        MARGIN_LEFT,
        y,
        f"Detalhamento dos Gastos ({len(manager.expenses)})",
        size=12.5,
        bold=True,
    )
    y -= 16

    if not manager.expenses:
        page.text(
            MARGIN_LEFT,
            y - 6,
            "Nenhum gasto registrado até o momento.",
            size=10,
            rgb=(0.45, 0.48, 0.54),
        )
    else:
        def draw_expense_header(cur_page: _PdfPageCanvas, cur_y: float) -> float:
            cur_page.rect(MARGIN_LEFT, cur_y - 16, CONTENT_WIDTH, 20, fill_rgb=(0.15, 0.35, 0.58))
            cur_page.text(MARGIN_LEFT + 8, cur_y - 10, "Data", size=9, bold=True, rgb=(1, 1, 1))
            cur_page.text(MARGIN_LEFT + 88, cur_y - 10, "Categoria", size=9, bold=True, rgb=(1, 1, 1))
            cur_page.text(MARGIN_LEFT + 205, cur_y - 10, "Descrição", size=9, bold=True, rgb=(1, 1, 1))
            cur_page.text_right(MARGIN_RIGHT - 8, cur_y - 10, "Valor", size=9, bold=True, rgb=(1, 1, 1))
            return cur_y - 22

        y = draw_expense_header(page, y)

        for idx, exp in enumerate(manager.expenses):
            if y < BOTTOM_LIMIT + 24:
                page = start_new_page()
                y = draw_expense_header(page, PAGE_HEIGHT - 74)

            if idx % 2 == 1:
                page.rect(MARGIN_LEFT, y - 14, CONTENT_WIDTH, 19, fill_rgb=(0.97, 0.98, 0.99))

            page.text(MARGIN_LEFT + 8, y - 8, _truncate_text(exp.created_at or "-", 14), size=9)
            page.text(MARGIN_LEFT + 88, y - 8, _truncate_text(exp.category, 18), size=9)
            page.text(MARGIN_LEFT + 205, y - 8, _truncate_text(exp.description, 34), size=9)
            page.text_right(
                MARGIN_RIGHT - 8,
                y - 8,
                format_currency(exp.amount, currency),
                size=9,
                bold=True,
            )
            page.line(MARGIN_LEFT, y - 14, MARGIN_RIGHT, y - 14)
            y -= 19

    # Page footers
    total_pages = len(pages)
    for page_idx, pg in enumerate(pages, start=1):
        pg.text(
            MARGIN_LEFT,
            26,
            "Calculadora de Despesas - Orçamento Simples",
            size=8,
            rgb=(0.50, 0.54, 0.60),
        )
        pg.text_right(
            MARGIN_RIGHT,
            26,
            f"Página {page_idx} de {total_pages}",
            size=8,
            rgb=(0.50, 0.54, 0.60),
        )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(_assemble_pdf(pages))
    return output_path
