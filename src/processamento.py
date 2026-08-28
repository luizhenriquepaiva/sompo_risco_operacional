"""
Módulo de PROCESSAMENTO
=========================
Responsável por transformar os dados já validados em uma única base analítica
consolidada, pronta para o motor de risco. Reaproveita e simplifica a lógica
de tratamento de dados e feature engineering construída na Sprint 2
(preenchimento de nulos, padronização de texto, definição de região,
agregação ambiental por região e criação de variáveis derivadas), agora
organizada em funções pequenas e reutilizáveis.
"""

from __future__ import annotations

import pandas as pd


def tratar_nulos(df: pd.DataFrame) -> pd.DataFrame:
    """Preenche nulos numéricos com a mediana e categóricos com a moda."""
    df = df.copy()

    colunas_numericas = df.select_dtypes(include=["int64", "float64"]).columns
    colunas_categoricas = df.select_dtypes(include="object").columns

    for coluna in colunas_numericas:
        if df[coluna].isna().any():
            df[coluna] = df[coluna].fillna(df[coluna].median())

    for coluna in colunas_categoricas:
        if "data" in coluna:
            continue
        if df[coluna].isna().any() and not df[coluna].mode().empty:
            df[coluna] = df[coluna].fillna(df[coluna].mode()[0])

    return df


def padronizar_textos(df: pd.DataFrame) -> pd.DataFrame:
    """
    Normaliza colunas de texto para minúsculas e sem espaços nas pontas.

    Colunas de identificador (ex.: id_equipamento) são propositalmente
    ignoradas: elas precisam continuar batendo, byte a byte, com o valor
    usado na simulação de sensores/API para o merge funcionar corretamente.
    """
    df = df.copy()
    for coluna in df.select_dtypes(include="object").columns:
        if coluna.startswith("id_"):
            continue
        df[coluna] = df[coluna].astype(str).str.lower().str.strip()
    return df


def definir_regiao(latitude: float) -> str:
    """Deriva a região operacional a partir da latitude (regra simplificada)."""
    if latitude >= -5:
        return "norte"
    elif latitude >= -12:
        return "nordeste"
    elif latitude >= -20:
        return "centro-oeste"
    elif latitude >= -27:
        return "sudeste"
    else:
        return "sul"


def preparar_base_operacional(df_operacional: pd.DataFrame) -> pd.DataFrame:
    """Trata nulos, padroniza texto e deriva a região a partir da latitude."""
    df = tratar_nulos(df_operacional)
    df = padronizar_textos(df)
    if "latitude" in df.columns:
        df["regiao"] = df["latitude"].apply(definir_regiao)
    return df


def preparar_base_ambiental_por_regiao(df_ambiental: pd.DataFrame) -> pd.DataFrame:
    """Agrega a base ambiental diária em um resumo por região."""
    df = tratar_nulos(df_ambiental)
    df = padronizar_textos(df)

    if "data" in df.columns:
        df["data"] = pd.to_datetime(df["data"], errors="coerce")

    agregacoes = {
        "temp_media_60d": ("temp_media_c", "mean"),
        "temp_maxima_60d": ("temp_maxima_c", "max"),
        "precipitacao_media_60d": ("precipitacao_mm", "mean"),
        "chuva_acumulada_7d_media": ("chuva_acumulada_7d", "mean"),
        "umidade_media_60d": ("umidade_relativa_pct", "mean"),
        "vento_medio_60d": ("vento_ms", "mean"),
        "dias_sem_chuva_max": ("dias_sem_chuva_consecutivos", "max"),
        "qtd_dias_risco_critico": ("nivel_risco_agroclimatico", lambda x: (x == "critico").sum()),
        "qtd_dias_suspensao": ("condicao_operacional", lambda x: (x == "suspender_operacao").sum()),
    }
    # Só agrega colunas que de fato existem na base recebida.
    agregacoes_validas = {
        nome: (coluna, funcao) for nome, (coluna, funcao) in agregacoes.items() if coluna in df.columns
    }

    df_regiao = df.groupby("regiao").agg(**agregacoes_validas).reset_index()

    for coluna in df_regiao.columns:
        if coluna == "regiao":
            continue
        amplitude = df_regiao[coluna].max() - df_regiao[coluna].min()
        if amplitude == 0:
            df_regiao[f"{coluna}_norm"] = 0.0
        else:
            df_regiao[f"{coluna}_norm"] = (df_regiao[coluna] - df_regiao[coluna].min()) / amplitude

    colunas_indice = [c for c in df_regiao.columns if c.endswith("_norm")]
    if colunas_indice:
        df_regiao["indice_risco_ambiental_regional"] = df_regiao[colunas_indice].mean(axis=1)
    else:
        df_regiao["indice_risco_ambiental_regional"] = 0.0

    return df_regiao


def consolidar_bases(
    df_operacional: pd.DataFrame,
    df_historico: pd.DataFrame,
    df_ambiental_regiao: pd.DataFrame,
    df_sensores: pd.DataFrame,
) -> pd.DataFrame:
    """
    Une operacional + histórico (por id_equipamento), + ambiental agregado
    (por região) e + a leitura mais recente de sensores (por id_equipamento),
    formando a base analítica consolidada usada pelo motor de risco.
    """
    df_historico_tratado = tratar_nulos(padronizar_textos(df_historico))

    df = df_operacional.merge(df_historico_tratado, on="id_equipamento", how="left")
    df = df.merge(df_ambiental_regiao, on="regiao", how="left")
    df = df.merge(df_sensores, on="id_equipamento", how="left")

    # Equipamentos sem histórico de incidentes ou sem leitura de sensor
    # entram com valores neutros, em vez de NaN, para não quebrar o cálculo
    # de risco.
    df["incidentes_historicos"] = df.get("incidentes_historicos", 0)
    df["incidentes_historicos"] = df["incidentes_historicos"].fillna(0)
    if "sensor_status" in df.columns:
        df["sensor_status"] = df["sensor_status"].fillna("sem_leitura")

    # Regiões sem correspondência na base ambiental (ou equipamentos sem
    # leitura de sensor) podem deixar colunas numéricas/categóricas em NaN
    # após os merges acima — trata de novo antes de seguir para o motor de risco.
    df = tratar_nulos(df)

    return df


def engenharia_de_atributos(df: pd.DataFrame) -> pd.DataFrame:
    """Cria as variáveis analíticas derivadas usadas pelo motor de risco."""
    df = df.copy()

    df["frequencia_incidentes"] = df["incidentes_historicos"].apply(
        lambda x: "alta" if x >= 5 else "media" if x >= 2 else "baixa"
    )

    df["perfil_maquina"] = df["idade_maquina_anos"].apply(
        lambda x: "antiga" if x >= 15 else "intermediaria" if x >= 7 else "nova"
    )

    df["exposicao_agua"] = df["distancia_agua_km"].apply(
        lambda x: "alta" if x <= 1 else "media" if x <= 5 else "baixa"
    )

    df["teve_incidente"] = df["incidentes_historicos"].apply(lambda x: 1 if x > 0 else 0)

    return df
