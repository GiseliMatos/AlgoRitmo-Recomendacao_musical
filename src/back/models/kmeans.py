import os
import glob
import joblib
import pandas as pd
import numpy as np
from sklearn.preprocessing import MinMaxScaler
from sklearn.cluster import MiniBatchKMeans
import kagglehub

KAGGLE_DATASET_HANDLE = "rodolfofigueroa/spotify-12m-songs"

FEATURE_COLUMNS = [
    'danceability',
    'energy',
    'valence',
    'acousticness',
    'instrumentalness',
    'speechiness',
    'liveness',
    'tempo'
]

N_CLUSTERS = 50
RANDOM_STATE = 42
BATCH_SIZE = 2048


def get_dataset_path() -> str:
    print(f"-> Verificando dataset '{KAGGLE_DATASET_HANDLE}' no cache...")
    dataset_dir = kagglehub.dataset_download(KAGGLE_DATASET_HANDLE)
    
    csv_files = glob.glob(os.path.join(dataset_dir, "**", "*.csv"), recursive=True)
    if not csv_files:
        raise FileNotFoundError(f"Nenhum arquivo CSV foi encontrado no diretório: {dataset_dir}")
    
    csv_files.sort(key=lambda x: os.path.getsize(x), reverse=True)
    return csv_files[0]


def preprocess_data(df: pd.DataFrame, feature_cols: list[str]):
    missing_cols = [col for col in feature_cols if col not in df.columns]
    if missing_cols:
        raise KeyError(f"As seguintes colunas estão ausentes no dataset: {missing_cols}")

    df_clean = df.dropna(subset=feature_cols).copy()
    
    X = df_clean[feature_cols].values

    scaler = MinMaxScaler()
    X_scaled = scaler.fit_transform(X)

    return df_clean, X_scaled, scaler


def run_pipeline(
    output_parquet_path: str = "data/spotify_1.2M_clustered.parquet",
    output_model_path: str = "models/kmeans_k50.joblib",
    output_scaler_path: str = "models/scaler_8d.joblib"
):
  
    csv_file_path = get_dataset_path()
    print(f"-> Utilizando arquivo: {csv_file_path}")

    print("-> Carregando dados no Pandas...")
    df_raw = pd.read_csv(csv_file_path)
    print(f"-> Total de registros carregados: {len(df_raw):,}")

    print("-> Normalizando as 8 variáveis de áudio via MinMaxScaler...")
    df_clean, X_scaled, scaler = preprocess_data(df_raw, FEATURE_COLUMNS)

    print(f"-> Treinando MiniBatchKMeans (K={N_CLUSTERS}, Batch Size={BATCH_SIZE})...")
    kmeans = MiniBatchKMeans(
        n_clusters=N_CLUSTERS,
        batch_size=BATCH_SIZE,
        random_state=RANDOM_STATE,
        n_init="auto"
    )
    

    df_clean['cluster_id'] = kmeans.fit_predict(X_scaled)
    print(f"-> Treinamento concluído. Inércia final (WCSS): {kmeans.inertia_:.2f}")

    print("-> Salvando artefatos nas pastas 'data' e 'models'...")
    os.makedirs(os.path.dirname(output_parquet_path), exist_ok=True)
    os.makedirs(os.path.dirname(output_model_path), exist_ok=True)

    df_clean.to_parquet(output_parquet_path, index=False)
    
    joblib.dump(kmeans, output_model_path)
    joblib.dump(scaler, output_scaler_path)
    
    print(f"   [✓] Base rotulada salva em: {output_parquet_path}")
    print(f"   [✓] Modelo K-Means salvo em: {output_model_path}")
    print(f"   [✓] Scaler salvo em: {output_scaler_path}")

    return kmeans, scaler, df_clean


if __name__ == "__main__":
    model, scaler, df_clustered = run_pipeline()
    
    print("\nExemplo das primeiras 5 faixas agrupadas:")
    print(df_clustered[['cluster_id'] + FEATURE_COLUMNS].head())