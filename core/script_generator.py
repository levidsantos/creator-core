"""Roteiros por modelos de texto, sem IA.

Regra: nada sobre um produto é escrito se não vier do cadastro.
Os modelos não elogiam nem prometem resultados.
"""
import random

from core.product_manager import format_price

INTROS = {
    "lista": ["{titulo}. Vem ver a lista.", "{titulo}. Separei {quantos} para te mostrar.",
              "{titulo}. Olha só o que entrou na seleção."],
    "destaque": ["{titulo}. Hoje o foco é um só.", "{titulo}. Vamos olhar de perto.",
                 "{titulo}. Dá uma olhada nos detalhes."],
    "setup": ["{titulo}. Bora montar esse setup.", "{titulo}. Peça por peça, olha a seleção.",
              "{titulo}. Se você está montando seu espaço, vem ver."],
}
FIRST = ["Começando: {nome}.", "O primeiro é: {nome}.", "Para abrir: {nome}."]
MIDDLE = ["Próximo: {nome}.", "Agora: {nome}.", "Seguindo a lista: {nome}."]
LAST = ["Para fechar: {nome}.", "Por último: {nome}.", "Fechando a lista: {nome}."]
ONLY = ["Este é: {nome}.", "O escolhido: {nome}.", "Apresentando: {nome}."]
CLOSINGS = ["Essa foi a seleção.", "E é isso.", "Agora me conta: o que você achou?",
            "Qual desses você usaria?"]
ONE_CLOSINGS = ["E é isso.", "Agora me conta: o que você achou?", "Você usaria esse?"]
CTAS = ["O link está na bio.", "Para ver o preço atualizado, acesse o link na bio.",
        "Se quiser conferir, o link está na bio."]
DISCLOSURE = " É link de afiliado: posso ganhar comissão pela compra."


def _sentence(text: str) -> str:
    text = " ".join(text.split()).strip(" -•*;,")
    return text if not text or text[-1] in ".!?" else text + "."


def _product_text(product: dict, opening: str, with_price: bool) -> str:
    parts = [opening.format(nome=product["name"])]
    if product["description"]:
        parts.append(_sentence(product["description"]))
    parts += [_sentence(line) for line in product["features"].splitlines()]
    if with_price and product["price_cents"] is not None:
        parts.append(f"No momento do cadastro, custava R$ {format_price(product['price_cents'])}.")
    return " ".join(p for p in parts if p)


def generate(project: dict, products: list[dict], seed: int = 0, with_price: bool = False,
             affiliate: bool = True) -> list[dict]:
    """Devolve as cenas. A mesma semente gera sempre o mesmo texto."""
    if not products:
        raise ValueError("Adicione pelo menos um produto ao projeto.")
    total = len(products)

    def pick(options: list[str], offset: int = 0) -> str:
        start = random.Random(f"{seed}-{options[0]}").randrange(len(options))
        return options[(start + offset) % len(options)]

    quantos = "1 item" if total == 1 else f"{total} itens"
    title = project["title"].rstrip(" .!?:")
    intro = pick(INTROS[project["format"]]).format(titulo=title, quantos=quantos)
    scenes = [("intro", "Introdução", None, intro)]

    for index, product in enumerate(products):
        if total == 1:
            opening = pick(ONLY)
        elif index == 0:
            opening = pick(FIRST)
        elif index == total - 1:
            opening = pick(LAST)
        else:
            opening = pick(MIDDLE, index - 1)
        scenes.append((f"product-{product['id']}", product["name"], product["id"],
                       _product_text(product, opening, with_price)))

    scenes.append(("closing", "Encerramento", None, pick(ONE_CLOSINGS if total == 1 else CLOSINGS)))
    scenes.append(("cta", "Chamada para ação", None, pick(CTAS) + (DISCLOSURE if affiliate else "")))
    return [{"key": k, "label": label, "product_id": pid, "text": text, "auto": text}
            for k, label, pid, text in scenes]


def is_edited(scene: dict) -> bool:
    return scene["text"] != scene["auto"]


def merge(saved: list[dict], fresh: list[dict]) -> list[dict]:
    """Atualiza o roteiro (ordem, produtos, cadastro) sem perder frases editadas."""
    edited = {s["key"]: s["text"] for s in saved if is_edited(s)}
    return [dict(s, text=edited.get(s["key"], s["text"])) for s in fresh]


def as_text(scenes: list[dict]) -> str:
    return "\n\n".join(f"[{s['label']}]\n{s['text']}" for s in scenes) + "\n"
