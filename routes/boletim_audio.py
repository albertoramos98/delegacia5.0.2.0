import os
import uuid
import sqlite3
import sys
from datetime import datetime
from flask import Blueprint, request, jsonify

print(">>> IMPORTANDO BOLETIM_AUDIO DE:", __file__)
sys.stdout.flush()

boletim_audio = Blueprint('boletim_audio_bp', __name__, url_prefix="/api/boletim")



DB_PATH = "boletins.db"

# --------------------------------------------------------
# Inicializa DB caso não exista
# --------------------------------------------------------
def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS boletins (
            id TEXT PRIMARY KEY,
            datahora TEXT,
            local TEXT,
            transcricao TEXT,
            relatorio TEXT,
            assinado INTEGER DEFAULT 0
        )
    """)
    conn.commit()
    conn.close()

init_db()

# --------------------------------------------------------
# ROTA /listar (DEVE FICAR AQUI — FORA DE QUALQUER FUNÇÃO)
# --------------------------------------------------------
@boletim_audio.route("/listar", methods=["GET"])
def listar_boletins():
    print(">>> ROTA /listar REGISTRADA — arquivo:", __file__)
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT id, datahora, local, assinado FROM boletins")
    rows = c.fetchall()
    conn.close()

    result = [
        {
            "id": r[0],
            "datahora": r[1],
            "local": r[2],
            "assinado": bool(r[3]),
        }
        for r in rows
    ]
    return jsonify(result)


@boletim_audio.route("/get/<id>", methods=["GET"])
def get_boletim(id):
    try:
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        c.execute("SELECT id, datahora, local, transcricao, relatorio, assinado FROM boletins WHERE id = ?", (id,))
        row = c.fetchone()
        conn.close()

        if not row:
            return jsonify({"error": "Boletim não encontrado"}), 404

        boletim = {
            "id": row[0],
            "datahora": row[1],
            "local": row[2],
            "transcricao": row[3],
            "relatorio": row[4],
            "assinado": bool(row[5])
        }

        return jsonify(boletim)

    except Exception as e:
        print("ERRO NO /get/<id>:", e)
        return jsonify({"error": "Erro interno"}), 500

# --------------------------------------------------------
# ROTA /upload_audio
# --------------------------------------------------------
@boletim_audio.route("/upload_audio", methods=["POST"])
def upload_audio():
    try:
        print(">>> ROTA upload_audio chamada — arquivo:", __file__)

        if "audio" not in request.files:
            return jsonify({"error": "Nenhum arquivo enviado"}), 400

        audio = request.files["audio"]

        filename = f"{uuid.uuid4().hex}.webm"
        os.makedirs("uploads", exist_ok=True)
        save_path = os.path.join("uploads", filename)
        audio.save(save_path)

        # -----------------------------------------
        # TRANSCRIÇÃO REAL
        # -----------------------------------------
        from openai import OpenAI
        client = OpenAI()

        with open(save_path, "rb") as f:
            transcription = client.audio.transcriptions.create(
                model="gpt-4o-mini-transcribe",
                file=f
            )

        transcricao = transcription.text.strip()
        print(">>> TRANSCRIÇÃO:", transcricao[:200])

        # -----------------------------------------
        # GERAR RELATÓRIO
        # -----------------------------------------
        prompt_relatorio = f"""
Gere um relatório policial claro, objetivo e técnico com base na transcrição:

\"\"\"{transcricao}\"\"\"
"""

        response = client.chat.completions.create(
            model="gpt-4.1-mini",
            messages=[
                {"role": "user", "content": prompt_relatorio}
            ]
        )

        relatorio = response.choices[0].message.content
        print(">>> RELATÓRIO:", relatorio[:200])

        # -----------------------------------------
        # SALVAR NO BANCO
        # -----------------------------------------
        rec_id = uuid.uuid4().hex

        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        c.execute("""
            INSERT INTO boletins (id, datahora, local, transcricao, relatorio, assinado)
            VALUES (?, ?, ?, ?, ?, 0)
        """,
        (rec_id, datetime.now().isoformat(), "Não informado", transcricao, relatorio))
        conn.commit()
        conn.close()

        return jsonify({
            "id": rec_id,
            "transcricao": transcricao,
            "relatorio": relatorio
        })

    except Exception as e:
        print("ERRO NO SERVIDOR:", str(e))
        return jsonify({"error": str(e)}), 500
