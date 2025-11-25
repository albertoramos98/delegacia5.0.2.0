"""
Script para gerar dados simulados de crimes em Pernambuco
Compatível com Windows e Linux.
Gera um CSV com dados realistas para treinamento dos modelos de ML.
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import random
import os

# ==============================
# 🔧 CONFIGURAÇÕES INICIAIS
# ==============================

# Garante resultados reprodutíveis
np.random.seed(42)
random.seed(42)

# Define a estrutura de cidades e bairros
cidades_bairros = {
    "Jaboatão dos Guararapes": [
        "Cavaleiro", "Sucupira", "Jardim Jordão", "Barra de Jangada",
        "Prazeres", "Curado", "Vila Rica", "Guararapes", "Piedade",
        "Candeias", "Comportas", "Muribeca"
    ],
    "Olinda": [
        "Sítio Novo", "Águas Compridas", "Alto da Sé", "Jardim Atlântico",
        "Peixinhos", "Fragoso", "Bairro Novo", "Sapucaia", "Varadouro",
        "Casa Caiada", "Rio Doce", "Ouro Preto"
    ],
    "Recife": [
        "Centro", "Graças", "Ibura", "Coelhos", "Sancho", "Parnamirim",
        "Madalena", "São José", "Boa Viagem", "Ilha do Leite", "Pina",
        "Imbiribeira", "Santo Antônio", "Estância", "Boa Vista", "Aflitos",
        "Várzea", "Afogados", "Casa Forte", "Encruzilhada", "Jardim São Paulo",
        "Tejipió", "Totó", "Cordeiro", "Caxangá", "Engenho do Meio", "Areias", "Torre"
    ]
}

# Tipos de crime e outros parâmetros
tipos_crime = [
    "Latrocínio", "Tráfico", "Homicídio", "Furto de veículo", "Furto",
    "Invasão de propriedade", "Estupro", "Roubo", "Lesão corporal"
]

status_crime = ["Investigação", "Em andamento", "Concluída", "Arquivada"]
dias_semana = [
    "Segunda-feira", "Terça-feira", "Quarta-feira", "Quinta-feira",
    "Sexta-feira", "Sábado", "Domingo"
]

# Quantidade de registros
n_registros = 5000

# ==============================
# 🧠 GERAÇÃO DOS DADOS
# ==============================

dados = []
data_inicial = datetime(2023, 1, 1)

for _ in range(n_registros):
    cidade = random.choice(list(cidades_bairros.keys()))
    bairro = random.choice(cidades_bairros[cidade])

    # Probabilidade ajustada de tipos de crimes
    pesos_crimes = [0.05, 0.08, 0.06, 0.12, 0.25, 0.10, 0.04, 0.20, 0.10]
    tipo_crime = random.choices(tipos_crime, weights=pesos_crimes)[0]

    # Data e hora do crime
    dias_aleatorios = random.randint(0, 730)
    data_crime = data_inicial + timedelta(days=dias_aleatorios)
    dia_semana = dias_semana[data_crime.weekday()]

    # Crimes mais comuns à noite (40%)
    hora = random.randint(18, 23) if random.random() < 0.4 else random.randint(0, 23)

    # Status e quantidade de ocorrências
    status = random.choice(status_crime)
    quantidade = random.randint(1, 5) if tipo_crime in ["Furto", "Roubo", "Lesão corporal"] else random.randint(1, 2)

    dados.append({
        'cidade': cidade,
        'bairro': bairro,
        'tipo_crime': tipo_crime,
        'data': data_crime.strftime('%Y-%m-%d'),
        'dia_semana': dia_semana,
        'hora': hora,
        'status_crime': status,
        'quantidade': quantidade
    })

# ==============================
# 💾 SALVAR CSV
# ==============================

# Garante que a pasta "data" existe
data_dir = os.path.join(os.getcwd(), 'data')
os.makedirs(data_dir, exist_ok=True)

# Caminho completo do arquivo
output_path = os.path.join(data_dir, 'crimes_pe.csv')

# Salvar o DataFrame
df = pd.DataFrame(dados)
df.to_csv(output_path, index=False, encoding='utf-8')

# ==============================
# 📊 RESUMO NO CONSOLE
# ==============================

print("\n✅ Dados gerados com sucesso!")
print(f"📁 Arquivo salvo em: {output_path}")
print(f"📊 Total de registros: {len(df)}")

print("\n📈 Distribuição por cidade:")
print(df['cidade'].value_counts())

print("\n🔍 Distribuição por tipo de crime:")
print(df['tipo_crime'].value_counts())

print("\n🚀 Pronto! Você já pode treinar os modelos com esses dados.\n")
