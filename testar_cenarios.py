"""
Validação funcional do MVP
============================
Este script não é um pipeline de produção: ele existe para EVIDENCIAR que o
sistema recebe dados, processa informações e gera respostas corretas em
cenários diferentes, do início ao fim — conforme pedido no enunciado da
Sprint 3 ("Validação Funcional do MVP").

Ele monta, manualmente, linhas de equipamento representando três cenários
(baixo, médio e alto risco) e verifica se o motor de risco classifica cada
uma como esperado.
"""

from __future__ import annotations

import sys

import pandas as pd

import main
from src import risco

CENARIOS = [
    {
        "descricao": "Equipamento novo, manutenção em dia, longe de água, sem sensores em alerta",
        "linha": {
            "tipo_operacao": "colheita",
            "distancia_agua_km": 20,
            "manutencao_em_dia": "sim",
            "idade_maquina_anos": 3,
            "horas_operacao_mes": 90,
            "frequencia_incidentes": "baixa",
            "vibracao_mm_s": 1.5,
            "temperatura_motor_c": 60,
            "sensor_status": "ok",
            "indice_risco_ambiental_regional": 0.1,
            "qtd_dias_suspensao": 0,
            "chuva_ultima_hora_mm": 0,
            "vento_atual_ms": 2,
        },
        "classificacao_esperada": "baixo",
    },
    {
        "descricao": "Equipamento de transporte com uso intenso e histórico moderado de incidentes",
        "linha": {
            "tipo_operacao": "transporte",
            "distancia_agua_km": 8,
            "manutencao_em_dia": "sim",
            "idade_maquina_anos": 10,
            "horas_operacao_mes": 230,
            "frequencia_incidentes": "media",
            "vibracao_mm_s": 4,
            "temperatura_motor_c": 75,
            "sensor_status": "ok",
            "indice_risco_ambiental_regional": 0.7,
            "qtd_dias_suspensao": 3,
            "chuva_ultima_hora_mm": 5,
            "vento_atual_ms": 5,
        },
        "classificacao_esperada": "medio",
    },
    {
        "descricao": "Equipamento antigo, próximo de água, manutenção atrasada, sensores em alerta e chuva forte",
        "linha": {
            "tipo_operacao": "proximidade_agua",
            "distancia_agua_km": 0.5,
            "manutencao_em_dia": "nao",
            "idade_maquina_anos": 18,
            "horas_operacao_mes": 260,
            "frequencia_incidentes": "alta",
            "vibracao_mm_s": 9.5,
            "temperatura_motor_c": 100,
            "sensor_status": "falha_comunicacao",
            "indice_risco_ambiental_regional": 0.85,
            "qtd_dias_suspensao": 5,
            "chuva_ultima_hora_mm": 25,
            "vento_atual_ms": 14,
        },
        "classificacao_esperada": "alto",
    },
]


def executar_validacao() -> bool:
    print("=" * 70)
    print("VALIDAÇÃO FUNCIONAL DO MVP — cenários de teste")
    print("=" * 70)

    todos_passaram = True

    for i, cenario in enumerate(CENARIOS, start=1):
        linha = pd.Series(cenario["linha"])
        linha["score_operacional"] = risco.calcular_score_operacional(linha)
        linha["score_ambiental"] = risco.calcular_score_ambiental(linha)
        score_total = round(0.6 * linha["score_operacional"] + 0.4 * linha["score_ambiental"], 2)
        classificacao = risco.classificar_risco(score_total)
        linha["classificacao_risco"] = classificacao
        alerta = risco.gerar_alertas(linha)

        passou = classificacao == cenario["classificacao_esperada"]
        todos_passaram = todos_passaram and passou
        status = "OK" if passou else "FALHOU"

        print(f"\nCenário {i}: {cenario['descricao']}")
        print(f"  Score operacional: {linha['score_operacional']:.1f} | Score ambiental: {linha['score_ambiental']:.1f}")
        print(f"  Score total: {score_total:.1f} -> classificação: {classificacao} (esperado: {cenario['classificacao_esperada']}) [{status}]")
        print(f"  Alerta gerado: {alerta}")

    print("\n" + "=" * 70)
    if todos_passaram:
        print("RESULTADO: todos os cenários passaram. Fluxo validado do início ao fim.")
    else:
        print("RESULTADO: pelo menos um cenário não bateu com o esperado — revisar regras de score.")
    print("=" * 70)

    return todos_passaram


def executar_teste_ponta_a_ponta() -> bool:
    """
    Roda o pipeline completo (entrada -> validação -> processamento -> risco)
    em modo offline e verifica se a base final sai coerente, sem NaN nas
    colunas de score e classificação.
    """
    print("\n" + "=" * 70)
    print("TESTE PONTA A PONTA — pipeline completo (main.executar_pipeline)")
    print("=" * 70)

    df_resultado = main.executar_pipeline(usar_dados_remotos=False, seed=1)

    base_nao_vazia = not df_resultado.empty
    sem_nan_score = not df_resultado["score_total"].isna().any()
    sem_nan_classificacao = not df_resultado["classificacao_risco"].isna().any()

    passou = base_nao_vazia and sem_nan_score and sem_nan_classificacao
    status = "OK" if passou else "FALHOU"

    print(f"\nLinhas na base final: {len(df_resultado)}")
    print(f"Sem NaN em 'score_total': {sem_nan_score}")
    print(f"Sem NaN em 'classificacao_risco': {sem_nan_classificacao}")
    print(f"RESULTADO: teste ponta a ponta [{status}]")
    print("=" * 70)

    return passou


if __name__ == "__main__":
    cenarios_ok = executar_validacao()
    ponta_a_ponta_ok = executar_teste_ponta_a_ponta()
    sys.exit(0 if (cenarios_ok and ponta_a_ponta_ok) else 1)
