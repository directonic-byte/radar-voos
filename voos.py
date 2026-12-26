#!/usr/bin/env python3
"""Radar de voos a partir de Lisboa: recolhe preços, guarda histórico e avisa"""
import html, json, math, os, statistics, sys, urllib.parse, urllib.request
from datetime import date
from pathlib import Path

# ---------- O que podes ajustar ----------
ORIGEM = "LIS"
CONTINENTES = {"Europa": "/m/02j9z", "África": "/m/0dg3n1", "Ásia": "/m/0j0k",
               "América do Norte": "/m/059g4", "América do Sul": "/m/06n3y", "Oceânia": "/m/05nrg"}
# Todos os dias: turística, 1 semana, em cada continente (classe 1 turística, 3 executiva)
DIARIA = (1, 2, "Turística, 1 semana")
# Mais uma por dia, à vez, continente a continente (duração 1 fim de semana, 2 uma semana, 3 duas semanas)
ROTATIVAS = [(1, 1, "Turística, fim de semana"), (1, 3, "Turística, 2 semanas"), (3, 2, "Executiva, 1 semana")]
# Preço máximo ida e volta (EUR) para ser achado, por distância: até 2500 km, até 6000 km, mais longe
TETOS = {1: (50, 200, 350), 3: (250, 700, 1100)}
DESCIDA = 0.60        # também é achado se custar 60% ou menos do preço habitual
MIN_DIAS = 7          # dias de histórico antes de usar o preço habitual
# -----------------------------------------

HIST = Path("historico.json")
PAGINA = Path("docs/index.html")


def pesquisar(classe, duracao, area):
    q = {"engine": "google_travel_explore", "departure_id": ORIGEM, "currency": "EUR",
         "gl": "pt", "hl": "pt-pt", "travel_class": classe, "arrival_area_id": area, "travel_duration": duracao,
         "api_key": os.environ["SERPAPI_KEY"]}
    url = "https://serpapi.com/search.json?" + urllib.parse.urlencode(q)
    with urllib.request.urlopen(url, timeout=60) as r:
        dados = json.load(r)
    if "error" in dados:
        raise RuntimeError(dados["error"])
    return dados.get("destinations", [])


def km(gps):
    if not gps:
        return 99999
    a, b = math.radians(38.7742), math.radians(-9.1342)
    c, d = math.radians(gps["latitude"]), math.radians(gps["longitude"])
    h = math.sin((c - a) / 2) ** 2 + math.cos(a) * math.cos(c) * math.sin((d - b) / 2) ** 2
    return 12742 * math.asin(math.sqrt(h))


def plano(dia):
    """As 7 pesquisas do dia: (classe, duração, nome, continente)"""
    nomes = list(CONTINENTES)
    n = dia.toordinal() % (len(nomes) * len(ROTATIVAS))
    return [(*DIARIA, c) for c in nomes] + [(*ROTATIVAS[n // len(nomes)], nomes[n % len(nomes)])]


def avaliar(preco, classe, dist, anteriores):
    """Devolve o motivo se for achado, senão None"""
    teto = TETOS[classe][0 if dist <= 2500 else 1 if dist <= 6000 else 2]
    if len(anteriores) >= MIN_DIAS:
        habitual = statistics.median(anteriores)
        if preco <= habitual * DESCIDA:
            return f"{round((1 - preco / habitual) * 100)}% abaixo do habitual ({round(habitual)} €)"
    return f"abaixo de {teto} €" if preco <= teto else None


def avisar(linhas):
    topico = os.environ.get("NTFY_TOPIC")
    if not topico or not linhas:
        return
    pedido = urllib.request.Request(
        "https://ntfy.sh/" + topico, data="\n".join(linhas[:12]).encode("utf-8"),
        headers={"Title": "Achados de voos", "Tags": "airplane"})
    urllib.request.urlopen(pedido, timeout=30).close()


def gerar_pagina(ofertas, hoje):
    def cartao(o):
        e = lambda v: html.escape(str(v))
        v = o["variacao"]
        if v is None:
            classe, texto = "n", "Ainda sem histórico para comparar"
        elif v == 0:
            classe, texto = "n", f'Igual ao normal ({o["habitual"]} €)'
        else:
            classe = "b" if v < 0 else "m"
            texto = f'{"▼" if v < 0 else "▲"} {abs(v)}% {"abaixo" if v < 0 else "acima"} do normal ({o["habitual"]} €)'
        etiqueta = '<em>ACHADO</em>' if o["motivo"] else ""
        return (f'<div class="c">{etiqueta}<div class="t"><b>{e(o["destino"])}</b><span>{o["preco"]} €</span></div>'
                f'<small>Ida e volta, 1 adulto</small><p>📅 {e(o["datas"])}</p>'
                f'<small>{e(o["tipo"])} · {e(o["companhia"])} · {e(o["escalas"])}</small>'
                f'<p class="{classe}">{texto}</p><a href="{e(o["link"])}">Ver e comprar →</a></div>')
    achados = sorted((o for o in ofertas if o["motivo"]), key=lambda o: o["preco"])
    grupos = ""
    for nome in CONTINENTES:
        lista = sorted((o for o in ofertas if o["continente"] == nome), key=lambda o: o["preco"])[:10]
        if lista:
            grupos += f'<details><summary>{nome} · desde {lista[0]["preco"]} €</summary>{"".join(map(cartao, lista))}</details>'
    PAGINA.parent.mkdir(exist_ok=True)
    PAGINA.write_text(f"""<!doctype html><html lang="pt-PT"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Radar de voos</title>
<style>body{{font:16px -apple-system,sans-serif;margin:0;padding:16px;background:#0f172a;color:#e2e8f0}}
.c{{background:#1e293b;border-radius:14px;padding:14px;margin:10px 0}}.t{{display:flex;justify-content:space-between;gap:8px}}
span{{font-size:22px;font-weight:700;white-space:nowrap}}small{{color:#94a3b8}}p{{margin:8px 0}}
em{{display:inline-block;background:#fbbf24;color:#0f172a;font:700 11px sans-serif;border-radius:6px;padding:3px 7px;margin-bottom:8px}}
.b{{color:#4ade80}}.m{{color:#f87171}}.n{{color:#94a3b8}}
summary{{background:#334155;border-radius:10px;padding:13px;margin:8px 0;font-weight:700}}
a{{display:block;text-align:center;background:#38bdf8;color:#0f172a;font-weight:700;text-decoration:none;border-radius:10px;padding:11px}}</style>
<h1>Lisboa → qualquer lado</h1><p class="n">Atualizado a {hoje}, confirma o preço antes de pagar</p>
<h2>Achados</h2>{"".join(map(cartao, achados)) or "<p>Nenhum hoje</p>"}
<h2>Por continente</h2>{grupos}</html>""", encoding="utf-8")


def main():
    hoje = date.today().isoformat()
    hist = json.loads(HIST.read_text()) if HIST.exists() else {"precos": {}, "avisados": {}}
    ofertas, alertas, falhas = [], [], 0
    for classe, duracao, tipo, continente in plano(date.today()):
        try:
            destinos = pesquisar(classe, duracao, CONTINENTES[continente])
        except Exception as erro:
            # não mostrar o URL, porque leva a chave
            print(f"Falhou {continente}, {tipo}: {type(erro).__name__} {getattr(erro, 'code', '')}", file=sys.stderr)
            falhas += 1
            continue
        if not destinos:
            print(f"Sem destinos: {continente}, {tipo}", file=sys.stderr)
        for d in destinos:
            preco = d.get("flight_price")
            if not preco:
                continue
            chave = f'{d.get("destination_id") or d["name"]}|{classe}|{duracao}'
            serie = hist["precos"].get(chave, {})
            anteriores = [v for k, v in serie.items() if k != hoje]
            motivo = avaliar(preco, classe, km(d.get("gps_coordinates")), anteriores)
            habitual = round(statistics.median(anteriores)) if len(anteriores) >= MIN_DIAS else None
            variacao = round((preco / habitual - 1) * 100) if habitual else None
            serie[hoje] = preco
            hist["precos"][chave] = dict(sorted(serie.items())[-120:])
            datas = " a ".join(x for x in (d.get("start_date"), d.get("end_date")) if x)
            datas_pt = " → ".join(date.fromisoformat(x).strftime("%d/%m/%Y")
                                  for x in (d.get("start_date"), d.get("end_date")) if x)
            escalas = d.get("number_of_stops")
            link = d.get("link") or "https://www.google.com/travel/flights?" + urllib.parse.urlencode(
                {"q": f'Flights from {ORIGEM} to {d["name"]} {datas.replace(" a ", " through ")}'})
            o = {"continente": continente, "destino": f'{d["name"]}, {d.get("country", "")}', "preco": preco, "tipo": tipo,
                 "datas": datas_pt, "habitual": habitual, "variacao": variacao, "companhia": d.get("airline", ""), "link": link, "motivo": motivo,
                 "escalas": "direto" if escalas == 0 else f"{escalas} escala(s)" if escalas else ""}
            ofertas.append(o)
            # só volta a avisar se ficar 10% mais barato ou passados 14 dias
            ultimo = hist["avisados"].get(chave)
            if motivo and (not ultimo or preco <= ultimo[0] * 0.9
                           or (date.today() - date.fromisoformat(ultimo[1])).days >= 14):
                alertas.append((chave, preco, f'{o["destino"]}: {preco} € ({tipo}, {datas_pt}), {motivo}'))
    if not ofertas:
        sys.exit("Sem resultados, confirma a chave SERPAPI_KEY e as pesquisas disponíveis")
    gerar_pagina(ofertas, hoje)
    alertas.sort(key=lambda a: a[1])
    avisar([a[2] for a in alertas])
    for chave, preco, _ in alertas[:12]:
        hist["avisados"][chave] = [preco, hoje]
    HIST.write_text(json.dumps(hist, ensure_ascii=False))
    print(f"{len(ofertas)} ofertas, {len(alertas)} alertas, {falhas} pesquisas falhadas")


if __name__ == "__main__":
    main()
