from openai import OpenAI
import base64, os, json, re

client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

IMAGE_PATH = r"static/images/cristal.jpeg"

with open(IMAGE_PATH, "rb") as f:
    img_bytes = f.read()

b64 = base64.b64encode(img_bytes).decode("utf-8")

prompt = """
Você é um analista forense da Polícia Civil.

1. Analise a imagem enviada.
2. Identifique objetos importantes: pessoas, rosto, cachorro, veículo, placa, arma, celular, documentos, objetos suspeitos.
3. Gere um RELATÓRIO detalhado em linguagem policial.
4. Detecte objetos e retorne BOUNDING BOXES **em JSON válido**, no formato:

[
  {"label": "objeto", "score": 0.93, "x": 120, "y": 80, "w": 200, "h": 300}
]

Regras:
- x,y = coordenada superior esquerda.
- w,h = largura e altura.
- Use valores em **pixels**.
- NÃO invente valores. Apenas gere bounding boxes se conseguir estimar de verdade.
- Sempre retorne **um JSON válido no final da resposta**.
"""

print("🔍 Enviando imagem para OpenAI…")

r = client.responses.create(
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
    max_output_tokens=1000,
)

output = r.output_text

print("\n📄 RELATÓRIO COMPLETO:\n")
print(output)

# --- EXTRAI JSON DE BOXES DO TEXTO ---
json_match = re.search(r"\[\s*{.*}\s*]", output, re.DOTALL)
if json_match:
    try:
        boxes = json.loads(json_match.group(0))
        print("\n📦 BOUNDING BOXES ENCONTRADAS:")
        print(json.dumps(boxes, indent=4))
    except Exception as e:
        print("\n⚠ Falha ao decodificar JSON:", e)
else:
    print("\n⚠ Nenhum JSON de bounding boxes encontrado.")
