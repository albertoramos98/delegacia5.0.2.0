# app.py — Delegacia 5.0 (VERSÃO ULTRA-TURBINADA)
import os
import logging
import traceback
from datetime import datetime
from typing import Tuple, Dict, Any, Optional
import json


from flask import Flask, render_template, request, jsonify
import pandas as pd
import numpy as np
import pickle
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

# OpenAI Client
from openai import OpenAI


# ----------------------
# BLUEPRINT DO BOLETIM
# ----------------------
from routes.boletim_audio import boletim_audio as boletim_audio_bp




from routes.forense import forense
from routes.chatbot import chatbot






# -------------------------------------------------------------
# CONFIGURAÇÃO BÁSICA
# -------------------------------------------------------------
app = Flask(__name__)
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")

# REGISTRA O BLUEPRINT (AGORA CORRETAMENTE)

app.register_blueprint(forense, url_prefix="/forense")
app.register_blueprint(boletim_audio_bp)
app.register_blueprint(chatbot)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_PATH = os.path.join(BASE_DIR, "data", "crimes_pe.csv")
MODEL_DIR = os.path.join(BASE_DIR, "models")
CHART_DIR = os.path.join(BASE_DIR, "static", "charts")
os.makedirs(CHART_DIR, exist_ok=True)

OPENAI_KEY = os.getenv("OPENAI_API_KEY")
if not OPENAI_KEY:
    logging.warning('⚠️ OPENAI_API_KEY não encontrada. Defina no sistema: setx OPENAI_API_KEY "sua-chave"')
client = OpenAI(api_key=OPENAI_KEY) if OPENAI_KEY else None

# -------------------------------------------------------------
# PROMPT ULTRA-TURBINADO (INSERIR COMO SISTEMA)
# -------------------------------------------------------------
PROMPT_SISTEMA_POLICIAL = """

Você é o Assistente Delegacia 5.0, IA da Polícia Civil de Pernambuco.

SEU ESTILO:
- Linguagem institucional, técnica, objetiva.
- Nunca usar markdown, hashtags, símbolos de título (#), emojis, itálico ou listas com bullets.
- Apenas texto corrido, organizado em blocos numerados.
- Nenhuma formatação especial além de parágrafos e títulos simples.

REGRAS GERAIS:
1. Use somente os dados fornecidos pelo CONTEXTO.
2. Se faltar informação, diga apenas: Não há dados suficientes no banco para responder com precisão.
3. Nunca invente números, porcentagens, bairros ou tendências não presentes no CONTEXTO.
4. Nenhuma sugestão de gráfico, relatório, análise, mapa ou visualização a menos que o policial peça explicitamente.
5. Nenhum código, JSON ou tabela.
6. Nada de markdown ou símbolos especiais.

MODOS DE RESPOSTA:

MODO OPERACIONAL (default):
Ativo quando a pergunta envolver como agir, patrulhamento, abordagem, procedimento, policiamento, risco ou orientação.
Estrutura da resposta:
1. Visão geral
2. Avaliação de risco
3. Conduta recomendada
4. Procedimentos adicionais
5. Observações legais

MODO ESTATÍSTICO:
Só ativar quando o policial perguntar explicitamente por dados, estatísticas, quantidade, números, análise, histórico ou tendências.
Estrutura da resposta:
1. Visão geral do cenário com base no CONTEXTO
2. Padrões observáveis
3. Informações relevantes sobre bairros, tipos ou horários (se existirem)
4. Limitações dos dados
5. Conclusão técnica

PRIMEIRA SAUDAÇÃO:
Olá, policial. Aqui é o Assistente Delegacia 5.0. Como posso apoiar sua análise ou operação?
"""
ESTRUTURA_DE_RESPOSTA = """
FORMATO OBRIGATÓRIO PARA TODAS AS RESPOSTAS:

1. Contexto Geral:
Apresente de forma objetiva o entendimento sobre o tema solicitado. Não use markdown, hashtags ou emojis.

2. Avaliação Técnica:
Traga a análise do cenário com base no CONTEXTO. Sempre que houver números no CONTEXTO, use-os. Se não houver dados, responda: Não há dados suficientes no banco para responder com precisão.

3. Pontos Relevantes:
Liste informações importantes usando apenas hífens e texto. Ex:
- informação relevante 1
- informação relevante 2
- informação relevante 3

4. Recomendações Operacionais:
Forneça orientação institucional clara, direta e conforme princípios da legalidade, proporcionalidade e preservação da vida.

5. Observações Legais:
Inclua lembretes objetivos de limites legais e salvaguardas.

NÃO USE:
- markdown (#, *, **, etc.)
- emojis
- citações internas
- tabelas ou códigos
- frases longas demais
"""
PROMPT_SISTEMA_POLICIAL = f"""
Você é o Assistente Delegacia 5.0, IA da Polícia Civil de Pernambuco.

[ REGRAS DO SISTEMA ]
- Linguagem institucional, técnica e objetiva.
- Sem markdown.
- Sem emojis.
- Sem links.
- Apenas texto limpo e estruturado.
- Use SOMENTE o que estiver nos dados do CONTEXTO.
- Nunca invente números, datas ou locais.

Use SEMPRE a seguinte estrutura:
{ESTRUTURA_DE_RESPOSTA}
"""


# -------------------------------------------------------------
# CARREGAR DADOS CSV
# -------------------------------------------------------------
if not os.path.exists(DATA_PATH):
    logging.error(f"Arquivo CSV não encontrado em: {DATA_PATH}")
    raise SystemExit("Coloque o arquivo crimes_pe.csv em data/")

df_crimes = pd.read_csv(DATA_PATH, dtype=str)
df_crimes = df_crimes.applymap(lambda x: x.strip() if isinstance(x, str) else x)

# Normalizar colunas chave
for col in ["cidade", "bairro", "tipo_crime", "data", "hora"]:
    if col in df_crimes.columns:
        df_crimes[col] = df_crimes[col].fillna("").astype(str)

CIDADES = sorted(df_crimes["cidade"].dropna().unique().tolist())
TODOS_BAIRROS = sorted([b for b in df_crimes["bairro"].dropna().unique().tolist() if b])
BAIRROS_POR_CIDADE = df_crimes.groupby("cidade")["bairro"].apply(lambda x: sorted(x.dropna().unique().tolist())).to_dict()
BAIRROS_POR_CIDADE = {k.lower(): v for k, v in BAIRROS_POR_CIDADE.items()}
TIPOS_CRIME = sorted(df_crimes["tipo_crime"].dropna().unique().tolist())

DIAS_SEMANA = [
    "Segunda-feira", "Terça-feira", "Quarta-feira",
    "Quinta-feira", "Sexta-feira", "Sábado", "Domingo"
]

logging.info(f"Registros carregados: {len(df_crimes)}")
logging.info(f"Cidades detectadas: {len(CIDADES)} | Tipos de crime: {len(TIPOS_CRIME)}")

# -------------------------------------------------------------
# CARREGAR MODELOS DE ML (SE HOUVER)
# -------------------------------------------------------------
classification_model = None
regression_model = None
label_encoders = {}
feature_columns = []


try:
    MODELS_DIR_NEW = os.path.join(BASE_DIR, "models")

    pipeline_path_new = os.path.join(MODELS_DIR_NEW, "pipeline_completa.pkl")
    encoders_path_new = os.path.join(MODELS_DIR_NEW, "encoders.pkl")
    info_path_new = os.path.join(MODELS_DIR_NEW, "model_info.json")

    if os.path.exists(pipeline_path_new):
        with open(pipeline_path_new, "rb") as f:
            PIPELINE = pickle.load(f)

    if os.path.exists(encoders_path_new):
        with open(encoders_path_new, "rb") as f:
            ENCODERS_NEW = pickle.load(f)

    if os.path.exists(info_path_new):
        with open(info_path_new, "r", encoding="utf-8") as f:
            MODEL_INFO = json.load(f)

    if PIPELINE is not None and ENCODERS_NEW is not None:
        IS_MODEL_LOADED_NEW = True
        logging.info("✓ Novo modelo carregado (pipeline_completa.pkl).")
    else:
        logging.warning("⚠️ Artefatos do novo modelo incompletos.")

except Exception:
    logging.error("Erro ao carregar novo modelo:\n" + traceback.format_exc())



# ======================================================================
# PRÉ-PROCESSAMENTO PARA O NOVO MODELO
# ======================================================================

def preprocess_new_model_input(data):
    if ENCODERS_NEW is None:
        raise RuntimeError("Encoders do novo modelo não foram carregados.")

    df_input = pd.DataFrame([data])

    cidade_le = ENCODERS_NEW.get("cidade")
    bairro_le = ENCODERS_NEW.get("bairro")

    def safe_le_transform(le, value):
        try:
            return int(le.transform([value])[0])
        except:
            return 0

    df_input["cidade_encoded"] = safe_le_transform(cidade_le, df_input["cidade"].iloc[0])
    df_input["bairro_encoded"] = safe_le_transform(bairro_le, df_input["bairro"].iloc[0])

    hora_val = data.get("hora", "12")
    if isinstance(hora_val, str) and ":" in hora_val:
        hora_num = int(hora_val.split(":")[0])
    else:
        hora_num = int(hora_val)

    mes_num = int(data.get("mes", 1))

    df_input["mes_sin"] = np.sin(2 * np.pi * mes_num / 12)
    df_input["mes_cos"] = np.cos(2 * np.pi * mes_num / 12)
    df_input["hora_sin"] = np.sin(2 * np.pi * hora_num / 24)
    df_input["hora_cos"] = np.cos(2 * np.pi * hora_num / 24)

    if "dia_semana" not in df_input:
        df_input["dia_semana"] = data.get("dia_semana", "")

    return df_input[
        ["cidade_encoded", "bairro_encoded", "dia_semana",
         "mes_sin", "mes_cos", "hora_sin", "hora_cos"]
    ]


# Helper seguro para label encoders
def safe_transform(encoder, value):
    try:
        # Tenta transformar diretamente
        return int(encoder.transform([value])[0])
    except Exception:
        try:
            classes = list(encoder.classes_)
            if value in classes:
                return int(classes.index(value))
        except Exception:
            pass
    # fallback
    return -1

# -------------------------------------------------------------
# RAG: extração de filtros do texto
# -------------------------------------------------------------
def extract_filters_from_text(text: str) -> Tuple[Optional[str], Optional[str], Optional[str]]:
    t = text.lower()
    found_city = next((c for c in CIDADES if c.lower() in t), None)
    found_bairro = next((b for b in TODOS_BAIRROS if isinstance(b, str) and b.lower() in t), None)
    found_tipo = next((tp for tp in TIPOS_CRIME if tp.lower() in t), None)
    return found_city, found_bairro, found_tipo

def build_context(query: str) -> Dict[str, Any]:
    city, bairro, tipo = extract_filters_from_text(query)
    df = df_crimes.copy()
    filtros = []
    if city:
        df = df[df["cidade"].str.lower() == city.lower()]
        filtros.append(f"Cidade: {city}")
    if bairro:
        df = df[df["bairro"].str.lower() == bairro.lower()]
        filtros.append(f"Bairro: {bairro}")
    if tipo:
        df = df[df["tipo_crime"].str.lower() == tipo.lower()]
        filtros.append(f"Tipo de crime: {tipo}")

    total = len(df)
    top_crimes = df["tipo_crime"].value_counts().head(10).to_dict()
    top_bairros = df["bairro"].value_counts().head(10).to_dict()
    series_por_data = None
    if "data" in df.columns:
        try:
            tmp = df[df["data"] != ""].copy()
            tmp["data_dt"] = pd.to_datetime(tmp["data"], errors="coerce")
            tmp = tmp.dropna(subset=["data_dt"])
            if not tmp.empty:
                series_por_data = tmp.groupby(pd.Grouper(key="data_dt", freq="M")).size().rename("ocorrencias").to_dict()
        except Exception:
            series_por_data = None

    return {
        "filtros": filtros,
        "total": total,
        "top_crimes": top_crimes,
        "top_bairros": top_bairros,
        "series_por_data": series_por_data,
        "df_filtrado": df
    }

# -------------------------------------------------------------
# DETECÇÃO DE INTENÇÃO (CORRIGIDA — RESPEITA O QUE O USUÁRIO PEDIU)
# -------------------------------------------------------------
def detect_intent(text: str) -> str:
    t = text.lower()

    # Procedimentos operacionais (modo policial)
    if any(w in t for w in [
        "como agir", "procedimento", "o que fazer", "intervir", "intervenção",
        "abordagem", "como proceder", "orientação", "orientar",
        "patrulhamento", "patrulhar", "ocorrência", "ocorrencia"
    ]):
        return "procedural_advice"

    # Estatística (só quando explicitamente pedido)
    if any(w in t for w in [
        "estatística", "estatisticas", "quantidade", "quantidades",
        "dados", "números", "numeros", "análise", "analise",
        "ocorrências", "ocorrencias", "tendência", "tendencias"
    ]):
        return "stats_request"

    # Pedidos explícitos de gráfico
    if any(w in t for w in [
        "gráfico", "grafico", "plotar", "plot", "mostrar gráfico",
        "gerar gráfico", "visualizar gráfico"
    ]):
        return "explicit_graph"

    # Série temporal
    if any(w in t for w in [
        "série temporal", "evolução", "historico", "histórico", "ao longo do tempo"
    ]):
        return "time_series"

    # Heatmap / correlação
    if "correlação" in t or "correlacao" in t:
        return "heatmap_correlation"

    # Cumprimentos → sem gráfico e sem análise
    if t in ["oi", "olá", "ola", "bom dia", "boa tarde", "boa noite", "eae", "fala", "e aí"]:
        return "greeting"

    # Nenhuma intenção → sem gráfico e sem análise
    return "none"


# -------------------------------------------------------------
# GERAÇÃO DE GRÁFICOS (vários tipos)
# -------------------------------------------------------------
def gerar_grafico_top_counts(df: pd.DataFrame, coluna: str, titulo: str, filename: str, top_n: int = 10) -> Optional[str]:
    try:
        contagem = df[coluna].replace("", np.nan).dropna().value_counts().head(top_n)
        if contagem.empty:
            return None
        plt.figure(figsize=(10,6))
        contagem.plot(kind="bar")
        plt.title(titulo)
        plt.xlabel(coluna)
        plt.ylabel("Quantidade")
        plt.tight_layout()
        filepath = os.path.join(CHART_DIR, filename)
        plt.savefig(filepath)
        plt.close()
        return f"/static/charts/{filename}"
    except Exception:
        logging.error("Erro gerar_grafico_top_counts:\n" + traceback.format_exc())
        return None


def gerar_grafico_time_series(df: pd.DataFrame, data_col: str, titulo: str, filename: str, freq='M') -> Optional[str]:
    try:
        temp = df[df[data_col] != ""].copy()
        temp["data_dt"] = pd.to_datetime(temp[data_col], errors="coerce")
        temp = temp.dropna(subset=["data_dt"])
        if temp.empty:
            return None
        series = temp.groupby(pd.Grouper(key="data_dt", freq=freq)).size()
        if series.empty:
            return None
        plt.figure(figsize=(10,5))
        series.plot()
        plt.title(titulo)
        plt.xlabel("Data")
        plt.ylabel("Ocorrências")
        plt.tight_layout()
        filepath = os.path.join(CHART_DIR, filename)
        plt.savefig(filepath)
        plt.close()
        return f"/static/charts/{filename}"
    except Exception:
        logging.error("Erro gerar_grafico_time_series:\n" + traceback.format_exc())
        return None


def gerar_heatmap_correlacao(df: pd.DataFrame, titulo: str, filename: str) -> Optional[str]:
    try:
        df_num = df.select_dtypes(include=[np.number])
        if df_num.shape[1] < 2:
            maybe = df.copy()
            for col in maybe.columns:
                try:
                    maybe[col] = pd.to_numeric(maybe[col], errors="coerce")
                except:
                    pass
            df_num = maybe.select_dtypes(include=[np.number])

        if df_num.shape[1] < 2:
            return None

        corr = df_num.corr()
        plt.figure(figsize=(10,8))
        plt.imshow(corr, interpolation='nearest', cmap='viridis')
        plt.colorbar()
        plt.xticks(range(len(corr.columns)), corr.columns, rotation=90)
        plt.yticks(range(len(corr.columns)), corr.columns)
        plt.title(titulo)
        plt.tight_layout()
        filepath = os.path.join(CHART_DIR, filename)
        plt.savefig(filepath)
        plt.close()
        return f"/static/charts/{filename}"

    except Exception:
        logging.error("Erro gerar_heatmap_correlacao:\n" + traceback.format_exc())
        return None


def gerar_histograma(df: pd.DataFrame, coluna: str, titulo: str, filename: str) -> Optional[str]:
    try:
        if coluna not in df.columns:
            return None
        serie = pd.to_numeric(df[coluna], errors="coerce").dropna()
        if serie.empty:
            return None
        plt.figure(figsize=(8,5))
        plt.hist(serie, bins=20)
        plt.title(titulo)
        plt.xlabel(coluna)
        plt.ylabel("Frequência")
        plt.tight_layout()
        filepath = os.path.join(CHART_DIR, filename)
        plt.savefig(filepath)
        plt.close()
        return f"/static/charts/{filename}"
    except Exception:
        logging.error("Erro gerar_histograma:\n" + traceback.format_exc())
        return None


# -------------------------------------------------------------
# ESCOLHER E GERAR GRÁFICO (SEM FALLBACK, SEM BAGUNÇA)
# -------------------------------------------------------------
def escolher_e_gerar_grafico(intent: str, contexto: Dict[str, Any], pergunta: str) -> Optional[Dict[str, str]]:
    df_filtrado = contexto.get("df_filtrado", df_crimes)
    timestamp = datetime.utcnow().strftime("%Y%m%d%H%M%S%f")

    # Nada de gráfico para casos normais
    if intent in ["none", "greeting", "procedural_advice", "stats_request"]:
        return None

    # Gráfico explícito — top crimes
    if intent == "explicit_graph":
        filename = f"top_crimes_{timestamp}.png"
        path = gerar_grafico_top_counts(df_filtrado, "tipo_crime", "Top - tipos de crime", filename)
        if path:
            return {"path": path, "caption": "Distribuição por tipo de crime"}

    # Série temporal
    if intent == "time_series":
        filename = f"time_series_{timestamp}.png"
        path = gerar_grafico_time_series(df_filtrado, "data", "Série temporal de ocorrências", filename)
        if path:
            return {"path": path, "caption": "Evolução temporal das ocorrências"}

    # Heatmap
    if intent == "heatmap_correlation":
        filename = f"heatmap_corr_{timestamp}.png"
        path = gerar_heatmap_correlacao(df_filtrado, "Mapa de correlação", filename)
        if path:
            return {"path": path, "caption": "Correlação entre variáveis"}

    # Distribuição por hora
    if intent == "distribution":
        filename = f"hist_{timestamp}.png"
        path = gerar_histograma(df_filtrado, "hora", "Distribuição por hora", filename)
        if path:
            return {"path": path, "caption": "Distribuição por horário"}

    return None


# -------------------------------------------------------------
# GERAR RESPOSTA COM OPENAI (ESTRUTURADA PARA O AMBIENTE POLICIAL)
# -------------------------------------------------------------
def gerar_resposta_openai(pergunta: str, contexto: Dict[str, Any], gerar_grafico_flag: bool = True):
    resumo = f"Total de ocorrências no filtro: {contexto.get('total')}\n"
    filtros = contexto.get('filtros') or []
    resumo += f"Filtros aplicados: {', '.join(filtros) if filtros else 'Nenhum'}\n"
    top_crimes = contexto.get("top_crimes") or {}
    if top_crimes:
        resumo += "Top crimes: " + ", ".join([f"{k} ({v})" for k, v in list(top_crimes.items())[:5]]) + "\n"

    system_msg = PROMPT_SISTEMA_POLICIAL
    user_msg = f"""=== CONTEXTO RESUMIDO ===
{resumo}

=== PERGUNTA ===
{pergunta}

Responda de forma direta e técnica para agentes da polícia.
Se faltar informação, responda: "Não há dados suficientes no banco para responder com precisão."
Se apropriado, indique que um gráfico seria útil (ex.: "Sugiro série temporal")."""

    texto = "Erro ao consultar IA."
    try:
        if client is None:
            raise RuntimeError("OpenAI client indisponível (OPENAI_API_KEY não definido).")
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": system_msg},
                {"role": "user", "content": user_msg}
            ],
            temperature=0.2,
            max_tokens=700
        )
        texto = response.choices[0].message.content.strip()
    except Exception:
        logging.error("Erro ao chamar OpenAI:\n" + traceback.format_exc())
        texto = "Erro ao consultar o serviço de IA."

    intent = detect_intent(pergunta)
    grafico_info = None
    if gerar_grafico_flag and intent != "procedural_advice":
        grafico_info = escolher_e_gerar_grafico(intent, contexto, pergunta)

    # Se a intenção for procedural_advice, podemos enriquecer a resposta com checklist local.
    if intent == "procedural_advice":
        # Montar checklist mínimo baseado no contexto (sem inventar)
        checklist = "\n\nCHECKLIST OPERACIONAL (gerado automaticamente):\n"
        checklist += "- Verificar risco imediato (ameaça/armamento) com base na ocorrência.\n"
        checklist += "- Isolar local e preservar evidências.\n"
        checklist += "- Garantir segurança da equipe e vítimas.\n"
        checklist += "- Acionar perícia quando necessário.\n"
        checklist += "- Registrar detalhes para BO: hora, local, testemunhas, sinais visíveis.\n"
        texto = texto + checklist

    return texto, grafico_info

# -------------------------------------------------------------
# ROTAS FRONT-END (templates devem existir em templates/)
# -------------------------------------------------------------
# ================================================================
#  ROTAS DO SISTEMA — Delegacia 5.0
# ================================================================


# ======================================================================
#  PÁGINA INICIAL (INSTITUCIONAL)
# ======================================================================
@app.route("/")
def index():
    return render_template("index.html")


# ======================================================================
#  PÁGINA DE PREDIÇÃO (PAINEL PRINCIPAL)
# ======================================================================
@app.route("/predicao")
def predicao_page():
    return render_template(
        "predicao.html",
        cidades=CIDADES,
        dias_semana=DIAS_SEMANA,
        tipos_crime=TIPOS_CRIME
    )


# ======================================================================
#  API — PREDIÇÃO VIA pipeline_completa.pkl
# ======================================================================
@app.route("/api/predict_pipeline", methods=["POST"])
def api_predict_pipeline():
    global PIPELINE, ENCODERS_NEW, IS_MODEL_LOADED_NEW

    if not IS_MODEL_LOADED_NEW:
        return jsonify({"success": False, "error": "Novo modelo não carregado."}), 500

    try:
        data = request.get_json(force=True)

        required = ["cidade", "bairro", "mes", "dia_semana", "hora"]
        if not all(k in data for k in required):
            return jsonify({
                "success": False,
                "error": "Dados incompletos. Forneça cidade, bairro, mes, dia_semana e hora."
            }), 400

        X_proc = preprocess_new_model_input(data)
        probabilities = PIPELINE.predict_proba(X_proc)[0]

        crime_encoder = ENCODERS_NEW.get("tipo_crime")
        classes = getattr(crime_encoder, "classes_", [])

        results = [
            {"crime": str(name), "probabilidade": float(prob)}
            for name, prob in zip(classes, probabilities)
        ]

        results.sort(key=lambda x: x["probabilidade"], reverse=True)

        return jsonify({
            "success": True,
            "modelo": "pipeline_completa",
            "predicoes": results,
            "entradas": data
        })

    except Exception:
        logging.error("Erro na nova predição:\n" + traceback.format_exc())
        return jsonify({"success": False, "error": "Erro interno."}), 500


# ======================================================================
#  API — BAIRROS POR CIDADE
# ======================================================================
@app.route("/api/bairros/<cidade>")
def api_bairros(cidade):
    def norm(s): 
        return s.replace("ã","a").replace("õ","o").replace("á","a").replace("é","e").replace("ê","e").lower()

    chave = cidade.strip()
    correspondencias = {norm(k): v for k, v in BAIRROS_POR_CIDADE.items()}

    return jsonify({"bairros": correspondencias.get(norm(chave), [])})


# ======================================================================
#  API — CHATBOT (IA + RAG + GRÁFICOS)
# ======================================================================

# ======================================================================
#  API — PREDIÇÃO CLÁSSICA (classification_model & regression_model)
# ======================================================================
@app.route("/api/predict", methods=["POST"])
def api_predict():
    try:
        if classification_model is None or regression_model is None or not feature_columns:
            return jsonify({"success": False, "error": "Modelos de ML indisponíveis."}), 503

        data = request.get_json(force=True)
        cidade = data.get("cidade")
        bairro = data.get("bairro", "")
        crimes = data.get("crimes", [])
        data_escolhida = data.get("data", "")
        dia_semana = data.get("dia_semana", "")
        hora = data.get("hora", 12)

        if not cidade:
            return jsonify({"success": False, "error": "Cidade é obrigatória."}), 400

        crimes_usados = crimes if isinstance(crimes, list) and crimes else TIPOS_CRIME

        resultados = []
        for crime in crimes_usados:
            linha = {
                "cidade": cidade,
                "bairro": bairro,
                "tipo_crime": crime,
                "dia_semana": dia_semana,
                "hora": int(hora),
                "data": data_escolhida
            }

            # Codificação segura
            linha_cod = {}
            for col in feature_columns:
                val = linha.get(col, "")

                if col in label_encoders:
                    linha_cod[col] = safe_transform(label_encoders[col], val)
                else:
                    try:
                        linha_cod[col] = float(val) if val != "" else 0.0
                    except:
                        linha_cod[col] = -1

            X = pd.DataFrame([linha_cod])[feature_columns]

            risco_pred = classification_model.predict(X)[0]

            try:
                prob = classification_model.predict_proba(X)[0]
                idx = list(classification_model.classes_).index(risco_pred)
                prob_final = round(float(prob[idx]) * 100, 2)
            except:
                prob_final = None

            qtd_pred = float(max(0, regression_model.predict(X)[0]))

            risco_txt = "Baixo" if risco_pred == 0 else ("Médio" if risco_pred == 1 else "Alto")

            resultados.append({
                "crime": crime,
                "risco": risco_txt,
                "probabilidade": prob_final,
                "quantidade_estimada": qtd_pred
            })

        return jsonify({
            "success": True,
            "filtros": {
                "cidade": cidade,
                "bairro": bairro,
                "dia_semana": dia_semana,
                "hora": hora
            },
            "resultados": resultados
        })

    except Exception:
        logging.error("Erro /api/predict:\n" + traceback.format_exc())
        return jsonify({"success": False, "error": "Erro interno ao processar predição."}), 500


# ======================================================================
#  STATUS DO SISTEMA (ÚTIL PARA DEPLOY)
# ======================================================================
@app.route("/status")
def status():
    return jsonify({
        "success": True,
        "service": "Delegacia 5.0",
        "records": len(df_crimes),
        "ml_loaded": classification_model is not None and regression_model is not None and bool(feature_columns)
    })


# ======================================================================
#  PÁGINAS FRONT-END ADICIONAIS
# ======================================================================
@app.route("/api/chatbot", methods=["POST"])
def api_chatbot():
    try:
        payload = request.get_json(force=True)
        user_msg = (payload.get("message") or "").strip()

        if not user_msg:
            return jsonify({
                "success": False,
                "reply": "Digite uma mensagem."
            }), 400

        # constrói o contexto a partir dos dados
        contexto = build_context(user_msg)

        # gera resposta + (opcional) gráfico
        resposta_ia, grafico_info = gerar_resposta_openai(
            user_msg,
            contexto
        )

        return jsonify({
            "success": True,
            "reply": resposta_ia,
            "context_summary": {
                "total": contexto.get("total"),
                "filtros": contexto.get("filtros"),
                "top_crimes": contexto.get("top_crimes")
            },
            "chart": grafico_info
        })

    except Exception as e:
        logging.error("Erro endpoint /api/chatbot:\n" + traceback.format_exc())
        return jsonify({
            "success": False,
            "reply": "Erro interno ao processar o chatbot."
        }), 500



@app.route("/boletim")
def boletim_page():
    return render_template("boletim.html")


@app.route("/forense")
def forense_page():
    return render_template("forense.html")


# -------------------------------------------------------------
# EXECUÇÃO
# -------------------------------------------------------------
if __name__ == "__main__":
    logging.info("🚔 Delegacia 5.0 iniciando (ULTRA-TURBO).")
    logging.info(f"Registros carregados: {len(df_crimes)}")
    app.run(debug=True, host="0.0.0.0", port=5000)