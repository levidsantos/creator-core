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


def table(data: list[dict], first: str) -> list[dict]:
    lines = []
    for item in data:
        line = {first: item["name"]}
        if "videos" in item:
            line["Vídeos"] = item["videos"]
        for name, label in results.FIELDS.items():
            value = item[name]
            if name == "commission_cents":
                line[label] = br_number(value / 100, 2)
            else:
                line[label] = br_number(value, 1 if value % 1 else 0)
        lines.append(line)
    return lines


def analysis() -> None:
    data = results.rows()
    if not data:
        st.info("Os gráficos aparecem depois que você salvar os números de algum vídeo.")
        return
    metric = st.selectbox("Métrica", list(results.FIELDS), format_func=results.FIELDS.get)
    scale = 100 if metric == "commission_cents" else 1
    st.subheader("Por vídeo")
    st.bar_chart([{"Vídeo": f"#{r['video_id']} {r['title']}", results.FIELDS[metric]: r[metric] / scale}
                  for r in data], x="Vídeo", y=results.FIELDS[metric], horizontal=True)
    st.dataframe(table([dict(r, name=r["title"]) for r in data], "Vídeo"),
                 hide_index=True, width="stretch")

    for group, label in (("format", "Formato"), ("style", "Estilo")):
        groups = results.compare(data, group)
        st.subheader(f"Média por vídeo, por {label.lower()}")
        ranked = sorted(groups, key=lambda g: g[metric], reverse=True)
        if len(ranked) < 2:
            st.caption(f"Para comparar, registre números de vídeos com {label.lower()}s diferentes.")
        elif ranked[0][metric] > ranked[1][metric]:
            st.markdown(f"Maior média de {results.FIELDS[metric].lower()}: **{md(ranked[0]['name'])}**")
            if min(g["videos"] for g in ranked) < 3:
                st.caption("Poucos vídeos ainda: trate como indício, não como conclusão.")
        else:
            st.caption("Empate nesta métrica.")
        st.dataframe(table(ranked, label), hide_index=True, width="stretch")


st.title("Resultados")
show_flash()
st.caption("Os números são digitados por você, a partir do que o TikTok e o Mercado Livre mostram.")
register()
st.divider()
analysis()
