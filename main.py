from __future__ import annotations

from datetime import datetime
import os
from pathlib import Path
import customtkinter as ctk

from budget_model import (
    CURRENCIES,
    DEFAULT_CATEGORIES,
    BudgetManager,
    Expense,
    format_currency,
    parse_monetary_value,
)
from pdf_report import generate_budget_pdf_report


APP_DIR = Path(__file__).resolve().parent
STORAGE_FILE = APP_DIR / "dados_orcamento.json"
REPORTS_DIR = APP_DIR / "relatorios"


class ConfirmDialog(ctk.CTkToplevel):
    """Modal confirmation dialog built purely with CustomTkinter."""

    def __init__(
        self,
        parent: ctk.CTk,
        title: str,
        message: str,
        confirm_text: str = "Confirmar",
    ) -> None:
        super().__init__(parent)
        self.confirmed = False
        self.title(title)
        self.geometry("380x170")
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)

        container = ctk.CTkFrame(self, fg_color="transparent")
        container.grid(row=0, column=0, padx=20, pady=20, sticky="nsew")
        container.grid_columnconfigure((0, 1), weight=1)

        msg_label = ctk.CTkLabel(
            container,
            text=message,
            wraplength=330,
            justify="center",
            font=ctk.CTkFont(size=14),
        )
        msg_label.grid(row=0, column=0, columnspan=2, pady=(4, 20), sticky="ew")

        cancel_btn = ctk.CTkButton(
            container,
            text="Cancelar",
            fg_color=("gray75", "gray30"),
            hover_color=("gray65", "gray40"),
            text_color=("gray10", "gray95"),
            command=self._on_cancel,
        )
        cancel_btn.grid(row=1, column=0, padx=(0, 8), sticky="ew")

        confirm_btn = ctk.CTkButton(
            container,
            text=confirm_text,
            fg_color="#D94848",
            hover_color="#B83737",
            command=self._on_confirm,
        )
        confirm_btn.grid(row=1, column=1, padx=(8, 0), sticky="ew")

        self.bind("<Escape>", lambda _event: self._on_cancel())
        self.update_idletasks()
        self._center_over_parent(parent)

    def _center_over_parent(self, parent: ctk.CTk) -> None:
        px = parent.winfo_rootx()
        py = parent.winfo_rooty()
        pw = parent.winfo_width()
        ph = parent.winfo_height()
        w = self.winfo_width()
        h = self.winfo_height()
        x = px + max((pw - w) // 2, 0)
        y = py + max((ph - h) // 2, 0)
        self.geometry(f"+{x}+{y}")

    def _on_confirm(self) -> None:
        self.confirmed = True
        self.destroy()

    def _on_cancel(self) -> None:
        self.confirmed = False
        self.destroy()


class ReportCreatedDialog(ctk.CTkToplevel):
    """Modal notification after generating a PDF budget report."""

    def __init__(self, parent: ctk.CTk, pdf_path: Path) -> None:
        super().__init__(parent)
        self.pdf_path = pdf_path
        self.title("Relatório Gerado")
        self.geometry("460x210")
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)

        container = ctk.CTkFrame(self, fg_color="transparent")
        container.grid(row=0, column=0, padx=22, pady=20, sticky="nsew")
        container.grid_columnconfigure((0, 1), weight=1)

        ctk.CTkLabel(
            container,
            text="Relatório PDF criado com sucesso!",
            font=ctk.CTkFont(size=16, weight="bold"),
            text_color="#2FA572",
        ).grid(row=0, column=0, columnspan=2, pady=(0, 8), sticky="w")

        ctk.CTkLabel(
            container,
            text=f"Arquivo salvo em:\n{pdf_path}",
            wraplength=410,
            justify="left",
            font=ctk.CTkFont(size=12),
            text_color=("gray30", "gray78"),
        ).grid(row=1, column=0, columnspan=2, pady=(0, 18), sticky="ew")

        open_btn = ctk.CTkButton(
            container,
            text="Abrir PDF",
            fg_color="#2FA572",
            hover_color="#24855B",
            command=self._open_pdf,
        )
        open_btn.grid(row=2, column=0, padx=(0, 8), sticky="ew")

        close_btn = ctk.CTkButton(
            container,
            text="Fechar",
            fg_color=("gray75", "gray30"),
            hover_color=("gray65", "gray40"),
            text_color=("gray10", "gray95"),
            command=self.destroy,
        )
        close_btn.grid(row=2, column=1, padx=(8, 0), sticky="ew")

        self.bind("<Escape>", lambda _event: self.destroy())
        self.update_idletasks()
        px = parent.winfo_rootx()
        py = parent.winfo_rooty()
        pw = parent.winfo_width()
        ph = parent.winfo_height()
        x = px + max((pw - self.winfo_width()) // 2, 0)
        y = py + max((ph - self.winfo_height()) // 2, 0)
        self.geometry(f"+{x}+{y}")

    def _open_pdf(self) -> None:
        if hasattr(os, "startfile"):
            os.startfile(str(self.pdf_path))
        self.destroy()


class SummaryCard(ctk.CTkFrame):
    """Reusable KPI card displaying a metric title, primary value, and helper note."""

    def __init__(self, master: ctk.CTkBaseClass, title: str, accent_color: str) -> None:
        super().__init__(master, corner_radius=12)
        self.grid_columnconfigure(0, weight=1)

        self.title_label = ctk.CTkLabel(
            self,
            text=title,
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color=("gray40", "gray68"),
            anchor="w",
        )
        self.title_label.grid(row=0, column=0, padx=16, pady=(12, 2), sticky="ew")

        self.value_label = ctk.CTkLabel(
            self,
            text="R$ 0,00",
            font=ctk.CTkFont(size=22, weight="bold"),
            text_color=accent_color,
            anchor="w",
        )
        self.value_label.grid(row=1, column=0, padx=16, pady=(0, 2), sticky="ew")

        self.subtitle_label = ctk.CTkLabel(
            self,
            text="",
            font=ctk.CTkFont(size=11),
            text_color=("gray45", "gray62"),
            anchor="w",
        )
        self.subtitle_label.grid(row=2, column=0, padx=16, pady=(0, 12), sticky="ew")

    def update_card(
        self,
        value_text: str,
        subtitle_text: str = "",
        value_color: str | tuple[str, str] | None = None,
    ) -> None:
        self.value_label.configure(text=value_text)
        self.subtitle_label.configure(text=subtitle_text)
        if value_color is not None:
            self.value_label.configure(text_color=value_color)


class ExpenseCalculatorApp(ctk.CTk):
    """Main CustomTkinter application for monthly expense & budget tracking."""

    def __init__(
        self,
        storage_path: Path | None = STORAGE_FILE,
        reports_dir: Path = REPORTS_DIR,
    ) -> None:
        super().__init__()
        ctk.set_appearance_mode("System")
        ctk.set_default_color_theme("blue")

        self.manager = BudgetManager(storage_path=storage_path)
        self.reports_dir = reports_dir
        self.selected_filter = "Todas"

        self.title("Calculadora de Despesas - Orçamento Simples")
        self.geometry("1020x700")
        self.minsize(860, 580)

        self._build_layout()
        self._load_initial_values()
        self._refresh_ui()

    def _build_layout(self) -> None:
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(3, weight=1)

        self._build_header()
        self._build_income_bar()
        self._build_summary_section()
        self._build_main_workspace()

    def _build_header(self) -> None:
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.grid(row=0, column=0, padx=20, pady=(16, 8), sticky="ew")
        header.grid_columnconfigure(0, weight=1)

        title_box = ctk.CTkFrame(header, fg_color="transparent")
        title_box.grid(row=0, column=0, sticky="w")

        ctk.CTkLabel(
            title_box,
            text="Calculadora de Despesas",
            font=ctk.CTkFont(size=24, weight="bold"),
        ).pack(anchor="w")

        ctk.CTkLabel(
            title_box,
            text="Controle simples de renda mensal e gastos por categoria",
            font=ctk.CTkFont(size=13),
            text_color=("gray40", "gray65"),
        ).pack(anchor="w")

        controls = ctk.CTkFrame(header, fg_color="transparent")
        controls.grid(row=0, column=1, sticky="e")

        ctk.CTkLabel(
            controls,
            text="Moeda:",
            font=ctk.CTkFont(size=12),
            text_color=("gray40", "gray65"),
        ).pack(side="left", padx=(0, 6))

        self.currency_selector = ctk.CTkSegmentedButton(
            controls,
            values=list(CURRENCIES),
            command=self._on_currency_change,
            width=165,
        )
        self.currency_selector.pack(side="left", padx=(0, 12))

        self.theme_selector = ctk.CTkSegmentedButton(
            controls,
            values=["Sistema", "Claro", "Escuro"],
            command=self._on_theme_change,
            width=180,
        )
        self.theme_selector.set("Sistema")
        self.theme_selector.pack(side="left", padx=(0, 12))

        self.report_btn = ctk.CTkButton(
            controls,
            text="Criar Relatório",
            width=130,
            fg_color="#2FA572",
            hover_color="#24855B",
            font=ctk.CTkFont(size=13, weight="bold"),
            command=self._on_create_report,
        )
        self.report_btn.pack(side="left")

    def _build_income_bar(self) -> None:
        income_frame = ctk.CTkFrame(self, corner_radius=12)
        income_frame.grid(row=1, column=0, padx=20, pady=(4, 10), sticky="ew")
        income_frame.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(
            income_frame,
            text="Quanto você ganha no mês?",
            font=ctk.CTkFont(size=14, weight="bold"),
        ).grid(row=0, column=0, padx=(16, 12), pady=12, sticky="w")

        self.income_entry = ctk.CTkEntry(
            income_frame,
            placeholder_text="Ex: 3500,00",
            height=36,
            font=ctk.CTkFont(size=14),
        )
        self.income_entry.grid(row=0, column=1, padx=(0, 10), pady=12, sticky="ew")
        self.income_entry.bind("<Return>", lambda _e: self._on_save_income())

        self.save_income_btn = ctk.CTkButton(
            income_frame,
            text="Definir Renda",
            height=36,
            width=140,
            font=ctk.CTkFont(size=13, weight="bold"),
            command=self._on_save_income,
        )
        self.save_income_btn.grid(row=0, column=2, padx=(0, 12), pady=12)

        self.income_feedback = ctk.CTkLabel(
            income_frame,
            text="",
            font=ctk.CTkFont(size=12),
            text_color=("gray40", "gray68"),
        )
        self.income_feedback.grid(row=0, column=3, padx=(0, 16), pady=12, sticky="e")

    def _build_summary_section(self) -> None:
        wrapper = ctk.CTkFrame(self, fg_color="transparent")
        wrapper.grid(row=2, column=0, padx=20, pady=(0, 12), sticky="ew")
        wrapper.grid_columnconfigure((0, 1, 2, 3), weight=1, uniform="kpi")

        self.income_card = SummaryCard(wrapper, "RENDA MENSAL", "#3B8ED0")
        self.income_card.grid(row=0, column=0, padx=(0, 8), sticky="ew")

        self.spent_card = SummaryCard(wrapper, "TOTAL GASTO", "#E59A38")
        self.spent_card.grid(row=0, column=1, padx=4, sticky="ew")

        self.remaining_card = SummaryCard(wrapper, "QUANTO SOBROU", "#2FA572")
        self.remaining_card.grid(row=0, column=2, padx=4, sticky="ew")

        self.percent_card = SummaryCard(wrapper, "PORCENTAGEM USADA", "#2FA572")
        self.percent_card.grid(row=0, column=3, padx=(8, 0), sticky="ew")

        progress_frame = ctk.CTkFrame(wrapper, corner_radius=10)
        progress_frame.grid(row=1, column=0, columnspan=4, pady=(8, 0), sticky="ew")
        progress_frame.grid_columnconfigure(0, weight=1)

        self.usage_progress = ctk.CTkProgressBar(progress_frame, height=14, corner_radius=7)
        self.usage_progress.grid(row=0, column=0, padx=14, pady=10, sticky="ew")
        self.usage_progress.set(0.0)

        self.usage_status_label = ctk.CTkLabel(
            progress_frame,
            text="Informe sua renda e adicione seus gastos.",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color=("gray35", "gray72"),
        )
        self.usage_status_label.grid(row=0, column=1, padx=(0, 14), pady=10, sticky="e")

    def _build_main_workspace(self) -> None:
        workspace = ctk.CTkFrame(self, fg_color="transparent")
        workspace.grid(row=3, column=0, padx=20, pady=(0, 20), sticky="nsew")
        workspace.grid_columnconfigure(0, weight=4, uniform="col")
        workspace.grid_columnconfigure(1, weight=6, uniform="col")
        workspace.grid_rowconfigure(0, weight=1)

        # Left column: Add Expense form + Category breakdown
        left_col = ctk.CTkFrame(workspace, fg_color="transparent")
        left_col.grid(row=0, column=0, padx=(0, 10), sticky="nsew")
        left_col.grid_columnconfigure(0, weight=1)
        left_col.grid_rowconfigure(1, weight=1)

        self._build_expense_form(left_col)
        self._build_category_breakdown(left_col)

        # Right column: Expense list
        self._build_expense_list(workspace)

    def _build_expense_form(self, parent: ctk.CTkFrame) -> None:
        form = ctk.CTkFrame(parent, corner_radius=12)
        form.grid(row=0, column=0, pady=(0, 10), sticky="ew")
        form.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(
            form,
            text="Adicionar Gasto",
            font=ctk.CTkFont(size=16, weight="bold"),
        ).grid(row=0, column=0, columnspan=2, padx=16, pady=(14, 10), sticky="w")

        ctk.CTkLabel(form, text="Descrição:", font=ctk.CTkFont(size=13)).grid(
            row=1, column=0, padx=(16, 10), pady=6, sticky="w"
        )
        self.desc_entry = ctk.CTkEntry(
            form,
            placeholder_text="Ex: Supermercado, Uber, Cinema",
            height=34,
        )
        self.desc_entry.grid(row=1, column=1, padx=(0, 16), pady=6, sticky="ew")
        self.desc_entry.bind("<Return>", lambda _e: self._on_add_expense())

        ctk.CTkLabel(form, text="Categoria:", font=ctk.CTkFont(size=13)).grid(
            row=2, column=0, padx=(16, 10), pady=6, sticky="w"
        )
        self.category_combo = ctk.CTkComboBox(
            form,
            values=list(DEFAULT_CATEGORIES),
            height=34,
        )
        self.category_combo.set(DEFAULT_CATEGORIES[0])
        self.category_combo.grid(row=2, column=1, padx=(0, 16), pady=6, sticky="ew")

        ctk.CTkLabel(form, text="Valor:", font=ctk.CTkFont(size=13)).grid(
            row=3, column=0, padx=(16, 10), pady=6, sticky="w"
        )
        self.amount_entry = ctk.CTkEntry(
            form,
            placeholder_text="Ex: 45,90",
            height=34,
        )
        self.amount_entry.grid(row=3, column=1, padx=(0, 16), pady=6, sticky="ew")
        self.amount_entry.bind("<Return>", lambda _e: self._on_add_expense())

        self.expense_feedback = ctk.CTkLabel(
            form,
            text="",
            font=ctk.CTkFont(size=12),
            text_color="#E05252",
            anchor="w",
        )
        self.expense_feedback.grid(row=4, column=0, columnspan=2, padx=16, pady=(2, 4), sticky="ew")

        self.add_expense_btn = ctk.CTkButton(
            form,
            text="+ Adicionar Gasto",
            height=38,
            font=ctk.CTkFont(size=14, weight="bold"),
            command=self._on_add_expense,
        )
        self.add_expense_btn.grid(row=5, column=0, columnspan=2, padx=16, pady=(4, 16), sticky="ew")

    def _build_category_breakdown(self, parent: ctk.CTkFrame) -> None:
        container = ctk.CTkFrame(parent, corner_radius=12)
        container.grid(row=1, column=0, sticky="nsew")
        container.grid_columnconfigure(0, weight=1)
        container.grid_rowconfigure(1, weight=1)

        ctk.CTkLabel(
            container,
            text="Gastos por Categoria",
            font=ctk.CTkFont(size=15, weight="bold"),
        ).grid(row=0, column=0, padx=16, pady=(12, 6), sticky="w")

        self.category_scroll = ctk.CTkScrollableFrame(container, fg_color="transparent")
        self.category_scroll.grid(row=1, column=0, padx=10, pady=(0, 10), sticky="nsew")
        self.category_scroll.grid_columnconfigure(0, weight=1)

    def _build_expense_list(self, parent: ctk.CTkFrame) -> None:
        right_panel = ctk.CTkFrame(parent, corner_radius=12)
        right_panel.grid(row=0, column=1, sticky="nsew")
        right_panel.grid_columnconfigure(0, weight=1)
        right_panel.grid_rowconfigure(1, weight=1)

        top_bar = ctk.CTkFrame(right_panel, fg_color="transparent")
        top_bar.grid(row=0, column=0, padx=16, pady=(14, 8), sticky="ew")
        top_bar.grid_columnconfigure(0, weight=1)

        self.list_title_label = ctk.CTkLabel(
            top_bar,
            text="Gastos Adicionados (0)",
            font=ctk.CTkFont(size=16, weight="bold"),
            anchor="w",
        )
        self.list_title_label.grid(row=0, column=0, sticky="w")

        self.filter_menu = ctk.CTkOptionMenu(
            top_bar,
            values=["Todas"],
            width=140,
            command=self._on_filter_change,
        )
        self.filter_menu.grid(row=0, column=1, padx=(8, 8))

        self.clear_all_btn = ctk.CTkButton(
            top_bar,
            text="Limpar Tudo",
            width=105,
            fg_color=("gray78", "gray28"),
            hover_color="#D94848",
            text_color=("gray10", "gray92"),
            command=self._on_clear_expenses,
        )
        self.clear_all_btn.grid(row=0, column=2)

        self.expenses_scroll = ctk.CTkScrollableFrame(right_panel, fg_color="transparent")
        self.expenses_scroll.grid(row=1, column=0, padx=10, pady=(0, 12), sticky="nsew")
        self.expenses_scroll.grid_columnconfigure(0, weight=1)

    def _load_initial_values(self) -> None:
        self.currency_selector.set(self.manager.currency)
        if self.manager.income > 0:
            formatted = f"{self.manager.income:.2f}".replace(".", ",")
            self.income_entry.insert(0, formatted)

    def _on_theme_change(self, selection: str) -> None:
        mapping = {"Sistema": "System", "Claro": "Light", "Escuro": "Dark"}
        ctk.set_appearance_mode(mapping.get(selection, "System"))

    def _on_currency_change(self, symbol: str) -> None:
        self.manager.set_currency(symbol)
        self._refresh_ui()

    def _on_filter_change(self, category: str) -> None:
        self.selected_filter = category
        self._render_expense_list()

    def _on_save_income(self) -> None:
        try:
            amount = parse_monetary_value(self.income_entry.get())
            self.manager.set_income(amount)
        except ValueError as exc:
            self.income_feedback.configure(text=str(exc), text_color="#E05252")
            return

        self.income_feedback.configure(text="Renda atualizada!", text_color="#2FA572")
        self._refresh_ui()

    def _on_add_expense(self) -> None:
        description = self.desc_entry.get().strip()
        category = self.category_combo.get().strip() or "Outros"

        try:
            amount = parse_monetary_value(self.amount_entry.get())
            self.manager.add_expense(description=description, category=category, amount=amount)
        except ValueError as exc:
            self.expense_feedback.configure(text=str(exc), text_color="#E05252")
            return

        self.expense_feedback.configure(text="", text_color="#2FA572")
        self.desc_entry.delete(0, "end")
        self.amount_entry.delete(0, "end")
        self.desc_entry.focus()
        self._refresh_ui()

    def _on_remove_expense(self, expense_id: int) -> None:
        if self.manager.remove_expense(expense_id):
            self._refresh_ui()

    def _on_clear_expenses(self) -> None:
        if not self.manager.expenses:
            return
        dialog = ConfirmDialog(
            self,
            title="Limpar Gastos",
            message="Deseja remover todos os gastos lançados deste orçamento?",
            confirm_text="Limpar Tudo",
        )
        self.wait_window(dialog)
        if dialog.confirmed:
            self.manager.clear_expenses()
            self.selected_filter = "Todas"
            self._refresh_ui()

    def _sync_income_from_entry(self) -> None:
        raw_income = self.income_entry.get().strip()
        if not raw_income:
            return
        try:
            parsed = parse_monetary_value(raw_income)
        except ValueError:
            return
        if parsed >= 0 and parsed != self.manager.income:
            self.manager.set_income(parsed)
            self.income_feedback.configure(text="Renda atualizada!", text_color="#2FA572")
            self._refresh_ui()

    def _create_report_file(self, output_path: Path | None = None) -> Path:
        self._sync_income_from_entry()
        if output_path is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_path = self.reports_dir / f"relatorio_orcamento_{timestamp}.pdf"
        return generate_budget_pdf_report(self.manager, output_path)

    def _on_create_report(self) -> None:
        self._sync_income_from_entry()
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        initial_dir = self.reports_dir if self.reports_dir.exists() else self.reports_dir.parent

        selected_path = ctk.filedialog.asksaveasfilename(
            parent=self,
            title="Salvar Relatório em PDF",
            initialdir=str(initial_dir),
            initialfile=f"relatorio_orcamento_{timestamp}.pdf",
            defaultextension=".pdf",
            filetypes=[("Arquivo PDF", "*.pdf"), ("Todos os arquivos", "*.*")],
        )
        if not selected_path:
            return

        pdf_path = self._create_report_file(Path(selected_path))
        dialog = ReportCreatedDialog(self, pdf_path)
        self.wait_window(dialog)

    def _refresh_ui(self) -> None:
        self._refresh_summary()
        self._refresh_filter_options()
        self._render_category_breakdown()
        self._render_expense_list()

    def _refresh_summary(self) -> None:
        summary = self.manager.get_summary()
        cur = self.manager.currency

        self.income_card.update_card(
            value_text=format_currency(summary.income, cur),
            subtitle_text="Orçamento disponível no mês",
        )
        self.spent_card.update_card(
            value_text=format_currency(summary.total_spent, cur),
            subtitle_text=f"{len(self.manager.expenses)} gasto(s) registrado(s)",
        )

        if summary.remaining >= 0:
            rem_color = "#2FA572"
            rem_sub = "Saldo positivo no orçamento"
        else:
            rem_color = "#E05252"
            rem_sub = "Orçamento excedido!"

        self.remaining_card.update_card(
            value_text=format_currency(summary.remaining, cur),
            subtitle_text=rem_sub,
            value_color=rem_color,
        )

        pct = summary.used_percentage
        pct_text = f"{pct:.1f}%".replace(".", ",")
        if pct <= 70:
            pct_color = "#2FA572"
            status_text = f"{pct_text} da renda utilizada (Sob controle)"
        elif pct <= 90:
            pct_color = "#E5A93B"
            status_text = f"{pct_text} da renda utilizada (Atenção)"
        else:
            pct_color = "#E05252"
            status_text = f"{pct_text} da renda utilizada (Limite crítico)"

        if summary.income == 0 and summary.total_spent == 0:
            pct_color = ("gray35", "gray72")
            status_text = "Informe sua renda mensal acima para calcular."
        elif summary.income == 0 and summary.total_spent > 0:
            pct_color = "#E05252"
            status_text = "Gastos lançados sem renda mensal definida."

        self.percent_card.update_card(
            value_text=pct_text,
            subtitle_text="Do total da renda mensal",
            value_color=pct_color,
        )

        progress_ratio = min(max(pct / 100.0, 0.0), 1.0)
        self.usage_progress.set(progress_ratio)
        self.usage_progress.configure(
            progress_color=pct_color if isinstance(pct_color, str) else "#3B8ED0"
        )
        self.usage_status_label.configure(text=status_text, text_color=pct_color)

    def _refresh_filter_options(self) -> None:
        categories = sorted({exp.category for exp in self.manager.expenses})
        options = ["Todas", *categories]
        if self.selected_filter not in options:
            self.selected_filter = "Todas"
        self.filter_menu.configure(values=options)
        self.filter_menu.set(self.selected_filter)

    def _render_category_breakdown(self) -> None:
        for child in self.category_scroll.winfo_children():
            child.destroy()

        totals = self.manager.get_category_totals()
        if not totals:
            ctk.CTkLabel(
                self.category_scroll,
                text="Nenhum gasto por categoria ainda.",
                text_color=("gray45", "gray62"),
                font=ctk.CTkFont(size=13),
            ).grid(row=0, column=0, pady=24, sticky="ew")
            return

        total_spent = sum(amount for _, amount in totals)
        base = self.manager.income if self.manager.income > 0 else total_spent

        for idx, (category, amount) in enumerate(totals):
            row_frame = ctk.CTkFrame(self.category_scroll, fg_color=("gray90", "gray20"), corner_radius=8)
            row_frame.grid(row=idx, column=0, pady=(0, 8), sticky="ew")
            row_frame.grid_columnconfigure(0, weight=1)

            header_row = ctk.CTkFrame(row_frame, fg_color="transparent")
            header_row.grid(row=0, column=0, padx=10, pady=(8, 4), sticky="ew")
            header_row.grid_columnconfigure(0, weight=1)

            pct_of_spent = (amount / total_spent * 100.0) if total_spent > 0 else 0.0
            ctk.CTkLabel(
                header_row,
                text=category,
                font=ctk.CTkFont(size=13, weight="bold"),
                anchor="w",
            ).grid(row=0, column=0, sticky="w")

            ctk.CTkLabel(
                header_row,
                text=f"{format_currency(amount, self.manager.currency)} ({pct_of_spent:.0f}%)",
                font=ctk.CTkFont(size=12),
                text_color=("gray30", "gray78"),
                anchor="e",
            ).grid(row=0, column=1, sticky="e")

            bar = ctk.CTkProgressBar(row_frame, height=8, corner_radius=4)
            bar.grid(row=1, column=0, padx=10, pady=(0, 8), sticky="ew")
            bar.set(min(max(amount / base, 0.0), 1.0) if base > 0 else 0.0)

    def _render_expense_list(self) -> None:
        for child in self.expenses_scroll.winfo_children():
            child.destroy()

        if self.selected_filter == "Todas":
            visible_expenses = list(reversed(self.manager.expenses))
        else:
            visible_expenses = [
                exp for exp in reversed(self.manager.expenses) if exp.category == self.selected_filter
            ]

        self.list_title_label.configure(text=f"Gastos Adicionados ({len(visible_expenses)})")

        if not visible_expenses:
            ctk.CTkLabel(
                self.expenses_scroll,
                text="Nenhum gasto registrado.\nAdicione um gasto no painel ao lado para acompanhar seu orçamento.",
                text_color=("gray45", "gray62"),
                font=ctk.CTkFont(size=13),
                justify="center",
            ).grid(row=0, column=0, pady=50, sticky="ew")
            return

        for idx, expense in enumerate(visible_expenses):
            self._create_expense_row(idx, expense)

    def _create_expense_row(self, row_index: int, expense: Expense) -> None:
        row = ctk.CTkFrame(
            self.expenses_scroll,
            fg_color=("gray92", "gray19"),
            corner_radius=10,
        )
        row.grid(row=row_index, column=0, pady=(0, 8), sticky="ew")
        row.grid_columnconfigure(1, weight=1)

        badge = ctk.CTkLabel(
            row,
            text=expense.category,
            fg_color=("#D6E8FA", "#1F4263"),
            text_color=("#184E77", "#B8DCFF"),
            corner_radius=6,
            padx=10,
            pady=4,
            font=ctk.CTkFont(size=11, weight="bold"),
        )
        badge.grid(row=0, column=0, padx=(12, 10), pady=10, sticky="w")

        info = ctk.CTkFrame(row, fg_color="transparent")
        info.grid(row=0, column=1, pady=8, sticky="ew")
        info.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            info,
            text=expense.description,
            font=ctk.CTkFont(size=14, weight="bold"),
            anchor="w",
        ).grid(row=0, column=0, sticky="w")

        if expense.created_at:
            ctk.CTkLabel(
                info,
                text=f"Adicionado em {expense.created_at}",
                font=ctk.CTkFont(size=11),
                text_color=("gray45", "gray62"),
                anchor="w",
            ).grid(row=1, column=0, sticky="w")

        ctk.CTkLabel(
            row,
            text=format_currency(expense.amount, self.manager.currency),
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color=("#C44536", "#F28B82"),
        ).grid(row=0, column=2, padx=(8, 10), pady=10, sticky="e")

        delete_btn = ctk.CTkButton(
            row,
            text="✕",
            width=30,
            height=30,
            corner_radius=8,
            fg_color="transparent",
            hover_color=("#F8D7DA", "#5C2328"),
            text_color=("gray40", "gray70"),
            font=ctk.CTkFont(size=13, weight="bold"),
            command=lambda exp_id=expense.id: self._on_remove_expense(exp_id),
        )
        delete_btn.grid(row=0, column=3, padx=(0, 10), pady=10)


def main() -> None:
    app = ExpenseCalculatorApp()
    app.mainloop()


if __name__ == "__main__":
    main()
