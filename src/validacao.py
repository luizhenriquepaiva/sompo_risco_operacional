"""
Módulo de VALIDAÇÃO
====================
Responsável por checar se os dados que chegaram pela etapa de entrada estão
em condições de seguir para o processamento: campos obrigatórios presentes,
tipos e faixas de valores plausíveis, e ausência de duplicidades.

A ideia central é que nenhum dado "sujo" ou incompleto avance silenciosamente
pelo pipeline: linhas problemáticas são separadas e reportadas, não
descartadas sem explicação.
"""

from __future__ import annotations

import pandas as pd

from src.entrada import TIPOS_OPERACAO

# Colunas que cada base precisa ter, no mínimo, para ser processável.
COLUNAS_OBRIGATORIAS = {
    "operacional": [
        "id_equipamento", "tipo_operacao", "idade_maquina_anos", "horas_operacao_mes",
        "distancia_agua_km", "manutencao_em_dia", "latitude",
    ],
    "historico": ["id_equipamento", "incidentes_historicos"],
    "ambiental": ["regiao", "data"],
    "sensores": ["id_equipamento", "sensor_status"],
}

# Faixas plausíveis para validação de consistência (campo -> (mínimo, máximo)).
FAIXAS_VALIDAS = {
    "idade_maquina_anos": (0, 60),
    "horas_operacao_mes": (0, 744),  # 31 dias * 24h
    "distancia_agua_km": (0, 1000),
    "incidentes_historicos": (0, 1000),
    "vibracao_mm_s": (0, 50),
    "temperatura_motor_c": (-10, 200),
}

# Categorias aceitas para colunas de domínio fechado (campo -> valores permitidos).
DOMINIOS_VALIDOS = {
    "tipo_operacao": TIPOS_OPERACAO,
    "manutencao_em_dia": ["sim", "nao"],
}


def validar_dataframe(df: pd.DataFrame, nome_base: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Valida um DataFrame de acordo com as regras de campos obrigatórios e
    faixas de valores plausíveis.

    Retorna uma tupla (df_valido, df_rejeitado):
    - df_valido: linhas que passaram em todas as checagens.
    - df_rejeitado: linhas removidas, com uma coluna extra "motivo_rejeicao"
      explicando por que cada uma foi descartada.
    """
    df = df.copy()
    colunas_obrigatorias = COLUNAS_OBRIGATORIAS.get(nome_base, [])

    colunas_faltando = [c for c in colunas_obrigatorias if c not in df.columns]
    if colunas_faltando:
        raise ValueError(
            f"[validacao] A base '{nome_base}' está sem colunas obrigatórias: {colunas_faltando}"
        )

    motivos = pd.Series([""] * len(df), index=df.index)

    # 1) Campos obrigatórios não podem estar vazios.
    for coluna in colunas_obrigatorias:
        vazio = df[coluna].isna() | (df[coluna].astype(str).str.strip() == "")
        motivos.loc[vazio] += f"campo obrigatório '{coluna}' ausente; "

    # 2) Faixas de valores plausíveis, quando a coluna existir na base.
    # Convertida com pd.to_numeric antes de comparar, pois o valor pode chegar
    # como string numérica (ex.: "10") vindo de CSV/API — between() quebraria
    # com TypeError nesse caso.
    for coluna, (minimo, maximo) in FAIXAS_VALIDAS.items():
        if coluna in df.columns:
            coluna_numerica = pd.to_numeric(df[coluna], errors="coerce")
            nao_numerico = coluna_numerica.isna() & df[coluna].notna()
            motivos.loc[nao_numerico] += f"'{coluna}' não é um valor numérico válido; "

            fora_da_faixa = ~coluna_numerica.between(minimo, maximo) & coluna_numerica.notna()
            motivos.loc[fora_da_faixa] += f"'{coluna}' fora da faixa plausível [{minimo}, {maximo}]; "

            df[coluna] = coluna_numerica

    # 3) Domínio fechado de categorias válidas, quando a coluna existir na base.
    for coluna, valores_permitidos in DOMINIOS_VALIDOS.items():
        if coluna in df.columns:
            valor_normalizado = df[coluna].astype(str).str.strip().str.lower()
            fora_do_dominio = ~valor_normalizado.isin(valores_permitidos) & df[coluna].notna()
            motivos.loc[fora_do_dominio] += f"'{coluna}' fora do domínio esperado {valores_permitidos}; "

    # 4) Duplicidade de id_equipamento dentro da mesma leitura (quando aplicável).
    if "id_equipamento" in df.columns:
        duplicado = df.duplicated(subset="id_equipamento", keep="first")
        motivos.loc[duplicado] += "id_equipamento duplicado; "

    tem_problema = motivos.str.len() > 0

    df_valido = df.loc[~tem_problema].reset_index(drop=True)
    df_rejeitado = df.loc[tem_problema].copy()
    df_rejeitado["motivo_rejeicao"] = motivos.loc[tem_problema].str.rstrip("; ")
    df_rejeitado = df_rejeitado.reset_index(drop=True)

    print(
        f"[validacao] Base '{nome_base}': {len(df_valido)} linha(s) válida(s), "
        f"{len(df_rejeitado)} linha(s) rejeitada(s)."
    )

    return df_valido, df_rejeitado


def validar_conjunto_de_bases(bases: dict[str, pd.DataFrame]) -> tuple[dict[str, pd.DataFrame], pd.DataFrame]:
    """
    Aplica validar_dataframe em cada base de um dicionário {nome: df} e
    devolve as versões válidas, imprimindo um resumo de rejeições.

    Retorna uma tupla (bases_validas, df_rejeitados):
    - bases_validas: dicionário {nome: df} só com as linhas válidas.
    - df_rejeitados: concatenação de todas as linhas rejeitadas de todas as
      bases, com uma coluna extra "base_origem" para rastreabilidade (vazio
      se não houve nenhuma rejeição).
    """
    bases_validas = {}
    rejeitados_por_base = []

    for nome_base, df in bases.items():
        df_valido, df_rejeitado = validar_dataframe(df, nome_base)
        bases_validas[nome_base] = df_valido
        if not df_rejeitado.empty:
            df_rejeitado = df_rejeitado.copy()
            df_rejeitado["base_origem"] = nome_base
            rejeitados_por_base.append(df_rejeitado)

    df_rejeitados = pd.concat(rejeitados_por_base, ignore_index=True) if rejeitados_por_base else pd.DataFrame()

    if df_rejeitados.empty:
        print("[validacao] Todas as bases passaram na validação sem rejeições.")
    else:
        print(f"[validacao] Total de {len(df_rejeitados)} linha(s) rejeitada(s) em todas as bases.")

    return bases_validas, df_rejeitados
