# Backend – Playlist Spotify (projeto local)

Usa apenas Spotify (histórico + busca de candidatas) e MeloData (features por ISRC). Sem dataset offline.

## Rodar (Windows)
```
python -m pip install -r requirements.txt
copy .env.example .env
python app.py
```

## Spotify Dashboard
- Redirect URI: `http://127.0.0.1:5000/callback` (idêntico ao .env)
- Em modo Development, adicione o email de cada testador em "User Management".
