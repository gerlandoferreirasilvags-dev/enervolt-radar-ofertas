import os
import json
import time
import re
import html
import xml.etree.ElementTree as ET
import requests

TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN")
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID")

# ==========================================================
# CONFIGURAÇÕES DO BUSCADOR
# ==========================================================
# Deixe [] para receber tudo o que aparecer nos feeds abaixo.
PALAVRAS_CHAVE = []
MAX_POR_EXECUCAO = 6

FEEDS = [
    ("Eletrodomésticos", "https://news.google.com/rss/search?q=promo%C3%A7%C3%A3o+eletrodom%C3%A9sticos+OR+air+fryer+OR+geladeira+OR+lavadora+OR+micro-ondas&hl=pt-BR&gl=BR&ceid=BR:pt-419"),
    ("Utensílios e Casa", "https://news.google.com/rss/search?q=oferta+utens%C3%ADlios+cozinha+OR+panelas+OR+liquidificador+OR+cafeteira&hl=pt-BR&gl=BR&ceid=BR:pt-419"),
    ("Ferramentas e Elétrica", "https://news.google.com/rss/search?q=promo%C3%A7%C3%A3o+ferramentas+OR+parafusadeira+OR+furadeira+OR+mult%C3%ADmetro+OR+solar&hl=pt-BR&gl=BR&ceid=BR:pt-419"),
    ("Ofertas Gerais", "https://news.google.com/rss/search?q=melhores+ofertas+do+dia+amazon+OR+mercado+livre+OR+shopee+OR+magalu&hl=pt-BR&gl=BR&ceid=BR:pt-419"),
]

HISTORICO_ARQUIVO = "historico.json"


def carregar_historico():
    if os.path.exists(HISTORICO_ARQUIVO):
        try:
            with open(HISTORICO_ARQUIVO, "r", encoding="utf-8") as f:
                dados = json.load(f)
                return dados if isinstance(dados, list) else []
        except Exception as e:
            print(f"Aviso ao ler historico.json ({e}). Recriando lista vazia.")
    return []


def salvar_historico(historico):
    historico = historico[-500:]
    with open(HISTORICO_ARQUIVO, "w", encoding="utf-8") as f:
        json.dump(historico, f, indent=2, ensure_ascii=False)


def limpar_texto(texto):
    if not texto:
        return ""
    sem_tags = re.sub(r"<[^>]+>", " ", texto)
    decodificado = html.unescape(sem_tags)
    return re.sub(r"\s+", " ", decodificado).strip()


def escapar_html_telegram(texto):
    return html.escape(texto, quote=False)


def buscar_ofertas_feed(categoria, url):
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/122.0.0.0 Safari/537.36"
        ),
        "Accept": "application/rss+xml, application/xml, text/xml;q=0.9, */*;q=0.8",
    }
    resp = requests.get(url, headers=headers, timeout=20)
    resp.raise_for_status()

    root = ET.fromstring(resp.content)
    ofertas = []

    for item in root.findall(".//item"):
        titulo = limpar_texto(item.findtext("title") or "")
        link = (item.findtext("link") or "").strip()
        desc = limpar_texto(item.findtext("description") or "")
        guid = (item.findtext("guid") or link or titulo).strip()

        if titulo and link:
            ofertas.append({
                "id": guid,
                "categoria": categoria,
                "titulo": titulo,
                "link": link,
                "desc": desc[:220],
            })

    return ofertas


def enviar_telegram(oferta):
    titulo_seguro = escapar_html_telegram(oferta["titulo"])
    categoria_segura = escapar_html_telegram(oferta["categoria"])
    desc_segura = escapar_html_telegram(oferta["desc"])
    link_seguro = oferta["link"]

    mensagem = (
        f"🔥 <b>NOVA OFERTA • {categoria_segura}</b>\n\n"
        f"📦 <b>{titulo_seguro}</b>\n"
    )
    if desc_segura and desc_segura != titulo_seguro:
        mensagem += f"\n📝 {desc_segura}\n"
    mensagem += f"\n👉 <a href=\"{link_seguro}\">Abrir oferta</a>"

    url_msg = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    payload = {
        "chat_id": TELEGRAM_CHAT_ID,
        "text": mensagem,
        "parse_mode": "HTML",
        "disable_web_page_preview": False,
    }
    resp = requests.post(url_msg, data=payload, timeout=20)
    if resp.status_code != 200:
        print(f"Erro Telegram ({resp.status_code}): {resp.text}")
        resp.raise_for_status()


def main():
    if not all([TELEGRAM_TOKEN, TELEGRAM_CHAT_ID]):
        raise ValueError("Faltam TELEGRAM_TOKEN ou TELEGRAM_CHAT_ID nos Secrets.")

    historico = carregar_historico()
    enviados = 0
    total_encontradas = 0

    for categoria, feed_url in FEEDS:
        if enviados >= MAX_POR_EXECUCAO:
            break

        print(f"Lendo feed [{categoria}]...")
        try:
            ofertas = buscar_ofertas_feed(categoria, feed_url)
        except Exception as e:
            print(f"Erro ao ler [{categoria}]: {e}")
            continue

        print(f"Ofertas encontradas em [{categoria}]: {len(ofertas)}")
        total_encontradas += len(ofertas)

        for o in ofertas:
            if enviados >= MAX_POR_EXECUCAO:
                break

            if o["id"] in historico:
                continue

            if PALAVRAS_CHAVE:
                texto_busca = f"{o['titulo']} {o['desc']}".lower()
                if not any(p.lower() in texto_busca for p in PALAVRAS_CHAVE):
                    continue

            try:
                enviar_telegram(o)
                historico.append(o["id"])
                enviados += 1
                print(f"Enviada ({enviados}/{MAX_POR_EXECUCAO}): {o['titulo'][:60]}")
                time.sleep(2)
            except Exception as e:
                print(f"Falha ao enviar oferta '{o['titulo'][:40]}': {e}")

    salvar_historico(historico)
    print(f"Finalizado! Encontradas: {total_encontradas} | Enviadas nesta rodada: {enviados}")


if __name__ == "__main__":
    main()
