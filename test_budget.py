from __future__ import annotations

import re
import tempfile
import unittest
from unittest.mock import patch
import zlib
from pathlib import Path

from budget_model import BudgetManager, format_currency, parse_monetary_value
from main import ExpenseCalculatorApp
from pdf_report import generate_budget_pdf_report


def _extract_pdf_streams_text(pdf_bytes: bytes) -> str:
    """Decompress FlateDecode PDF streams for content verification in tests."""
    chunks: list[str] = []
    for match in re.finditer(rb"stream\r?\n(.*?)\r?\nendstream", pdf_bytes, flags=re.DOTALL):
        decompressed = zlib.decompress(match.group(1))
        chunks.append(decompressed.decode("cp1252", errors="replace"))
    return "\n".join(chunks)


class TestBudgetModel(unittest.TestCase):
    def test_parse_monetary_value(self) -> None:
        self.assertEqual(parse_monetary_value("2500"), 2500.0)
        self.assertEqual(parse_monetary_value("2500,50"), 2500.5)
        self.assertEqual(parse_monetary_value("1.250,75"), 1250.75)
        self.assertEqual(parse_monetary_value("R$ 89,90"), 89.9)
        self.assertEqual(parse_monetary_value("Kz 15.500,00"), 15500.0)
        self.assertEqual(parse_monetary_value("1,250.75"), 1250.75)
        with self.assertRaises(ValueError):
            parse_monetary_value("abc")
        with self.assertRaises(ValueError):
            parse_monetary_value("")

    def test_format_currency(self) -> None:
        self.assertEqual(format_currency(1250.5, "R$"), "R$ 1.250,50")
        self.assertEqual(format_currency(150000.0, "Kz"), "Kz 150.000,00")
        self.assertEqual(format_currency(-42.1, "€"), "-€ 42,10")

    def test_budget_calculations_and_persistence(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            storage = Path(tmpdir) / "orcamento.json"
            manager = BudgetManager(storage_path=storage)
            manager.set_currency("Kz")
            manager.set_income(3000.0)
            exp1 = manager.add_expense("Mercado", "Alimentação", 450.0)
            manager.add_expense("Ônibus", "Transporte", 150.0)
            manager.add_expense("Cinema", "Lazer", 150.0)

            summary = manager.get_summary()
            self.assertEqual(summary.income, 3000.0)
            self.assertEqual(summary.total_spent, 750.0)
            self.assertEqual(summary.remaining, 2250.0)
            self.assertEqual(summary.used_percentage, 25.0)
            self.assertFalse(summary.over_budget)

            totals = manager.get_category_totals()
            self.assertEqual(totals[0], ("Alimentação", 450.0))

            # Reload from disk
            reloaded = BudgetManager(storage_path=storage)
            self.assertEqual(reloaded.currency, "Kz")
            self.assertEqual(reloaded.income, 3000.0)
            self.assertEqual(len(reloaded.expenses), 3)

            # Remove one expense
            self.assertTrue(reloaded.remove_expense(exp1.id))
            self.assertEqual(reloaded.get_summary().total_spent, 300.0)

    def test_over_budget(self) -> None:
        manager = BudgetManager()
        manager.set_income(1000.0)
        manager.add_expense("Aluguel", "Moradia", 1200.0)
        summary = manager.get_summary()
        self.assertEqual(summary.remaining, -200.0)
        self.assertEqual(summary.used_percentage, 120.0)
        self.assertTrue(summary.over_budget)


class TestPdfReport(unittest.TestCase):
    def test_generate_pdf_single_and_multipage(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            manager = BudgetManager()
            manager.set_currency("Kz")
            manager.set_income(250000.0)
            for idx in range(45):
                manager.add_expense(f"Gasto #{idx + 1}", "Alimentação" if idx % 2 == 0 else "Transporte", 1500.0)

            pdf_path = Path(tmpdir) / "relatorios" / "teste.pdf"
            result_path = generate_budget_pdf_report(manager, pdf_path)

            self.assertTrue(result_path.exists())
            data = result_path.read_bytes()
            self.assertTrue(data.startswith(b"%PDF-1.4"))
            self.assertTrue(data.rstrip().endswith(b"%%EOF"))

            text = _extract_pdf_streams_text(data)
            self.assertIn("Kz 250.000,00", text)
            self.assertIn("Kz 67.500,00", text)
            self.assertIn("Kz 182.500,00", text)
            self.assertIn("27,0%", text)
            self.assertIn("Gasto #1", text)
            self.assertIn("Gasto #45", text)
            self.assertIn("Página 2 de", text)


class TestCustomTkinterUI(unittest.TestCase):
    def test_ui_workflow_with_kwanza_and_pdf(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            storage = Path(tmpdir) / "ui_test.json"
            reports_dir = Path(tmpdir) / "relatorios"
            app = ExpenseCalculatorApp(storage_path=storage, reports_dir=reports_dir)
            try:
                app._on_currency_change("Kz")
                app.income_entry.delete(0, "end")
                app.income_entry.insert(0, "100000,00")
                app._on_save_income()

                app.desc_entry.insert(0, "Supermercado")
                app.category_combo.set("Alimentação")
                app.amount_entry.insert(0, "25000,00")
                app._on_add_expense()

                app.desc_entry.insert(0, "Táxi")
                app.category_combo.set("Transporte")
                app.amount_entry.insert(0, "5000,00")
                app._on_add_expense()

                app.update_idletasks()

                self.assertEqual(app.spent_card.value_label.cget("text"), "Kz 30.000,00")
                self.assertEqual(app.remaining_card.value_label.cget("text"), "Kz 70.000,00")
                self.assertEqual(app.percent_card.value_label.cget("text"), "30,0%")

                pdf_path = app._create_report_file()
                self.assertTrue(pdf_path.exists())
                pdf_text = _extract_pdf_streams_text(pdf_path.read_bytes())
                self.assertIn("Kz 100.000,00", pdf_text)
                self.assertIn("Kz 30.000,00", pdf_text)
                self.assertIn("Supermercado", pdf_text)

                custom_dest = Path(tmpdir) / "pasta_escolhida" / "meu_relatorio.pdf"
                with patch("main.ctk.filedialog.asksaveasfilename", return_value=str(custom_dest)) as mock_ask, \
                     patch.object(app, "wait_window") as mock_wait:
                    app._on_create_report()
                    mock_ask.assert_called_once()
                    mock_wait.assert_called_once()
                    self.assertTrue(custom_dest.exists())
                    for win in list(app.winfo_children()):
                        if win.__class__.__name__ == "ReportCreatedDialog":
                            win.destroy()

                # Cancel case: empty path should not generate file
                cancelled_dest = Path(tmpdir) / "nao_criado.pdf"
                with patch("main.ctk.filedialog.asksaveasfilename", return_value=""), \
                     patch.object(app, "wait_window") as mock_wait:
                    app._on_create_report()
                    mock_wait.assert_not_called()
                    self.assertFalse(cancelled_dest.exists())
            finally:
                app.destroy()


if __name__ == "__main__":
    unittest.main()
