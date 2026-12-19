from pathlib import Path
import json
import pytest
from fastapi.testclient import TestClient
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.outputs import ChatResult, ChatGeneration
from streamlit.testing.v1 import AppTest
from app import analytics as a
from app import llm
from app.data import load_match, DEMO_ID, fetch_raw_events
from app.api import app
from app.agent import make_tools, ask_agent


@pytest.fixture(scope="module")
def events():
    return load_match(DEMO_ID)


@pytest.fixture
def client():
    return TestClient(app)


def test_snapshot(events):
    assert len(events) == 4407
    assert len({e["id"] for e in events}) == len(events)
    assert events == sorted(events, key=lambda e: e["index"])


def test_online_statsbomb(monkeypatch):
    # Testa o adaptador sem nova conexão; consulta real é executada à parte.
    from statsbombpy import sb
    monkeypatch.setattr(sb, "events", lambda match_id, fmt: {"a": {"index": 2}, "b": {"index": 1}})
    fetch_raw_events.cache_clear()
    assert fetch_raw_events(123) == [{"index": 1}, {"index": 2}]
    fetch_raw_events.cache_clear()


def test_score(events):
    assert a.score(events) == {"placar":{"Argentina":3,"France":3},"disputa_penaltis":{"Argentina":4,"France":2}}


def test_event_filters(events):
    assert len(a.query_events(events,"gols")) == 6
    assert len(a.query_events(events,"assistencias")) == 2
    assert len(a.query_events(events,"cartoes")) == 8
    assert all(e["periodo"] == 1 for e in a.query_events(events,"finalizacoes",1))
    assert sum(e["evento"]=="Gol" for e in a.query_events(events,"penaltis")) == 6


def test_profile_real(events):
    p=a.player_profile(events,5503)
    assert (p["passes"],p["passes_certos"],p["finalizacoes"],p["desarmes"],p["gols"],p["minutos_jogados"])==(60,49,5,2,2,120)
    assert p["precisao_passes_pct"] == 81.7
    assert a.player_profile(events,3009)["gols"] == 3
    assert a.player_profile(events,2995)["minutos_jogados"] == 63.9


def test_compare(events):
    assert [p["player_id"] for p in a.compare_players(events,5503,3009)] == [5503,3009]
    with pytest.raises(ValueError):
        a.compare_players(events,5503,5503)


def test_rankings(events):
    leaders=a.leaderboard(events,"passes")
    assert (leaders[0]["player_id"],leaders[0]["total"])==(38718,94)
    leaders=a.leaderboard(events,"finalizacoes",1)
    assert {p["player_id"] for p in leaders if p["total"]==2} == {27886,2995}


@pytest.mark.parametrize("style",["formal","humoristico","tecnico"])
def test_prompt_and_llm_injected(events,style):
    class Model:
        model_name="double-teste"
        def invoke(self,messages):
            payload=json.loads(messages[1][1])
            assert "Argentina 3 x 3 France" in payload["resultado"][0]
            assert "79 min" in payload["gols"][0]
            assert "117 min" in payload["gols"][0]
            assert "Thuram" in payload["assistencias"][0]
            assert style in messages[0][1]
            return AIMessage(content=json.dumps({key:0 for key in payload}))
    result=llm.generate_text(events,style,True,"llm",Model())
    assert result["origem"]=="llm"
    assert result["modelo"]=="double-teste"
    assert "3 x 3" in result["texto"] and "4 x 2" in result["texto"]


def test_summary_llm_prompt(events):
    class Model:
        def invoke(self,messages):
            payload=json.loads(messages[1][1])
            return AIMessage(content=json.dumps({key:1 for key in payload}))
    result=llm.generate_text(events,mode="llm",model=Model())
    assert "693 passes realizados" in result["texto"]
    assert "570 passes realizados" in result["texto"]
    assert "117 min" in result["texto"]


def test_guardrails_rejeita_texto_inventado(events):
    class Model:
        def invoke(self,messages):
            return AIMessage(content='{"gols":"Giroud marcou três gols"}')
    with pytest.raises(llm.LLMUnavailable):
        llm.generate_text(events,mode="llm",model=Model())


def test_llm_error(events):
    class Broken:
        def invoke(self,messages):
            raise RuntimeError("erro do provedor")
    with pytest.raises(llm.LLMUnavailable):
        llm.generate_text(events,mode="llm",model=Broken())


def test_demo_distinct(events):
    texts=[llm.generate_text(events,s,True,"demo") for s in llm.STYLES]
    assert len({t["texto"] for t in texts})==3
    assert all(t["origem"]=="demo_deterministico" for t in texts)


class ReActTestModel(FakeMessagesListChatModel):
    """Modelo controlado: solicita ferramenta e sintetiza a observação real."""
    def bind_tools(self, tools, **kwargs):
        return self
    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        observed=[m for m in messages if isinstance(m,ToolMessage)]
        if not observed:
            return super()._generate(messages,stop,run_manager,**kwargs)
        rows=json.loads(observed[-1].content)
        best=rows[0]["total"]
        winners=[row["nome"] for row in rows if row["total"]==best]
        return ChatResult(generations=[ChatGeneration(message=AIMessage(content=", ".join(winners)+f": {best}"))])


@pytest.mark.parametrize("question, metric, period, expected",[
    ("Quem deu mais passes?","passes",None,["Enzo Fernandez","94"]),
    ("Quem mais finalizou no primeiro tempo?","finalizacoes",1,["Alexis Mac Allister","Ángel Fabián Di María Hernández","2"])
])
def test_react_real_tools_controlled_model(events,question,metric,period,expected):
    model=ReActTestModel(responses=[AIMessage(content="",tool_calls=[{"name":"ranking_jogadores","args":{"metrica":metric,"periodo":period},"id":"ranking_1"}])])
    result=ask_agent(events,question,model=model)
    assert result["ferramentas"]==["ranking_jogadores"]
    assert all(item in result["resposta"] for item in expected)


def test_agent_tools(events):
    tools={tool.name:tool for tool in make_tools(events)}
    assert len(tools["consultar_eventos"].invoke({"categoria":"gols"})["eventos"])==6
    assert tools["comparar_jogadores"].invoke({"jogador_1":5503,"jogador_2":3009})[0]["passes"]==60
    assert len(tools["listar_jogadores"].invoke({}))>=22
    assert tools["consultar_placar"].invoke({})["placar"]["Argentina"]==3


@pytest.mark.parametrize("url",[
    "/match_summary?match_id=3869685&mode=demo",
    "/match_narrative?match_id=3869685&style=tecnico&mode=demo",
    "/player_profile?match_id=3869685&player_id=5503",
    "/events?match_id=3869685&category=gols",
    "/compare?match_id=3869685&player_id=5503&other_id=3009",
    "/leaderboard?match_id=3869685&metric=passes",
    "/docs", "/openapi.json"
])
def test_api_success(client,url):
    assert client.get(url).status_code==200


@pytest.mark.parametrize("url,status",[
    ("/match_summary?match_id=0",422),
    ("/match_narrative?match_id=3869685&style=errado",422),
    ("/player_profile?match_id=3869685&player_id=9999999",404),
    ("/compare?match_id=3869685&player_id=5503&other_id=5503",422),
    ("/events?match_id=3869685&period=9",422),
])
def test_api_validation(client,url,status):
    assert client.get(url).status_code==status


def test_api_llm_unavailable(client,monkeypatch):
    monkeypatch.setattr(llm,"configured",lambda:False)
    assert client.get("/match_summary?match_id=3869685&mode=llm").status_code==503
    assert client.post("/ask",json={"match_id":3869685,"question":"Quem deu mais passes?"}).status_code==503


def test_streamlit(monkeypatch):
    monkeypatch.setattr(llm, "configured", lambda: False)
    at=AppTest.from_file(Path(__file__).resolve().parents[1] / "streamlit_app.py",default_timeout=30).run()
    assert not at.exception
    assert at.metric[0].value=="4407"
    at.selectbox(key="category").select("gols").run()
    assert not at.exception
    assert any("6 registros encontrados" in c.value for c in at.caption)
    at.selectbox(key="profile").select(5503).run()
    assert any(m.label=="Passes" and m.value=="60" for m in at.metric)
    at.selectbox(key="first").select(5503).run()
    at.selectbox(key="second").select(3009).run()
    assert not at.exception
    at.button(key="Gerar resumo").click().run()
    assert not at.exception
    assert any("Demonstração determinística" in c.value for c in at.caption)


def test_groq_configuration_absent(monkeypatch):
    monkeypatch.setattr(llm, "load_dotenv", lambda: None)
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    assert not llm.configured()
    with pytest.raises(llm.LLMUnavailable):
        llm.chat_model()


def test_groq_factory_without_network(monkeypatch):
    monkeypatch.setattr(llm, "load_dotenv", lambda: None)
    monkeypatch.setenv("GROQ_API_KEY", "test-placeholder-not-a-real-key")
    monkeypatch.delenv("GROQ_MODEL", raising=False)
    model = llm.chat_model()
    from langchain_groq import ChatGroq
    assert isinstance(model, ChatGroq)
    assert model.model_name == "openai/gpt-oss-20b"
    assert model.temperature <= 0.01
