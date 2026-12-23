"""Monta os arquivos do site a partir dos dados baixados da Câmara de Araguaína. Quem chama é o robo.py.
O mapa do Radar Palmas (posicoes.json) não existe aqui: a função mapa() fica, mas não é chamada."""
import json, re, shutil, subprocess, collections, unicodedata
from pathlib import Path
from grupos import grupo, GRUPOS, limpo
import temas
import lugares, datetime

AQUI = Path(__file__).resolve().parent
SITE, CACHE = AQUI / "site", AQUI / "cache"
ANOS = (2025, 2026)   # o robo.py acrescenta o ano novo sozinho
FUNCAO = {1: "Suplente", 2: "Suplente em exercício", 3: "Titular", 4: "Licenciado"}

MIN = set("a à ao aos as às o os e em de da do das dos na no nas nos para por pelo pela pelos pelas com que sem sob sobre entre até ou um uma uns umas".split())
SIG = set("II III IV VI VII VIII IX XI XII XIII XIV XV TO PL UBS UBSF UPA SUS CMEI ETI CRAS CAPS LED PCD SAMU APM TEA OAB BR QD LT NS LO".split())
def titulo(t, nome=False):
    """Texto todo em maiúsculas vira iniciais maiúsculas, mais fácil de ler. As palavras não mudam."""
    t = re.sub(r"\s+", " ", t or "").strip()
    letras = [c for c in t if c.isalpha()]
    if not letras or sum(c.isupper() for c in letras) / len(letras) < .6: return t
    i = 0
    def p(m):
        nonlocal i
        w = m.group(); i += 1
        if w.upper() in SIG: return w
        antes = re.search(r"\b(AV|AVENIDA|RUA|BLOCO|QUADRA)\.? $", m.string[max(0, m.start() - 9):m.start()], re.I)
        if antes and len(w) == 1: return w
        if i > 1 and w.lower() in MIN: return w.lower()
        if len(w) == 1: return w
        return w[0] + w[1:].lower()
    return re.sub(r"[^\W\d_]+", p, t)

def slug(s):
    s = unicodedata.normalize("NFD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")

def situacao(s):
    s = (s or "").lower()
    if "1º turno" in s: return "Aprovada na primeira votação"
    if s.startswith("aprovad"): return "Aprovada"
    if s.startswith("arquivad"): return "Arquivada"
    if s.startswith("rejeitad"): return "Rejeitada"
    if s.startswith("retirado") and "pauta" not in s: return "Retirada"
    if s == "apresentado no plenário": return "Apresentada"
    return "Em andamento"

def gravar(nome, expr, obj):
    (SITE / "dados").mkdir(parents=True, exist_ok=True)
    (SITE / "dados" / nome).write_text(expr + "=" + obj + ";\n", encoding="utf-8")

J = lambda o: json.dumps(o, ensure_ascii=False, separators=(",", ":"))

def montar(b):
    pessoas = {}
    def pessoa(v): return pessoas.setdefault(v["id"], dict(id=v["id"], raw=v["nome_exibicao"], nome=titulo(v["nome_exibicao"]), completo=titulo(v["nome"]),
                                             slug=v.get("slug") or slug(v["nome_exibicao"]), funcao=None, foto=None))
    for v in b["vers"]:
        x = pessoa(v)
        f = v.get("funcao_gestao") or []
        x["funcao"] = FUNCAO.get(f[0]["funcao_id"]) if f else None
        x["foto"] = (v.get("foto") or {}).get("url")
        x["oficial"] = True
    for v in b["antigos"]:      # já estiveram no site e saíram da lista atual da Câmara
        if v["id"] not in pessoas: pessoas[v["id"]] = dict(id=v["id"], raw=v["raw"], nome=v["nome"], completo=v["completo"], slug=v["slug"], funcao=None, foto=None)
    props = collections.defaultdict(list)
    for m in b["mats"]:
        for q in m["vereadores"]:
            if q["vereador"] and q["vereador_id"] in pessoas: props[q["vereador_id"]].append(m)
    out = []
    for x in pessoas.values():
        i = x["id"]
        c = collections.Counter((m["tipo"]["id"], m["ano"]) for m in props[i])
        x["tipos"] = [[t, *(c[(t, a)] for a in ANOS)] for t in sorted({k[0] for k in c}, key=lambda t: -sum(c[(t, a)] for a in ANOS))]
        g = collections.Counter(grupo(m["tipo"]["id"], m["ementa"])[0] for m in props[i])
        x["grupos"] = [g[k] for k in GRUPOS]
        tm = collections.Counter(temas.tema(m["ementa"], grupo(m["tipo"]["id"], m["ementa"])[0]) for m in props[i])
        x["temas"] = [tm[k] for k in temas.CHAVES]
        f = SITE / "fotos" / f"{i}.jpg"
        if x["foto"] and not f.exists() and shutil.which("ffmpeg"):     # sem foto, o site mostra as iniciais
            f.parent.mkdir(exist_ok=True, parents=True); o = CACHE / f"foto{i}"; CACHE.mkdir(exist_ok=True)
            if not subprocess.run(["curl", "-sfL", "-m", "60", "-o", str(o), x["foto"].replace(" ", "%20")]).returncode:
                subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(o), "-vf", "crop='min(iw,ih)':'min(iw,ih)':(iw-ow)/2:0,scale=176:176", "-q:v", "4", str(f)])
            o.unlink(missing_ok=True)
        x["foto"] = f.exists()
        ms = sorted(props[i], key=lambda m: m["id"], reverse=True)
        gravar(f"{x['slug']}.js", f"DADOS[{J(x['slug'])}]", "[\n" + ",\n".join(
            J([m["id"], m["slug"], m["nome_materia"], m["tipo"]["id"], situacao(m["situacao"]), len(m["vereadores"]), titulo(m["ementa"]), m["ano"], *grupo(m["tipo"]["id"], m["ementa"])[:2]]) for m in ms) + "\n]")
        out.append(x)
    out.sort(key=lambda x: slug(re.sub(r"^(Dr\.|Professora|Pastor) ", "", x["nome"])))
    r = dict(quando=b["quando"], anos=ANOS, votacoes=b["votacoes"], salario=b["salario"], tipos={m["tipo"]["id"]: m["tipo"]["descricao"] for m in b["mats"]})
    gravar("resumo.js", "var RESUMO", J(r)[:-1] + ',"vereadores":[\n' + ",\n".join(J(x) for x in out) + "\n]}")
    montar_busca(b, out)
    print(len(out), "vereadores")

def datas(mats):
    """Primeira data de cada pedido no sistema. Como a Câmara cadastrou muitos pedidos com atraso, a ordem dos números
    serve para (1) aceitar ou não a data escrita no arquivo e (2) não chamar de repetido o que só foi cadastrado tarde."""
    D = datetime.date.fromisoformat
    base = {}
    for m in mats:
        c = [D(x[:10]) for x in (m["data_publicacao"], (m.get("tramitacao") or {}).get("data")) if x]
        if c: base[m["id"]] = min(c)
    num = lambda m: int(re.sub(r"\D", "", m["numero"]) or 0)
    mostra, estima = {}, {}
    lista = collections.defaultdict(list)
    for m in mats:
        if m["id"] in base: lista[(m["tipo"]["id"], m["ano"])].append(m)
    for l in lista.values():
        l.sort(key=num)
        for i, m in enumerate(l):
            viz = sorted(base[x["id"]] for x in l[i:i + 40])
            e = viz[len(viz) // 5]
            d = base[m["id"]]
            for f in m["midias"]:
                g = re.search(r"(\d\d)\.+(\d\d)\.+(?:20)?(\d\d)\b", f["file_name"])
                try: x = datetime.date(2000 + int(g[3]), int(g[2]), int(g[1]))
                except (TypeError, ValueError): continue
                if x < d and abs((x - e).days) <= 12: d = x
            mostra[m["id"]], estima[m["id"]] = d, min(d, e)
    return mostra, estima

RECENTES = 300     # quantas propostas a página inicial pode mostrar, das mais novas para as mais antigas
CURTO = {"bairro": "Melhoria no bairro", "pergunta": "Pergunta ou cobrança", "homenagem": "Homenagem", "lei": "Proposta de lei", "outro": "Outro"}
def recentes(b, idx, mostra, nt, ped, tp, tx, rep, bonito):
    """Página inicial: números da cidade, temas e lugares mais pedidos, pedidos que voltaram e as propostas mais novas.
    propostas.js tem todas, para abrir um grupo inteiro; só é baixado quando a pessoa pede."""
    todas = [m for m in b["mats"] if any(q["vereador_id"] in idx for q in m["vereadores"]) and m["id"] in mostra]
    todas.sort(key=lambda m: (mostra[m["id"]], m["ano"], int(re.sub(r"\D", "", m["numero"]) or 0), m["id"]), reverse=True)
    linhas, gs = [], collections.Counter()
    for m in todas:
        g, sub = grupo(m["tipo"]["id"], m["ementa"])[:2]
        gs[g] += 1
        tipos = lugares.tipos(lugares.norma(m["ementa"])) if g == "bairro" else []
        rot = lugares.TIPOS[nt[tipos[0]]][1] if tipos else sub if g == "homenagem" and sub else CURTO[g]
        linhas.append(J([m["id"], m["slug"], m["tipo"]["id"], m["nome_materia"].split(" ")[-1], str(mostra[m["id"]]), titulo(m["ementa"]), rot,
                         [idx[q["vereador_id"]] for q in m["vereadores"] if q["vereador_id"] in idx], g]))
    temas, onde = collections.Counter(), collections.Counter()
    for m in ped:
        if grupo(m["tipo"]["id"], m["ementa"])[0] != "bairro": continue
        for k in tp[m["id"]]: temas[k] += 1
        r, q, bs = lugares.lugar(tx[m["id"]])
        for x in {*(bonito(re.sub(r"^(setor|bairro) (?!sul)", "", x)) for x in bs), *(f"{n} {l.capitalize()}" for n, l in q)}: onde[x] += 1
    rs = [[x[0], x[1], x[2], x[3], len(x[4]), x[5], len({k for i in x[4] for k in ped_aut(ped[i], idx)}),
           min(str(mostra[ped[i]["id"]]) for i in x[4]), max(str(mostra[ped[i]["id"]]) for i in x[4])] for x in rep]
    topo = dict(total=len(todas), tipos=[x[1] for x in lugares.TIPOS], grupos=[gs[k] for k in GRUPOS], temas=temas.most_common(6), lugares=onde.most_common(12), rep=rs)
    gravar("recentes.js", "var RECENTES", J(topo)[:-1] + ',"lista":[\n' + ",\n".join(linhas[:RECENTES]) + "\n]}")
    gravar("propostas.js", "var TODAS", "[\n" + ",\n".join(linhas) + "\n]")
ped_aut = lambda m, idx: [idx[q["vereador_id"]] for q in m["vereadores"] if q["vereador_id"] in idx]

ROMANOS = {"1": "I", "2": "II", "3": "III", "4": "IV"}
def montar_busca(b, pessoas):
    idx = {x["id"]: i for i, x in enumerate(pessoas)}
    ped = [m for m in b["mats"] if any(q["vereador_id"] in idx for q in m["vereadores"]) and grupo(m["tipo"]["id"], m["ementa"])[0] in ("bairro", "pergunta", "outro")]
    mostra, estima = datas(b["mats"])
    ped.sort(key=lambda m: (mostra.get(m["id"], datetime.date.min), m["id"]), reverse=True)
    acc = collections.defaultdict(collections.Counter)
    for m in b["mats"]:
        for w in re.findall(r"[^\W\d_]+", m["ementa"] or ""): acc[limpo(w)][w.lower()] += 1
    def bonito(s):
        w = []
        for i, p in enumerate(s.split()):
            q = acc[p].most_common(1)[0][0] if acc.get(p) else p
            if acc.get(p) and limpo(q) == q: q = next((k for k, n in acc[p].most_common() if k != q and n > acc[p][q] * .25), q)
            w.append(q.upper() if len(p) <= 3 and p not in ("da", "de", "do", "dos", "das", "rua", "sao", "bom", "rio", "sol", "fe", "sul", "vao", "meu") else q if i and p in ("da", "de", "do", "dos", "das") else q.capitalize())
        x = " ".join(w)
        x = re.sub(r"\b(NS|LO|TLO|TNS|SF|SR|NE|NW|T|P) (\d+)\b", r"\1-\2", x)
        return re.sub(r"(Aureny|Fé|Dulce|Flamboyant|Vitória|Araras) ([1-4])\b", lambda m: m[1] + " " + ROMANOS[m[2]], x)
    tx = {m["id"]: lugares.norma(m["ementa"]) for m in ped}
    lugares.aprender(tx.values())
    nt = {k: i for i, (k, _, _) in enumerate(lugares.TIPOS)}
    tp = {m["id"]: [nt[k] for k in lugares.tipos(tx[m["id"]])] for m in ped}
    gr, com = collections.defaultdict(list), 0
    for i, m in enumerate(ped):
        com += any(lugares.lugar(tx[m["id"]]))
        for c in lugares.chaves(tx[m["id"]]):
            for k in tp[m["id"]]: gr[(c, k)].append(i)
    rep = []
    for ((tip, nome, area), k), l in gr.items():
        l = [i for i in l if ped[i]["id"] in mostra]     # sem data (a Câmara não respondeu o detalhe): fica fora do cruzamento
        ds ={mostra[ped[i]["id"]] for i in l}; es = [estima[ped[i]["id"]] for i in l]
        if len(ds) < 2 or (max(es) - min(es)).days < 30: continue     # volta = pelo menos 30 dias entre o primeiro e o último
        ar = re.sub(r"\+", " e ", area); ar = bonito(re.sub(r"^(setor|bairro) (?!sul)", "", ar)) if area else ""
        ar = re.sub(r"\bE\b", "e", ar)
        if ar[:1].isdigit(): ar = "Quadra " + ar if " e " not in ar else "entre as quadras " + ar
        rep.append([0 if tip == "rua" else 1, ("Quadra " if tip == "quadra" else "") + bonito(nome), ar, k, l, len(ds), f"{nome} {area}"])
    rep.sort(key=lambda x: (-x[5], -len(x[4]), x[1], x[2]))
    linhas = [J([m["id"], m["slug"], m["nome_materia"].split(" ")[-1], [idx[q["vereador_id"]] for q in m["vereadores"] if q["vereador_id"] in idx],
                 str(mostra.get(m["id"], "")), titulo(m["ementa"]), situacao(m["situacao"]), tp[m["id"]]]) for m in ped]
    ant = {k: f"{n} {l}" for k, (n, l) in lugares.ANTIGA.items()}
    gravar("busca.js", "var BUSCA", '{"tipos":' + J([x[1] for x in lugares.TIPOS]) + f',"comLugar":{com},"antiga":' + J(ant) + ',"rep":[\n' + ",\n".join(J(x) for x in rep) + '\n],"ped":[\n' + ",\n".join(linhas) + "\n]}")
    recentes(b, idx, mostra, nt, ped, tp, tx, rep, bonito)
    print(len(ped), "pedidos;", com, "com lugar;", sum(x[0] == 0 for x in rep), "repetidos por rua;", sum(x[0] for x in rep), "por quadra")

# ---------- mapa: onde cada vereador fez pedidos ----------
REGIOES = ["Plano Diretor Norte", "Plano Diretor Sul", "Região Sul: Taquaralto, Aurenys e Taquari", "Distritos: Taquaruçu e Buritirana"]
SUL_N = re.compile(r"^(taquari|sonia regina|irma dulce|janaina|laila|maria rosa|santa helena|jardim vitoria|araras|recanto das araras|flamboyant|morada do sol|sol nascente|ipe amarelo|novo horizonte|setor sul|setor palmas sul|jardim paulista|santa fe)\b")
DIST_N = re.compile(r"^(taquarucu|buritirana)\b")
ACENTO = {"Fe": "Fé", "Irma": "Irmã", "Sonia": "Sônia", "Taquarucu": "Taquaruçu", "Uniao": "União", "Barbara": "Bárbara", "Ipe": "Ipê", "Janaina": "Janaína",
          "Vitoria": "Vitória", "Agua": "Água", "Universitario": "Universitário", "Fumaca": "Fumaça", "Canaa": "Canaã", "Capadocia": "Capadócia"}
def mapa(ped, tx, idx):
    """Conta, por vereador, os bairros e quadras citados nos pedidos. A posição é aproximada (posicoes.json)."""
    pos = json.load(open(AQUI / "posicoes.json", encoding="utf-8"))
    def grade(num, lado):
        r, d = int(num[:-2]), int(num[-2:])
        if not (1 <= d <= 14 and 1 <= r <= 15): return None
        x = [(1 if d % 2 == 0 else -1) * ((d + 1) // 2 - .5), (1 if lado == "norte" else -1) * (r - .5), 1]
        return [sum(a * b for a, b in zip(pos["grade"][c], x)) for c in range(2)]
    def onde(k, n):
        if k == "q": return pos["quadras"].get(n) or grade(*n.split())
        p = pos["bairros"].get(n) or pos["bairros"].get(re.sub(r" [1-5]$", "", n))
        return p and p[:2]
    def regiao(k, n, p):
        if k == "q": return 0 if n.endswith("norte") else 1
        if DIST_N.match(n): return 3
        if SUL_N.match(n): return 2
        if p: return 3 if p[1] > -48.25 else 2 if p[0] < -10.28 else 0 if p[0] > -10.19 else 1
        return -1
    def nome(k, n):
        if k == "q": a, b = n.split(); return f"Quadra {a} {b.capitalize()}"
        n = re.sub(r"\b([1-5])$", lambda m: ROMANOS[m[1]] if m[1] in ROMANOS else m[1], n)
        return " ".join(w if w in ("da", "de", "do", "dos", "das") or w in ROMANOS.values() else ACENTO.get(w.capitalize(), w.capitalize()) for w in n.split())
    tot, por = collections.Counter(), collections.defaultdict(collections.Counter)
    for m in ped:
        r, q, bs = lugares.lugar(tx[m["id"]])
        for c in {("b", x) for x in bs} | {("q", f"{a} {l}") for a, l in q}:
            tot[c] += 1
            for a in ped_aut(m, idx): por[a][c] += 1
    lug, ix = [], {}
    for (k, n), t in sorted(tot.items(), key=lambda x: (-x[1], x[0])):
        p = onde(k, n); ix[(k, n)] = len(lug)
        lug.append([nome(k, n), round(p[0], 5) if p else None, round(p[1], 5) if p else None, t, regiao(k, n, p)])
    out = {"regioes": REGIOES, "lugares": lug, "por": {str(a): sorted([[ix[c], x] for c, x in l.items()], key=lambda y: (-y[1], y[0])) for a, l in sorted(por.items())}}
    gravar("mapa.js", "var MAPA", J(out))
