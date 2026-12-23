"""Robô diário do Radar Araguaína: baixa os dados da Câmara de Araguaína, confere e só então troca os arquivos do site.

python robo.py                    coleta, confere e monta
python robo.py --aceitar-mudanca  aceita diferença grande em relação à última versão boa
                                  (coleta incompleta continua barrada)

Saída 0: pode publicar. Saída 1: barrado, a pasta site/ não foi tocada.
"""
import json, re, shutil, subprocess, sys, tempfile, time, datetime, collections, os
from pathlib import Path
import montar, salarios, licitacoes, tribunais, camara

AQUI = Path(__file__).resolve().parent
SITE = AQUI / "site"
HOJE = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=-3))).date()   # hora do Tocantins
ANOS = tuple(range(2025, HOJE.year + 1))

class Barrado(Exception): pass

def exige(ok, motivo):
    if not ok: raise Barrado(motivo)

# ---------- 1. coleta ----------
def slug(s):
    return montar.slug(s)

def limpa_nome(s):
    return " ".join(re.sub(r"^\s*Ver(\.|eador[a]?)\s+", "", s or "").split())

def e_vereador(p):
    return bool(re.match(r"\s*Ver(\.|eador)", p.get("nome") or ""))

def converter(brutos, parl, det):
    """Põe os dados do sistema da Câmara de Araguaína no formato que o montar.py usa."""
    vers = [dict(id=x["ID"], nome=limpa_nome(x["nome"]), nome_exibicao=limpa_nome(x["nome"]), slug=slug(limpa_nome(x["nome"])),
                 funcao_gestao=[dict(funcao_id=3 if (x.get("tipo_mandato") or "").lower() == "titular" else 2)] if (x.get("situacao") or "").lower() == "em atividade" else [],
                 foto=dict(url=x.get("url_foto"))) for x in parl]
    atuais = {v["id"] for v in vers}
    antigos, mats = {}, []
    for x in brutos:
        esp = x.get("id_especie")
        if esp not in camara.TIPOS: continue
        ps = [p for p in x.get("proponente") or [] if e_vereador(p)]
        if not ps: continue
        for p in ps:
            if p["ID"] not in atuais and p["ID"] not in antigos:
                n = limpa_nome(p["nome"]); antigos[p["ID"]] = dict(id=p["ID"], raw=n, nome=n, completo=n, slug=slug(n))
        d = det.get(str(x["ID"])) or {}
        mats.append(dict(id=x["ID"], slug=slug(f'{x.get("sigla_especie") or ""}-{x["numero"]}-{x["ano"]}'), numero=str(x["numero"]),
                         nome_materia=f'{camara.TIPOS[esp]} {x["numero"]}/{x["ano"]}', situacao=d.get("ultima") or "", ementa=x.get("ementa") or "",
                         ano=x["ano"], tipo=dict(id=esp, descricao=camara.TIPOS[esp]),
                         vereadores=[dict(vereador_id=p["ID"], vereador=dict(id=p["ID"])) for p in ps], midias=[],
                         data_publicacao=d.get("data") or None, tramitacao=dict(data=d.get("data_ultima")) if d.get("data_ultima") else None))
    return mats, vers, list(antigos.values())

def coletar():
    try:
        brutos = []
        for a in ANOS:
            l = camara.lista(a); print(f"{a}: {len(l)} documentos no sistema da Câmara"); brutos += l
        parl = camara.parlamentares()
        det = camara.detalhes([x for x in brutos if x.get("id_especie") in camara.TIPOS], HOJE)
    except camara.Ruim as e: raise Barrado(str(e))
    mats, vers, antigos = converter(brutos, parl, det)
    try: sal = salarios.coletar(HOJE)
    except salarios.Ruim as e: raise Barrado(str(e))
    print(f"salários até {sal['ate']}: R$ {sal['total']:,.2f}")
    print(f"{len(mats)} propostas de vereadores; {len(vers)} vereadores na lista da Câmara; {len(antigos)} que já saíram")
    try:
        t = (SITE / "dados" / "licitacoes.js").read_text(encoding="utf-8"); anterior = json.loads(t[t.index("=") + 1:].rstrip().rstrip(";"))
    except (OSError, ValueError): anterior = None
    try: lic = licitacoes.coletar(HOJE, anterior)
    except licitacoes.Ruim as e: lic = None; avisar(f"⚠️ Licitações não atualizadas hoje (fica a última versão boa): {e}")
    try: trib = tribunais.coletar(HOJE)
    except tribunais.Ruim as e: trib = None; avisar(f"⚠️ Decisões dos Tribunais de Contas não atualizadas hoje (fica a última versão boa): {e}")
    return dict(quando=HOJE.strftime("%d/%m/%Y"), mats=mats, vers=vers, saidos=antigos, votacoes=0, salario=sal, lic=lic, trib=trib)

# ---------- 2. a coleta está inteira? ----------
def conferir_coleta(b):
    s = b["salario"]; exige(s["total"] > 5e6 and 10000 < s["mensal"] < 60000 and 19 <= s["pessoas"] < 60, "o total de salários veio estranho")
    ids = set()
    for m in b["mats"]:
        falta = [k for k in ("id", "slug", "numero", "nome_materia", "situacao", "ementa", "ano", "tipo", "vereadores", "midias", "data_publicacao") if k not in m]
        exige(not falta, f"proposta {m.get('id')} veio sem {', '.join(falta)}")
        exige(m["ano"] in ANOS, f"proposta {m['id']} veio com ano {m['ano']}")
        exige(m["tipo"] and m["tipo"].get("id") and m["slug"] and m["nome_materia"], f"proposta {m['id']} veio sem tipo ou nome")
        ids.add(m["id"])
    exige(len(ids) == len(b["mats"]), "há propostas repetidas")
    n = len(b["mats"])
    vazias = sum(not (m["ementa"] or "").strip() for m in b["mats"]); exige(vazias <= n * .02, f"{vazias} propostas sem texto")
    soltas = sum(not any(q.get("vereador") for q in m["vereadores"]) for m in b["mats"]); exige(soltas <= n * .04, f"{soltas} propostas sem vereador")
    exige(15 <= len(b["vers"]) <= 40, f"a lista de vereadores veio com {len(b['vers'])} nomes")
    for v in b["vers"]: exige(v.get("id") and v.get("nome_exibicao") and v.get("nome"), "vereador sem nome na lista")
    sem = sum(not (v.get("funcao_gestao") or []) for v in b["vers"]); exige(sem <= 3, f"{sem} vereadores vieram sem o cargo")

# ---------- 3. mudou demais? / o site saiu certo? ----------
def ler(pasta):
    """Lê um site pronto: resumo, propostas de cada vereador e pedidos da busca."""
    def js(f):
        t = f.read_text(encoding="utf-8"); return json.loads(t[t.index("=") + 1:].rstrip().rstrip(";"))
    r = js(pasta / "dados" / "resumo.js")
    return r, {v["id"]: js(pasta / "dados" / f"{v['slug']}.js") for v in r["vereadores"]}, js(pasta / "dados" / "busca.js")

def conferir_site(pasta, b):
    r, p, busca = ler(pasta)
    exige((pasta / "index.html").stat().st_size > 15000, "a página principal está faltando")
    exige(len({v["slug"] for v in r["vereadores"]}) == len(r["vereadores"]), "dois vereadores com o mesmo endereço")
    real = collections.Counter(q["vereador_id"] for m in b["mats"] for q in m["vereadores"])
    for v in r["vereadores"]:
        n = len(p[v["id"]])
        exige(n == sum(sum(t[1:]) for t in v["tipos"]) == sum(v["grupos"]) == real[v["id"]], f"os números de {v['nome']} não fecham")
        for x in ("pres", "extra"): exige(x not in v, "a presença voltou para o site")
    t = (pasta / "dados" / "recentes.js").read_text(encoding="utf-8"); rec = json.loads(t[t.index("=") + 1:].rstrip().rstrip(";"))
    ds = [x[4] for x in rec["lista"]]
    exige(len(ds) >= 50 and ds == sorted(ds, reverse=True) and ds[0] <= HOJE.isoformat(), "as propostas recentes estão fora de ordem")
    exige(all(x[7] and max(x[7]) < len(r["vereadores"]) for x in rec["lista"]), "uma proposta recente sem autor")
    exige(len(busca["ped"]) > 0 and len(busca["tipos"]) > 0, "a busca ficou vazia")
    tam = len(busca["ped"])
    exige(all(len(x[4]) >= 2 and max(x[4]) < tam for x in busca["rep"]), "a lista de pedidos repetidos está errada")
    exige(all(0 <= k < len(r["vereadores"]) for x in busca["ped"] for k in x[3]), "um pedido aponta para um vereador que não existe")
    exige(all(len(v.get("temas", [])) == 4 and sum(v["temas"]) <= sum(v["grupos"]) for v in r["vereadores"]) and sum(sum(v["temas"]) for v in r["vereadores"]) >= 300, "a contagem por assunto (saúde, educação...) veio estranha")
    lc = pasta / "dados" / "licitacoes.js"; exige(lc.exists() or not (SITE / "dados" / "licitacoes.js").exists(), "as licitações sumiram do site")
    if lc.exists(): t = lc.read_text(encoding="utf-8"); motivo = licitacoes.conferir(json.loads(t[t.index("=") + 1:].rstrip().rstrip(";")), HOJE); exige(not motivo, f"licitações: {motivo}")
    tb = pasta / "dados" / "tribunais.js"; exige(tb.exists() or not (SITE / "dados" / "tribunais.js").exists(), "as decisões dos Tribunais de Contas sumiram do site")
    if tb.exists(): t = tb.read_text(encoding="utf-8"); motivo = tribunais.conferir(json.loads(t[t.index("=") + 1:].rstrip().rstrip(";")), HOJE); exige(not motivo, f"tribunais: {motivo}")
    for f in (pasta / "dados").glob("*.js"): exige("email_publico" not in f.read_text(encoding="utf-8"), "dado que não devia sair no site")
    return r, p, busca

def comparar(antes, agora):
    """Compara com a última versão boa. Devolve tudo o que parece estranho."""
    (r0, p0, b0), (r1, p1, b1), e = antes, agora, []
    def props(p): return {x[0]: x for l in p.values() for x in l}
    a, n = props(p0), props(p1)
    sumiu, novo = len(a.keys() - n.keys()), len(n.keys() - a.keys())
    if sumiu > max(15, len(a) * .005): e.append(f"sumiram {sumiu} propostas que estavam no site")
    if novo > max(400, len(a) * .1): e.append(f"entraram {novo} propostas de uma vez")
    for v in r0["vereadores"]:
        i = v["id"]
        if i not in p1: e.append(f"{v['nome']} sumiu do site"); continue
        x, y = len(p0[i]), len(p1[i])
        if x - y > max(5, x * .05): e.append(f"{v['nome']} caiu de {x} para {y} propostas")
    o0, o1 = ({v["id"] for v in r["vereadores"] if v.get("oficial")} for r in (r0, r1))
    if len(o0 ^ o1) > 5: e.append(f"a lista de vereadores mudou em {len(o0 ^ o1)} nomes")
    ig = a.keys() & n.keys()
    tx = sum(a[i][6] != n[i][6] for i in ig)
    if tx > max(50, len(ig) * .02): e.append(f"{tx} propostas mudaram de texto")
    for k, nome in ((5, "pedidos na busca"), (4, "repetidos")):
        x, y = (len(z["ped" if k == 5 else "rep"]) for z in (b0, b1))
        if abs(x - y) > max(400 if k == 5 else 60, x * .1): e.append(f"{nome}: de {x} para {y}")
    e += salarios.estranho(r0.get("salario"), r1["salario"])
    print(f"comparação: {novo} propostas novas, {sumiu} removidas, {sum(a[i][4] != n[i][4] for i in ig)} mudaram de situação")
    return e

# ---------- 4. tudo junto ----------
def rodar(b, aceitar=False, gravar=True):
    """Monta em pasta separada. Só troca os arquivos do site depois que tudo passou."""
    conferir_coleta(b)
    antes = ler(SITE) if (SITE / "dados" / "resumo.js").exists() else None      # None: primeira vez
    vistos = {v["id"] for v in b["vers"]}
    b["antigos"] = [v for v in (antes[0]["vereadores"] if antes else []) if v["id"] not in vistos]
    b["antigos"] += [v for v in b.get("saidos", []) if v["id"] not in vistos | {x["id"] for x in b["antigos"]}]
    with tempfile.TemporaryDirectory() as tmp:
        novo = Path(tmp) / "site"
        shutil.copytree(SITE, novo); shutil.rmtree(novo / "dados")
        montar.SITE, montar.CACHE, montar.ANOS = novo, Path(tmp) / "cache", ANOS
        montar.montar(b)
        motivo = licitacoes.conferir(b["lic"], HOJE) if b.get("lic") else "não vieram"
        if not motivo: montar.gravar("licitacoes.js", "var LIC", montar.J(b["lic"]))
        else:
            if b.get("lic"): avisar(f"⚠️ Licitações não atualizadas hoje (fica a última versão boa): {motivo}")
            if (SITE / "dados" / "licitacoes.js").exists(): shutil.copy(SITE / "dados" / "licitacoes.js", novo / "dados" / "licitacoes.js")
        motivo = tribunais.conferir(b["trib"], HOJE) if b.get("trib") else "não vieram"
        if not motivo: montar.gravar("tribunais.js", "var TRIB", montar.J(b["trib"]))
        else:
            if b.get("trib"): avisar(f"⚠️ Decisões dos Tribunais de Contas não atualizadas hoje (fica a última versão boa): {motivo}")
            if (SITE / "dados" / "tribunais.js").exists(): shutil.copy(SITE / "dados" / "tribunais.js", novo / "dados" / "tribunais.js")
        agora = conferir_site(novo, b)
        estranho = comparar(antes, agora) if antes else []
        if estranho and aceitar: print("aceito por uma pessoa: " + "; ".join(estranho))
        exige(aceitar or not estranho, "; ".join(estranho))
        if gravar: shutil.copytree(novo, SITE, dirs_exist_ok=True)

def avisar(texto):
    print(texto)
    if os.environ.get("GITHUB_ACTIONS") and texto[:1] in "⛔⚠":     # aparece na página da execução, sem precisar abrir o log
        print(("::error::" if texto.startswith("⛔") else "::warning::") + texto.replace("\n", " "))
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f: f.write(texto + "\n")

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        rodar(coletar(), "--aceitar-mudanca" in sys.argv)
        avisar("✅ Coleta completa e conferida. O site pode ser publicado.")
    except Exception as e:      # qualquer erro barra: na dúvida, não publica
        avisar(f"⛔ NÃO PUBLICADO. O site continua com a última versão boa. Motivo: {e if isinstance(e, Barrado) else type(e).__name__ + ': ' + str(e)}")
        sys.exit(1)
