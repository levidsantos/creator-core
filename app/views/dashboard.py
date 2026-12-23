import streamlit as st

from core.dashboard import get_counts, get_history, get_metrics

STATUS = {
    "aguardando_revisao": "Aguardando revisão",
    "aprovado": "Aprovado",
    "pronto": "Pronto para publicação",
    "publicado": "Publicado",
    "recusado": "Recusado",
}


def number(value: int) -> str:
    return f"{value:,}".replace(",", ".")


def money(cents: int) -> str:
    text = f"{cents / 100:,.2f}"
    return "R$ " + text.replace(",", "_").replace(".", ",").replace("_", ".")


def cards(items: list[tuple[str, str]], per_row: int) -> None:
    for start in range(0, len(items), per_row):
        columns = st.columns(per_row)
        for column, (label, value) in zip(columns, items[start : start + per_row]):
            column.metric(label, value, border=True)


st.title("Dashboard")

counts = get_counts()
cards(
    [
        ("Produtos", number(counts["products"])),
        ("Vídeos produzidos", number(counts["videos"])),
        ("Projetos em andamento", number(counts["projects"])),
        ("Aguardando revisão", number(counts["review"])),
        ("Prontos para publicar", number(counts["ready"])),
    ],
    per_row=3,
)

st.subheader("Histórico de produção")
history = get_history()
if history:
    st.dataframe(
        [
            {"Projeto": h["title"], "Status": STATUS[h["status"]], "Criado em": h["created_at"]}
            for h in history
        ],
        hide_index=True,
        width="stretch",
    )
else:
    st.caption("Nenhum vídeo ainda. O histórico aparece aqui depois da primeira renderização.")

st.subheader("Desempenho")
st.caption("Soma dos números que você registrar manualmente (tela Resultados, Fase 5).")
m = get_metrics()
cards(
    [
        ("Visualizações", number(m["views"])),
        ("Curtidas", number(m["likes"])),
        ("Comentários", number(m["comments"])),
        ("Compartilhamentos", number(m["shares"])),
        ("Cliques", number(m["clicks"])),
        ("Vendas", number(m["sales"])),
        ("Comissões", money(m["commission_cents"])),
    ],
    per_row=4,
)
