# Futebol Data-Driven - Assessment (AT)

Projeto acadêmico de **Desenvolvimento de Data-Driven Apps com Python**. A aplicação transforma eventos reais de partidas em estatísticas, resumos, narrativas e respostas conversacionais.

**Fonte:** StatsBomb Open Data (https://github.com/statsbomb/open-data). A partida de referência 3869685 é a final de 2022, Argentina × França. O snapshot em `data/3869685.json.gz` foi obtido por `sb.events(match_id=3869685, fmt="dict")` em 17/12/2026: 4.407 registros. O aplicativo não depende de uma assinatura paga da StatsBomb.

## Arquitetura

```text
StatsBombPy (online) / snapshot real (offline)
                   |
        app/data.py -> app/analytics.py
                   |
         app/llm.py + app/agent.py
           /                     \
 app/api.py (FastAPI)       streamlit_app.py
 Pydantic + Swagger         filtros, gráficos, chat
```

Os executáveis são independentes: Streamlit usa os serviços Python diretamente e não exige que FastAPI esteja rodando. Ambos consultam a mesma camada de dados e cálculos, inclusive o agente. A API também fornece os endpoints opcionais de consulta, comparação, ranking e chat.

## 1. Instalação

Python **3.12** recomendado e testado. As versões modernas do LangChain e demais bibliotecas exigem Python mais recente que 3.8, portanto a escolha atende ao requisito 3.8+ sem prometer execução em 3.8.

```bash
python -m venv .venv
# Linux/macOS
source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Copie `.env.example` para `.env` (Windows: `copy .env.example .env`). Informe sua própria chave Groq em `GROQ_API_KEY` (a mesma chave dos TP2/TP3, se ainda válida), e mantenha `GROQ_MODEL=openai/gpt-oss-20b`. O plano Free possui cotas: https://console.groq.com/docs/rate-limits. Obtenha sua chave em https://console.groq.com/keys. Não é necessário contratar a API da OpenAI. Não envie a chave para terceiros nem faça commit do arquivo .env.

Há três modos:
- **auto**: LLM se existir chave; senão texto determinístico explicitamente rotulado.
- **llm**: exige chave, gera pelo modelo; erros são tratados e informados.
- **demo**: texto por regras, útil para executar offline (não é resposta de LLM).

O agente requer chave válida; sem ela, use as funcionalidades de ranking e comparação. A avaliação com o provedor real exige acesso/cota, não incluídos no projeto.

## 2. FastAPI

```bash
python -m uvicorn app.api:app --reload
```

Abra http://127.0.0.1:8000/docs para testar Swagger. A URL de OpenAPI é http://127.0.0.1:8000/openapi.json.

| Método | Endpoint | Parâmetros |
|---|---|---|
| GET | /match_summary | match_id, source, mode |
| GET | /player_profile | match_id, player_id, source |
| GET | /match_narrative | match_id, style, source, mode |
| GET | /events | match_id, category, period, source |
| GET | /compare | match_id, player_id, other_id, source |
| GET | /leaderboard | match_id, metric, period, source |
| POST | /ask | JSON match_id, source, question |

`source=snapshot` usa o snapshot somente para 3869685; demais IDs consultam StatsBombPy. `source=online` força consulta online. As respostas textuais identificam fonte e origem.

```bash
curl "http://127.0.0.1:8000/match_summary?match_id=3869685&mode=demo"
curl "http://127.0.0.1:8000/player_profile?match_id=3869685&player_id=5503"
curl "http://127.0.0.1:8000/match_narrative?match_id=3869685&style=tecnico&mode=llm"
curl "http://127.0.0.1:8000/events?match_id=3869685&category=gols"
curl "http://127.0.0.1:8000/compare?match_id=3869685&player_id=5503&other_id=3009"
curl "http://127.0.0.1:8000/leaderboard?match_id=3869685&metric=finalizacoes&period=1"
curl -X POST "http://127.0.0.1:8000/ask" -H "Content-Type: application/json" -d '{"match_id":3869685,"question":"Quem deu mais passes na partida?"}'
```

Exemplo de saída real de /player_profile:

```json
{
  "player_id": 5503,
  "nome": "Lionel Andrés Messi Cuccittini",
  "equipe": "Argentina",
  "passes": 60,
  "passes_certos": 49,
  "precisao_passes_pct": 81.7,
  "finalizacoes": 5,
  "desarmes": 2,
  "gols": 2,
  "assistencias": 0,
  "xg": 1.455,
  "minutos_jogados": 120
}
```

Resumo demonstrativo: Argentina 3 x 3 France; disputa de pênaltis 4 x 2. A resposta completa está em `docs/evidencias/resultados.json`, com origem `demo_deterministico`. Retornos 422 representam entradas inválidas, 404 jogador inexistente e 503 indisponibilidade de dados ou LLM. A validação de entrada e resposta é realizada com Pydantic.

## 3. Streamlit

Em outro terminal com o ambiente ativo (não é preciso iniciar FastAPI):

```bash
python -m streamlit run streamlit_app.py
```

Abra http://localhost:8501. Selecione ID e fonte, pressione **Carregar partida**. A interface contém:
- resumo e três estilos de narrativa;
- filtro por evento e período, tabela e download CSV;
- perfil individual com valores e gráfico;
- comparação lado a lado e ranking com recorte temporal;
- chat ReAct, com nomes das ferramentas executadas.

## 4. Metodologia dos dados

- Passes: tentativas registradas como Pass; sem outcome = completo.
- Finalizações: Shot, excluindo período 5 (disputa de pênaltis).
- Gols de jogador: Shot com outcome Goal (sem gols contra e sem disputa).
- Placar: gols de Shot e Own Goal For; o Own Goal Against não é contado novamente.
- Assistências: Pass com flag goal_assist. Cartões: foul_committed.card ou bad_behaviour.card, inclusive após o tempo regulamentar.
- Desarmes: eventos Duel com tipo Tackle (tentativas registradas, não necessariamente desarmes ganhos).
- Minutos: estimativa nominal por Starting XI, Substitution e expulsões; limita cada período à duração regulamentar (45/45/15/15), exclui acréscimos e disputa. Não desconta saídas temporárias para atendimento.
- xG: soma de statsbomb_xg (exclui disputa); é estimativa probabilística fornecida pela fonte, não gols reais.

O LLM recebe JSON serializado com placar, eventos reais (gols, assistências, cartões, finalizações, substituições, defesas decisivas), e agregações calculadas. O prompt exige fidelidade factual, distingue pênaltis e limita inferências. O modelo escreve; não calcula as estatísticas. A narrativa varia as instruções por estilo. Conferir resultados gerados, pois LLMs podem cometer erros mesmo com grounding.

O agente usa `langchain.agents.create_agent` (ciclo ReAct baseado em ferramentas), com limite de recursão. Ferramentas: listar jogadores, consultar eventos, comparar jogadores, ranking e placar. A consulta retorna página e total; ranking conserva empates. Não executa código arbitrário, não pesquisa na internet e não acessa secrets.

## 5. Testes e reprodução

```bash
python -m pytest -q
python -m app.validate_live --case resumo
```

A suíte faz testes com o snapshot real, validação dos endpoints, erros, execução de ferramentas via ReAct com modelo controlado, prompts e interação da interface pelo AppTest. A segunda instrução faz a validação **online** do resumo com StatsBombPy e Groq. Execute separadamente os casos `formal`, `humoristico`, `tecnico`, `passes`, `finalizacoes` e `comparacao` (substitua `resumo` em `--case`). Faça um caso de cada vez para respeitar as cotas gratuitas. O primeiro conjunto não comprova uma chamada externa ao LLM. O log real da execução automatizada está em `docs/testes.txt`.

## 6. Publicação no GitHub

O histórico Git local foi criado progressivamente durante a implementação. O repositório remoto não foi publicado nesta sessão, pois a conta GitHub não está autenticada. Não há URL remota fictícia.

Para preservar o histórico, use `historico.bundle` caso esteja recebendo a entrega ZIP. A partir da pasta que contém o projeto:

```bash
git clone futebol-data-driven/historico.bundle futebol-data-driven-publicacao
cd futebol-data-driven-publicacao
git log --oneline
git remote remove origin
gh auth login
gh repo create futebol-data-driven-dr3 --public --source=. --remote=origin --push
```

Alternativa: crie um repositório vazio em https://github.com/new e siga as instruções de `git remote add origin` e `git push -u origin main`. Revise o código, dados e créditos antes de publicar; nunca publique credenciais. Inclua a URL verificada no PDF final e confirme que o professor consegue acessá-la.

## Referências

- StatsBomb Open Data: https://github.com/statsbomb/open-data
- StatsBombPy: https://github.com/statsbomb/statsbombpy
- FastAPI: https://fastapi.tiangolo.com/tutorial/response-model/
- Pydantic: https://docs.pydantic.dev/
- LangChain agents: https://docs.langchain.com/oss/python/langchain/agents
- Streamlit AppTest: https://docs.streamlit.io/develop/api-reference/app-testing/st.testing.v1.apptest
- Aulas do professor Tiago Xavier (01, 04, 08, 11 e 15/12/2026).

- GroqCloud (modelos e limites): https://console.groq.com/docs/rate-limits


### Validação factual das narrativas

O modo LLM usa composição textual restrita: o Groq escolhe, para o estilo solicitado, variantes de blocos construídos com os fatos da StatsBombPy. A seleção JSON é validada antes da renderização. Nomes, gols, assistências, placar, cartões e métricas são calculados pelo Python e não podem ser modificados pela resposta generativa. Trata-se de uma abordagem híbrida, com menos liberdade criativa e maior rastreabilidade; JSON inválido é rejeitado.
