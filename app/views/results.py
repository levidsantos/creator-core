import altair as alt
import streamlit as st

from core import results
from ui import flash, md, show_flash


def br_number(value: float, decimals: int = 0) -> str:
    text = f"{value:,.{decimals}f}"
    return text.replace(",", "_").replace(".", ",").replace("_", ".")


def register() -> None:
    videos = {v["id"]: v for v in results.candidates()}
    if not videos:
        st.info("Marque um vídeo como publicado (no Calendário ou na Biblioteca) para registrar os números.")
        return
    vid = st.selectbox(
        "Vídeo", list(videos),
        format_func=lambda i: f"{videos[i]['title']} · {videos[i]['published_at'] or 'sem data'} (#{i})")
    values = results.get(vid)
    with st.form(f"metrics_{vid}"):
        columns = st.columns(3)
        typed = {}
        for index, (name, label) in enumerate(results.FIELDS.items()):
            column = columns[index % 3]
            if name == "commission_cents":
                amount = column.number_input(label, 0.0, value=values[name] / 100, step=1.0,
                                             format="%.2f", key=f"{name}_{vid}")
                typed[name] = round(amount * 100)
            else:
                typed[name] = column.number_input(label, 0, value=values[name], step=1,
                                                  key=f"{name}_{vid}")
        if st.form_submit_button("Salvar números", type="primary"):
            results.save(vid, typed)
            flash("Números salvos.")
            st.rerun()
    st.caption("Digite os totais atuais; eles substituem os anteriores deste vídeo.")
    if any(values.values()) and st.button("Apagar os números deste vídeo"):
        results.delete(vid)
        for name in results.FIELDS:
            st.session_state.pop(f"{name}_{vid}", None)
        flash("Números apagados.")
        st.rerun()


def short(text: str, size: int = 40) -> str:
    return text if len(text) <= size else text[: size - 1].rstrip() + "…"


def show(name: str, value: float) -> str:
    if name == "commission_cents":
        return "R$ " + br_number(value / 100, 2)
    return br_number(value, 1 if value % 1 else 0)


def percent(value: float | None) -> str:
    return "—" if value is None else br_number(value, 1) + "%"


def table(data: list[dict], first: str) -> None:
    lines = []
    for item in data:
        line = {first: short(item["name"])}
        if "videos" in item:
            line["Vídeos"] = item["videos"]
        line.update({label: show(name, item[name]) for name, label in results.FIELDS.items()})
        lines.append(line)
    st.dataframe(lines, hide_index=True, width="stretch")


def chart(labels: list[str], data: list[dict], metric: str, axis: str) -> None:
    """Barras deitadas, com os nomes inteiros."""
    scale = 100 if metric == "commission_cents" else 1
    column = results.FIELDS[metric]
    values = [{axis: label, column: item[metric] / scale} for label, item in zip(labels, data)]
    bars = alt.Chart(alt.Data(values=values)).mark_bar(color="#1565d8").encode(
        x=alt.X(f"{column}:Q"),
        y=alt.Y(f"{axis}:N", sort=None, title=None, axis=alt.Axis(labelLimit=260)))
    st.altair_chart(bars.properties(height=alt.Step(34)), width="stretch")


def metric_picker(key: str) -> str:
    return st.selectbox("Métrica", list(results.FIELDS), format_func=results.FIELDS.get, key=key)


def cards(items: list[tuple[str, str, str | None]]) -> None:
    for column, (label, value, hint) in zip(st.columns(len(items)), items):
        column.metric(label, value, help=hint, border=True)


def overview(data: list[dict]) -> None:
    total = results.totals(data)
    st.caption(f"Soma de {len(data)} vídeo(s) com números registrados.")
    cards([(results.FIELDS[n].replace(" (R$)", ""), show(n, total[n]), None)
           for n in ("views", "clicks", "sales", "commission_cents")])
    interactions = total["likes"] + total["comments"] + total["shares"]
    cards([
        ("Cliques por visualização", percent(results.rate(total["clicks"], total["views"])),
         "Quantos, de quem viu, clicaram no link."),
        ("Vendas por clique", percent(results.rate(total["sales"], total["clicks"])),
         "Quantos, de quem clicou, compraram."),
        ("Engajamento", percent(results.rate(interactions, total["views"])),
         "Curtidas, comentários e compartilhamentos divididos pelas visualizações."),
    ])
    st.caption(f"{show('likes', total['likes'])} curtidas · {show('comments', total['comments'])} "
               f"comentários · {show('shares', total['shares'])} compartilhamentos")
    st.subheader("Por vídeo")
    if len(data) > 1:  # uma barra sozinha não compara nada
        metric = metric_picker("metric_videos")
        chart([f"#{r['video_id']} {short(r['title'], 24)}" for r in data], data, metric, "Vídeo")
    table([dict(r, name=r["title"]) for r in data], "Vídeo")


def compare(data: list[dict]) -> None:
    label = st.segmented_control("Comparar por", ["Formato", "Estilo"], default="Formato",
                                 key="compare_by") or "Formato"
    groups = results.compare(data, "format" if label == "Formato" else "style")
    if len(groups) < 2:
        st.info(f"Para comparar, registre números de vídeos com {label.lower()}s diferentes.")
        return
    metric = metric_picker("metric_groups")
    ranked = sorted(groups, key=lambda g: g[metric], reverse=True)
    if ranked[0][metric] > ranked[1][metric]:
        st.markdown(f"Maior média de {results.FIELDS[metric].lower()}: **{md(ranked[0]['name'])}**")
    else:
        st.markdown("Empate nesta métrica.")
    if min(g["videos"] for g in ranked) < 3:
        st.caption("Poucos vídeos ainda: trate como indício, não como conclusão.")
    chart([g["name"] for g in ranked], ranked, metric, label)
    st.caption("Médias por vídeo:")
    table(ranked, label)


st.title("Resultados")
show_flash()
tab = st.segmented_control("Seção", ["Visão geral", "Comparar", "Registrar"], default="Visão geral",
                           key="results_tab", label_visibility="collapsed") or "Visão geral"
if tab == "Registrar":
    st.caption("Os números são digitados por você, a partir do que a rede social e o programa de afiliados mostram.")
    register()
elif not (data := results.rows()):
    st.info("Ainda não há números. Salve os de algum vídeo na seção Registrar.")
elif tab == "Visão geral":
    overview(data)
else:
    compare(data)
