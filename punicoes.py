"""Punições de empresas, das listas oficiais da CGU (CEIS e CNEP), e o motivo em português simples.

CEIS: empresas inidôneas e suspensas. CNEP: empresas punidas pela Lei Anticorrupção.
Arquivos abertos, sem senha: https://portaldatransparencia.gov.br/download-de-dados/ceis
A CGU só deixa baixar o arquivo do dia; se ainda não saiu, tenta os dias anteriores.
"""
import csv, datetime, io, re, subprocess, zipfile

L14133_155 = {
    "I": "Não cumpriu parte do contrato",
    "II": "Não cumpriu parte do contrato, causando grave prejuízo",
    "III": "Não cumpriu o contrato",
    "IV": "Não entregou documentos exigidos na licitação",
    "V": "Desistiu da proposta sem justificativa",
    "VI": "Não assinou o contrato ou não entregou documentos para assinar",
    "VII": "Atrasou a entrega ou o serviço sem justificativa",
    "VIII": "Apresentou documento ou declaração falsa",
    "IX": "Fraudou a licitação ou o contrato",
    "X": "Agiu de forma inidônea ou cometeu fraude",
    "XI": "Praticou ato ilícito para atrapalhar a licitação",
    "XII": "Praticou ato previsto na Lei Anticorrupção",
}
GRAVE_14133 = {"VIII", "IX", "X", "XI", "XII"}
L12846_5 = {
    "I": "Ofereceu vantagem indevida a agente público",
    "II": "Financiou ou patrocinou ato ilícito contra a administração",
    "III": "Usou outra pessoa ou empresa para esconder interesses",
    "IV,A": "Frustrou ou fraudou a concorrência de licitação",
    "IV,B": "Atrapalhou o andamento de uma licitação",
    "IV,C": "Afastou concorrente de licitação por fraude ou vantagem",
    "IV,D": "Fraudou licitação ou contrato",
    "IV,E": "Criou empresa de fachada para participar de licitação",
    "IV,F": "Obteve vantagem indevida em mudança de contrato",
    "IV,G": "Manipulou o equilíbrio de contrato público",
    "IV": "Fraude em licitação ou contrato",
    "V": "Dificultou investigação ou fiscalização",
}
L8666_78 = {"I": "Não cumpriu cláusulas, especificações ou prazos do contrato", "II": "Cumpriu o contrato de forma irregular",
            "III": "Atrasou o cumprimento do contrato", "IV": "Atrasou o início da obra, serviço ou entrega", "V": "Parou a obra, serviço ou entrega sem justificativa"}
L8666_88 = {"I": "Condenada por fraude no pagamento de tributos", "II": "Praticou ato ilícito para frustrar a licitação", "III": "Não tem idoneidade por atos ilícitos praticados"}

def _artigos(fund):
    """Lista (lei, artigo, inciso, alínea) de cada trecho da fundamentação."""
    out = []
    for f in fund.split(";"):
        m = re.match(r"\s*LEI (\d+) - ART\.\s*(?:ART\.\s*)?(\d+)[º°O]*\s*(?:,\s*([IVX]+)\b)?(?:,\s*([A-Z])\b)?", f.strip().upper())
        if m: out.append(m.groups())
    return out

def motivo(fund, obs=""):
    """Devolve (motivo em português simples, gravidade): 'a' anticorrupção, 'f' fraude/ilícito, '' falha de contrato ou não informado."""
    ms, grav = [], ""
    texto = (fund + " " + obs).upper()
    for lei, art, inc, al in _artigos(fund):
        if lei == "12846":
            grav = "a"
            if art == "5" and inc: ms.append(L12846_5.get(f"{inc},{al}" if al else inc) or L12846_5.get(inc))
        elif lei == "14133" and art == "155" and inc in L14133_155:
            ms.append(L14133_155[inc]); grav = grav or ("f" if inc in GRAVE_14133 else "")
            if inc == "XII": grav = "a"
        elif lei == "8666" and art == "78" and inc in L8666_78: ms.append(L8666_78[inc])
        elif lei == "8666" and art == "88" and inc in L8666_88: ms.append(L8666_88[inc]); grav = grav or "f"
        elif lei == "8429": ms.append("Condenada por improbidade administrativa"); grav = grav or "f"
        elif lei == "10520": ms.append("Infração em pregão (a lei junta atraso, falta de entrega, recusa de assinar, documento falso e fraude; a lista não diz qual)")
    if grav == "a" and not any(ms):
        e = re.search(r"5º,?\s*([IVX]+)[,\s]*'?\s*([a-g])?'?", obs, re.I)
        if e: ms.append(L12846_5.get(f"{e.group(1).upper()},{(e.group(2) or '').upper()}") or L12846_5.get(e.group(1).upper()))
    ms = [m for i, m in enumerate(ms) if m and m not in ms[:i]]
    return "; ".join(ms), grav

def limpa_obs(obs):
    """Texto do órgão, sem CPF e curto."""
    if len(obs) < 170 and re.match(r"\s*(impedimento|suspens|declara|multa|penalidade)", obs, re.I) and not re.search(r"inexecu|entreg|atras|fraud|fals|descumpr|irregular|recus|não ", obs, re.I): return ""   # só repete a pena
    o = re.sub(r"(?<!\d)\d{3}\.?\d{3}\.?\d{3}-?\d{2}\b", "***", " ".join(obs.split()))
    return o if len(o) <= 320 else o[:317].rsplit(" ", 1)[0] + "…"

URL = "https://portaldatransparencia.gov.br/download-de-dados/{}/{}"
MINIMO = {"ceis": 10000, "cnep": 500}      # as listas têm ~23 mil e ~1,9 mil linhas: menos que isso é arquivo cortado

def _iso(d): return f"{d[6:]}-{d[3:5]}-{d[:2]}" if d else ""

def _baixar(lista, hoje):
    for atras in range(4):
        dia = (hoje - datetime.timedelta(days=atras)).strftime("%Y%m%d")
        r = subprocess.run(["curl", "-sL", "-m", "180", "--fail", URL.format(lista, dia)], capture_output=True)
        if r.returncode == 0 and r.stdout[:2] == b"PK":
            z = zipfile.ZipFile(io.BytesIO(r.stdout))
            nome = next(n for n in z.namelist() if n.lower().endswith(".csv"))
            return z.read(nome).decode("latin1"), dia
    return None, None

def baixar(hoje):
    """Devolve ({raiz do CNPJ: [punições]}, 'dd/mm/aaaa') ou (None, motivo) se não deu."""
    por, dias = {}, []
    for lista in ("ceis", "cnep"):
        texto, dia = _baixar(lista, hoje)
        if not texto: return None, f"a CGU não entregou a lista {lista.upper()}"
        linhas = list(csv.DictReader(io.StringIO(texto), delimiter=";"))
        if len(linhas) < MINIMO[lista]: return None, f"a lista {lista.upper()} veio cortada ({len(linhas)} linhas)"
        dias.append(dia)
        for s in linhas:
            doc = s["CPF OU CNPJ DO SANCIONADO"]
            if len(doc) != 14: continue            # pessoa física: fica de fora
            obs = s.get("OBSERVAÇÕES") or ""
            m, grav = motivo(s["FUNDAMENTAÇÃO LEGAL"] or "", obs)
            por.setdefault(doc[:8], set()).add((s["CADASTRO"], s["CATEGORIA DA SANÇÃO"].strip(), _iso(s["DATA INÍCIO SANÇÃO"]), _iso(s["DATA FINAL SANÇÃO"]),
                                               " ".join(s["ÓRGÃO SANCIONADOR"].split()), s["UF ÓRGÃO SANCIONADOR"], s["ABRAGÊNCIA DA SANÇÃO"],
                                               s["CÓDIGO DA SANÇÃO"], doc, m, grav, limpa_obs(obs)))
    for k, ss in por.items():
        ss = sorted(ss, key=lambda x: x[2], reverse=True)
        por[k] = [list(x) for x in sorted(ss, key=lambda x: x[0] != "CNEP")]
    d = min(dias)
    return por, f"{d[6:]}/{d[4:6]}/{d[:4]}"
