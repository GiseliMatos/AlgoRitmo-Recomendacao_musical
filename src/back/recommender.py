import glob
import os

import joblib
import numpy as np
import pandas as pd
from sklearn.metrics.pairwise import cosine_similarity

FEATURES_COLS = [
    'danceability', 'energy', 'valence', 'acousticness',
    'instrumentalness', 'speechiness', 'liveness', 'tempo'
]

MODELS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "models")
KMEANS_FILE = "kmeans_k50.joblib"


def _find(patterns):
    for p in patterns:
        hits = sorted(glob.glob(os.path.join(MODELS_DIR, p)))
        if hits:
            return hits[0]
    return None


def load_artifacts():
    """Carrega o K-Means pré-treinado, o scaler e o catálogo de faixas (pasta models/).

    Espera em models/:
      - kmeans_k50.joblib
      - um scaler (nome contendo 'scaler', .joblib ou .pkl) ajustado no mesmo dataset do K-Means
      - o dataset usado no treino (.csv ou .parquet) com ID da faixa + as 8 features
    Se o dataset já tiver a coluna 'cluster', ela é usada; senão o cluster é calculado com kmeans.predict.
    """
    kmeans = joblib.load(os.path.join(MODELS_DIR, KMEANS_FILE))

    scaler_path = _find(["*scaler*.joblib", "*scaler*.pkl"])
    if scaler_path is None:
        raise FileNotFoundError("Scaler não encontrado em models/ (nome com 'scaler', .joblib ou .pkl).")
    scaler = joblib.load(scaler_path)

    data_path = _find(["*.csv", "*.parquet"])
    if data_path is None:
        raise FileNotFoundError("Dataset (.csv/.parquet) não encontrado em models/.")
    df = pd.read_parquet(data_path) if data_path.endswith(".parquet") else pd.read_csv(data_path)

    print(f"[models] colunas do dataset: {list(df.columns)}")

    if 'id' not in df.columns:
        alt = next((c for c in ('track_id', 'spotify_id') if c in df.columns), None)
        if alt is None:
            raise ValueError("O dataset precisa ter a coluna 'id', 'track_id' ou 'spotify_id' (ID da faixa no Spotify).")
        df = df.rename(columns={alt: 'id'})
    missing = [c for c in FEATURES_COLS if c not in df.columns]
    if missing:
        raise ValueError(f"Faltam colunas de features no dataset: {missing}")

    has_cluster = 'cluster' in df.columns
    keep = ['id'] + FEATURES_COLS + (['cluster'] if has_cluster else [])
    df = df[keep].dropna(subset=['id'] + FEATURES_COLS).drop_duplicates(subset=['id']).reset_index(drop=True)

    X = df[FEATURES_COLS].to_numpy(dtype=float)
    if df['tempo'].max() > 1.5:  # dataset em escala original -> normaliza com o scaler
        X = scaler.transform(X)
    df[FEATURES_COLS] = X
    if not has_cluster:  # sem rótulo no arquivo: calcula com o K-Means pré-treinado
        df['cluster'] = kmeans.predict(X)

    print(f"[models] {len(df)} faixas, {kmeans.n_clusters} clusters, scaler={os.path.basename(scaler_path)}")
    return kmeans, scaler, df


def build_user_centroid(extracted_features_matrix, scaler):
    """Normaliza os vetores e calcula o centroide do histórico (v_historico)."""
    scaled = scaler.transform(np.array(extracted_features_matrix, dtype=float))
    return np.mean(scaled, axis=0)


def combine_vectors(v_historico, v_manual=None, alpha=0.0):
    """v_final = alpha * v_manual + (1 - alpha) * v_historico"""
    if v_manual is None or alpha == 0.0:
        return v_historico
    return alpha * np.array(v_manual) + (1.0 - alpha) * v_historico


def recommend_top_10(v_final, kmeans_model, dataset_df, listened_track_ids, top_n=10):
    """Centroide mais próximo -> filtra o cluster -> cosseno -> contingência (próximo centroide)."""
    query_vector = v_final.reshape(1, -1)
    predicted_cluster = kmeans_model.predict(query_vector)[0]

    def get_cluster_recommendations(cluster_id):
        data = dataset_df[dataset_df['cluster'] == cluster_id].copy()
        data = data[~data['id'].isin(listened_track_ids)]
        if data.empty:
            return pd.DataFrame()
        data['similarity'] = cosine_similarity(query_vector, data[FEATURES_COLS].values)[0]
        return data.sort_values(by='similarity', ascending=False)

    recommendations = get_cluster_recommendations(predicted_cluster)

    if len(recommendations) < top_n:
        distances = np.linalg.norm(kmeans_model.cluster_centers_ - query_vector, axis=1)
        for next_cluster in np.argsort(distances):  # do centroide mais próximo ao mais distante
            if next_cluster == predicted_cluster:
                continue
            secondary = get_cluster_recommendations(next_cluster)
            recommendations = pd.concat([recommendations, secondary]).drop_duplicates(subset=['id'])
            if len(recommendations) >= top_n:
                break

    return recommendations.head(top_n)