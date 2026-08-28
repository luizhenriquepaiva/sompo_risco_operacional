"""
Módulo de ENTRADA
==================
Responsável por trazer dados para dentro do sistema, de duas formas:

1. Bases históricas em CSV (operacional, histórico de incidentes e ambiental),
   herdadas da Sprint 2 do projeto.
2. Simulação de sensores/API: gera leituras "em tempo real" de telemetria e
   condição ambiental para os equipamentos, imitando uma integração dinâmica
   (ex.: um sensor IoT em campo ou uma API meteorológica).

Nenhuma outra etapa do sistema (validação, processamento, risco, saída) deve
saber de onde os dados vieram — a responsabilidade deste módulo é só entregar
DataFrames pandas "crus" para a próxima etapa do pipeline.
"""

from __future__ import annotations

import random
from datetime import datetime, timedelta

import numpy as np
import pandas as pd

# URLs das bases publicadas no GitHub durante a Sprint 2.
URL_AMBIENTAL = "https://raw.githubusercontent.com/luizhenriquepaiva/datasets_cs2_python/main/sprint2_base_ambiental.csv"
URL_HISTORICO = "https://raw.githubusercontent.com/luizhenriquepaiva/datasets_cs2_python/main/sprint2_base_historico.csv"
URL_OPERACIONAL = "https://raw.githubusercontent.com/luizhenriquepaiva/datasets_cs2_python/main/sprint2_base_operacional.csv"

TIPOS_OPERACAO = ["proximidade_agua", "transporte", "colheita", "pulverizacao", "irrigacao"]
CONDICOES_OPERACIONAIS = ["operar_normalmente", "operar_com_restricao", "suspender_operacao"]
NIVEIS_RISCO_AGROCLIMATICO = ["baixo", "medio", "alto", "critico"]


def carregar_bases_historicas(usar_dados_remotos: bool = True) -> dict[str, pd.DataFrame]:
    """
    Carrega as três bases históricas (operacional, histórico, ambiental).

    Tenta primeiro ler diretamente do GitHub (dados reais da Sprint 2). Se não
    houver conexão com a internet disponível, cai automaticamente para uma
    base simulada localmente, para que o sistema nunca pare de funcionar por
    falta de rede — o que também é útil para testes e demonstrações.

    Retorna um dicionário com as chaves "operacional", "historico" e "ambiental".
    """
    if usar_dados_remotos:
        try:
            df_operacional = pd.read_csv(URL_OPERACIONAL)
            df_historico = pd.read_csv(URL_HISTORICO)
            df_ambiental = pd.read_csv(URL_AMBIENTAL)
            print("[entrada] Bases carregadas com sucesso a partir do GitHub (dados reais da Sprint 2).")
            return {
                "operacional": df_operacional,
                "historico": df_historico,
                "ambiental": df_ambiental,
            }
        except Exception as erro:
            print(f"[entrada] Não foi possível acessar as bases remotas ({erro}).")
            print("[entrada] Utilizando bases simuladas localmente como contingência.")

    return _gerar_bases_simuladas_localmente()


def _gerar_bases_simuladas_localmente(n_equipamentos: int = 40, seed: int | None = 42) -> dict[str, pd.DataFrame]:
    """
    Gera uma versão simplificada e sintética das três bases, com o mesmo
    formato de colunas usado na Sprint 2. Serve como contingência quando não
    há acesso à internet, e também é útil para testar o pipeline offline.
    """
    rng = random.Random(seed)
    np_rng = np.random.default_rng(seed)

    ids_equipamento = [f"EQP{i:03d}" for i in range(1, n_equipamentos + 1)]

    df_operacional = pd.DataFrame({
        "id_equipamento": ids_equipamento,
        "tipo_operacao": [rng.choice(TIPOS_OPERACAO) for _ in ids_equipamento],
        "idade_maquina_anos": np_rng.integers(1, 25, size=n_equipamentos),
        "horas_operacao_mes": np_rng.integers(60, 280, size=n_equipamentos),
        "distancia_agua_km": np.round(np_rng.uniform(0.1, 15, size=n_equipamentos), 2),
        "manutencao_em_dia": [rng.choice(["sim", "nao"]) for _ in ids_equipamento],
        "horario_operacao": [rng.choice(["diurno", "noturno", "misto"]) for _ in ids_equipamento],
        "latitude": np.round(np_rng.uniform(-33, 4, size=n_equipamentos), 4),
        "longitude": np.round(np_rng.uniform(-73, -35, size=n_equipamentos), 4),
    })

    df_historico = pd.DataFrame({
        "id_equipamento": ids_equipamento,
        "incidentes_historicos": np_rng.integers(0, 8, size=n_equipamentos),
        "valor_prejuizo": np.round(np_rng.uniform(0, 50000, size=n_equipamentos), 2),
        "data_incidente": [
            (datetime.now() - timedelta(days=int(d))).strftime("%Y-%m-%d")
            for d in np_rng.integers(1, 365, size=n_equipamentos)
        ],
    })

    regioes = ["norte", "nordeste", "centro-oeste", "sudeste", "sul"]
    linhas_ambiental = []
    for regiao in regioes:
        for dia in range(60):
            data = datetime.now() - timedelta(days=dia)
            linhas_ambiental.append({
                "regiao": regiao,
                "data": data.strftime("%Y-%m-%d"),
                "temp_media_c": round(np_rng.uniform(15, 38), 1),
                "temp_maxima_c": round(np_rng.uniform(25, 44), 1),
                "precipitacao_mm": round(np_rng.uniform(0, 60), 1),
                "chuva_acumulada_7d": round(np_rng.uniform(0, 180), 1),
                "umidade_relativa_pct": round(np_rng.uniform(30, 95), 1),
                "vento_ms": round(np_rng.uniform(0, 12), 1),
                "dias_sem_chuva_consecutivos": int(np_rng.integers(0, 20)),
                "nivel_risco_agroclimatico": rng.choice(NIVEIS_RISCO_AGROCLIMATICO),
                "condicao_operacional": rng.choice(CONDICOES_OPERACIONAIS),
            })
    df_ambiental = pd.DataFrame(linhas_ambiental)

    print("[entrada] Bases simuladas geradas localmente (modo offline).")
    return {"operacional": df_operacional, "historico": df_historico, "ambiental": df_ambiental}


def simular_leitura_sensores(ids_equipamento: list[str], seed: int | None = None) -> pd.DataFrame:
    """
    Simula uma leitura "em tempo real" vinda de sensores de telemetria
    (equipamento) e de uma API meteorológica (ambiente), para os
    equipamentos informados.

    Isso representa a "Simulação de Integração com Sensores ou APIs" pedida
    no enunciado: uma fonte de dados dinâmica, separada das bases históricas,
    que alimenta o motor de risco com leituras do momento.

    Parâmetros
    ----------
    ids_equipamento : lista de ids de equipamento a simular.
    seed : se informado, torna a simulação reprodutível (mesmos valores toda
        vez). Se None, os valores variam a cada execução, simulando um
        cenário dinâmico real.
    """
    rng = random.Random(seed)
    np_rng = np.random.default_rng(seed)

    leituras = []
    agora = datetime.now()
    for id_equipamento in ids_equipamento:
        leituras.append({
            "id_equipamento": id_equipamento,
            "timestamp_leitura": agora.strftime("%Y-%m-%d %H:%M:%S"),
            "vibracao_mm_s": round(np_rng.uniform(0.5, 12.0), 2),
            "temperatura_motor_c": round(np_rng.uniform(40, 110), 1),
            "nivel_combustivel_pct": round(np_rng.uniform(5, 100), 1),
            "chuva_ultima_hora_mm": round(np_rng.uniform(0, 40), 1),
            "vento_atual_ms": round(np_rng.uniform(0, 18), 1),
            "sensor_status": rng.choices(
                ["ok", "instavel", "falha_comunicacao"],
                weights=[0.85, 0.10, 0.05],
            )[0],
        })

    df_sensores = pd.DataFrame(leituras)
    print(f"[entrada] {len(df_sensores)} leituras de sensores/API simuladas às {agora.strftime('%H:%M:%S')}.")
    return df_sensores
