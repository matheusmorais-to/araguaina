"""Prova que o robô barra coletas ruins. Usa o site guardado como se fosse a coleta do dia e estraga uma coisa de cada vez."""
import copy, hashlib, sys
import robo
sys.stdout.reconfigure(encoding="utf-8")
foto = lambda: {str(f): hashlib.sha256(f.read_bytes()).hexdigest() for f in robo.SITE.rglob("*") if f.is_file()}

def coleta_falsa():
    """Refaz uma coleta no formato da Câmara a partir do site guardado."""
    r, p, busca = robo.ler(robo.SITE); m = {}
    dia = {x[0]: x[4] for x in busca["ped"]}
    cargo = {v: k for k, v in robo.montar.FUNCAO.items()}
    for v in r["vereadores"]:
        for x in p[v["id"]]:
            y = m.setdefault(x[0], dict(id=x[0], slug=x[1], numero=x[2].split(" ")[-1].split("/")[0], nome_materia=x[2], tipo=dict(id=x[3], descricao=r["tipos"][str(x[3])]),
                situacao={"Aprovada": "aprovado", "Aprovada na primeira votação": "1º turno"}.get(x[4], "x"), ementa=x[6], ano=x[7], data_publicacao=dia.get(x[0]) or f"{x[7]}-03-01", midias=[], vereadores=[]))
            y["vereadores"].append(dict(vereador_id=v["id"], vereador=dict(id=v["id"])))
    vers = [dict(id=v["id"], nome=v["completo"], nome_exibicao=v["raw"], slug=v["slug"], funcao_gestao=[dict(funcao_id=cargo[v["funcao"]])]) for v in r["vereadores"] if v.get("oficial")]
    return dict(quando=r["quando"], mats=list(m.values()), vers=vers, votacoes=r["votacoes"], salario=dict(r["salario"]))

base, antes, ruim = coleta_falsa(), foto(), 0
def caso(nome, mexer, espera_barrar=True):
    global ruim
    b = copy.deepcopy(base); mexer(b)
    motivo = simular(b)     # qualquer outro erro derruba o teste, para não contar como trava que funcionou
    ok = (motivo is not None) == espera_barrar and foto() == antes; ruim += not ok
    print(("OK   " if ok else "ERRO ") + nome + " -> " + (f"barrado: {motivo[:150]}" if motivo else "aceito"))

def simular(b):
    try: robo.rodar(b, gravar=False)
    except robo.Barrado as e: return str(e)

def corta(b): b["mats"] = b["mats"][:len(b["mats"]) // 2]
def some(b):
    i = b["vers"][0]["id"]; b["mats"] = [m for m in b["mats"] if not any(q["vereador_id"] == i for q in m["vereadores"])]
def sem_texto(b):
    for m in b["mats"][:500]: m["ementa"] = ""
def outro_texto(b):
    for m in b["mats"][:500]: m["ementa"] = "texto trocado"
def repete(b): b["mats"] += b["mats"][:100]
def incha(b): b["mats"] += [dict(m, id=10**7 + i) for i, m in enumerate(b["mats"][:2000])]
def campo(b): del b["mats"][5]["vereadores"]
def ano(b): b["mats"][0]["ano"] = 2019
def vers(b): b["vers"] = b["vers"][:8]
def cargo(b):
    for v in b["vers"]: v["funcao_gestao"] = []
def nada(b): b["mats"] = []
for n, f in (("metade das propostas", corta), ("nenhuma proposta", nada), ("um vereador sem propostas", some), ("500 propostas sem texto", sem_texto), ("500 textos trocados", outro_texto),
             ("propostas repetidas", repete), ("2.000 propostas novas de uma vez", incha), ("campo faltando", campo), ("ano errado", ano), ("lista de vereadores cortada", vers), ("cargos vazios", cargo)): caso(n, f)
def cai(b): b["salario"]["total"] *= .9
def pula(b): b["salario"]["total"] += 3e6
def dobra(b): b["salario"]["mensal"] *= 2
def volta(b): b["salario"]["ate"] = "2026-01"
for n, f in (("salários diminuíram", cai), ("salários saltaram sem mês novo", pula), ("salário mensal dobrou", dobra), ("folha perdeu meses", volta)): caso(n, f)
# licitações (PNCP): dado ruim não entra, mas também não trava o resto do site (fica a lista anterior)
LC = robo.SITE / "dados" / "licitacoes.js"
lic = robo.json.loads((t := LC.read_text(encoding="utf-8"))[t.index("=") + 1:].rstrip().rstrip(";")) if LC.exists() else None
for n, mexe in () if lic is None else (("licitações cortadas", lambda l: l["itens"].__delitem__(slice(100, None))), ("licitação de outro órgão", lambda l: l["itens"][0].__setitem__(9, "00000000000000/2026/1")),
                ("licitações fora de ordem", lambda l: l["itens"].reverse()),
                ("CPF de pessoa física no vencedor", lambda l: next(r for r in l["itens"] if r[10])[10][0].__setitem__(1, "12345678901")),
                ("CPF no texto de uma punição", lambda l: next(r for r in l["itens"] if r[10])[10][0].__setitem__(slice(3, None), [[["CEIS", "x", "", "", "y", "TO", "", "1", "", "", "", "sócio 123.456.789-01"]]])),
                ("compras sem vencedor", lambda l: [r.__setitem__(10, []) for r in l["itens"]])):
    l = copy.deepcopy(lic); mexe(l); m = robo.licitacoes.conferir(l, robo.HOJE); ruim += m is None
    print(("OK   " if m else "ERRO ") + n + " -> " + (f"recusada: {m}" if m else "aceita"))
# motivo das punições em português simples, sem CPF
for n, ok in (("motivo de fraude", robo.licitacoes.punicoes.motivo("LEI 14133 - ART. 155, IX", "") == ("Fraudou a licitação ou o contrato", "f")),
              ("motivo anticorrupção", robo.licitacoes.punicoes.motivo("LEI 12846 - ART. 5, IV, D", "")[1] == "a"),
              ("CPF apagado do texto do órgão", "123" not in robo.licitacoes.punicoes.limpa_obs("Fraude na entrega, sócio 123.456.789-01 assinou"))):
    ruim += not ok; print(("OK   " if ok else "ERRO ") + n)
# Tribunais de Contas: dado ruim não entra (fica a lista anterior) e CPF nunca passa
TB = robo.SITE / "dados" / "tribunais.js"
trib = robo.json.loads((t := TB.read_text(encoding="utf-8"))[t.index("=") + 1:].rstrip().rstrip(";")) if TB.exists() else None
for n, mexe in () if trib is None else (("decisões cortadas", lambda d: d["tce"].__delitem__(slice(10, None))), ("decisão de órgão de outra cidade", lambda d: d["tce"][0].__setitem__(3, "Prefeitura Municipal de Gurupi")),
                ("decisões fora de ordem", lambda d: d["tce"].reverse()), ("sumiram as contas do prefeito", lambda d: d.__setitem__("tce", [r for r in d["tce"] if r[10] != "prefeito"])),
                ("CPF com pontos numa decisão", lambda d: d["tce"][0][7].append(["multa", "Aplicar multa a Fulano, CPF 123.456.789-01", []])),
                ("CPF sem pontos numa decisão", lambda d: d["tce"][0][7].append(["multa", "Aplicar multa a Fulano, 12345678901, Secretário", []]))):
    d = copy.deepcopy(trib); mexe(d); m = robo.tribunais.conferir(d, robo.HOJE); ruim += m is None
    print(("OK   " if m else "ERRO ") + n + " -> " + (f"recusada: {m}" if m else "aceita"))
for n, ok in (("CPF apagado do texto da decisão", "12345678901" not in robo.tribunais.limpa("aos senhores Fulano de Tal, 12345678901, Secretário Municipal") and "123.456" not in robo.tribunais.limpa("Fulano - CPF: 123.456.789-01")),
              ("decisão de órgão do Estado não entra", not robo.tribunais.de_araguaina("HOSPITAL REGIONAL DE ARAGUAÍNA - SECRETARIA DE ESTADO DA SAÚDE")),
              ("ordem interna do Tribunal fica de fora", robo.tribunais.itens("8.1. Determinar à Secretaria da Segunda Câmara que publique a decisão.\n8.2. Recomendar ao gestor que melhore o controle.") == [["rec", "Recomendar ao gestor que melhore o controle.", []]])):
    ruim += not ok; print(("OK   " if ok else "ERRO ") + n)
caso("tribunais ruins mantêm a lista anterior", lambda b: b.__setitem__("trib", dict(quando="x", tce=[], tcu=[])), espera_barrar=False)
caso("licitações ruins mantêm a lista anterior", lambda b: b.__setitem__("lic", dict(quando="x", itens=[])), espera_barrar=False)
m = simular(copy.deepcopy(base)); ruim += m is not None or foto() != antes
print(("ERRO " if m else "OK   ") + "coleta normal -> " + (f"barrado: {m}" if m else "aceita"))
sys.exit(1 if ruim else 0)
