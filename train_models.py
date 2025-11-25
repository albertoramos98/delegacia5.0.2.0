# train_models.py
import os
import pandas as pd
import numpy as np
from sklearn.preprocessing import LabelEncoder
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report, r2_score, confusion_matrix
import joblib
import pickle
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import seaborn as sns

BASE = os.path.abspath(os.path.dirname(__file__))
DATA_CSV = os.path.join(BASE, 'data', 'crimes_pe.csv')
MODELS_DIR = os.path.join(BASE, 'models')
IMAGES_DIR = os.path.join(BASE, 'static', 'images')

os.makedirs(MODELS_DIR, exist_ok=True)
os.makedirs(IMAGES_DIR, exist_ok=True)

df = pd.read_csv(DATA_CSV, parse_dates=['data'])

# Criar features temporais
df['mes'] = df['data'].dt.month
df['ano'] = df['data'].dt.year
df['dia_mes'] = df['data'].dt.day
df['trimestre'] = df['data'].dt.quarter

# Criar variável risco baseada na quantidade
def classificar_risco(q):
    if q <= 1:
        return 'Baixo'
    elif q <= 3:
        return 'Médio'
    else:
        return 'Alto'
df['risco'] = df['quantidade'].apply(classificar_risco)

# Encoders
label_encoders = {}
for col in ['cidade', 'bairro', 'tipo_crime', 'dia_semana', 'risco']:
    le = LabelEncoder()
    df[col + '_enc'] = le.fit_transform(df[col])
    label_encoders[col] = le

# Colunas de features esperadas pelo app (mesma ordem)
feature_columns = [
    'cidade_encoded', 'bairro_encoded', 'tipo_crime_encoded', 'dia_semana_encoded',
    'hora', 'mes', 'trimestre'
]

# Para treinar usamos colunas com nome _enc (ordem)
X = df[['cidade_enc', 'bairro_enc', 'tipo_crime_enc', 'dia_semana_enc', 'hora', 'mes', 'trimestre']]
y_clf = df['risco_enc']

X_train, X_test, y_train, y_test = train_test_split(X, y_clf, test_size=0.2, random_state=42, stratify=y_clf)

# Classificação
clf = RandomForestClassifier(n_estimators=100, random_state=42)
clf.fit(X_train, y_train)
y_pred = clf.predict(X_test)
print("Classification report (RandomForest):")
print(classification_report(y_test, y_pred))

# Regressão (quantidade)
Xr = X.copy()
yr = df['quantidade']
Xr_train, Xr_test, yr_train, yr_test = train_test_split(Xr, yr, test_size=0.2, random_state=42)
rfr = RandomForestRegressor(n_estimators=100, random_state=42)
rfr.fit(Xr_train, yr_train)
yr_pred = rfr.predict(Xr_test)
print(f"Regression R2 (RandomForest): {r2_score(yr_test, yr_pred):.4f}")

# Salvando modelos (salvo com pickle para compatibilidade com app.py)
with open(os.path.join(MODELS_DIR, 'best_classification_model.pkl'), 'wb') as f:
    pickle.dump(clf, f)
with open(os.path.join(MODELS_DIR, 'best_regression_model.pkl'), 'wb') as f:
    pickle.dump(rfr, f)
with open(os.path.join(MODELS_DIR, 'label_encoders.pkl'), 'wb') as f:
    pickle.dump(label_encoders, f)
# Salva feature_columns no formato que o app espera
with open(os.path.join(MODELS_DIR, 'feature_columns.pkl'), 'wb') as f:
    pickle.dump(['cidade_encoded','bairro_encoded','tipo_crime_encoded','dia_semana_encoded','hora','mes','trimestre'], f)

print("Modelos e artefatos salvos em:", MODELS_DIR)

# Plots:
cm = confusion_matrix(y_test, y_pred)
from sklearn.metrics import ConfusionMatrixDisplay
disp = ConfusionMatrixDisplay(confusion_matrix=cm, display_labels=label_encoders['risco'].classes_)
disp.plot(cmap='viridis')
plt.title('Confusion Matrix - RandomForest Classifier')
plt.tight_layout()
plt.savefig(os.path.join(IMAGES_DIR, 'confusion_matrix.png'))
plt.close()

importances = clf.feature_importances_
plt.figure(figsize=(8,4))
sns.barplot(x=importances, y=['cidade','bairro','tipo_crime','dia_semana','hora','mes','trimestre'])
plt.title('Feature Importances - Classification')
plt.tight_layout()
plt.savefig(os.path.join(IMAGES_DIR, 'feature_importances.png'))
plt.close()

print("Plots salvos em:", IMAGES_DIR)
