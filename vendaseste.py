"""
Dashboard de vendas (Algar Telecom) - aplicação desktop (janela única).

Ao executar, abre uma janela com um campo para digitar o nome do vendedor.
Ao clicar em "Buscar", mostra dentro da própria janela:
  - Gráfico de barras: valor (R$) vendido por produto/plano
  - Gráfico de pizza: % de vendas por semana do mês (1, 2, 3, 4)

Como usar:
    1. Cole o link da sua planilha publicada na variável SHEET_CSV_URL abaixo.
    2. Instale as dependências (uma vez só):
         pip install pandas matplotlib
    3. Rode:
         python vendas.py
"""

import tkinter as tk
from tkinter import ttk, messagebox

import pandas as pd
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure
from matplotlib.ticker import FuncFormatter

# ---------------------------------------------------------------------------
# CONFIGURAÇÃO - troque pelo link real da sua planilha publicada como CSV
# (Arquivo > Compartilhar > Publicar na Web > Documento inteiro > CSV)
# ---------------------------------------------------------------------------
SHEET_CSV_URL = "https://docs.google.com/spreadsheets/d/e/2PACX-1vTB9F0h-RPBmLMo4THwnzzoSztvQSIiOQfocEK32bMfbyTCg3FYraHP26IJ62-Q3Nb0EmDVk_DmfdBV/pub?output=csv"


# ---------------------------------------------------------------------------
# CARREGAMENTO E TRATAMENTO DOS DADOS
# ---------------------------------------------------------------------------
def carregar_vendas(url: str) -> pd.DataFrame:
    """Lê a planilha de vendas publicada no Google Sheets como CSV."""
    df = pd.read_csv(url, sep=None, engine="python")
    df.columns = [c.strip().lower() for c in df.columns]

    if "data_venda" in df.columns:
        df["data_venda"] = pd.to_datetime(df["data_venda"], errors="coerce")

    if "valor_final" in df.columns:
        df["valor_final"] = pd.to_numeric(df["valor_final"], errors="coerce")

    if "preco_tabela" in df.columns:
        df["preco_tabela"] = pd.to_numeric(df["preco_tabela"], errors="coerce")

    if "data_venda" in df.columns:
        df["semana_mes"] = df["data_venda"].dt.day.apply(calcular_semana_do_mes)

    return df


def calcular_semana_do_mes(dia):
    """Converte o dia do mês (1-31) em Semana 1, 2, 3 ou 4."""
    if pd.isna(dia):
        return None
    dia = int(dia)
    if dia <= 7:
        return "Semana 1"
    elif dia <= 14:
        return "Semana 2"
    elif dia <= 21:
        return "Semana 3"
    else:
        return "Semana 4"


def filtrar_por_vendedor(df: pd.DataFrame, nome: str) -> pd.DataFrame:
    """Filtra o DataFrame pelo nome do vendedor (busca parcial, sem case-sensitive)."""
    mascara = df["vendedor"].str.strip().str.lower().str.contains(
        nome.strip().lower(), na=False
    )
    return df[mascara]


# ---------------------------------------------------------------------------
# INTERFACE DESKTOP (Tkinter + Matplotlib embutido)
# ---------------------------------------------------------------------------
class DashboardApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Dashboard de Vendas - Algar Telecom")
        self.root.geometry("1100x700")

        self.df = None
        self._carregando_dados_iniciais()

        # --- Topo: campo de busca ---
        topo = ttk.Frame(root, padding=10)
        topo.pack(fill="x")

        ttk.Label(topo, text="Nome do vendedor:", font=("Segoe UI", 11)).pack(side="left", padx=(0, 8))

        self.entrada_nome = ttk.Entry(topo, font=("Segoe UI", 11), width=30)
        self.entrada_nome.pack(side="left", padx=(0, 8))
        self.entrada_nome.bind("<Return>", lambda event: self.buscar())

        ttk.Button(topo, text="Buscar", command=self.buscar).pack(side="left")
        ttk.Button(topo, text="Ver vendedores disponíveis", command=self.listar_vendedores).pack(side="left", padx=(8, 0))

        # --- Resumo (métricas) ---
        self.label_resumo = ttk.Label(root, text="", font=("Segoe UI", 11, "bold"), padding=(10, 0))
        self.label_resumo.pack(fill="x")

        # --- Área dos gráficos ---
        self.frame_graficos = ttk.Frame(root)
        self.frame_graficos.pack(fill="both", expand=True, padx=10, pady=10)

    def _carregando_dados_iniciais(self):
        if "COLE_AQUI" in SHEET_CSV_URL:
            messagebox.showerror(
                "Erro de configuração",
                "Você ainda não colou o link da planilha.\n"
                "Abra o arquivo vendas.py e substitua SHEET_CSV_URL pelo link real.",
            )
            self.root.destroy()
            return

        try:
            self.df = carregar_vendas(SHEET_CSV_URL)
        except Exception as e:
            messagebox.showerror("Erro ao carregar planilha", str(e))
            self.root.destroy()

    def listar_vendedores(self):
        nomes = sorted(self.df["vendedor"].dropna().unique().tolist())
        messagebox.showinfo("Vendedores disponíveis", "\n".join(nomes))

    def buscar(self):
        nome = self.entrada_nome.get().strip()
        if not nome:
            messagebox.showwarning("Atenção", "Digite o nome de um vendedor.")
            return

        df_vendedor = filtrar_por_vendedor(self.df, nome)

        if df_vendedor.empty:
            messagebox.showwarning(
                "Nenhum resultado", f"Nenhuma venda encontrada para '{nome}'."
            )
            return

        self._atualizar_resumo(nome, df_vendedor)
        self._desenhar_graficos(df_vendedor)

    def _atualizar_resumo(self, nome, df_vendedor):
        total_vendas = len(df_vendedor)
        valor_total = df_vendedor["valor_final"].sum() if "valor_final" in df_vendedor.columns else 0
        self.label_resumo.config(
            text=f"Vendedor: {nome}   |   Total de vendas: {total_vendas}   |   Valor total: R$ {valor_total:,.2f}"
        )

    def _desenhar_graficos(self, df_vendedor):
        # Limpa gráficos antigos antes de desenhar os novos
        for widget in self.frame_graficos.winfo_children():
            widget.destroy()

        fig = Figure(figsize=(11, 5.5), dpi=100)
        ax_barras = fig.add_subplot(1, 2, 1)
        ax_pizza = fig.add_subplot(1, 2, 2)

        # --- Gráfico de barras: valor total (R$) vendido por produto ---
        vendas_por_produto = (
            df_vendedor.groupby("plano")["valor_final"].sum().sort_values(ascending=False)
        )
        barras = ax_barras.bar(vendas_por_produto.index, vendas_por_produto.values, color="#1f77b4")
        ax_barras.set_title("Vendas por produto")
        ax_barras.set_xlabel("Produto")
        ax_barras.set_ylabel("Valor vendido (R$)")
        ax_barras.tick_params(axis="x", rotation=30)
        for label in ax_barras.get_xticklabels():
            label.set_ha("right")

        # Formata o eixo Y como moeda (R$ 1.234)
        ax_barras.yaxis.set_major_formatter(
            FuncFormatter(lambda valor, pos: f"R$ {valor:,.0f}")
        )

        # Mostra o valor em R$ acima de cada barra
        for barra in barras:
            altura = barra.get_height()
            ax_barras.annotate(
                f"R$ {altura:,.0f}",
                xy=(barra.get_x() + barra.get_width() / 2, altura),
                xytext=(0, 5),
                textcoords="offset points",
                ha="center",
                fontsize=9,
            )

        # --- Gráfico de pizza: % por semana do mês ---
        ordem_semanas = ["Semana 1", "Semana 2", "Semana 3", "Semana 4"]
        vendas_por_semana = (
            df_vendedor.groupby("semana_mes").size().reindex(ordem_semanas).fillna(0)
        )
        ax_pizza.pie(
            vendas_por_semana.values,
            labels=vendas_por_semana.index,
            autopct="%1.1f%%",
            startangle=90,
        )
        ax_pizza.set_title("Vendas por semana do mês")

        fig.tight_layout()

        canvas = FigureCanvasTkAgg(fig, master=self.frame_graficos)
        canvas.draw()
        canvas.get_tk_widget().pack(fill="both", expand=True)


def main():
    root = tk.Tk()
    app = DashboardApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()