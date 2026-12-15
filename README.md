# Calculadora de Despesas / Orçamento Simples

Aplicação desktop em Python construída exclusivamente com **CustomTkinter** e a biblioteca padrão do Python para controle simples de orçamento mensal.

## Funcionalidades

- **Renda mensal:** informe quanto ganha no mês (`R$`, `Kz`, `€` ou `$`).
- **Registro de gastos:** adicione despesas com descrição, categoria (pré-definidas como `Alimentação`, `Transporte`, `Lazer`, `Moradia`, `Saúde`, `Educação`, `Contas`, `Outros`, ou personalizada) e valor.
- **Resumo em tempo real:** exibe **Renda Mensal**, **Total Gasto**, **Quanto Sobrou**, **Porcentagem Usada** e barra de progresso indicativa.
- **Análise por categoria:** acompanhamento dos gastos agrupados por categoria e filtro na lista de lançamentos.
- **Relatório em PDF:** botão **Criar Relatório** gera um PDF completo de acordo com a renda atual, permitindo escolher onde salvar o arquivo.
- **Persistência local:** salva automaticamente os dados em `dados_orcamento.json` (ignorado pelo Git para proteger seus dados pessoais).
- **Temas:** suporte aos modos `Sistema`, `Claro` e `Escuro`.

## Estrutura do Projeto

```text
calculador de despesas/
├── .github/workflows/tests.yml  # Integração contínua (GitHub Actions)
├── budget_model.py              # Regras de cálculo, formatação e persistência JSON
├── main.py                      # Interface gráfica em CustomTkinter
├── pdf_report.py                # Gerador de relatórios PDF em Python puro
├── test_budget.py               # Testes unitários e de fluxo da interface
├── requirements.txt             # Dependências do projeto
├── LICENSE                      # Licença MIT
└── README.md
```

## Requisitos

- Python 3.10+
- `customtkinter` (com suporte a Tkinter instalado no sistema)

## Instalação e Execução

```bash
# 1. Criar e ativar um ambiente virtual (opcional, recomendado)
python -m venv .venv
# Windows (PowerShell):
.venv\Scripts\Activate.ps1
# Linux / macOS:
source .venv/bin/activate

# 2. Instalar dependências
pip install -r requirements.txt

# 3. Executar a aplicação
python main.py
```

## Testes

```bash
python -m unittest test_budget.py -v
```

## Licença

Distribuído sob a licença MIT. Veja [LICENSE](LICENSE) para mais detalhes.
