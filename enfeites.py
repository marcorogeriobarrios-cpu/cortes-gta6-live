

# ---------------- enfeites.py (05/12/2026) ----------------
# Acrescentado pelo ajustes.py no FIM do cortes/montagem.py (depois do visual_inicio.py).
# Marco mandou um corte do 3 Continentes de exemplo: "tem como fazer assim, com efeitos sonoros e imagens?"
#   - IMAGENS no meio da fala por ~1,4 s: a IA (Claude Haiku) escolhe até 2 momentos e, para cada um, um MEME da
#     lista dos mais usados do Imgflip (Marco: "memes famosos são permitidos") ou uma FOTO do Pixabay da coisa
#     de que estão falando ("restaurante", "carro esportivo").
#   - EFEITOS SONOROS feitos aqui mesmo (sem direitos): "whoosh" quando a imagem entra, "boom" no auge da reação.
# Qualquer falha aqui deixa o corte como estava (nunca derruba o vídeo).
ENFEITES = True
_SFX = Path(__file__).resolve().parent.parent / "dados" / "sfx"
_IMGS = Path(__file__).resolve().parent.parent / "dados" / "enfeites"


def _sfx(nome: str) -> Path:
    _SFX.mkdir(parents=True, exist_ok=True)
    arq = _SFX / f"{nome}.wav"
    if arq.exists():
        return arq
    fontes_sfx = {
        # grave que cai de 70 para 35 Hz, com um pouco de saturação ("vine boom")
        "boom": ("aevalsrc='0.9*sin(2*PI*(70-35*t)*t)*exp(-2.6*t)+0.25*sin(4*PI*(70-35*t)*t)*exp(-4*t)':d=1.3:s=48000",
                 "lowpass=f=400,volume=2.2,alimiter=limit=0.95"),
        # ruído rosa que sobe e desce ("whoosh")
        "whoosh": ("anoisesrc=d=0.55:c=pink:a=0.6:r=48000",
                   "highpass=f=500,lowpass=f=5000,afade=t=in:d=0.25,afade=t=out:st=0.25:d=0.3,volume=1.6"),
    }
    src, filtro = fontes_sfx[nome]
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", src, "-af", filtro, "-ac", "2",
                    str(arq)], check=True)
    return arq


def _memes_imgflip() -> list[dict]:
    import json as _json
    import urllib.request
    cache = _IMGS / "imgflip.json"
    try:
        if cache.exists():
            return _json.loads(cache.read_text(encoding="utf-8"))
        with urllib.request.urlopen("https://api.imgflip.com/get_memes", timeout=20) as r:
            memes = _json.loads(r.read().decode("utf-8"))["data"]["memes"]
        _IMGS.mkdir(parents=True, exist_ok=True)
        cache.write_text(_json.dumps(memes), encoding="utf-8")
        return memes
    except Exception as e:
        print(f"  enfeites: lista de memes indisponível ({str(e)[:100]})", flush=True)
        return []


def _escolher_imagens(palavras_rel: list[dict], dur: float, memes: list[dict]) -> list[dict]:
    """[{t, tipo, nome|busca}] escolhidos pela IA. Sem chave da API ou em erro: []."""
    import json as _json
    import os as _os
    if not _os.environ.get("ANTHROPIC_API_KEY") or len(palavras_rel) < 8:
        return []
    frases, atual = [], []
    for p in palavras_rel:
        atual.append(p)
        if p["p"].rstrip().endswith((".", "!", "?")) or len(atual) >= 10:
            frases.append(f"[{atual[0]['ini']:5.1f}s] " + " ".join(x["p"] for x in atual))
            atual = []
    if atual:
        frases.append(f"[{atual[0]['ini']:5.1f}s] " + " ".join(x["p"] for x in atual))
    nomes = [m["name"] for m in memes[:100]]
    sistema = (
        "Você edita shorts de cortes de podcast/live no estilo dos canais grandes brasileiros: no meio da fala, "
        "por ~1 segundo, aparece um MEME famoso ou uma FOTO da coisa de que estão falando, para dar graça e ritmo.\n"
        "Recebe a transcrição (com o segundo de cada frase) e escolhe de 0 a 2 momentos. Para cada um:\n"
        "- tipo 'meme': nome EXATO de um meme da lista, quando a reação/situação combina com ele (alguém apontando "
        "para o outro, cara de choque, risada, 'isso não é verdade', etc.);\n"
        "- tipo 'foto': uma busca curta em INGLÊS (1-3 palavras, coisa concreta: 'restaurant', 'sports car', "
        "'chef cooking') quando falam de um objeto/lugar/comida. Nunca pessoas famosas, marcas, política, "
        "violência, símbolos de ódio ou nada ofensivo.\n"
        "Só escolha se melhora o corte de verdade; na dúvida, devolva lista vazia. 't' = segundo em que a imagem "
        f"entra (entre 1.0 e {max(1.0, dur - 2):.1f}), longe do outro momento (5 s ou mais).")
    esquema = {"type": "object", "additionalProperties": False, "required": ["momentos"],
               "properties": {"momentos": {"type": "array", "items": {
                   "type": "object", "additionalProperties": False, "required": ["t", "tipo", "valor"],
                   "properties": {"t": {"type": "number"}, "tipo": {"type": "string", "enum": ["meme", "foto"]},
                                  "valor": {"type": "string"}}}}}}
    try:
        import anthropic
        from gancho_ia import MODELO
        r = anthropic.Anthropic(max_retries=2, timeout=60.0).messages.create(
            model=MODELO, max_tokens=2000, system=sistema,
            output_config={"effort": "low", "format": {"type": "json_schema", "schema": esquema}},
            messages=[{"role": "user", "content": "Memes disponíveis: " + " | ".join(nomes)
                       + "\n\nTranscrição:\n" + "\n".join(frases)}])
        momentos = _json.loads(next(b.text for b in r.content if b.type == "text"))["momentos"]
    except Exception as e:
        print(f"  enfeites: IA não escolheu imagens ({type(e).__name__}: {str(e)[:100]})", flush=True)
        return []
    ok, ultimo = [], -99.0
    for m in sorted(momentos, key=lambda m: m["t"])[:2]:
        t = float(m["t"])
        if 0.8 <= t <= dur - 1.6 and t - ultimo >= 4:
            ok.append({"t": t, "tipo": m["tipo"], "valor": m["valor"].strip()})
            ultimo = t
    return ok


def _baixar_imagem(m: dict, memes: list[dict]) -> Path | None:
    import hashlib
    import json as _json
    import urllib.parse
    import urllib.request
    _IMGS.mkdir(parents=True, exist_ok=True)
    url = None
    if m["tipo"] == "meme":
        achado = next((x for x in memes if x["name"].lower() == m["valor"].lower()), None)
        url = achado["url"] if achado else None
    else:
        chave_arq = _IMGS.parent / "pixabay.txt"
        if chave_arq.exists():
            q = urllib.parse.urlencode({"key": chave_arq.read_text(encoding="utf-8").strip(), "q": m["valor"],
                                        "image_type": "photo", "safesearch": "true", "per_page": 5})
            try:
                with urllib.request.urlopen(f"https://pixabay.com/api/?{q}", timeout=20) as r:
                    hits = _json.loads(r.read().decode("utf-8")).get("hits", [])
                url = (hits[0].get("webformatURL") or hits[0].get("largeImageURL")) if hits else None
            except Exception:
                url = None
    if not url:
        return None
    destino = _IMGS / (hashlib.md5(url.encode()).hexdigest()[:12] + Path(urllib.parse.urlparse(url).path).suffix)
    if not destino.exists():
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=30) as r:
                destino.write_bytes(r.read())
        except Exception:
            return None
    return destino


def _enfeitar(video: Path, palavras_rel: list[dict], pico_rel: float | None) -> None:
    dur = duracao(video)
    if not dur or dur < 5:
        return
    memes = _memes_imgflip()
    imagens = []
    for m in _escolher_imagens(palavras_rel, dur, memes):
        arq = _baixar_imagem(m, memes)
        if arq:
            imagens.append((m["t"], arq, m))
    boom = pico_rel if pico_rel is not None and 0.5 <= pico_rel <= dur - 0.5 else None
    if not imagens and boom is None:
        return
    entradas = ["-i", str(video)]
    fv, ultimo_v = [], "[0:v]"
    for k, (t, arq, _) in enumerate(imagens):
        entradas += ["-loop", "1", "-t", "1.5", "-i", str(arq)]
        n = k + 1
        # moldura branca (cara de meme), entra com um "pop" de tamanho
        fv.append(f"[{n}:v]scale=860:640:force_original_aspect_ratio=decrease,pad=iw+24:ih+24:12:12:white,"
                  f"format=rgba,setpts=PTS-STARTPTS+{t:.2f}/TB[im{n}]")
        fv.append(f"{ultimo_v}[im{n}]overlay=x=(W-w)/2:y=H*0.30:enable='between(t,{t:.2f},{t + 1.4:.2f})'[v{n}]")
        ultimo_v = f"[v{n}]"
    sons, fa = [], []
    base = 1 + len(imagens)
    for t, _, _ in imagens:
        sons.append(("whoosh", max(0.0, t - 0.15), 0.55))
    if boom is not None:
        sons.append(("boom", boom, 0.6))
    for k, (nome, t, vol) in enumerate(sons):
        entradas += ["-i", str(_sfx(nome))]
        ms = int(t * 1000)
        fa.append(f"[{base + k}:a]adelay={ms}|{ms},volume={vol}[s{k}]")
    mix = "[0:a]" + "".join(f"[s{k}]" for k in range(len(sons)))
    fa.append(f"{mix}amix=inputs={len(sons) + 1}:normalize=0:duration=first,alimiter=limit=0.95[a]")
    filtro = ";".join(fv + fa)
    mapa_v = ultimo_v if imagens else "0:v"
    tmp = video.with_name(video.stem + "_enf.mp4")
    cmd = (["ffmpeg", "-y", "-loglevel", "error"] + entradas
           + ["-filter_complex", filtro, "-map", mapa_v, "-map", "[a]"]
           + (["-c:v", "libx264", "-preset", "veryfast", "-crf", "18"] if imagens else ["-c:v", "copy"])
           + ["-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(tmp)])
    subprocess.run(cmd, check=True, capture_output=True)
    tmp.replace(video)
    desc = ", ".join(f"{m['tipo']} '{m['valor']}' em {t:.1f}s" for t, _, m in imagens) or "sem imagem"
    print(f"  enfeites: {desc}" + (f", boom em {boom:.1f}s" if boom is not None else ""), flush=True)


_short_sem_enfeites = short


def short(trecho, ini, fim, palavras, arroba, foco_x, saida, gancho="", pico=None, pergunta=""):  # noqa: F811
    r = _short_sem_enfeites(trecho, ini, fim, palavras, arroba, foco_x, saida, gancho=gancho, pico=pico,
                            pergunta=pergunta)
    if not ENFEITES:
        return r
    try:
        ini_real = globals().get("_ULTIMO_INI", ini)  # o visual_inicio pode ter adiantado o começo
        pal = [{**p, "ini": p["ini"] - ini_real, "fim": p["fim"] - ini_real} for p in palavras
               if p["ini"] >= ini_real and p["fim"] <= fim]
        _enfeitar(Path(saida), pal, (pico - ini_real) if pico is not None else None)
    except Exception as e:
        print(f"  enfeites falharam (corte segue sem): {str(e)[:200]}", flush=True)
    return r
