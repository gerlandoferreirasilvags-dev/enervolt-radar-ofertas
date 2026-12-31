import os
import json
import time
import requests

TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN")
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID")

# CONFIGURAÇÕES DO BUSCADOR (Edite do seu jeito!)
PALAVRAS_CHAVE = [
    "multimetro digital",
    "alicate amperimetro",
    "inversor solar",
    "ferramenta eletricista",
    "disjuntor dps",
]
DESCONTO_MINIMO = 10      # % mínima de desconto real
PRECO_MAXIMO = 800.00     # Ignora produtos acima desse valor (em R$)
MAX_POR_EXECUCAO = 5      # Máximo de ofertas enviadas por rodada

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


def buscar_ofertas_ml(keyword):
    url = "https://api.mercadolibre.com/sites/MLB/search"
    params = {
        "q": keyword,
        "limit": 30,
        "condition": "new",
    }
    headers = {
        "User-Agent": "Mozilla/5.0 (compatible; EnervoltRadar/1.0)"
    }
    resp = requests.get(url, params=params, headers=headers, timeout=20)
    resp.raise_for_status()
    return resp.json().get("results", [])


def enviar_telegram(produto, desconto):
    nome = produto.get("title", "Produto sem título")
    preco = float(produto.get("price", 0))
    preco_antigo = produto.get("original_price")
    link = produto.get("permalink", "")
    imagem = produto.get("thumbnail", "").replace("-I.jpg", "-O.jpg")

    bloco_preco = f"💰 Por: <b>R$ {preco:.2f}</b>"
    if preco_antigo and float(preco_antigo) > preco:
        bloco_preco = (
            f"De: <s>R$ {float(preco_antigo):.2f}</s>\n"
            f"💰 Por: <b>R$ {preco:.2f}</b>"
        )

    legenda = (
        f"🔥 <b>OFERTA MERCADO LIVRE (-{desconto}%)</b>\n\n"
        f"📦 <b>{nome}</b>\n"
        f"{bloco_preco}\n\n"
        f"👉 <a href='{link}'>Ver oferta no Mercado Livre</a>"
    )

    url_foto = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendPhoto"
    payload = {
        "chat_id": TELEGRAM_CHAT_ID,
        "photo": imagem,
        "caption": legenda,
        "parse_mode": "HTML",
    }
    resp = requests.post(url_foto, data=payload, timeout=20)
    if resp.status_code != 200:
        url_msg = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
        requests.post(
            url_msg,
            data={
                "chat_id": TELEGRAM_CHAT_ID,
                "text": legenda,
                "parse_mode": "HTML",
                "disable_web_page_preview": False,
            },
            timeout=20,
        )


def main():
    if not all([TELEGRAM_TOKEN, TELEGRAM_CHAT_ID]):
        raise ValueError("Faltam TELEGRAM_TOKEN ou TELEGRAM_CHAT_ID nos Secrets.")

    historico = carregar_historico()
    enviados = 0

    for termo in PALAVRAS_CHAVE:
        if enviados >= MAX_POR_EXECUCAO:
            break

        print(f"Buscando no Mercado Livre por: {termo}...")
        produtos = buscar_ofertas_ml(termo)

        for p in produtos:
            if enviados >= MAX_POR_EXECUCAO:
                break

            item_id = str(p.get("id"))
            preco = float(p.get("price") or 0)
            preco_antigo = p.get("original_price")

            if item_id in historico or preco <= 0 or preco > PRECO_MAXIMO:
                continue
            if not preco_antigo or float(preco_antigo) <= preco:
                continue

            desconto = int(round((1 - (preco / float(preco_antigo))) * 100))
            if desconto < DESCONTO_MINIMO:
                continue

            enviar_telegram(p, desconto)
            historico.append(item_id)
            enviados += 1
            time.sleep(2)

    salvar_historico(historico)
    print(f"Finalizado! Ofertas enviadas nesta rodada: {enviados}")


if __name__ == "__main__":
    main()
