"""
Módulo de RISCO
=================
O "motor de risco" do sistema: recebe a base analítica consolidada e devolve,
para cada equipamento, um score de risco operacional, ambiental e total, sua
classificação (baixo/médio/alto), alertas automáticos e recomendações.

É aqui que ficam concentradas as regras de negócio conectadas ao modelo de
risco desenvolvido nas Sprints anteriores.
"""

from __future__ import annotations

import pandas as pd

PESOS_SCORE = {
    "operacao_proximidade_agua": 20,
    "operacao_transporte": 10,
    "distancia_agua_alta": 20,
    "manutencao_atrasada": 15,
    "maquina_antiga": 15,
    "horas_operacao_altas": 10,
    "incidentes_alta": 20,
    "incidentes_media": 10,
}

LIMIAR_RISCO_BAIXO = 40
LIMIAR_RISCO_MEDIO = 55


def calcular_score_operacional(linha: pd.Series) -> float:
    """Score de 0 a 100 associado ao equipamento e à forma de operação."""
    score = 0

    if linha.get("tipo_operacao") == "proximidade_agua":
        score += PESOS_SCORE["operacao_proximidade_agua"]
    elif linha.get("tipo_operacao") == "transporte":
        score += PESOS_SCORE["operacao_transporte"]

    if linha.get("distancia_agua_km", 0) <= 1:
        score += PESOS_SCORE["distancia_agua_alta"]

    if linha.get("manutencao_em_dia") == "nao":
        score += PESOS_SCORE["manutencao_atrasada"]

    if linha.get("idade_maquina_anos", 0) >= 15:
        score += PESOS_SCORE["maquina_antiga"]

    if linha.get("horas_operacao_mes", 0) >= 220:
        score += PESOS_SCORE["horas_operacao_altas"]

    if linha.get("frequencia_incidentes") == "alta":
        score += PESOS_SCORE["incidentes_alta"]
    elif linha.get("frequencia_incidentes") == "media":
        score += PESOS_SCORE["incidentes_media"]

    # Componente vinda da leitura de sensores (telemetria em tempo real):
    # vibração alta e temperatura de motor elevada somam risco adicional.
    if linha.get("vibracao_mm_s", 0) >= 8:
        score += 10
    if linha.get("temperatura_motor_c", 0) >= 95:
        score += 10
    if linha.get("sensor_status") == "falha_comunicacao":
        score += 5

    return min(score, 100)


def calcular_score_ambiental(linha: pd.Series) -> float:
    """Score de 0 a 100 associado ao contexto agroclimático da região."""
    indice_regional = linha.get("indice_risco_ambiental_regional", 0) or 0
    score = 60 * indice_regional  # parcela contínua baseada no índice normalizado da região

    if linha.get("qtd_dias_suspensao", 0) >= 3:
        score += 15

    # Componente vinda da leitura de sensores (chuva e vento no momento).
    if linha.get("chuva_ultima_hora_mm", 0) >= 20:
        score += 15
    if linha.get("vento_atual_ms", 0) >= 12:
        score += 10

    return min(round(score, 2), 100)


def classificar_risco(score_total: float) -> str:
    """Classifica o score total em baixo, médio ou alto risco."""
    if pd.isna(score_total):
        return "indeterminado"
    if score_total < LIMIAR_RISCO_BAIXO:
        return "baixo"
    elif score_total < LIMIAR_RISCO_MEDIO:
        return "medio"
    else:
        return "alto"


def gerar_alertas(linha: pd.Series) -> str:
    """Gera alertas automáticos legíveis com base nas condições identificadas."""
    alertas = []

    if linha.get("classificacao_risco") == "alto":
        alertas.append("RISCO ALTO: avaliar suspensão temporária da operação")

    if linha.get("sensor_status") == "falha_comunicacao":
        alertas.append("Sensor sem comunicação — verificar equipamento em campo")

    if linha.get("vibracao_mm_s", 0) >= 8:
        alertas.append("Vibração acima do normal — possível falha mecânica")

    if linha.get("temperatura_motor_c", 0) >= 95:
        alertas.append("Temperatura do motor elevada — risco de superaquecimento")

    if linha.get("chuva_ultima_hora_mm", 0) >= 20:
        alertas.append("Chuva forte na última hora — atenção a áreas alagáveis")

    if linha.get("manutencao_em_dia") == "nao":
        alertas.append("Manutenção preventiva atrasada")

    if not alertas:
        return "sem alertas no momento"

    return " | ".join(alertas)


def gerar_recomendacao(linha: pd.Series) -> str:
    """Gera recomendações de mitigação a partir do perfil de risco do equipamento."""
    recomendacoes = []

    if linha.get("risco_ambiental_alto", False) or (linha.get("indice_risco_ambiental_regional", 0) or 0) >= 0.66:
        recomendacoes.append("reduzir operação em períodos de maior risco agroclimático")

    if linha.get("tipo_operacao") == "proximidade_agua" or linha.get("distancia_agua_km", 0) <= 1:
        recomendacoes.append("avaliar rota ou operação com menor proximidade de água")

    if linha.get("manutencao_em_dia") == "nao":
        recomendacoes.append("regularizar manutenção preventiva")

    if linha.get("idade_maquina_anos", 0) >= 15:
        recomendacoes.append("priorizar inspeção técnica da máquina")

    if linha.get("horas_operacao_mes", 0) >= 220:
        recomendacoes.append("reduzir exposição operacional mensal")

    if linha.get("frequencia_incidentes") == "alta":
        recomendacoes.append("analisar histórico de incidentes e causas recorrentes")

    if not recomendacoes:
        return "manter monitoramento regular"

    return " | ".join(recomendacoes)


def aplicar_motor_de_risco(df: pd.DataFrame) -> pd.DataFrame:
    """
    Aplica todo o motor de risco sobre a base consolidada: calcula os scores,
    classifica, gera alertas e recomendações. Retorna o DataFrame enriquecido
    com essas colunas.
    """
    df = df.copy()

    df["score_operacional"] = df.apply(calcular_score_operacional, axis=1)
    df["score_ambiental"] = df.apply(calcular_score_ambiental, axis=1)
    df["score_total"] = (0.6 * df["score_operacional"] + 0.4 * df["score_ambiental"]).round(2)
    df["classificacao_risco"] = df["score_total"].apply(classificar_risco)
    df["alerta"] = df.apply(gerar_alertas, axis=1)
    df["recomendacao"] = df.apply(gerar_recomendacao, axis=1)

    return df
