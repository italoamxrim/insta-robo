#!/usr/bin/env python3
"""
Robô de postagem do Instagram — Impulso Digital
Publica sozinho os posts da fila (fila.json) na hora marcada, pela API oficial
do Instagram (Instagram API com login do Instagram, host graph.instagram.com).

Uso:
  python3 robo.py --verificar     # testa o token e mostra a conta conectada
  python3 robo.py --simular       # mostra o que seria publicado agora, sem publicar
  python3 robo.py                 # publica o que já passou do horário (use no cron)
  python3 robo.py --renovar-token # renova o token de longa duração (rode 1x por mês)

Configuração (variáveis de ambiente, nunca no código):
  IG_TOKEN    token de acesso de longa duração da conta @impulso.digitalweb
  IG_USER_ID  ID da conta no Instagram (o --verificar mostra)
  IG_API_VER  versão da API (padrão v26.0)

Só usa a biblioteca padrão do Python: não precisa instalar nada.
"""
import json, os, sys, time, urllib.parse, urllib.request, urllib.error
from datetime import datetime, timezone, timedelta

BASE = os.path.dirname(os.path.abspath(__file__))
FILA = os.path.join(BASE, "fila.json")
FEITOS = os.path.join(BASE, "publicados.json")
LOG = os.path.join(BASE, "robo.log")
HOST = "https://graph.instagram.com"
VER = os.environ.get("IG_API_VER", "v26.0")
TOKEN = os.environ.get("IG_TOKEN", "")
USER = os.environ.get("IG_USER_ID", "")
BRT = timezone(timedelta(hours=-3))  # horário de Brasília


def log(msg):
    linha = f"[{datetime.now(BRT):%d/%m %H:%M:%S}] {msg}"
    print(linha)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(linha + "\n")


def api(metodo, caminho, params=None, host=HOST, versao=True):
    params = dict(params or {})
    params["access_token"] = TOKEN
    url = f"{host}/{VER}/{caminho}" if versao else f"{host}/{caminho}"
    dados = None
    if metodo == "GET":
        url += "?" + urllib.parse.urlencode(params)
    else:
        dados = urllib.parse.urlencode(params).encode()
    req = urllib.request.Request(url, data=dados, method=metodo)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        corpo = e.read().decode(errors="replace")
        raise RuntimeError(f"API respondeu {e.code}: {corpo}") from None


def carregar(caminho, padrao):
    if not os.path.exists(caminho):
        return padrao
    with open(caminho, encoding="utf-8") as f:
        return json.load(f)


def salvar(caminho, dados):
    tmp = caminho + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(dados, f, ensure_ascii=False, indent=2)
    os.replace(tmp, caminho)


def quando(item):
    return datetime.fromisoformat(item["quando"]).replace(tzinfo=BRT)


def esperar_container(cid, limite=300):
    """Vídeos e reels precisam ser processados antes de publicar."""
    inicio = time.time()
    while time.time() - inicio < limite:
        st = api("GET", cid, {"fields": "status_code,status"})
        code = st.get("status_code")
        if code == "FINISHED":
            return
        if code in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"processamento falhou: {st}")
        time.sleep(10)
    raise RuntimeError("o Instagram demorou demais para processar o vídeo")


def publicar(item):
    tipo = item.get("tipo", "imagem")
    p = {}
    if item.get("legenda") and tipo != "story":
        p["caption"] = item["legenda"]
    if tipo == "imagem":
        p["image_url"] = item["midia"]
    elif tipo == "reels":
        p.update(media_type="REELS", video_url=item["midia"], share_to_feed="true")
        if item.get("capa_seg") is not None:
            p["thumb_offset"] = str(int(float(item["capa_seg"]) * 1000))
    elif tipo == "story":
        p["media_type"] = "STORIES"
        if item["midia"].lower().endswith((".mp4", ".mov")):
            p["video_url"] = item["midia"]
        else:
            p["image_url"] = item["midia"]
    else:
        raise RuntimeError(f"tipo desconhecido: {tipo}")

    cid = api("POST", f"{USER}/media", p)["id"]
    if tipo in ("reels",) or p.get("video_url"):
        esperar_container(cid)
    else:
        time.sleep(3)
    return api("POST", f"{USER}/media_publish", {"creation_id": cid})["id"]


def rodar(simular=False):
    if not simular and not (TOKEN and USER):
        sys.exit("Configure IG_TOKEN e IG_USER_ID antes (veja o GUIA).")
    fila = carregar(FILA, [])
    feitos = carregar(FEITOS, {})
    agora = datetime.now(BRT)
    pendentes = [i for i in fila if i["id"] not in feitos and quando(i) <= agora]
    if not pendentes:
        prox = sorted([i for i in fila if i["id"] not in feitos], key=quando)
        log("Nada para publicar agora." + (f" Próximo: {prox[0]['id']} em {quando(prox[0]):%d/%m %H:%M}" if prox else " Fila vazia."))
        return
    for item in sorted(pendentes, key=quando)[:3]:  # no máximo 3 por rodada, por segurança
        if simular:
            log(f"[SIMULAÇÃO] publicaria {item['id']} ({item.get('tipo','imagem')}) marcado para {quando(item):%d/%m %H:%M}")
            continue
        try:
            mid = publicar(item)
            feitos[item["id"]] = {"media_id": mid, "publicado_em": datetime.now(BRT).isoformat(timespec="minutes")}
            salvar(FEITOS, feitos)
            log(f"Publicado {item['id']} (media {mid})")
        except Exception as e:  # registra e tenta de novo na próxima rodada
            log(f"ERRO em {item['id']}: {e}")


def verificar():
    eu = api("GET", "me", {"fields": "user_id,username,account_type,media_count"})
    log(f"Conectado como @{eu.get('username')} · tipo {eu.get('account_type')} · {eu.get('media_count')} posts · IG_USER_ID={eu.get('user_id')}")
    if USER:
        lim = api("GET", f"{USER}/content_publishing_limit", {"fields": "quota_usage,config"})
        log(f"Limite de publicação: {lim}")


def renovar():
    r = api("GET", "refresh_access_token", {"grant_type": "ig_refresh_token"}, versao=False)
    dias = int(r.get("expires_in", 0)) // 86400
    log(f"Token renovado. Vale por mais {dias} dias. Atualize a variável IG_TOKEN com o novo valor.")
    print("\nNOVO TOKEN (guarde só no servidor, não compartilhe):\n" + r.get("access_token", ""))


if __name__ == "__main__":
    a = sys.argv[1:]
    if "--verificar" in a:
        verificar()
    elif "--renovar-token" in a:
        renovar()
    else:
        rodar(simular="--simular" in a)
