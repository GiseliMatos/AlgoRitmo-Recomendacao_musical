"""Testa o ReccoBeats com UM ID de faixa do Spotify e mostra a resposta bruta.
Uso: python debug_features.py 4uLU6hMCjMI75M1A2tKUQC   (troque por um ID real)"""
import json, sys, requests

r = requests.get("https://api.reccobeats.com/v1/audio-features",
                 params={"ids": sys.argv[1]}, headers={"Accept": "application/json"}, timeout=30)
print("Status:", r.status_code)
try:
    print(json.dumps(r.json(), indent=2, ensure_ascii=False)[:1500])
except ValueError:
    print(r.text[:500])