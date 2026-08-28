"""
Módulo de SAÍDA
=================
Responsável por apresentar os resultados do motor de risco de forma
interpretável: um resumo no console, um CSV exportado e gráficos simples
para apoiar a leitura dos resultados.
"""

from __future__ import annotations

import os

import matplotlib
matplotlib.use("Agg")  # gera imagens em arquivo, sem precisar de tela
import matplotlib.pyplot as plt
import pandas as pd


def exibir_resumo_console(df: pd.DataFrame) -> None:
    """Imprime um resumo legível dos resultados no console."""
    print("\n" + "=" * 70)
    print("RESUMO DA ANÁLISE DE RISCO OPERACIONAL")
    print("=" * 70)

    print(f"\nTotal de equipamentos analisados: {len(df)}")

    print("\nDistribuição por classificação de risco:")
    print(df["classificacao_risco"].value_counts().to_string())

    equipamentos_com_alerta = df[df["alerta"] != "sem alertas no momento"]
    print(f"\nEquipamentos com alerta ativo: {len(equipamentos_com_alerta)}")

    print("\nTop 5 equipamentos de maior risco:")
    colunas_top = [
        "id_equipamento", "regiao", "tipo_operacao",
        "score_operacional", "score_ambiental", "score_total",
        "classificacao_risco", "alerta",
    ]
    colunas_top = [c for c in colunas_top if c in df.columns]
    print(df.sort_values("score_total", ascending=False)[colunas_top].head(5).to_string(index=False))
    print("=" * 70 + "\n")


def exportar_csv(df: pd.DataFrame, caminho: str) -> None:
    """Exporta o resultado consolidado para um arquivo CSV."""
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    df.to_csv(caminho, index=False)
    print(f"[saida] Relatório exportado para: {caminho}")


def gerar_graficos(df: pd.DataFrame, pasta_saida: str) -> None:
    """Gera e salva alguns gráficos simples de apoio à interpretação."""
    os.makedirs(pasta_saida, exist_ok=True)

    # 1) Distribuição da classificação de risco
    plt.figure(figsize=(7, 5))
    cores_por_classe = {"baixo": "#2e7d32", "medio": "#f9a825", "alto": "#c62828", "indeterminado": "#757575"}
    ordem = [c for c in cores_por_classe if c in df["classificacao_risco"].unique()]
    contagem = df["classificacao_risco"].value_counts().reindex(ordem).fillna(0)
    contagem.plot(kind="bar", color=[cores_por_classe[c] for c in ordem])
    plt.title("Equipamentos por classificação de risco")
    plt.xlabel("Classificação")
    plt.ylabel("Quantidade")
    plt.xticks(rotation=0)
    plt.tight_layout()
    plt.savefig(os.path.join(pasta_saida, "classificacao_risco.png"))
    plt.close()

    # 2) Distribuição do score total
    plt.figure(figsize=(7, 5))
    plt.hist(df["score_total"], bins=15, color="#1565c0")
    plt.title("Distribuição do score total de risco")
    plt.xlabel("Score total")
    plt.ylabel("Quantidade de equipamentos")
    plt.tight_layout()
    plt.savefig(os.path.join(pasta_saida, "distribuicao_score_total.png"))
    plt.close()

    # 3) Score médio por região
    if "regiao" in df.columns:
        plt.figure(figsize=(7, 5))
        df.groupby("regiao")["score_total"].mean().sort_values(ascending=False).plot(kind="bar", color="#6a1b9a")
        plt.title("Score médio de risco por região")
        plt.xlabel("Região")
        plt.ylabel("Score médio")
        plt.xticks(rotation=30)
        plt.tight_layout()
        plt.savefig(os.path.join(pasta_saida, "score_medio_por_regiao.png"))
        plt.close()

    print(f"[saida] Gráficos salvos em: {pasta_saida}")
