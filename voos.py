#!/usr/bin/env python3
"""Radar de voos a partir de Lisboa: recolhe preços, guarda histórico e avisa"""
import html, json, math, os, statistics, sys, urllib.parse, urllib.request
from datetime import date
from pathlib import Path

# ---------- O que podes ajustar ----------
ORIGEM = "LIS"
ADULTOS = 2
PRECO_E_TOTAL = True  # confirma na 1.ª execução: se o preço vier por pessoa, muda para False
CONTINENTES = {"Europa": "/m/02j9z", "África": "/m/0dg3n1", "Ásia": "/m/0j0k",
               "América do Norte": "/m/059g4", "América do Sul": "/m/06n3y", "Oceânia": "/m/05nrg"}
# Todos os dias: turística, 1 semana (Europa: fim de semana, Ásia: 2 semanas), em cada continente (classe 1 turística, 3 executiva)
DIARIA = (1, 2, "Turística, 1 semana")
# Mais uma por dia, à vez, continente a continente (duração 1 fim de semana, 2 uma semana, 3 duas semanas)
EXCECOES = {"Europa": (1, 1, "Turística, fim de semana"), "Ásia": (1, 3, "Turística, 2 semanas")}
ROTATIVAS = [(1, 1, "Turística, fim de semana"), (1, 3, "Turística, 2 semanas"), (3, 2, "Executiva, 1 semana")]
# Preço máximo ida e volta POR PESSOA (EUR) para ser achado, por distância: até 2500 km, até 6000 km, mais longe
TETOS = {1: (50, 200, 350), 3: (250, 700, 1100)}
DESCIDA = 0.60        # também é achado se custar 60% ou menos do preço habitual
MIN_DIAS = 7          # dias de histórico antes de usar o preço habitual
# -----------------------------------------

HIST = Path("historico.json")
PAGINA = Path("docs/index.html")


def pesquisar(classe, duracao, area):
    q = {"engine": "google_travel_explore", "departure_id": ORIGEM, "currency": "EUR",
         "gl": "pt", "hl": "pt-pt", "adults": ADULTOS, "travel_class": classe, "travel_duration": duracao,
         "api_key": os.environ["SERPAPI_KEY"]}
    if area:
        q["arrival_area_id"] = area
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
    return [(*EXCECOES.get(c, DIARIA), c) for c in nomes] + [rotativa(n)]


def rotativa(n):
    nomes = list(CONTINENTES)
    escolha, nome = ROTATIVAS[n // len(nomes)], nomes[n % len(nomes)]
    if escolha == EXCECOES.get(nome):  # já é vista todos os dias
        escolha = DIARIA
    return (*escolha, nome)


def avaliar(preco, classe, dist, anteriores):
    pessoas = ADULTOS if PRECO_E_TOTAL else 1
    """Devolve o motivo se for achado, senão None"""
    teto = TETOS[classe][0 if dist <= 2500 else 1 if dist <= 6000 else 2] * pessoas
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
    try:
        urllib.request.urlopen(pedido, timeout=30).close()
    except Exception as erro:
        print(f"Notificação não enviada: {type(erro).__name__} {getattr(erro, 'code', '')}", file=sys.stderr)


MESES = "jan fev mar abr mai jun jul ago set out nov dez".split()
PAISES = dict(p.split(":") for p in (
    "Portugal:PT|Espanha:ES|França:FR|Itália:IT|Reino Unido:GB|Irlanda:IE|Alemanha:DE|Países Baixos:NL|Bélgica:BE|"
    "Luxemburgo:LU|Suíça:CH|Áustria:AT|Dinamarca:DK|Noruega:NO|Suécia:SE|Finlândia:FI|Islândia:IS|Polónia:PL|Chéquia:CZ|"
    "República Checa:CZ|Hungria:HU|Roménia:RO|Bulgária:BG|Grécia:GR|Croácia:HR|Eslovénia:SI|Eslováquia:SK|Sérvia:RS|"
    "Albânia:AL|Montenegro:ME|Malta:MT|Chipre:CY|Estónia:EE|Letónia:LV|Lituânia:LT|Turquia:TR|Marrocos:MA|Tunísia:TN|"
    "Egito:EG|Argélia:DZ|Senegal:SN|Cabo Verde:CV|São Tomé e Príncipe:ST|Angola:AO|Moçambique:MZ|Guiné-Bissau:GW|"
    "África do Sul:ZA|Quénia:KE|Tanzânia:TZ|Maurícia:MU|Seicheles:SC|Emirados Árabes Unidos:AE|Catar:QA|Israel:IL|"
    "Jordânia:JO|Índia:IN|China:CN|Japão:JP|Coreia do Sul:KR|Tailândia:TH|Vietname:VN|Indonésia:ID|Singapura:SG|"
    "Malásia:MY|Filipinas:PH|Maldivas:MV|Sri Lanka:LK|Estados Unidos:US|Canadá:CA|México:MX|Cuba:CU|"
    "República Dominicana:DO|Costa Rica:CR|Panamá:PA|Brasil:BR|Argentina:AR|Chile:CL|Peru:PE|Colômbia:CO|"
    "Uruguai:UY|Equador:EC|Austrália:AU|Nova Zelândia:NZ|Fiji:FJ").split("|"))
ICONE = ('<svg viewBox="0 0 24 24" width="{t}" height="{t}" fill="none" stroke="currentColor" '
         'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">{d}</svg>')
RELOGIO = ICONE.format(t=18, d='<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>')
BILHETE = ICONE.format(t=28, d='<path d="M3 6h18v4a2 2 0 0 0 0 4v4H3v-4a2 2 0 0 0 0-4z"/><path d="m12 9 1 2h2l-1.6 1.4.6 2.1-2-1.2-2 1.2.6-2.1L9 11h2z"/>')
ORDEM = ICONE.format(t=28, d='<path d="M4 6h10M4 12h7M4 18h4M18 6v12m-3-3 3 3 3-3"/>')


def bandeira(pais):
    codigo = PAISES.get(pais)
    return "".join(chr(127397 + ord(x)) for x in codigo) if codigo else "🌍"


def periodo(inicio, fim):
    """'2027-02-12', '2027-02-15' -> '12 a 15 fev'"""
    if not (inicio and fim):
        return ""
    a, b = date.fromisoformat(inicio), date.fromisoformat(fim)
    primeiro = str(a.day) if a.month == b.month else f"{a.day} {MESES[a.month - 1]}"
    return f"{primeiro} a {b.day} {MESES[b.month - 1]}"


def comparadores(codigo, inicio, fim, classe):
    """Ligações para comparar o mesmo voo noutros sites"""
    jetcost = [("Jetcost", "https://www.jetcost.pt/")]  # abre só a página inicial
    if not (codigo and inicio and fim):
        return jetcost
    executiva = classe == 3
    sky = (f"https://www.skyscanner.pt/transport/flights/{ORIGEM.lower()}/{codigo.lower()}/"
           f"{inicio[2:].replace('-', '')}/{fim[2:].replace('-', '')}/?adultsv2={ADULTOS}"
           f"&cabinclass={'business' if executiva else 'economy'}")
    momondo = (f"https://www.momondo.pt/flight-search/{ORIGEM}-{codigo}/{inicio}/{fim}/"
               f"{'business/' if executiva else ''}{ADULTOS}adults")
    return [("Skyscanner", sky), ("Momondo", momondo)] + jetcost


def gerar_pagina(ofertas, hoje):
    e = lambda v: html.escape(str(v))

    def cartao(o):
        v = o["variacao"]
        if v is None:
            nota = ""
        else:
            cor, texto = (("#f87171", "Caro") if v > 10 else ("#4ade80", "Muito barato") if v <= -30
                          else ("#4ade80", "Barato") if v < -10 else ("#e2e8f0", "Preço normal"))
            sinal = "+" if v > 0 else "−" if v < 0 else ""
            habitual = o["habitual"] * (1 if PRECO_E_TOTAL else ADULTOS)
            nota = (f'<div class="n"><b style="color:{cor}">{texto} {sinal}{abs(v)}%</b>'
                    f' · habitual {habitual} €</div>')
        detalhes = " · ".join(e(x) for x in (o["tipo"], o["datas"], o["companhia"], o["escalas"]) if x)
        total = o["preco"] if PRECO_E_TOTAL else o["preco"] * ADULTOS
        cada = f"{total / ADULTOS:.2f}".removesuffix(".00").replace(".", ",")
        sites = "".join(f'<a href="{e(u)}">{n}</a>' for n, u in o.get("sites", []))
        return (f'<div class="c"><div class="t"><b>{bandeira(o["pais"])} {e(o["destino"])}</b>'
                f'<span>{total} €<em>{cada} € por pessoa</em></span></div><small>{detalhes}</small>{nota}<a class="g" href="{e(o["link"])}">Ver no Google Flights →</a>'
                f'<div class="cmp">Comparar em {sites}</div></div>')

    ordenar = lambda lista: sorted(lista, key=lambda o: o["preco"])
    achados = ordenar(o for o in ofertas if o["motivo"])
    grupos = ""
    for nome in CONTINENTES:
        lista = ordenar(o for o in ofertas if o["continente"] == nome)[:10]
        if lista:
            grupos += f'<details><summary>{nome} · desde {lista[0]["preco"] * (1 if PRECO_E_TOTAL else ADULTOS)} €</summary>{"".join(map(cartao, lista))}</details>'
    dia = date.fromisoformat(hoje).strftime("%d-%m-%Y")
    preco = f"total para {ADULTOS} adultos"
    etiquetas = "".join(f"<u>{x}</u>" for x in ("Lisboa (LIS)", "Qualquer destino", "Ida e volta", f"{ADULTOS} adultos"))
    PAGINA.parent.mkdir(exist_ok=True)
    PAGINA.write_text(f"""<!doctype html><html lang="pt-PT"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Radar de voos</title>
<link rel="apple-touch-icon" href="https://raw.githubusercontent.com/directonic-byte/radar-voos/main/icone.png">
<meta name="apple-mobile-web-app-title" content="Voos">
<style>body{{font:16px -apple-system,Inter,sans-serif;margin:0;padding:24px 14px;background:#0f172a;color:#e2e8f0}}
h1{{font-size:27px;margin:0 0 18px}}h2{{display:flex;align-items:center;gap:10px;font-size:23px;margin:24px 0 14px}}
.h{{display:flex;gap:10px;color:#94a3b8;line-height:1.5}}.h svg{{flex:none;margin-top:3px}}
.e{{display:flex;gap:8px;overflow-x:auto;margin-top:16px}}u{{text-decoration:none;white-space:nowrap;font-size:13px;border:1px solid #334155;background:#1e293b;border-radius:20px;padding:8px 12px}}
.c{{display:block;background:#1e293b;border:1px solid #334155;border-radius:14px;padding:14px 12px;margin:10px 0;color:inherit;text-decoration:none}}
.t{{display:flex;justify-content:space-between;gap:8px;font-size:17px;margin-bottom:6px}}span{{color:#4ade80;font-weight:700;white-space:nowrap;text-align:right}}em{{display:block;font-style:normal;font-weight:400;font-size:12px;color:#94a3b8;margin-top:2px}}
small{{color:#94a3b8;font-size:14px;line-height:1.5}}.n{{margin-top:8px;font-size:13px;color:#94a3b8}}.n b{{font-weight:600}}
.g{{display:block;text-align:right;text-decoration:none;font-size:13px;color:#38bdf8;margin-top:6px}}
.cmp{{display:flex;flex-wrap:wrap;gap:6px;align-items:center;margin-top:10px;padding-top:10px;border-top:1px solid #334155;font-size:12px;color:#94a3b8}}
.cmp a{{flex:1;text-align:center;text-decoration:none;color:#e2e8f0;border:1px solid #38bdf8;border-radius:8px;padding:8px 4px}}
summary{{background:#1e293b;border:1px solid #334155;border-radius:14px;padding:14px 12px;margin:10px 0;font-weight:700}}</style>
<h1>Lisboa → Qualquer Lado</h1><div class="h">{RELOGIO}<div>Atualizado a {dia}, ida e volta, {preco}, confirma o preço antes de pagar</div></div>
<div class="e">{etiquetas}</div>
<h2>{BILHETE} Achados</h2>{"".join(map(cartao, achados)) or "<p>Nenhum hoje</p>"}
<h2>{ORDEM} Mais baratos</h2>{"".join(map(cartao, ordenar(ofertas)[:20]))}
<h2>Por continente</h2>{grupos}</html>""", encoding="utf-8")


def main():
    hoje = date.today().isoformat()
    hist = json.loads(HIST.read_text()) if HIST.exists() else {"precos": {}, "avisados": {}}
    ofertas, alertas, falhas = [], [], 0
    fila, reserva = plano(date.today()), False
    for classe, duracao, tipo, continente in fila:
        try:
            destinos = pesquisar(classe, duracao, CONTINENTES.get(continente))
        except Exception as erro:
            # não mostrar o URL, porque leva a chave
            print(f"Falhou {continente}, {tipo}: {type(erro).__name__} {getattr(erro, 'code', '')}", file=sys.stderr)
            falhas += 1
            destinos = []
        if not destinos:
            print(f"Sem destinos: {continente}, {tipo}", file=sys.stderr)
            # se um continente falhar, faz uma pesquisa geral (uma só por execução)
            if not reserva and continente in CONTINENTES:
                fila.append((*DIARIA, "Qualquer lado"))
                reserva = True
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
            if variacao is not None and variacao > 10:
                motivo = None  # caro face ao habitual: não conta como achado nem avisa
            serie[hoje] = preco
            hist["precos"][chave] = dict(sorted(serie.items())[-120:])
            datas = " a ".join(x for x in (d.get("start_date"), d.get("end_date")) if x)
            datas_pt = periodo(d.get("start_date"), d.get("end_date"))
            escalas = d.get("number_of_stops")
            link = d.get("link") or "https://www.google.com/travel/flights?" + urllib.parse.urlencode(
                {"q": f'Flights from {ORIGEM} to {d["name"]} {datas.replace(" a ", " through ")}'})
            o = {"sites": comparadores((d.get("destination_airport") or {}).get("code"),
                                      d.get("start_date"), d.get("end_date"), classe),
                 "continente": continente, "pais": d.get("country", ""), "destino": f'{d["name"]}, {d.get("country", "")}', "preco": preco, "tipo": tipo,
                 "datas": datas_pt, "habitual": habitual, "variacao": variacao, "companhia": d.get("airline", ""), "link": link, "motivo": motivo,
                 "escalas": "direto" if escalas == 0 else f"{escalas} escala(s)" if escalas else ""}
            ofertas.append(o)
            # só volta a avisar se ficar 10% mais barato ou passados 14 dias
            ultimo = hist["avisados"].get(chave)
            if motivo and (not ultimo or preco <= ultimo[0] * 0.9
                           or (date.today() - date.fromisoformat(ultimo[1])).days >= 14):
                alertas.append((chave, preco, f'{o["destino"]}: {preco} € ({tipo}, {datas_pt})'))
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
