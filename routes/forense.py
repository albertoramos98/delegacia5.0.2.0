import os
import uuid
import sqlite3
import io
import base64
import traceback
import json
from datetime import datetime
from flask import Blueprint, request, jsonify, send_from_directory, render_template

# ============================================================
# BLUEPRINT FORNSE
# ============================================================
forense = Blueprint('forense', __name__, url_prefix='/forense')

BASE_DIR = os.path.dirname(os.path.dirname(__file__))
DB_PATH = os.path.join(BASE_DIR, "boletins.db")
UPLOAD_DIR = os.path.join(BASE_DIR, "static", "forense_uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)

# ============================================================
# DB INIT
# ============================================================
def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS forensic_analyses (
            id TEXT PRIMARY KEY,
            filename TEXT,
            timestamp TEXT,
            report_text TEXT,
            boxes TEXT
        )
    """)
    conn.commit()
    conn.close()

init_db()

def save_record(rec_id, filename, report_text, boxes):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""
        INSERT INTO forensic_analyses (id, filename, timestamp, report_text, boxes)
        VALUES (?, ?, ?, ?, ?)
    """, (rec_id, filename, datetime.utcnow().isoformat(), report_text, json.dumps(boxes)))
    conn.commit()
    conn.close()

# ============================================================
# OPENAI VISION - FORÇA A USAR A IA (OPÇÃO A)
# ============================================================
def analyze_with_openai_forced(filepath):
    """
    Força uso de OpenAI Vision (Responses API). Se OPENAI_API_KEY ausente,
    retorna erro (503) para o cliente — comport. exigido (A).
    """
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        # Não faz fallback: comportamento A exige que a AI seja usada.
        raise RuntimeError("OPENAI_API_KEY não encontrada. Configure a variável de ambiente e reinicie o serviço.")

    try:
        from openai import OpenAI
    except Exception as e:
        raise RuntimeError(f"Biblioteca openai não disponível: {e}")

    client = OpenAI(api_key=api_key)

    with open(filepath, "rb") as f:
        img_bytes = f.read()

    b64 = base64.b64encode(img_bytes).decode("utf-8")

    prompt = """
Você é um perito forense da Polícia Civil de Pernambuco.
Analise a imagem enviada e gere dois itens:

1) RELATÓRIO: descrição técnica, objetiva e adequada para um laudo policial.
2) BOUNDING BOXES: um JSON válido ao final da resposta com lista de objetos detectados
   no formato:
[
  {"label":"pessoa","score":0.95,"x":120,"y":80,"w":140,"h":300},
  ...
]

Regras:
- x,y = coordenadas do canto superior esquerdo (em pixels).
- w,h = largura e altura (em pixels).
- Só gere boxes se conseguir estimar com confiança.
- Retorne o JSON exatamente no final da resposta (após o relatório).
- Se nada for detectado, retorne um JSON vazio [].
"""

    # Monta payload compatível com o SDK/responses API (input_text + input_image)
    response = client.responses.create(
        model="gpt-4.1",
        input=[
            {
                "role": "user",
                "content": [
                    {"type": "input_text", "text": prompt},
                    {"type": "input_image", "image_url": f"data:image/jpeg;base64,{b64}"}
                ]
            }
        ],
        max_output_tokens=1200
    )

    # Pega texto do output
    report_text = getattr(response, "output_text", None)
    if report_text is None:
        # Fallback: tenta extrair de estruturas alternativas
        try:
            # Em alguns SDKs, .output may exist with nested items
            parts = response.output or []
            report_text = ""
            for p in parts:
                if isinstance(p, dict) and p.get("type") == "output_text":
                    report_text += p.get("text", "")
            if not report_text:
                report_text = str(response)
        except Exception:
            report_text = str(response)

    # Extrai JSON de bounding boxes do final do relatório
    import re
    json_match = re.search(r"\[\s*{.*}\s*\]|\[\s*\]", report_text, flags=re.DOTALL)
    if json_match:
        try:
            boxes = json.loads(json_match.group(0))
        except Exception:
            boxes = []
    else:
        boxes = []

    return report_text, boxes

# ============================================================
# ROUTES
# ============================================================
@forense.route("/", methods=["GET"])
def index():
    return render_template("forense.html")


@forense.route("/upload", methods=["POST"])
def upload_image():
    try:
        # Verifica chave de API já aqui (comportamento A)
        if not os.getenv("OPENAI_API_KEY"):
            return jsonify({
                "error": "OPENAI_API_KEY não configurada. Defina a variável de ambiente para usar o módulo Forense com OpenAI Vision."
            }), 503

        if 'image' not in request.files:
            return jsonify({"error": "Nenhuma imagem enviada."}), 400

        f = request.files['image']
        ext = os.path.splitext(f.filename)[1] or ".jpg"
        filename = f"{uuid.uuid4().hex}{ext}"
        save_path = os.path.join(UPLOAD_DIR, filename)
        f.save(save_path)

        # Chama OpenAI Vision (forçado)
        report_text, boxes = analyze_with_openai_forced(save_path)

        # Certifica-se que boxes é lista
        if not isinstance(boxes, list):
            boxes = []

        # Persiste no DB
        rec_id = uuid.uuid4().hex
        save_record(rec_id, filename, report_text, boxes)

        return jsonify({
            "id": rec_id,
            "filename": filename,
            "timestamp": datetime.utcnow().isoformat(),
            "report_text": report_text,
            "boxes": boxes
        }), 200

    except RuntimeError as rexc:
        # Erros controlados (como ausência de API KEY)
        traceback.print_exc()
        return jsonify({"error": str(rexc)}), 503
    except Exception as e:
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


@forense.route("/image/<filename>")
def serve_image(filename):
    return send_from_directory(UPLOAD_DIR, filename)


@forense.route("/analyze/<id>")
def get_analysis(id):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT filename, report_text, boxes FROM forensic_analyses WHERE id = ?", (id,))
    row = c.fetchone()
    conn.close()
    if not row:
        return jsonify({"error": "Análise não encontrada."}), 404
    return jsonify({
        "id": id,
        "filename": row[0],
        "report_text": row[1],
        "boxes": json.loads(row[2]) if row[2] else []
    })


@forense.route("/annotated/<id>")
def annotated_image(id):
    try:
        import cv2
        import numpy as np
    except Exception:
        return ("OpenCV não instalado no servidor.", 500)

    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT filename, boxes FROM forensic_analyses WHERE id = ?", (id,))
    row = c.fetchone()
    conn.close()
    if not row:
        return ("Not found", 404)

    filename, boxes_json = row
    boxes = json.loads(boxes_json or "[]")
    img_path = os.path.join(UPLOAD_DIR, filename)
    img = cv2.imread(img_path)
    if img is None:
        return ("Image not found", 404)

    # draw boxes
    for b in boxes:
        try:
            x = int(b.get("x", 0))
            y = int(b.get("y", 0))
            w = int(b.get("w", 0))
            h = int(b.get("h", 0))
            label = str(b.get("label", "objeto"))
            color = (0, 165, 255)
            cv2.rectangle(img, (x, y), (x + w, y + h), color, 2)
            cv2.putText(img, label, (x, max(16, y - 6)), cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)
        except Exception:
            continue

    ok, png = cv2.imencode(".png", img)
    if not ok:
        return ("Erro ao codificar imagem.", 500)
    return (png.tobytes(), 200, {"Content-Type": "image/png"})

# small helper (kept for compatibility)
def json_dumps(obj):
    return json.dumps(obj)
