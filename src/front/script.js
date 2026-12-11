const params = new URLSearchParams(location.search);
    const msg = document.getElementById('msg');
    if (params.get('playlist')) {
      const link = document.createElement('a');
      link.href = params.get('playlist'); link.target = '_blank'; link.rel = 'noopener noreferrer';
      msg.className = 'feedback success';
      msg.innerHTML = '<span class="feedback-icon" aria-hidden="true">✓</span><span class="feedback-content"><span class="feedback-title">Playlist pronta!</span></span>';
      link.className = 'playlist-link';
      link.textContent = '▶ Abrir no Spotify';
      msg.querySelector('.feedback-content').appendChild(link);
    } else if (params.get('error')) {
      msg.className = 'feedback error';
      msg.innerHTML = '<span class="feedback-icon" aria-hidden="true">!</span><span class="feedback-content"><span class="feedback-title">Não foi possível criar a playlist</span></span>';
      const errorText = document.createElement('span');
      errorText.textContent = params.get('error');
      msg.querySelector('.feedback-content').appendChild(errorText);
    }
    document.getElementById('f').addEventListener('submit', () => {
      const button = document.querySelector('#f button');
      button.disabled = true; button.textContent = 'Preparando sua playlist…';
      msg.className = 'feedback loading';
      msg.innerHTML = '<span class="feedback-icon" aria-hidden="true">…</span><span class="feedback-content"><span class="feedback-title">Gerando sua playlist</span><span>Isso pode levar alguns segundos.</span></span>';
    });
