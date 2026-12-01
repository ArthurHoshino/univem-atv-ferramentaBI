"""
Módulo de Normalizadores e Limpeza Automática de Dados (Bronze / Prata)
Trabalho de Conclusão de Business Intelligence - Desafio Extra de ETL Inteligente
"""

import re
import unicodedata
from datetime import datetime, date
import pandas as pd
import numpy as np

# Mapeamento de meses em português (extenso e abreviado)
MESES_PT = {
    'jan': 1, 'janeiro': 1,
    'fev': 2, 'fevereiro': 2,
    'mar': 3, 'marco': 3, 'março': 3,
    'abr': 4, 'abril': 4,
    'mai': 5, 'maio': 5,
    'jun': 6, 'junho': 6,
    'jul': 7, 'julho': 7,
    'ago': 8, 'agosto': 8,
    'set': 9, 'setembro': 9,
    'out': 10, 'outubro': 10,
    'nov': 11, 'novembro': 11,
    'dez': 12, 'dezembro': 12
}

# Representações textuais de valores ausentes
VALORES_NULOS = {'', 'n/a', 'na', 'null', '-', 'n/d', 'nd', 'none', 'nan', 'undefined', 'vazio'}


def eh_nulo_personalizado(val) -> bool:
    """Verifica se um valor corresponde a nulo/ausente conforme requisito E5."""
    if val is None or pd.isna(val):
        return True
    s = str(val).strip().lower()
    return s in VALORES_NULOS


def corrigir_mojibake(texto: str) -> str:
    """
    Corrige erros comuns de codificação de caracteres (Requisito E8).
    Ex.: 'SÃ£o Paulo' -> 'São Paulo'
    """
    if not isinstance(texto, str):
        return texto
    try:
        # Tenta reverter uma dupla decodificação utf-8 lida como latin1/cp1252
        corrigido = texto.encode('raw_unicode_escape').decode('utf-8')
        return corrigido
    except (UnicodeEncodeError, UnicodeDecodeError):
        # Mapeamentos manuais para casos residuais
        substituicoes = {
            'Ã£': 'ã', 'Ã¡': 'á', 'Ã©': 'é', 'Ã­': 'í', 'Ã³': 'ó', 'Ãº': 'ú',
            'Ã¢': 'â', 'Ãª': 'ê', 'Ã´': 'ô', 'Ã§': 'ç',
            'Ã': 'Á', 'Ã‰': 'É', 'Ã“': 'Ó', 'Ãš': 'Ú', 'Ã‡': 'Ç'
        }
        res = texto
        for errado, certo in substituicoes.items():
            res = res.replace(errado, certo)
        return res


def limpar_texto(val, normalizar_caixa=True, preservar_rotulo=False) -> str:
    """
    Trata textos (Requisito E3):
    - Remove espaços extras múltiplos
    - Corrige mojibake
    - Normaliza caixa para visualização limpa
    """
    if eh_nulo_personalizado(val):
        return None
    
    s = str(val).strip()
    s = corrigir_mojibake(s)
    # Remove múltiplos espaços internos
    s = re.sub(r'\s+', ' ', s)
    
    if normalizar_caixa:
        # Se for sigla curta (ex: SP, RJ, CMV), preserva maiúsculas
        if len(s) <= 3 and s.isupper():
            return s
        return s.title()
    return s


def padronizar_nome_coluna(col: str) -> str:
    """
    Padroniza nomes de colunas (Requisito E4):
    minúsculas, sem acentos, sem caracteres especiais e com underscores.
    Ex.: 'Data da Venda' -> 'data_da_venda', 'Valor (R$)' -> 'valor_r'
    """
    s = str(col).strip()
    s = corrigir_mojibake(s)
    # Remove acentos
    s = unicodedata.normalize('NFKD', s).encode('ASCII', 'ignore').decode('ASCII')
    # Substitui caracteres não alfanuméricos por underscore
    s = re.sub(r'[^a-zA-Z0-9]+', '_', s)
    s = s.strip('_').lower()
    return s if s else 'coluna'


def normalizar_numero(val):
    """
    Converte moedas, percentuais e números com separadores variados para float (Requisito E2).
    Trata: 'R$ 1.250,50', '1,250.50', '1250.5', '12,5%', 'R$ 450'
    """
    if eh_nulo_personalizado(val):
        return np.nan
    
    if isinstance(val, (int, float, np.integer, np.floating)):
        return float(val)
    
    s = str(val).strip()
    s = corrigir_mojibake(s)
    
    # Detecta percentual
    eh_percentual = '%' in s
    
    # Remove símbolos de moeda e caracteres não numéricos exceto vírgula, ponto e hífen
    s = re.sub(r'[^\d,\.\-\%]', '', s)
    if not s or s in {'-', '%'}:
        return np.nan
    
    s = s.replace('%', '').strip()
    
    # Se contém tanto ponto quanto vírgula (ex: 1.250,50 ou 1,250.50)
    if '.' in s and ',' in s:
        # Padrão brasileiro: 1.250,50 (último separador é vírgula)
        if s.rfind(',') > s.rfind('.'):
            s = s.replace('.', '').replace(',', '.')
        else:
            # Padrão americano: 1,250.50
            s = s.replace(',', '')
    elif ',' in s:
        # Apenas vírgula (ex: 1250,50 ou 980,00)
        s = s.replace(',', '.')
    # Se contém apenas ponto (ex: 1099.9 ou 1.099), se houver apenas 1 ponto e dígitos decimais
    elif '.' in s:
        partes = s.split('.')
        # Se após o ponto tiver exatamente 3 dígitos e for número grande, pode ser milhar (ex: 1.000)
        # Mas '1.099,9' cairia no primeiro caso. Se for '1.250', tratamos como float
        pass
    
    try:
        num = float(s)
        if eh_percentual:
            num = num / 100.0
        return round(num, 4)
    except ValueError:
        return np.nan


def normalizar_data(val, preferencia_brasil=True):
    """
    Normaliza formatos variados de datas para datetime64 (Requisito E1).
    Formatos tratados:
    - dd/mm/aaaa, dd/mm/aa (ex: 03/10/2026, 05/10/26)
    - aaaa-mm-dd (ex: 2026-10-04)
    - dd-mm-aaaa, dd-mm-aa (ex: 07-10-2026)
    - Textual: '5 de out. 2026', '05 de outubro de 2026', '05 out 2026'
    - Serial numérico do Excel (ex: 46299 -> 2026-10-03)
    
    Regra de desempate para datas ambíguas (ex.: 01/02/2026):
    Como o domínio de negócio é nacional (Brasil), adota-se preferencialmente DIA/MÊS/ANO
    (preferencia_brasil=True), documentando a convenção no relatório.
    """
    if eh_nulo_personalizado(val):
        return pd.NaT
    
    if isinstance(val, (datetime, date, pd.Timestamp)):
        return pd.to_datetime(val)
    
    # Se for número (possível data serial do Excel: dias desde 1899-12-30)
    if isinstance(val, (int, float, np.integer, np.floating)):
        try:
            # Range plausível de serial Excel para anos 1990-2035: ~32874 a ~49673
            if 30000 <= val <= 60000:
                return pd.to_datetime('1899-12-30') + pd.to_timedelta(val, 'D')
        except Exception:
            pass
    
    s = str(val).strip()
    s = corrigir_mojibake(s)
    s_clean = s.lower().replace('.', '').replace(',', '')
    
    # Tentativa 1: Formato textual em português (ex: "5 de out 2026" ou "5 out 2026")
    padrao_texto = re.search(r'(\d{1,2})\s+(?:de\s+)?([a-zçã]+)\s+(?:de\s+)?(\d{2,4})', s_clean)
    if padrao_texto:
        dia_txt, mes_txt, ano_txt = padrao_texto.groups()
        mes_num = MESES_PT.get(mes_txt[:3])
        if mes_num:
            dia_int = int(dia_txt)
            ano_int = int(ano_txt)
            if ano_int < 100:
                ano_int += 2000
            try:
                return pd.to_datetime(f"{ano_int:04d}-{mes_num:02d}-{dia_int:02d}")
            except Exception:
                pass
                
    # Tentativa 2.1: Se for explicitamente ISO aaaa-mm-dd
    if re.match(r'^\d{4}-\d{2}-\d{2}', s):
        try:
            return pd.to_datetime(s, format='ISO8601')
        except Exception:
            pass

    # Tentativa 2.2: Expressão para dd/mm/aa ou dd-mm-aa (ano com 2 dígitos)
    padrao_2dig = re.search(r'^(\d{1,2})[\/\-](\d{1,2})[\/\-](\d{2})$', s)
    if padrao_2dig:
        p1, p2, p3 = padrao_2dig.groups()
        ano_int = int(p3) + 2000
        if preferencia_brasil:
            dia_int, mes_int = int(p1), int(p2)
        else:
            mes_int, dia_int = int(p1), int(p2)
        try:
            return pd.to_datetime(f"{ano_int:04d}-{mes_int:02d}-{dia_int:02d}")
        except Exception:
            pass
            
    # Tentativa 3: Parsers convencionais com prioridade dia primeiro (dayfirst=True)
    try:
        dt = pd.to_datetime(s, dayfirst=preferencia_brasil, errors='coerce')
        if not pd.isna(dt):
            return dt
    except Exception:
        pass
        
    return pd.NaT


def executar_pipeline_etl_automatico(
    df_bruto: pd.DataFrame,
    remover_duplicatas: bool = True,
) -> tuple[pd.DataFrame, list[dict]]:
    """
    Executa o conjunto de regras pré-estabelecidas (automáticas) sobre um DataFrame:
    E1 (Datas), E2 (Moedas/Números), E3 (Textos), E4 (Colunas), E5 (Nulos),
    E6 (Tipos), E7 (Log), E8 (Mojibake) e E9 (Detecção/Remoção opcional de Duplicatas).
    """
    log_transformacoes = []
    df = df_bruto.copy()
    linhas_iniciais = len(df)
    
    # E4: Padronização de nomes de colunas
    novas_colunas = [padronizar_nome_coluna(c) for c in df.columns]
    # Garante nomes únicos caso haja repetição
    nomes_vistos = {}
    colunas_finais = []
    for c in novas_colunas:
        if c in nomes_vistos:
            nomes_vistos[c] += 1
            colunas_finais.append(f"{c}_{nomes_vistos[c]}")
        else:
            nomes_vistos[c] = 0
            colunas_finais.append(c)
            
    alteracoes_colunas = sum(1 for orig, nova in zip(df.columns, colunas_finais) if orig != nova)
    if alteracoes_colunas > 0:
        log_transformacoes.append({
            'regra': 'E4 - Padronização de Nomes de Colunas',
            'detalhe': f'{alteracoes_colunas} colunas renomeadas para padrão minúsculo sem acentos.',
            'exemplo_antes': str(list(df.columns[:3])),
            'exemplo_depois': str(colunas_finais[:3]),
            'qtd_alterada': alteracoes_colunas
        })
    df.columns = colunas_finais
    
    # E9: Detecção de Duplicatas (com opção de escolha do usuário)
    duplicadas_qtd = int(df.duplicated().sum())
    if duplicadas_qtd > 0:
        if remover_duplicatas:
            df = df.drop_duplicates().reset_index(drop=True)
            log_transformacoes.append({
                'regra': 'E9 - Remoção de Linhas Duplicadas',
                'detalhe': f'{duplicadas_qtd} linha(s) idêntica(s) detectada(s) e removida(s) conforme escolha do usuário.',
                'exemplo_antes': f'{linhas_iniciais} linhas',
                'exemplo_depois': f'{len(df)} linhas',
                'qtd_alterada': duplicadas_qtd
            })
        else:
            log_transformacoes.append({
                'regra': 'E9 - Linhas Duplicadas Detectadas (Mantidas)',
                'detalhe': f'{duplicadas_qtd} linha(s) idêntica(s) sinalizada(s) e mantida(s) por escolha do usuário.',
                'exemplo_antes': f'{linhas_iniciais} linhas',
                'exemplo_depois': f'{len(df)} linhas (sem remoção)',
                'qtd_alterada': duplicadas_qtd
            })
        
    # Processamento célula a célula inteligente por coluna
    for col in df.columns:
        serie_original = df[col].copy()
        
        # Amostragem para inferência de tipo
        amostra_nao_nula = serie_original.dropna()
        if len(amostra_nao_nula) == 0:
            continue
            
        primeiros_valores_str = [str(x) for x in amostra_nao_nula.head(20)]
        
        # Verifica se é coluna de data (precisa conter ano ou formato delimitado, não apenas uma substring de 3 letras)
        eh_data = any(termo in col for termo in ['data', 'dt_', 'date', 'emissao', 'venda', 'nascimento']) or (
            any(
                re.search(r'\b\d{1,2}[\/\-\.]\d{1,2}[\/\-\.]\d{2,4}\b', v) or
                re.search(r'\b\d{4}-\d{2}-\d{2}\b', v) or
                re.search(r'\b\d{1,2}\s+(?:de\s+)?(?:jan|fev|mar|abr|mai|jun|jul|ago|set|out|nov|dez)\w*\s+(?:de\s+)?\d{2,4}\b', v.lower())
                for v in primeiros_valores_str
            )
        )
        
        # Verifica se é moeda/número
        eh_moeda_ou_numero = any(
            any(termo in col for termo in ['valor', 'preco', 'price', 'total', 'qtd', 'quantidade', 'desconto', 'cmv', 'custo']) or
            re.search(r'R\$\s*[\d\.\,]+|[\d\.]+\,\d{2}', v)
            for v in primeiros_valores_str
        )
        
        if eh_data:
            serie_tratada = serie_original.apply(normalizar_data)
            modificadas = (serie_original.astype(str) != serie_tratada.astype(str)).sum()
            df[col] = serie_tratada
            log_transformacoes.append({
                'regra': 'E1 - Normalização de Datas',
                'detalhe': f"Coluna '{col}' normalizada para formato de data uniforme.",
                'exemplo_antes': str(serie_original.iloc[0]) if len(serie_original) > 0 else '',
                'exemplo_depois': str(serie_tratada.iloc[0]) if len(serie_tratada) > 0 else '',
                'qtd_alterada': int(modificadas)
            })
        elif eh_moeda_ou_numero:
            serie_tratada = serie_original.apply(normalizar_numero)
            modificadas = (serie_original.astype(str) != serie_tratada.astype(str)).sum()
            df[col] = serie_tratada
            log_transformacoes.append({
                'regra': 'E2 - Normalização de Números e Moeda',
                'detalhe': f"Coluna '{col}' convertida para numérico (remoção de R$, separadores decimais e %).",
                'exemplo_antes': str(serie_original.iloc[0]) if len(serie_original) > 0 else '',
                'exemplo_depois': str(serie_tratada.iloc[0]) if len(serie_tratada) > 0 else '',
                'qtd_alterada': int(modificadas)
            })
        else:
            # Tratamento de texto geral (E3, E5, E8)
            serie_tratada = serie_original.apply(lambda x: limpar_texto(x, normalizar_caixa=True))
            modificadas = (serie_original.astype(str) != serie_tratada.astype(str)).sum()
            df[col] = serie_tratada
            if modificadas > 0:
                log_transformacoes.append({
                    'regra': 'E3/E8 - Limpeza Textual e Mojibake',
                    'detalhe': f"Coluna '{col}' limpa (espaços extras, acentuação e caixa padronizada).",
                    'exemplo_antes': str(serie_original.iloc[0]) if len(serie_original) > 0 else '',
                    'exemplo_depois': str(serie_tratada.iloc[0]) if len(serie_tratada) > 0 else '',
                    'qtd_alterada': int(modificadas)
                })
                
    return df, log_transformacoes
