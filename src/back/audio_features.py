"""Features de áudio via ReccoBeats (gratuito, sem chave), usando IDs de faixa do Spotify."""
import json
import os
import time

import requests

from recommender import FEATURES_COLS

CACHE_FILE = "features_cache.json"  # evita repetir chamadas para a mesma faixa
BATCH = 40  # máximo de IDs por requisição (limite observado no ReccoBeats)

try:
    with open(CACHE_FILE, encoding="utf-8") as f:
        _CACHE = json.load(f)
except (FileNotFoundError, json.JSONDecodeError):
    _CACHE = {}


def _base_url():
    return os.getenv("RECCOBEATS_BASE_URL", "https://api.reccobeats.com/v1").rstrip("/")


def _fetch_batch(ids, retries=3):
    """GET /audio-features?ids=... -> lista 'content' (um item por faixa encontrada)."""
    for _ in range(retries):
        try:
            r = requests.get(f"{_base_url()}/audio-features",
                             params={"ids": ",".join(ids)},
                             headers={"Accept": "application/json"}, timeout=30)
        except requests.RequestException as e:
            print(f"[ReccoBeats] erro de conexão: {e}")
            return []
        if r.status_code == 200:
            return r.json().get("content", [])
        if r.status_code == 429:
            time.sleep(float(r.headers.get("Retry-After", 2)))
            continue
        print(f"[ReccoBeats] erro {r.status_code}: {r.text[:200]}")
        return []
    return []


def _spotify_id(item):
    """O item traz 'href' com a URL da faixa no Spotify; o ID é o último trecho."""
    href = item.get("href") or ""
    return href.rstrip("/").split("/")[-1] if "spotify" in href else None


def to_vector(item):
    """Converte o item em lista na ordem de FEATURES_COLS."""
    try:
        return [float(item[k]) for k in FEATURES_COLS]
    except (KeyError, TypeError, ValueError) as e:
        print(f"[ReccoBeats] item sem as features esperadas ({e!r}). Chaves: {list(item.keys())}")
        return None


def fetch_vectors(spotify_ids):
    """Retorna {spotify_id: vetor ou None}. Usa cache e consulta em lotes de 40."""
    unique = list(dict.fromkeys(i for i in spotify_ids if i))
    missing = [i for i in unique if i not in _CACHE]

    for start in range(0, len(missing), BATCH):
        batch = missing[start:start + BATCH]
        for item in _fetch_batch(batch):
            sid = _spotify_id(item)
            if sid is None:
                print(f"[ReccoBeats] item sem 'href' do Spotify. Chaves: {list(item.keys())}")
                continue
            vec = to_vector(item)
            if vec:
                _CACHE[sid] = vec
        time.sleep(0.3)  # gentileza com o limite de requisições

    try:
        with open(CACHE_FILE, "w", encoding="utf-8") as f:
            json.dump(_CACHE, f)
    except OSError:
        pass
    return {i: _CACHE.get(i) for i in unique}