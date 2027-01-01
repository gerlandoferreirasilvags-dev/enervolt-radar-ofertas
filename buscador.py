import os
import json
import time
import re
import xml.etree.ElementTree as ET
import requests

TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN")
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID")

# ==========================================================
# CONFIGURAÇÕES DO BUSCADOR (Edite do seu jeito!)
# ==========================================================
# Deixe vazio [] para receber TODAS as ofertas novas do feed,
# ou coloque palavras para filtrar (ex.: ["multimetro", "parafusadeira", "inversor", "solar", "ferramenta"])
PALAVRAS_CHAVE = []
MAX_POR_EXECUCAO = 5

FEEDS = [
    "https://gatry.com/feed",
]

HISTORICO_ARQUIVO = "historico.json"


def carregar_historico():
    if os.path.exists(HISTORICO_ARQUIVO):
        with open(HISTORICO_ARQUIVO, "r", encoding="utf-8") as f:
            return json.load(f)
    return []


def salvar_historico(historico):
    historico = historico[-500:]
    with open(HISTORICO_ARQUIVO, "w", encoding="utf-8") as f:
        json.dump(historico, f, indent=2)


def limpar_html(texto):
    if not texto:
        return ""
    return re.sub(r"<[^>]+>", "", texto).strip()


def buscar_ofertas_feed(url):
    headers = {
        "User-Agent": "Mozilla/5.0 (compatible; EnervoltRadar/1.0)"
    }
    resp = requests.get(url, headers=headers, timeout=20)
    resp.raise_for_status()

    root = ET.fromstring(resp.content)
    ofertas = []
    for item in root.findall(".//item"):
        titulo = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        desc = limpar_html(item.findtext("description") or "")
        guid = (item.findtext("guid") or link or titulo).strip()

        ofertas.append({
            "id": guid,
            "titulo": titulo,
            "link": link,
            "desc": desc[:250],
        })
    return ofertas


def enviar_telegram(oferta):
    mensagem = (
        f"🔥 <b>NOVA OFERTA ENCONTRADA</b>\n\n"
        f"📦 <b>{oferta['titulo']}</b>\n"
    )
    if oferta["desc"]:
        mensagem += f"\n📝 {oferta['desc']}\n"
    mensagem += f"\n👉 <a href='{oferta['link']}'>Ver oferta</a>"

    url_msg = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    payload = {
        "chat_id": TELEGRAM_CHAT_ID,
        "text": mensagem,
        "parse_mode": "HTML",
        "disable_web_page_preview": False,
    }
    resp = requests.post(url_msg, data=payload, timeout=20)
    resp.raise_for_status()


def main():
    if not all([TELEGRAM_TOKEN, TELEGRAM_CHAT_ID]):
        raise ValueError("Faltam TELEGRAM_TOKEN ou TELEGRAM_CHAT_ID nos Secrets.")

    historico = carregar_historico()
    enviados = 0

    for feed_url in FEEDS:
        if enviados >= MAX_POR_EXECUCAO:
            break

        print(f"Lendo feed: {feed_url}...")
        ofertas = buscar_ofertas_feed(feed_url)

        for o in ofertas:
            if enviados >= MAX_POR_EXECUCAO:
                break

            if o["id"] in historico:
                continue

            if PALAVRAS_CHAVE:
                texto_busca = f"{o['titulo']} {o['desc']}".lower()
                if not any(p.lower() in texto_busca for p in PALAVRAS_CHAVE):
                    continue

            enviar_telegram(o)
            historico.append(o["id"])
            enviados += 1
            time.sleep(2)

    salvar_historico(historico)
    print(f"Finalizado! Ofertas enviadas nesta rodada: {enviados}")


if __name__ == "__main__":
    main()
