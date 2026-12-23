"""Licitações e compras da Prefeitura de Araguaína, do Portal Nacional de Contratações Públicas (PNCP).

A lei 14.133/2021 obriga a Prefeitura a publicar ali todas as contratações.
Consulta pública, sem senha: https://pncp.gov.br/api/consulta/swagger-ui/index.html
Só entram as compras do CNPJ da Prefeitura (Município de Araguaína, 01.830.793/0001-39). Câmara e Estado ficam de fora.

Quem venceu: pelos contratos publicados no PNCP; se a compra não tem contrato (registro de preços),
pelo resultado de cada item. O resultado dos itens custa muitos pedidos, então fica guardado em
licitacoes-vencedores.json e só é buscado de novo para compras novas ou ainda sem resultado.
Pessoa física aparece só pelo nome: o CPF nunca vai para o site.
"""
import datetime, json, re, subprocess, time
from pathlib import Path
import punicoes

API = "https://pncp.gov.br/api/consulta/v1/contratacoes/publicacao"
CNPJ = "01830793000139"
MODALIDADES = range(1, 14)       # leilão, concurso, concorrência, pregão, dispensa, inexigibilidade, credenciamento...
GRUPO = (("Pregão", "pregao"), ("Concorrência", "concorrencia"), ("Dispensa", "dispensa"), ("Inexigibilidade", "inexigibilidade"))

class Ruim(Exception): pass

CONTRATOS = "https://pncp.gov.br/api/consulta/v1/contratos"
ITENS = "https://pncp.gov.br/api/pncp/v1/orgaos/{}/compras/{}/{}/itens"
GUARDADO = Path(__file__).resolve().parent / "licitacoes-vencedores.json"
PEDIDOS_ITENS = 300              # por dia, no máximo (~7 min); o resto fica para os próximos dias

def pagina(a, b, mod, p):
    return pedir(f"{API}?dataInicial={a}&dataFinal={b}&codigoModalidadeContratacao={mod}&cnpj={CNPJ}&pagina={p}&tamanhoPagina=50", f"modalidade {mod}, {a}, página {p}")

def pedir(q, onde, lista=False):
    for n in range(6):
        if n: time.sleep(20 * n)       # o portal limita pedidos seguidos: espera e tenta de novo
        r = subprocess.run(["curl", "-s", "-m", "90", "-w", "\n%{http_code}", q], capture_output=True)
        corpo, _, cod = r.stdout.rpartition(b"\n"); cod = cod.decode(errors="replace")
        if cod in ("204", "404") and lista: return []
        if cod == "204": return dict(data=[], totalRegistros=0, totalPaginas=0)
        try: d = json.loads(corpo) if cod == "200" else None
        except ValueError: d = None
        if lista and isinstance(d, list): return d
        if isinstance(d, dict) and isinstance(d.get("data"), list) and isinstance(d.get("totalRegistros"), int): return d
    raise Ruim(f"o PNCP não respondeu ({onde})")

def grupo(nome):
    return next((g for k, g in GRUPO if nome.startswith(k)), "outra")

def titulo(s):
    s = re.sub(r"^\d+\s*[-–]\s*", "", (s or "").strip())
    return s.title() if s.isupper() else s

def janelas(hoje):
    for ano in range(2025, hoje.year + 1):
        yield f"{ano}0101", (hoje.strftime("%Y%m%d") if ano == hoje.year else f"{ano}1231")

def chave(r):
    """'cnpj/ano/seq' do site -> número de controle do PNCP usado nos contratos."""
    c, a, q = r[9].split("/"); return f"{c}-1-{int(q):06d}/{a}"

def contratos(hoje):
    """{compra: {CNPJ/CPF do fornecedor: [nome, valor]}} pelos contratos da Prefeitura."""
    out = {}; total = 0
    for a, b in janelas(hoje):
        p, l = 1, []
        while True:
            d = pedir(f"{CONTRATOS}?dataInicial={a}&dataFinal={b}&cnpjOrgao={CNPJ}&pagina={p}&tamanhoPagina=500", f"contratos {a}, página {p}")
            l += d["data"]; time.sleep(1)
            if p >= d["totalPaginas"]: break
            p += 1
        if len(l) != d["totalRegistros"]: raise Ruim(f"vieram {len(l)} de {d['totalRegistros']} contratos ({a[:4]})")
        total += len(l)
        for c in l:
            if not c.get("numeroControlePncpCompra") or not c.get("niFornecedor"): continue
            f = out.setdefault(c["numeroControlePncpCompra"], {}).setdefault(c["niFornecedor"], [c.get("nomeRazaoSocialFornecedor") or "", 0])
            f[1] += c.get("valorGlobal") or 0
    if total < 50: raise Ruim(f"vieram poucos contratos ({total})")
    print(f"licitações: {total} contratos")
    return out

def resultados(lic, com_contrato, hoje):
    """Vencedores pelos itens, só das compras sem contrato. Guarda o que achou para não pedir de novo."""
    try: g = json.loads(GUARDADO.read_text(encoding="utf-8"))
    except (OSError, ValueError): g = {}
    dia = hoje.isoformat()
    def vez(r):      # nunca vista primeiro; depois as sem resultado vistas há mais de uma semana, as mais antigas antes
        k = chave(r); x = g.get(k)
        if not x: return (0, "")
        if x["forn"] or x["dia"] > (hoje - datetime.timedelta(days=7)).isoformat() or r[5] < f"{hoje.year - 2}": return None
        return (1, x["dia"])
    fila = sorted((r for r in lic["itens"] if chave(r) not in com_contrato and vez(r)), key=lambda r: r[5], reverse=True)
    fila.sort(key=lambda r: vez(r)[:2])
    pedidos = 0
    for r in fila:
        if pedidos >= PEDIDOS_ITENS: break
        c, a, q = r[9].split("/"); base = ITENS.format(c, a, q)
        try:
            it = pedir(base + "?pagina=1&tamanhoPagina=1000", "itens", lista=True); pedidos += 1; time.sleep(.8)
            forn = {}
            for x in it:
                if not x.get("temResultado"): continue
                for y in pedir(f"{base}/{x['numeroItem']}/resultados", "resultado", lista=True):
                    nome = y.get("nomeRazaoSocialFornecedor") or ""
                    doc = y.get("niFornecedor") or ""
                    doc = doc if len(doc) == 14 else "pf:" + " ".join(nome.upper().split())     # CPF não é guardado (o arquivo é público)
                    f = forn.setdefault(doc, [nome, 0]); f[1] += y.get("valorTotalHomologado") or 0
                pedidos += 1; time.sleep(.8)
        except Ruim: continue      # fica para outro dia
        g[chave(r)] = dict(dia=dia, forn=forn)
    GUARDADO.write_text(json.dumps(g, ensure_ascii=False, sort_keys=True, indent=0), encoding="utf-8")
    print(f"licitações: {len(fila)} compras sem contrato na fila, {pedidos} pedidos de itens hoje")
    return {k: x["forn"] for k, x in g.items() if x["forn"]}

def vencedores(lic, hoje, anterior):
    """Põe em cada compra (posição 10) a lista de vencedores [nome, CNPJ ou '' se pessoa física, valor, punições?]."""
    ant = {r[9]: r[10] for r in (anterior or {}).get("itens", []) if len(r) > 10}
    try: cont = contratos(hoje)
    except Ruim as e: cont = None; print(f"⚠️ contratos não vieram, ficam os vencedores de antes: {e}")
    res = resultados(lic, cont or {}, hoje) if cont is not None else {}
    pun, quando = punicoes.baixar(hoje)
    if pun is None:
        print(f"⚠️ punições não atualizadas hoje: {quando}")
        quando = (anterior or {}).get("sancoes", ""); pun = {}
        for ws in ant.values():
            for w in ws:
                if len(w) > 3: pun[w[1][:8]] = w[3]
    for r in lic["itens"]:
        k = chave(r)
        fs = (cont or {}).get(k) or res.get(k)
        if fs is None or (cont is None and r[9] in ant):
            ws = [w[:3] for w in ant.get(r[9], [])]
        else:
            ws = [[" ".join(n.upper().split()), doc if len(doc) == 14 else "", round(v, 2)] for doc, (n, v) in fs.items()]
        ws.sort(key=lambda w: -w[2])
        for w in ws:
            if w[1] and w[1][:8] in pun: w.append(pun[w[1][:8]])
        r[10:] = [ws]
    lic["sancoes"] = quando
    print(f"licitações: {sum(bool(r[10]) for r in lic['itens'])} compras com vencedor")

def coletar(hoje, anterior=None):
    brutos = []
    for a, b in janelas(hoje):
        ano = a[:4]
        for mod in MODALIDADES:
            p, l = 1, []
            while True:
                d = pagina(a, b, mod, p); l += d["data"]; time.sleep(1)
                if p >= d["totalPaginas"]: break
                p += 1
            if len(l) != d["totalRegistros"]: raise Ruim(f"vieram {len(l)} de {d['totalRegistros']} compras (modalidade {mod}, {ano})")
            brutos += l
    vistos, itens = set(), []
    for x in brutos:
        k = x["numeroControlePNCP"]
        if k in vistos or x["orgaoEntidade"]["cnpj"] != CNPJ: continue
        vistos.add(k)
        objeto = re.sub(r"^\s*\[[^\]]*\]\s*-?\s*", "", x.get("objetoCompra") or "").strip()
        itens.append([objeto[:420], titulo(x["unidadeOrgao"]["nomeUnidade"]), grupo(x["modalidadeNome"]), x["modalidadeNome"],
                      round(x.get("valorTotalEstimado") or 0, 2), x["dataPublicacaoPncp"][:10], (x.get("dataEncerramentoProposta") or "")[:16],
                      x["situacaoCompraNome"], f'{x["numeroCompra"]}/{x["anoCompra"]}', f'{CNPJ}/{x["anoCompra"]}/{x["sequencialCompra"]}'])
    itens.sort(key=lambda r: (r[5], r[9]), reverse=True)
    print(f"licitações: {len(itens)} compras da Prefeitura no PNCP")
    lic = dict(quando=hoje.strftime("%d/%m/%Y"), itens=itens)
    vencedores(lic, hoje, anterior)
    return lic

def conferir(lic, hoje):
    """Devolve o motivo se algo estiver estranho; None se está tudo certo."""
    it = lic.get("itens") if isinstance(lic, dict) else None
    if not it or len(it) < 100: return f"vieram poucas licitações ({len(it or [])})"
    if any(len(r) != 11 or not r[0] or not r[9].startswith(CNPJ) for r in it): return "uma licitação veio sem texto ou de outro órgão"
    ds = [r[5] for r in it]
    if ds != sorted(ds, reverse=True) or ds[0] > hoje.isoformat(): return "as licitações estão fora de ordem"
    if len({r[9] for r in it}) != len(it): return "há licitações repetidas"
    ws = [w for r in it for w in r[10]]
    if sum(bool(r[10]) for r in it) < len(it) * .4: return "poucas compras com vencedor"
    for w in ws:
        if not (3 <= len(w) <= 4 and w[0] and isinstance(w[2], (int, float)) and (w[1] == "" or re.fullmatch(r"\d{14}", w[1]))): return "um vencedor veio torto"
    if re.search(r"(?<!\d)\d{3}\.\d{3}\.\d{3}-\d{2}(?!\d)|\"\d{11}\"", json.dumps(ws)): return "apareceu um CPF"
    return None
