"""Gancho (texto da tela) e título do corte escritos por IA (25/11/2026).

Marco: o gancho tem que dizer o ASSUNTO do corte ("ALANZOKA REAGE AO GTA 6 A 60 FPS"), escolhendo o que ele
falou de mais polêmico / mais novo, e não uma frase solta. A IA lê a transcrição do corte e escreve gancho e
título. Sempre o Claude Haiku 5.5 com esforço baixo (o mais leve e barato, ~US$ 1/mês), pedido do Marco.

Só roda com o segredo ANTHROPIC_API_KEY. Sem a chave, sem a biblioteca, com erro ou recusa da IA, o robô usa
o gancho antigo (a frase dita no corte) — nunca trava um corte por causa disso.
"""
from __future__ import annotations

import json
import os

MODELO = "claude-haiku-5-5"  # SEMPRE o Haiku (leve); não trocar sem o Marco pedir
ESFORCO = "low"

SISTEMA = """Você escreve a capa de cortes (YouTube Shorts) de um canal brasileiro de cortes de streamers.
Você recebe a transcrição automática de um corte de live (a fala do streamer, com o tempo em segundos; pode ter
erros de transcrição) e devolve:

- gancho: a MANCHETE que fica na tela o vídeo todo, em 2 linhas. CAIXA ALTA, no máximo 38 caracteres. Diz a
  situação de um jeito que qualquer pessoa entende, mesmo sem conhecer o streamer. Exemplos do formato:
  "QUANDO A POLÍCIA NÃO DESISTE NO GTA 6", "LUCIA QUANDO NÃO É O ALAN NO CONTROLE",
  "ALAN DESCOBRE QUE DÁ PRA RESTAURAR CARRO", "PRIMEIRA VEZ DO ALAN EM MIAMI NO GTA 6". Escolha o assunto mais
  chamativo do trecho: o mais polêmico, o mais novo, o mais surpreendente ou o mais engraçado. Nunca uma frase
  solta de conversa.
- complemento: a frase que vai entre parênteses embaixo da manchete, CAIXA ALTA, no máximo 26 caracteres, que
  completa com a reação ou provoca a curiosidade (ex.: "ELE NÃO ACREDITOU", "OLHA NO QUE DEU", "FIZERAM DE NOVO",
  "MANDA PRO AMIGO"). Sem os parênteses.
- titulo: o título do YouTube, no máximo 60 caracteres, em CAIXA ALTA, com o nome do streamer e "GTA 6" quando
  for GTA (27/11/2026: nos números do canal, títulos em caixa alta com o nome dele tiveram ~10x mais views que
  frases soltas). Cria CURIOSIDADE sem entregar o que acontece e NUNCA promete algo que não acontece no trecho
  (o gancho já diz o assunto; o título faz a pessoa querer ver como termina). Exemplos do formato:
  "ALANZOKA NÃO ESPERAVA ISSO NO GTA 6", "A REAÇÃO DO ALANZOKA NO GTA 6",
  "NINGUÉM AVISOU O ALANZOKA DISSO". Pode terminar com KKKK se ele riu de verdade no trecho.

Regras: só afirme o que está na transcrição (não invente mortes, brigas, valores, nomes ou acontecimentos);
sem palavrão; sem emoji; sem aspas; sem hashtags (elas são colocadas depois)."""

ESQUEMA = {
    "type": "object",
    "properties": {
        "gancho": {"type": "string"},
        "complemento": {"type": "string"},
        "titulo": {"type": "string"},
    },
    "required": ["gancho", "complemento", "titulo"],
    "additionalProperties": False,
}
# manchete -> complemento entre parênteses (lido pelo visual_inicio na hora de desenhar a tela)
COMPLEMENTOS: dict = {}


def _transcricao(segs: list[dict], ini: float, fim: float) -> str:
    linhas = [f"[{max(0.0, s['ini'] - ini):5.1f}s] {s['texto'].strip()}" for s in segs
              if s["fim"] > ini and s["ini"] < fim and s["texto"].strip()]
    return "\n".join(linhas)


def gerar(segs: list[dict], ini: float, fim: float, nome: str, jogo: str) -> tuple[str, str] | None:
    """(gancho, titulo) escritos pela IA, ou None (sem chave, erro ou resposta ruim). Nunca levanta erro."""
    try:
        return _gerar(segs, ini, fim, nome, jogo)
    except Exception as e:  # qualquer surpresa (versão da biblioteca etc.): fica o gancho antigo
        print(f"  gancho IA falhou: {type(e).__name__}: {str(e)[:150]}", flush=True)
        return None


def _gerar(segs: list[dict], ini: float, fim: float, nome: str, jogo: str) -> tuple[str, str] | None:
    if not os.environ.get("ANTHROPIC_API_KEY"):
        return None
    texto = _transcricao(segs, ini, fim)
    if len(texto.split()) < 8:
        return None
    try:
        import anthropic
    except ImportError:
        return None
    try:
        client = anthropic.Anthropic(max_retries=2, timeout=60.0)
        r = client.messages.create(
            model=MODELO,
            max_tokens=4000,
            system=SISTEMA,
            output_config={"effort": ESFORCO, "format": {"type": "json_schema", "schema": ESQUEMA}},
            messages=[{"role": "user", "content": f"Streamer: {nome}\nJogo: {jogo}\n\n"
                                                  f"Transcrição do corte:\n{texto}"}],
        )
    except anthropic.RateLimitError:
        print("  gancho IA: limite de uso da API, usando o gancho antigo", flush=True)
        return None
    except anthropic.APIStatusError as e:
        print(f"  gancho IA: erro {e.status_code} da API: {str(e.message)[:150]}", flush=True)
        return None
    except anthropic.APIConnectionError:
        print("  gancho IA: sem conexão com a API, usando o gancho antigo", flush=True)
        return None
    if r.stop_reason != "end_turn":  # recusa ou corte no meio: fica com o gancho antigo
        print(f"  gancho IA: parou com {r.stop_reason}, usando o gancho antigo", flush=True)
        return None
    try:
        d = json.loads(next(b.text for b in r.content if b.type == "text"))
    except (StopIteration, ValueError):
        return None
    gancho = " ".join(d["gancho"].replace('"', "").split()).upper().strip(" .")
    titulo = " ".join(d["titulo"].replace('"', "").replace("#", "").split()).strip().upper()
    if len(gancho) < 8 or len(titulo) < 8:
        return None
    if len(gancho) > 48:
        gancho = gancho[:48].rsplit(" ", 1)[0]
    if len(titulo) > 70:
        titulo = titulo[:70].rsplit(" ", 1)[0]
    compl = " ".join(str(d.get("complemento", "")).replace('"', "").split()).upper().strip(" .()")
    if len(compl) > 30:
        compl = compl[:30].rsplit(" ", 1)[0]
    if compl:
        COMPLEMENTOS[gancho] = compl
    print(f"  gancho IA: {gancho} ({compl}) | título: {titulo}", flush=True)
    return gancho, titulo


# ---------------- COMEÇO E FIM DO CORTE (25/11/2026) ----------------
# Marco: "trechos sem sentido no início e corta do nada". A regra fixa (começar 8-15 s antes do pico) não entende
# a conversa; a IA lê o trecho todo e escolhe um começo que se entende sozinho e um fim depois do desfecho.
SISTEMA_JANELA = """Você edita cortes de live (YouTube Shorts) de um canal brasileiro de cortes de streamers.
Você recebe a transcrição automática de um trecho de live com o tempo de cada frase em segundos, o instante do
momento forte (a reação) e os limites de duração. Escolha onde o corte começa e termina:

- inicio: o começo de uma frase que dá o contexto do que vai acontecer, de forma que alguém que nunca viu a live
  entenda a situação desde o primeiro segundo. Não comece no meio de um assunto, nem com uma frase solta que não
  tem nada a ver com o momento forte.
- fim: logo depois que a situação se resolve (a reação termina, a piada fecha, a fuga acaba, ele comenta o que
  aconteceu). Nunca termine no meio de uma frase ou no meio da ação.
- O momento forte tem que ficar dentro do corte. Prefira cortes curtos (a duração ideal informada), mas NUNCA
  corte antes do desfecho: se a situação só se resolve depois, vá até o máximo permitido.
- Use os tempos das frases da transcrição (inicio = tempo de começo de uma frase; fim = tempo de fim de uma frase).
- nota: 0 a 10, quão divertido ou interessante o corte é para quem NÃO conhece o streamer e está rolando o feed
  (risada genuína, susto, situação absurda, opinião forte, desfecho que surpreende = nota alta; conversa à toa,
  ele só narrando o jogo, reação sem motivo claro, piada interna do chat = nota baixa). Seja exigente.
- O PRIMEIRO SEGUNDO decide se a pessoa continua assistindo: escolha como inicio uma frase que já desperta
  curiosidade ou emoção (pergunta, susto, afirmação forte, ação começando). Nunca comece com cumprimento,
  leitura de chat, "então...", "deixa eu ver" ou preparação morna. Se não houver como começar forte e ainda
  entender a situação, dê nota baixa."""

ESQUEMA_JANELA = {
    "type": "object",
    "properties": {"inicio": {"type": "number"}, "fim": {"type": "number"}, "nota": {"type": "number"}},
    "required": ["inicio", "fim", "nota"],
    "additionalProperties": False,
}
# 01/12/2026, Marco: "alguns vídeos cortam na melhor parte e ainda são chatos". Com o limite de 30 s (27/11) a IA
# era obrigada a cortar antes do desfecho; agora a ideal continua curta, mas pode ir até 45 s quando o desfecho
# precisa. E o corte com nota de interesse abaixo de 6 é descartado (sai menos corte, mas só os bons).
MAX_IA = 45.0
NOTA_MIN_CORTE = 6.0
DESCARTAR = "descartar"


def janela(segs: list[dict], ini: float, fim: float, pico: float, minimo: float, maximo: float):
    """(ini, fim) melhores escolhidos pela IA dentro do trecho, ou None. Nunca levanta erro."""
    try:
        return _janela(segs, ini, fim, pico, minimo, maximo)
    except Exception as e:
        print(f"  janela IA falhou: {type(e).__name__}: {str(e)[:150]}", flush=True)
        return None


def _janela(segs, ini, fim, pico, minimo, maximo):
    if not os.environ.get("ANTHROPIC_API_KEY"):
        return None
    falas = [s for s in segs if s["texto"].strip()]
    if len(falas) < 3:
        return None
    import anthropic
    texto = "\n".join(f"[{s['ini']:6.1f} - {s['fim']:6.1f}] {s['texto'].strip()}" for s in falas)
    teto = max(maximo, MAX_IA)
    pedido = (f"Momento forte: {pico:.1f} s. Sugestão automática: de {ini:.1f} a {fim:.1f} s.\n"
              f"Duração ideal: {minimo:.0f} a {maximo:.0f} s; máximo permitido: {teto:.0f} s (só se o desfecho "
              f"precisar).\n\nTranscrição do trecho:\n{texto}")
    client = anthropic.Anthropic(max_retries=2, timeout=60.0)
    try:
        r = client.messages.create(
            model=MODELO, max_tokens=4000, system=SISTEMA_JANELA,
            output_config={"effort": ESFORCO, "format": {"type": "json_schema", "schema": ESQUEMA_JANELA}},
            messages=[{"role": "user", "content": pedido}],
        )
    except anthropic.APIError as e:
        print(f"  janela IA: erro da API: {str(e)[:150]}", flush=True)
        return None
    if r.stop_reason != "end_turn":
        return None
    d = json.loads(next(b.text for b in r.content if b.type == "text"))
    nota = float(d.get("nota", 10))
    if nota < NOTA_MIN_CORTE:
        print(f"  janela IA: corte sem graça (nota {nota:.0f}), descartado", flush=True)
        return DESCARTAR
    a, b = float(d["inicio"]), float(d["fim"])
    # encaixa nos limites das frases (começo de frase / fim de frase) e confere as regras
    a = min((s["ini"] for s in falas), key=lambda x: abs(x - a))
    b = min((s["fim"] for s in falas), key=lambda x: abs(x - b)) + 0.6  # respiro no fim
    if not (a <= pico <= b) or not (minimo - 1 <= b - a <= teto + 1):
        print(f"  janela IA fora das regras ({a:.1f}-{b:.1f}), mantendo a automática", flush=True)
        return None
    print(f"  janela IA: {a:.1f}-{b:.1f} s, nota {nota:.0f} (automática era {ini:.1f}-{fim:.1f})", flush=True)
    return a, b


# ---------------- REVISÃO DA LEGENDA (01/12/2026) ----------------
# Marco: "youtubers falam coisas que são entendidas erradas pela legenda". Antes de montar o vídeo, a IA lê a
# legenda do Whisper e troca só as palavras claramente mal ouvidas (palavra uma a uma, o tempo de cada uma fica).
SISTEMA_REVISAO = """Você revisa a legenda automática (Whisper) de um corte de live de um streamer brasileiro.
Cada linha é "número: palavra". Corrija SÓ palavras que o reconhecimento de voz claramente errou: palavra que não
existe, ou que não faz sentido na frase e soa parecido com a certa (ex.: "calve" -> "salve", "escamado" ->
"scamado", "espaum" -> "spawn"). Nomes e termos do jogo: Lucia, Jason, Vice City, Leonida, Rockstar, NPC, GTA.
NÃO mexa em gírias, palavrões, "tá", "pra", "né", "cê", erros de fala do próprio streamer nem pontuação.
Na dúvida, não troque. Cada troca é uma palavra por uma palavra (pode manter a pontuação colada).
Devolva só as trocas; lista vazia se estiver tudo certo."""

ESQUEMA_REVISAO = {
    "type": "object",
    "properties": {"trocas": {"type": "array", "items": {
        "type": "object", "properties": {"i": {"type": "integer"}, "nova": {"type": "string"}},
        "required": ["i", "nova"], "additionalProperties": False}}},
    "required": ["trocas"],
    "additionalProperties": False,
}


def revisar_legenda(palavras: list[dict], ini: float, fim: float, quem: str) -> list[dict]:
    """Devolve as palavras com as mal ouvidas corrigidas (só dentro de [ini, fim]). Nunca levanta erro."""
    try:
        return _revisar_legenda(palavras, ini, fim, quem)
    except Exception as e:
        print(f"  revisão da legenda falhou: {type(e).__name__}: {str(e)[:150]}", flush=True)
        return palavras


def _revisar_legenda(palavras, ini, fim, quem):
    if not os.environ.get("ANTHROPIC_API_KEY"):
        return palavras
    idx = [k for k, p in enumerate(palavras) if p["fim"] > ini and p["ini"] < fim and p.get("p", "").strip()]
    if len(idx) < 4:
        return palavras
    import anthropic
    linhas = "\n".join(f"{n}: {palavras[k]['p'].strip()}" for n, k in enumerate(idx))
    client = anthropic.Anthropic(max_retries=2, timeout=60.0)
    try:
        r = client.messages.create(
            model=MODELO, max_tokens=4000, system=SISTEMA_REVISAO,
            output_config={"effort": ESFORCO, "format": {"type": "json_schema", "schema": ESQUEMA_REVISAO}},
            messages=[{"role": "user", "content": f"Streamer: {quem}\n\nLegenda:\n{linhas}"}],
        )
    except anthropic.APIError as e:
        print(f"  revisão da legenda: erro da API: {str(e)[:150]}", flush=True)
        return palavras
    if r.stop_reason != "end_turn":
        return palavras
    trocas = json.loads(next(b.text for b in r.content if b.type == "text"))["trocas"]
    validas = [t for t in trocas if 0 <= t["i"] < len(idx) and t["nova"].strip() and len(t["nova"].split()) <= 2]
    if len(validas) > max(3, len(idx) // 4):  # trocou demais: desconfia e deixa como estava
        print(f"  revisão da legenda: {len(validas)} trocas é demais, ignorei", flush=True)
        return palavras
    saida = [dict(p) for p in palavras]
    for t in validas:
        k = idx[t["i"]]
        if saida[k]["p"].strip() != t["nova"].strip():
            print(f"  legenda: '{saida[k]['p'].strip()}' -> '{t['nova'].strip()}'", flush=True)
            saida[k]["p"] = t["nova"].strip()
    return saida


def _instalar_janela() -> None:
    """Troca transcricao.janela_emocao: a regra automática acha o pico, a IA acerta começo e fim."""
    from cortes import transcricao
    if getattr(transcricao, "_janela_ia", False):
        return
    orig = transcricao.janela_emocao

    def janela_emocao(segs, pico_aprox, minimo, maximo):
        jan = orig(segs, pico_aprox, minimo, maximo)
        if not jan:
            return jan
        ini, fim, pico = jan
        melhor = janela(segs, ini, fim, pico, minimo, maximo)
        if melhor == DESCARTAR:
            return None  # quem chama pula o candidato (corte sem graça)
        return (melhor[0], melhor[1], pico) if melhor else jan

    transcricao.janela_emocao = janela_emocao
    transcricao._janela_ia = True


def instalar_live(g: dict) -> None:
    _instalar_janela()
    """Troca gancho_gta/titulo_gta do live_gta.py (chamar com globals() no fim do arquivo)."""
    orig_gancho, orig_titulo = g["gancho_gta"], g["titulo_gta"]
    ultimo: dict = {}

    def gancho_gta(segs, j_ini, j_fim, pico):
        r = gerar(segs, j_ini, j_fim, g["CANAL"]["nome"], "GTA 6")
        if r:
            ultimo["par"] = r
            return r[0]
        ultimo.clear()
        return orig_gancho(segs, j_ini, j_fim, pico)

    def titulo_gta(segs, pico, gancho):
        if ultimo.get("par") and ultimo["par"][0] == gancho:
            tag = g["CANAL"]["nome"].lower().replace(" ", "")
            return f"{ultimo['par'][1]} #{tag} #gta6"[:95]
        return orig_titulo(segs, pico, gancho)

    g["gancho_gta"], g["titulo_gta"] = gancho_gta, titulo_gta

    # 25/11/2026: desabafos e histórias (desabafo.py), além das reações
    try:
        import desabafo
    except ImportError:
        return
    desabafo.instalar_live(g)


def instalar_pipeline(g: dict) -> None:
    """Troca _titulo do cortes/pipeline.py (o gancho é a parte antes do " | ")."""
    _instalar_janela()
    orig = g["_titulo"]

    def _titulo(segs, pico, nome, jogo):
        r = gerar(segs, pico - 25, pico + 20, nome, jogo or "")
        if not r:
            return orig(segs, pico, nome, jogo)
        sufixo = f" | {nome}" + (f" {jogo.title()}" if jogo and len(nome) + len(jogo) < 40 else "")
        return (r[0] + sufixo)[:100]

    g["_titulo"] = _titulo
