import os
import secrets
import spotipy
from spotipy.oauth2 import SpotifyOAuth
from spotipy.cache_handler import MemoryCacheHandler

SCOPE = ("user-read-recently-played user-top-read user-read-email "
         "playlist-modify-public playlist-modify-private")


def get_auth_manager():
    return SpotifyOAuth(
        client_id=os.getenv("SPOTIPY_CLIENT_ID"),
        client_secret=os.getenv("SPOTIPY_CLIENT_SECRET"),
        redirect_uri=os.getenv("SPOTIPY_REDIRECT_URI"),
        scope=SCOPE,
        cache_handler=MemoryCacheHandler(),  # não grava token em disco
        show_dialog=True,
    )


def new_state():
    return secrets.token_urlsafe(16)


def client_from_code(code):
    am = get_auth_manager()
    am.get_access_token(code, as_dict=False, check_cache=False)
    return spotipy.Spotify(auth_manager=am)


def _track_info(t):
    return {
        'id': t['id'],
        'name': t['name'],
        'artist': t['artists'][0]['name'],
        'isrc': (t.get('external_ids') or {}).get('isrc'),
    }


def fetch_recent_tracks(sp, limit=30):
    """Últimas faixas únicas, com nome, artista e ISRC."""
    items = sp.current_user_recently_played(limit=min(limit, 50)).get('items', [])
    seen, tracks = set(), []
    for item in items:
        t = item['track']
        if not t.get('id') or t['id'] in seen:
            continue
        seen.add(t['id'])
        tracks.append(_track_info(t))
    return tracks


def fetch_candidates(sp, history, max_candidates=80):
    """Monta o conjunto de candidatas só com a API do Spotify (busca por artistas/gêneros do usuário)."""
    queries, artist_names = [], []
    try:
        top = sp.current_user_top_artists(limit=5, time_range="medium_term").get('items', [])
    except Exception as e:
        print(f"[Spotify] top artists indisponível: {e}")
        top = []

    for a in top:
        artist_names.append(a['name'])
        for g in (a.get('genres') or [])[:2]:
            queries.append(f'genre:"{g}"')
    if not artist_names:  # fallback: artistas do histórico recente
        artist_names = list(dict.fromkeys(t['artist'] for t in history))[:5]
    queries += [f'artist:"{n}"' for n in artist_names]

    seen = {t['id'] for t in history}
    candidates = []
    for q in dict.fromkeys(queries):
        for offset in (0, 10, 20):
            try:
                items = sp.search(q=q, type='track', limit=10, offset=offset)['tracks']['items']
            except Exception as e:
                print(f"[Spotify] busca falhou ({q}): {e}")
                break
            if not items:
                break
            for t in items:
                if t and t.get('id') and t['id'] not in seen:
                    seen.add(t['id'])
                    candidates.append(_track_info(t))
            if len(candidates) >= max_candidates:
                return candidates[:max_candidates]
    return candidates


def create_playlist(sp, track_ids, name="AlgoRitimo do Dia"):
    """Cria a playlist com os endpoints atuais (fev/2026): POST /me/playlists e POST /playlists/{id}/items."""
    description = "Gerada por K-Means + similaridade de cosseno"
    if hasattr(sp, "current_user_playlist_create"):
        playlist = sp.current_user_playlist_create(name, public=False, description=description)
    else:  # spotipy antigo
        playlist = sp._post("me/playlists", payload={"name": name, "public": False,
                                                      "description": description})

    uris = [f"spotify:track:{i}" for i in track_ids]
    try:
        sp.playlist_add_items(playlist['id'], uris)
    except spotipy.SpotifyException:
        # fallback: chamada direta ao endpoint novo (/items) caso o spotipy ainda use /tracks
        sp._post(f"playlists/{playlist['id']}/items", payload={"uris": uris})

    return (playlist.get('external_urls') or {}).get('spotify') \
        or f"https://open.spotify.com/playlist/{playlist['id']}"