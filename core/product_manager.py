"""Regras de produtos: validação, cadastro, busca, imagens e CSV."""
import csv
import io
import json
import re
import shutil
import unicodedata
import uuid
from pathlib import Path

from PIL import Image, UnidentifiedImageError

from core import config, narration
from core.database import connect

TEXT_FIELDS = ("name", "category", "subcategory", "description", "features",
               "affiliate_link", "tags", "notes")
CSV_COLUMNS = {
    "nome": "name", "categoria": "category", "subcategoria": "subcategory",
    "descricao": "description", "caracteristicas": "features", "preco": "price_cents",
    "link_afiliado": "affiliate_link", "tags": "tags", "observacoes": "notes",
    "ativo": "active", "data_cadastro": "created_at",
}
IMAGE_FORMATS = {"PNG": ".png", "JPEG": ".jpg", "WEBP": ".webp"}


def fold(text: str) -> str:
    """Minúsculas e sem acentos, para buscar 'cadeira ergonomica'."""
    normal = unicodedata.normalize("NFKD", text.casefold())
    return "".join(c for c in normal if not unicodedata.combining(c))


def parse_price(text: str) -> int | None:
    """Converte '1.299,90', '1299.90' ou 'R$ 99' em centavos. Vazio vira None."""
    value = text.replace("R$", "").replace("\xa0", "").replace(" ", "")
    if not value:
        return None
    if re.fullmatch(r"\d{1,3}(\.\d{3})+(,\d{1,2})?", value) or "," in value:
        value = value.replace(".", "").replace(",", ".")
    if not re.fullmatch(r"\d+(\.\d{1,2})?", value):
        raise ValueError(f"Preço inválido: '{text}'. Use, por exemplo, 1.299,90.")
    whole, _, cents = value.partition(".")
    return int(whole) * 100 + int(cents.ljust(2, "0") or 0)


def format_price(cents: int | None) -> str:
    if cents is None:
        return ""
    return f"{cents // 100:,}".replace(",", ".") + f",{cents % 100:02d}"


def split_tags(text: str) -> list[str]:
    tags: dict[str, str] = {}
    for tag in text.split(","):
        if tag.strip():
            tags.setdefault(fold(tag.strip()), tag.strip())
    return list(tags.values())


def clean(data: dict) -> dict:
    product = {field: (data.get(field) or "").strip() for field in TEXT_FIELDS}
    if not product["name"]:
        raise ValueError("Informe o nome do produto.")
    link = product["affiliate_link"]
    if link and not re.match(r"https?://\S+$", link):
        raise ValueError("O link deve começar com http:// ou https:// e não ter espaços.")
    product["tags"] = ", ".join(split_tags(product["tags"]))
    product["price_cents"] = parse_price(data.get("price") or "")
    product["active"] = int(bool(data.get("active", True)))
    return product


def _insert(conn, product: dict) -> int:
    columns = ", ".join(product)
    marks = ", ".join("?" for _ in product)
    cursor = conn.execute(f"INSERT INTO products ({columns}) VALUES ({marks})", list(product.values()))
    return cursor.lastrowid


def create_product(data: dict) -> int:
    product = clean(data)
    with connect() as conn:
        return _insert(conn, product)


def update_product(product_id: int, data: dict) -> None:
    product = clean(data)
    changes = ", ".join(f"{column} = ?" for column in product)
    with connect() as conn:
        conn.execute(f"UPDATE products SET {changes} WHERE id = ?", [*product.values(), product_id])


def _forget_scenes(conn, key: str) -> list[int]:
    """Tira dos roteiros as falas do produto. O número dele pode ser reaproveitado
    pelo próximo cadastro, que não pode herdar texto nem gravação."""
    rows = conn.execute("SELECT id, script FROM projects WHERE script <> ''").fetchall()
    for row in rows:
        try:
            scenes = json.loads(row["script"])
        except json.JSONDecodeError:
            continue
        kept = [s for s in scenes if s["key"] != key]
        if len(kept) < len(scenes):
            conn.execute("UPDATE projects SET script = ? WHERE id = ?",
                         (json.dumps(kept, ensure_ascii=False), row["id"]))
    return [r["id"] for r in conn.execute("SELECT id FROM projects")]


def delete_product(product_id: int) -> None:
    key = f"product-{product_id}"
    with connect() as conn:
        conn.execute("DELETE FROM products WHERE id = ?", (product_id,))
        projects = _forget_scenes(conn, key)
    for project_id in projects:
        narration.delete(project_id, key)
    shutil.rmtree(image_dir(product_id), ignore_errors=True)


def get_product(product_id: int) -> dict | None:
    with connect() as conn:
        row = conn.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
    return dict(row) if row else None


def list_products(search: str = "", category: str | None = None, tags: list[str] | None = None,
                  active: bool | None = None) -> list[dict]:
    with connect() as conn:
        products = [dict(r) for r in conn.execute("SELECT * FROM products")]
    words = fold(search).split()
    wanted = {fold(t) for t in tags or []}
    result = []
    for p in products:
        text = fold(" ".join(p[f] for f in ("name", "category", "subcategory", "description",
                                             "features", "tags")))
        if (all(w in text for w in words)
                and (category is None or p["category"] == category)
                and wanted <= {fold(t) for t in split_tags(p["tags"])}
                and (active is None or bool(p["active"]) == active)):
            result.append(p)
    return sorted(result, key=lambda p: fold(p["name"]))


def distinct_values(column: str) -> list[str]:
    assert column in ("category", "subcategory")
    return sorted({p[column] for p in list_products() if p[column]}, key=fold)


def all_tags() -> list[str]:
    return sorted(split_tags(",".join(p["tags"] for p in list_products())), key=fold)


# ---------- imagens ----------

def image_dir(product_id: int) -> Path:
    return config.DATA_DIR / "products" / str(product_id)


def check_image(content: bytes, label: str = "arquivo") -> str:
    """Devolve a extensão correta ou explica por que o arquivo não serve."""
    try:
        with Image.open(io.BytesIO(content)) as image:
            image_format = image.format
            image.load()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
        raise ValueError(f"'{label}' não é uma imagem válida.") from None
    if image_format not in IMAGE_FORMATS:
        raise ValueError(f"'{label}': use PNG, JPG ou WEBP.")
    return IMAGE_FORMATS[image_format]


def add_image(product_id: int, content: bytes, label: str = "arquivo") -> None:
    name = uuid.uuid4().hex + check_image(content, label)
    folder = image_dir(product_id)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / name).write_bytes(content)
    with connect() as conn:
        conn.execute("INSERT INTO product_images (product_id, file_name) VALUES (?, ?)", (product_id, name))


def list_images(product_id: int) -> list[tuple[int, Path]]:
    with connect() as conn:
        rows = conn.execute("SELECT id, file_name FROM product_images WHERE product_id = ? ORDER BY id",
                            (product_id,)).fetchall()
    return [(r["id"], image_dir(product_id) / r["file_name"]) for r in rows
            if (image_dir(product_id) / r["file_name"]).exists()]


def delete_image(image_id: int) -> None:
    with connect() as conn:
        row = conn.execute("SELECT product_id, file_name FROM product_images WHERE id = ?",
                           (image_id,)).fetchone()
        conn.execute("DELETE FROM product_images WHERE id = ?", (image_id,))
    if row:
        (image_dir(row["product_id"]) / row["file_name"]).unlink(missing_ok=True)


# ---------- CSV ----------

def export_csv(products: list[dict] | None = None) -> bytes:
    """CSV com ';' e BOM, que o Excel em português abre direito."""
    output = io.StringIO()
    writer = csv.writer(output, delimiter=";")
    writer.writerow(CSV_COLUMNS)
    for p in list_products() if products is None else products:
        row = dict(p, price_cents=format_price(p["price_cents"]), active="sim" if p["active"] else "não")
        writer.writerow([row[field] for field in CSV_COLUMNS.values()])
    return output.getvalue().encode("utf-8-sig")


def import_csv(content: bytes) -> tuple[int, int]:
    """Importa tudo ou nada. Devolve (importados, repetidos ignorados)."""
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = content.decode("cp1252", errors="replace")
    header = text.split("\n", 1)[0]
    delimiter = ";" if header.count(";") >= header.count(",") else ","
    try:
        rows = list(csv.reader(io.StringIO(text, newline=""), delimiter=delimiter))
    except csv.Error as error:
        raise ValueError(f"Não foi possível ler o CSV: {error}") from None
    reader = csv.DictReader(io.StringIO(text, newline=""), delimiter=delimiter)
    names = [fold(n or "").strip() for n in reader.fieldnames or []]
    if "nome" not in names:
        raise ValueError("O CSV precisa de uma coluna chamada 'nome'.")
    reader.fieldnames = names

    products, errors = [], []
    for row in reader:
        data = {field: row.get(column) or "" for column, field in CSV_COLUMNS.items()}
        if not any(v.strip() for v in data.values()):
            continue
        data["price"] = data["price_cents"]
        data["active"] = fold(data["active"]).strip() not in ("nao", "0", "false", "inativo")
        try:
            products.append(clean(data))
        except ValueError as error:
            errors.append(f"Linha {reader.line_num}: {error}")
    if errors:
        raise ValueError("Nada foi importado.\n" + "\n".join(errors[:10]))

    imported = skipped = 0
    with connect() as conn:
        seen = {(r["name"], r["affiliate_link"]) for r in
                conn.execute("SELECT name, affiliate_link FROM products")}
        for product in products:
            key = (product["name"], product["affiliate_link"])
            if key in seen:
                skipped += 1
                continue
            seen.add(key)
            _insert(conn, product)
            imported += 1
    return imported, skipped
