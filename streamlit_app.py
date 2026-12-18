"""Interface Streamlit independente, usando os mesmos serviços da FastAPI."""
import pandas as pd
import streamlit as st
from app import analytics as a
from app.data import DEMO_ID, load_match, actual_source, DataUnavailable
from app.llm import configured, generate_text, LLMUnavailable
from app.agent import ask_agent

st.set_page_config(page_title="Futebol Data-Driven", page_icon="⚽", layout="wide")
st.title("⚽ Futebol Data-Driven")
st.caption("Análise de partidas • StatsBomb Open Data")
with st.sidebar:
    st.header("Partida")
    match_id = st.number_input("ID da partida", min_value=1, value=DEMO_ID, step=1, key="match_id")
    source = st.radio("Fonte dos eventos", ["snapshot", "online"], format_func=lambda x: "Amostra real local (ID 3869685)" if x == "snapshot" else "StatsBombPy online")
    if st.button("Carregar partida", type="primary", key="load"):
        st.session_state["selection"] = (int(match_id), source)
        st.session_state["chat"] = []
        st.session_state["generated"] = {}
    st.caption("Para outros IDs, a consulta é feita online. Dados da demonstração: StatsBomb.")
    st.divider()
    ready = configured()
    if ready:
        st.success("Chave LLM configurada")
    else:
        st.info("Sem chave LLM: textos em modo demonstrativo; agente requer configuração no .env.")
    mode = st.radio("Geração de textos", ["auto", "llm", "demo"], format_func=lambda x: {"auto":"Automático", "llm":"LLM obrigatório", "demo":"Demonstração determinística"}[x])

if "selection" not in st.session_state:
    st.session_state["selection"] = (DEMO_ID, "snapshot")
if "chat" not in st.session_state:
    st.session_state["chat"] = []
if "generated" not in st.session_state:
    st.session_state["generated"] = {}
current_id, current_source = st.session_state["selection"]
try:
    with st.spinner("Carregando eventos..."):
        events = load_match(current_id, current_source)
    scoreboard = a.score(events)
except (DataUnavailable, ValueError) as exc:
    st.error(str(exc))
    st.stop()

teams = list(scoreboard["placar"].items())
st.subheader(f'{teams[0][0]}  {teams[0][1]} × {teams[1][1]}  {teams[1][0]}')
if scoreboard["disputa_penaltis"]:
    p = scoreboard["disputa_penaltis"]
    st.caption(f'Disputa por pênaltis: {teams[0][0]} {p[teams[0][0]]} × {p[teams[1][0]]} {teams[1][0]}')
st.caption(f"Partida {current_id} | {actual_source(current_id, current_source)}")
c1,c2,c3,c4=st.columns(4)
c1.metric("Eventos brutos", len(events))
c2.metric("Gols no jogo", len(a.query_events(events,"gols")))
c3.metric("Assistências", len(a.query_events(events,"assistencias")))
c4.metric("Cartões", len(a.query_events(events,"cartoes")))
tabs = st.tabs(["Resumo e narrativa", "Eventos", "Perfil", "Comparação", "Agente ReAct"])
players = a.roster(events)
player_ids = sorted(players, key=lambda p: players[p]["nome"])
def player_label(pid):
    return f'{players[pid]["nome"]} · {players[pid]["equipe"]} ({pid})'

with tabs[0]:
    st.subheader("Textos da partida")
    style = st.selectbox("Estilo de narração", ["formal", "humoristico", "tecnico"], format_func=lambda x: {"formal":"Formal","humoristico":"Humorístico","tecnico":"Técnico"}[x], key="style")
    b1,b2 = st.columns(2)
    for container, label, narrative, selected_style in [(b1,"Gerar resumo",False,"formal"),(b2,"Gerar narrativa",True,style)]:
        key = ("narrativa" if narrative else "resumo", mode, selected_style)
        with container:
            if st.button(label, key=label, use_container_width=True):
                try:
                    with st.spinner("Gerando texto..."):
                        st.session_state["generated"][key] = generate_text(events, selected_style, narrative, mode)
                except LLMUnavailable as exc:
                    st.error(str(exc))
            if key in st.session_state["generated"]:
                result = st.session_state["generated"][key]
                st.caption("LLM: " + str(result["modelo"]) if result["origem"]=="llm" else "Demonstração determinística (não gerada por LLM)")
                st.write(result["texto"])

with tabs[1]:
    st.subheader("Explorador de eventos")
    col1,col2 = st.columns(2)
    category = col1.selectbox("Tipo de evento", ["todos","gols","assistencias","cartoes","finalizacoes","substituicoes","passes","desarmes","defesas","penaltis"], key="category")
    period = col2.selectbox("Período", [None,1,2,3,4,5], format_func=lambda x:{None:"Todos",1:"1º tempo",2:"2º tempo",3:"Prorrogação 1",4:"Prorrogação 2",5:"Disputa de pênaltis"}[x], key="period")
    rows = a.query_events(events, category, period)
    st.caption(f"{len(rows)} registros encontrados")
    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
    if rows:
        st.download_button("Exportar CSV de eventos", pd.DataFrame(rows).to_csv(index=False).encode("utf-8-sig"), "eventos.csv", "text/csv")

with tabs[2]:
    st.subheader("Estatísticas individuais")
    pid = st.selectbox("Jogador", player_ids, format_func=player_label, key="profile")
    profile = a.player_profile(events, pid)
    st.markdown(f'**{profile["nome"]}** | {profile["equipe"]}')
    metrics = st.columns(4)
    for box, key, label in zip(metrics, ["passes","finalizacoes","desarmes","minutos_jogados"], ["Passes","Finalizações","Desarmes","Minutos nominais"]):
        box.metric(label, profile[key])
    st.dataframe(pd.DataFrame([profile]), hide_index=True, use_container_width=True)
    st.bar_chart(pd.DataFrame({"Quantidade": {k: profile[k] for k in ["passes","passes_certos","finalizacoes","desarmes","gols","assistencias"]}}))
    st.caption("Minutos nominais estimados por escalação, substituições e expulsões; sem acréscimos ou disputa.")

with tabs[3]:
    st.subheader("Comparação entre jogadores")
    left,right = st.columns(2)
    p1=left.selectbox("Jogador 1",player_ids,format_func=player_label,key="first")
    p2=right.selectbox("Jogador 2",player_ids,index=min(1,len(player_ids)-1),format_func=player_label,key="second")
    if p1==p2:
        st.warning("Selecione dois jogadores diferentes.")
    else:
        comparisons = a.compare_players(events,p1,p2)
        st.dataframe(pd.DataFrame(comparisons),hide_index=True,use_container_width=True)
        metric = st.selectbox("Métrica comparativa", ["passes","finalizacoes","desarmes","gols","assistencias","minutos_jogados","xg"],key="comp_metric")
        data = pd.DataFrame({"Jogador":[f'{p["nome"]} ({p["player_id"]})' for p in comparisons],"Valor":[p[metric] for p in comparisons]}).set_index("Jogador")
        st.bar_chart(data)
    st.markdown("**Ranking da partida**")
    rank_metric = st.selectbox("Métrica do ranking", ["passes","finalizacoes","desarmes","gols","assistencias"],key="rank_metric")
    rank_period = st.selectbox("Período do ranking", [None,1,2,3,4], format_func=lambda x:"Partida completa" if x is None else f"Período {x}",key="rank_period")
    st.dataframe(pd.DataFrame(a.leaderboard(events,rank_metric,rank_period)),hide_index=True,use_container_width=True)

with tabs[4]:
    st.subheader("Pergunte aos dados")
    st.caption("ReAct: o modelo chama ferramentas de consulta, ranking e comparação. Os cálculos são executados em Python.")
    st.markdown("Exemplos: *Quem deu mais passes na partida?* · *Qual jogador teve mais finalizações no primeiro tempo?*")
    if not ready:
        st.warning("Configure OPENAI_API_KEY para conversar com o agente. O ranking e a comparação continuam disponíveis.")
    for message in st.session_state["chat"]:
        with st.chat_message(message["role"]):
            st.write(message["content"])
            if message.get("tools"):
                st.caption("Ferramentas: " + ", ".join(message["tools"]))
    question=st.chat_input("Pergunte sobre esta partida",disabled=not ready,max_chars=500,key="question")
    if question:
        history=[{"role":m["role"],"content":m["content"]} for m in st.session_state["chat"]][-8:]
        st.session_state["chat"].append({"role":"user","content":question})
        with st.chat_message("user"):
            st.write(question)
        try:
            with st.spinner("Consultando ferramentas..."):
                result=ask_agent(events,question,history)
            st.session_state["chat"].append({"role":"assistant","content":result["resposta"],"tools":result["ferramentas"]})
            with st.chat_message("assistant"):
                st.write(result["resposta"])
                st.caption("Ferramentas: " + ", ".join(result["ferramentas"]))
        except (LLMUnavailable,ValueError) as exc:
            st.error(str(exc))

st.divider()
st.caption("Fonte dos dados: StatsBomb Open Data — https://github.com/statsbomb/open-data. Projeto acadêmico.")
