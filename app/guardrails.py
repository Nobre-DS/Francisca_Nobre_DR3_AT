"""Composição textual orientada pelo LLM com fatos e alternativas verificáveis."""
import json

ABERTURAS = {
    "formal": ("O registro da partida apresenta os seguintes resultados.", 
               "A partida pode ser descrita pelos eventos abaixo."),
    "humoristico": ("A bola rolou e os números fizeram a sua parte!", 
                    "A planilha também entrou em campo: confira o que aconteceu."),
    "tecnico": ("A análise utiliza os indicadores registrados na partida.", 
                "Os números permitem comparar o desempenho das equipes.")
}

def opções(content, style, narrative=False):
    teams = list(content["placar"])
    a, b = teams
    placar = content["placar"]
    placar_text = f"{a} {placar[a]} x {placar[b]} {b}"
    pens = content["disputa_penaltis"]
    pen_text = (f" Disputa de pênaltis: {a} {pens[a]} x {pens[b]} {b}."
                if pens is not None else "")
    goals = [e for e in content["eventos"]
             if e["evento"] == "Gol" and e["periodo"] != 5]
    assists = [e for e in content["eventos"]
               if e["evento"] == "Assistência" and e["periodo"] != 5]
    parciais = dict.fromkeys(teams, 0)
    gol_rows = []
    for e in goals:
        equipe = e["equipe"]
        parciais[equipe] += 1
        fase = "prorrogação" if e["periodo"] in (3, 4) else "tempo regulamentar"
        gol_rows.append(f'{e["jogador"] or equipe} ({equipe}, {e["minuto"]} min, {fase}, '
                        f'placar {parciais[a]} x {parciais[b]})')
    g = "; ".join(gol_rows) or "nenhum gol registrado"
    assists_text = "; ".join(
        f'{e["jogador"]} ({e["equipe"]}, {e["minuto"]} min; {e["detalhe"]})'
        for e in assists) or "nenhuma assistência registrada"
    stats = content["estatisticas_equipes"]
    cards = "; ".join(f'{team}: {stats[team]["cartoes"]}' for team in teams)
    stats_text = "; ".join(
        f'{team}: {stats[team]["passes"]} passes realizados e '
        f'{stats[team]["finalizacoes"]} finalizações' for team in teams)
    return {
        "abertura": list(ABERTURAS[style]),
        "resultado": [f"Resultado: {placar_text}.{pen_text}",
                      f"O placar do jogo foi {placar_text}.{pen_text}"],
        "gols": [f"Gols em ordem cronológica: {g}.",
                 f"Os registros de gol mostram: {g}."],
        "assistencias": [f"Assistências registradas: {assists_text}.",
                         f"Nos passes decisivos, constam: {assists_text}."],
        "cartoes": [f"Total de cartões por equipe (inclui eventual disputa): {cards}.",
                    f"Disciplina: {cards} cartões, incluindo eventual disputa."],
        "estatisticas": [f"Estatísticas do jogo: {stats_text}.",
                         f"Comparação quantitativa: {stats_text}."]
    }

def compor(content, style, narrative, llm):
    blocks = opções(content, style, narrative)
    messages = [
        ("system", "Você é um redator esportivo. Escolha uma das duas versões de cada bloco "
         "de texto e devolva SOMENTE um objeto JSON com o índice 0 ou 1 de cada chave. "
         "Não escreva fatos novos. Todas as chaves são obrigatórias. "
         f"Estilo: {style}. Exemplo de formato: "
         '{"abertura":0,"resultado":1,"gols":0,"assistencias":1,"cartoes":0,"estatisticas":1}'),
        ("human", json.dumps(blocks, ensure_ascii=False))
    ]
    response = llm.invoke(messages)
    raw = response.content
    if not isinstance(raw, str):
        raise ValueError("Resposta estruturada inválida.")
    raw = raw.strip()
    if raw.startswith("```"):
        raw = raw.split("\n", 1)[1].rsplit("```", 1)[0].strip()
    selected = json.loads(raw)
    if (not isinstance(selected, dict) or set(selected) != set(blocks)
            or any(type(value) is not int or value not in (0,1)
                   for value in selected.values())):
        raise ValueError("Seleção de redação inválida.")
    sentences = [blocks[key][selected[key]] for key in blocks]
    if narrative:
        return "\n\n".join([" ".join(sentences[:2]), " ".join(sentences[2:4]),
                            " ".join(sentences[4:])])
    return " ".join(sentences)
