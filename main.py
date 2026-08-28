"""
Sompo Seguros — Análise de Risco Operacional (Sprint 3)
=========================================================
Ponto de entrada do sistema. Orquestra o fluxo principal em cinco etapas
claramente separadas:

    1) ENTRADA        -> src/entrada.py
    2) VALIDAÇÃO       -> src/validacao.py
    3) PROCESSAMENTO   -> src/processamento.py
    4) MOTOR DE RISCO  -> src/risco.py
    5) SAÍDA           -> src/saida.py

Uso:
    python main.py                  # execução padrão (dados reais + sensores aleatórios)
    python main.py --offline        # força o uso das bases simuladas localmente
    python main.py --seed 7         # torna a simulação de sensores reprodutível
"""

from __future__ import annotations

import argparse
import os

import pandas as pd

from src import entrada, processamento, risco, saida, validacao

CAMINHO_CSV_SAIDA = "relatorios/base_risco_operacional.csv"
CAMINHO_CSV_REJEITADOS = "relatorios/registros_rejeitados.csv"
PASTA_GRAFICOS = "relatorios/graficos"


def executar_pipeline(usar_dados_remotos: bool = True, seed: int | None = None) -> pd.DataFrame:
    """Executa o fluxo completo do sistema, do dado bruto ao relatório final."""

    # ---------------------------------------------------------------
    # ETAPA 1 — ENTRADA
    # ---------------------------------------------------------------
    print("\n### ETAPA 1: ENTRADA ###")
    bases = entrada.carregar_bases_historicas(usar_dados_remotos=usar_dados_remotos)
    coluna_ids = bases["operacional"].get("id_equipamento", pd.Series(dtype="object"))
    ids_equipamento = coluna_ids.dropna().tolist()
    df_sensores = entrada.simular_leitura_sensores(ids_equipamento, seed=seed)
    bases["sensores"] = df_sensores

    # ---------------------------------------------------------------
    # ETAPA 2 — VALIDAÇÃO
    # ---------------------------------------------------------------
    print("\n### ETAPA 2: VALIDAÇÃO ###")
    bases_validas, df_rejeitados = validacao.validar_conjunto_de_bases(bases)

    # ---------------------------------------------------------------
    # ETAPA 3 — PROCESSAMENTO
    # ---------------------------------------------------------------
    print("\n### ETAPA 3: PROCESSAMENTO ###")
    df_operacional = processamento.preparar_base_operacional(bases_validas["operacional"])
    df_ambiental_regiao = processamento.preparar_base_ambiental_por_regiao(bases_validas["ambiental"])
    df_consolidado = processamento.consolidar_bases(
        df_operacional,
        bases_validas["historico"],
        df_ambiental_regiao,
        bases_validas["sensores"],
    )
    df_consolidado = processamento.engenharia_de_atributos(df_consolidado)
    print(f"[processamento] Base analítica consolidada com {len(df_consolidado)} equipamento(s).")

    # ---------------------------------------------------------------
    # ETAPA 4 — MOTOR DE RISCO
    # ---------------------------------------------------------------
    print("\n### ETAPA 4: MOTOR DE RISCO ###")
    df_resultado = risco.aplicar_motor_de_risco(df_consolidado)

    # ---------------------------------------------------------------
    # ETAPA 5 — SAÍDA
    # ---------------------------------------------------------------
    print("\n### ETAPA 5: SAÍDA ###")
    saida.exibir_resumo_console(df_resultado)
    saida.exportar_csv(df_resultado, CAMINHO_CSV_SAIDA)
    if not df_rejeitados.empty:
        saida.exportar_csv(df_rejeitados, CAMINHO_CSV_REJEITADOS)
    elif os.path.exists(CAMINHO_CSV_REJEITADOS):
        # Remove um CSV de rejeitados de uma execução anterior, para não deixar
        # dados desatualizados na pasta quando a execução atual não teve rejeições.
        os.remove(CAMINHO_CSV_REJEITADOS)
    saida.gerar_graficos(df_resultado, PASTA_GRAFICOS)

    return df_resultado


def main() -> None:
    parser = argparse.ArgumentParser(description="Sistema de Análise de Risco Operacional — Sompo Seguros")
    parser.add_argument(
        "--offline", action="store_true",
        help="Força o uso de dados simulados localmente, sem tentar acessar o GitHub.",
    )
    parser.add_argument(
        "--seed", type=int, default=None,
        help="Define uma seed para tornar a simulação de sensores reprodutível.",
    )
    argumentos = parser.parse_args()

    executar_pipeline(usar_dados_remotos=not argumentos.offline, seed=argumentos.seed)


if __name__ == "__main__":
    main()
