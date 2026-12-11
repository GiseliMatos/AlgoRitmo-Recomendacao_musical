from urllib.parse import quote

from dotenv import load_dotenv
from flask import Flask, redirect, request, send_from_directory

load_dotenv()

import spotify_service as sps
from audio_features import fetch_vectors
from recommender import (build_user_centroid, combine_vectors, load_artifacts,
                         recommend_top_10)

app = Flask(__name__, static_folder="../front")
KMEANS, SCALER, DATASET = load_artifacts()  # models/kmeans_k50.joblib + scaler + dataset
PENDING = {}  # state -> email (memória local, suficiente p/ projeto de faculdade)


@app.get("/")
def index():
    return send_from_directory("../front", "index.html")


@app.get("/login")
def login():
    email = (request.args.get("email") or "").strip().lower()
    if "@" not in email:
        return redirect("/?error=Email inválido")
    state = sps.new_state()
    PENDING[state] = email
    return redirect(sps.get_auth_manager().get_authorize_url(state=state))


@app.get("/callback")
def callback():
    state, code = request.args.get("state"), request.args.get("code")
    email = PENDING.pop(state, None)
    if not code or not email:
        return redirect("/?error=Autorização negada ou expirada")
    try:
        sp = sps.client_from_code(code)

        spotify_email = (sp.current_user().get("email") or "").lower()
        if spotify_email and spotify_email != email:
            return redirect("/?error=O email informado não é o da conta Spotify logada")

        # 1) Últimas 50 músicas -> features (ReccoBeats) -> vetor do usuário
        history = sps.fetch_recent_tracks(sp, limit=50)
        if not history:
            return redirect("/?error=Sem histórico recente no Spotify")
        hist_feats = fetch_vectors([t['id'] for t in history])
        hist_vectors = [v for v in hist_feats.values() if v]
        if len(hist_vectors) < 5:
            return redirect("/?error=Poucas faixas do histórico com features no ReccoBeats")
        v_final = combine_vectors(build_user_centroid(hist_vectors, SCALER))  # alpha=0 -> só histórico

        # 2) Centroide mais próximo (K-Means k=50) -> top 10 por cosseno (+ contingência)
        recs = recommend_top_10(v_final, KMEANS, DATASET, [t['id'] for t in history])
        if recs.empty:
            return redirect("/?error=Nenhuma recomendação encontrada")

        url = sps.create_playlist(sp, recs['id'].tolist())
        return redirect(f"/?playlist={url}")
    except Exception as e:
        app.logger.exception("falha no pipeline")
        msg = (str(e).splitlines() or [type(e).__name__])[0]
        return redirect("/?error=" + quote(f"Erro: {msg}"))


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
