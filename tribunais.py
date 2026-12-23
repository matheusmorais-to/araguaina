"""Decisões dos Tribunais de Contas (TCE-TO e TCU) sobre os órgãos do Município de Araguaína.

Fontes públicas:
- TCE-TO: pesquisa de decisões (jurisprudencia.tceto.tc.br), a mesma que o site usa,
  e o texto de cada decisão no e-Contas.
- TCU: pesquisa de acórdãos (pesquisa.apps.tcu.gov.br).
Cada decisão é lida uma vez e guardada em tribunais-decisoes.json; o robô só lê as novas.
Nunca guarda nem publica CPF.
"""
import datetime, html, http.cookiejar, json, re, time, urllib.parse, urllib.request
from pathlib import Path

GUARDADO = Path(__file__).resolve().parent / "tribunais-decisoes.json"
DESDE = "2023-01-01"
BASE = "https://jurisprudencia.tceto.tc.br"
DOC = "https://www.tceto.tc.br/sistemas_scp2/blank_visualiza_doc_ext/blank_visualiza_doc_ext.php?IdDocLer={}&juris=33e007d38ab87c3dfa00547b935bdc11"
TCU = "https://pesquisa.apps.tcu.gov.br/rest/publico/base/acordao-completo/"
UA = {"User-Agent": "Mozilla/5.0 (compatible; Radar Araguaina, robo de dados publicos)"}
BUSCAS = [
    '("MUNICIPAL DE ARAGUAÍNA" ou "MUNICÍPIO DE ARAGUAÍNA" ou IMPAR) não aposentadoria não pensão não "reserva remunerada" não admissão não reforma',
    '("MUNICÍPIO DE ARAGUAÍNA" ou "MUNICIPAL DE ARAGUAÍNA") e "contas consolidadas"',
    '"PREFEITURA MUNICIPAL DE ARAGUAÍNA" e "contas consolidadas" e prefeito',
    'ARAGUAÍNA e "prestação de contas" e previdência não aposentadoria não pensão',
]
NOVOS_POR_DIA = 400


class Ruim(Exception):
    pass


# ---------- leitura do texto de uma decisão ----------
def texto(b):
    t=b.decode('latin1',errors='ignore')
    try:
        t2=b.decode('utf-8');t=t2
    except Exception: pass
    t=re.sub(r'(?is)<script.*?</script>|<style.*?</style>','',t)
    t=re.sub(r'(?i)<br\s*/?>|</p>|</div>|</tr>|</li>|</h\d>','\n',t)
    t=html.unescape(re.sub(r'<[^>]+>',' ',t)).replace('\xa0',' ')
    t=re.sub(r'[ \t]+',' ',t); t=re.sub(r'\n\s*\n+','\n',t)
    return t.strip()
def campo(t,n,nome):
    m=re.search(r'(?m)^\s*\d+\.\s*'+nome+r'[^:\n]*:\s*(.*?)(?=^\s*\d+\.\s+[A-ZÁÉÍÓÚ][a-zçãéíóú]|^\s*EMENTA|\Z)',t,re.S)
    return ' '.join(m.group(1).split()) if m else ''
def ler_doc(b):
    t=texto(b)
    cab=t[:6000]
    origem=campo(cab,4,'Origem')
    classe=campo(cab,2,'Classe')
    tit=re.search(r'(AC[ÓO]RD[ÃA]O|RESOLU[ÇC][ÃA]O|PARECER PR[ÉE]VIO)\s+TCE/TO\s+N[ºo°]\s*([\d./]+)\s*-\s*([^\n]+)',t)
    ini=[]
    m=re.search(r'\b(ACORDAM|RESOLVEM|RESOLVE[,: ]|DECIDEM|DECIDE[,: ])',t)
    if m: ini.append(m.start())
    m=re.search(r'(?im)^\s*(?:[IVX]{1,4}\s*[.)\-–]\s*|\d{1,2}\.\d{1,2}\.?\s*)?(?:emitir|emite|é emitido)\b[^\n]{0,60}parecer',t)
    if m: ini.append(m.start())
    dec=t[min(ini):] if ini else ''
    dec=re.split(r'(?i)Sala das Sess|Documento assinado eletronicamente',dec)[0]
    em=re.search(r'(?s)EMENTA\s*:?\s*(.*?)(?=\n\s*\d+\.\s*(Decis|Ac[óo]rd|Resolu|Relat)|\n\s*(ACORDAM|RESOLVEM|VISTOS|Vistos))',t)
    return dict(origem=origem,classe=classe,titulo=(tit.group(0).strip() if tit else ''),ementa=' '.join((em.group(1) if em else '').split())[:3000],decisao=dec.strip(),tam=len(t))


# ---------- separação dos itens ----------
CPF = re.compile(r'(?i)\s*[-–,]?\s*\(?\s*CPF\s*(n[ºo°.]*)?\s*:?\s*[\dXx*.\-]{6,}\)?|\b\d{3}\.\d{3}\.\d{3}-\d{2}\b|\b\d{3}\.[xX*]{3}\.[xX*]{3}-\d{2}\b|,?\s*\b\d{11}\b(?=\s*[,;)]|\s+[A-ZÁÉÍÓÚ])')



def limpa(t):
    t = CPF.sub('', t)
    return ' '.join(t.split())


def de_araguaina(origem):
    o = origem.upper()
    if not re.search(r'\bARAGUA[IÍ]NA\b', o):
        return False
    # órgãos do Estado, da União ou de outras cidades que só citam Araguaína não são do Município
    if re.search(r'ESTADO|ESTADUAL|HOSPITAL REGIONAL|TRIBUNAL|UNIVERSIDADE|\bUFT\b|\bUFNT\b|UNITINS|POL[IÍ]CIA|JUSTI[CÇ]A|MINIST[EÉ]RIO', o):
        return False
    return True


de_palmas = de_araguaina      # nome antigo, do Radar Palmas


def orgao_nome(o):
    o = re.sub(r'\s*-\s*CNPJ.*$', '', o).strip()
    pequenas = {'DE', 'DA', 'DO', 'DAS', 'DOS', 'E'}
    siglas = {'IMPAR', 'SEMUS', 'SEMED', 'FMS', 'FUNAMC', 'ASTT', 'SEMAS', 'SEINFRA', 'SEFAZ', 'CGM', 'PGM', 'INTDS', 'FMAS', 'FUNDEB'}
    out = []
    for i, w in enumerate(o.split()):
        if w in siglas or (len(w) <= 5 and w.isupper() and not re.search(r'[AEIOUÁÉÍÓÚÃÕ]', w[1:] or 'A') and len(w) > 1):
            out.append(w)
        elif w in pequenas and i:
            out.append(w.lower())
        else:
            out.append(w.capitalize())
    return ' '.join(out)


def assunto(classe):
    c = re.split(r'\d+\.\s+', classe)[-1].strip(' -')
    c = re.sub(r'\s*-\s*$', '', c)
    base = c.split(' - ')[0].strip()
    base = re.sub(r'\s*-?\s*\d{4}$', '', base)
    resto = ' - '.join(c.split(' - ')[1:]).strip()
    return base.capitalize(), resto


TIPOS = [
    ('parecer', r'^(emitir|emite|é emitido).{0,80}parecer pr[ée]vio'),
    ('julg', r'^julgar\b'),
    ('multa', r'^(aplicar|aplica|impor)\b.{0,40}\bmulta'),
    ('debito', r'^(imputar|condenar)\b'),
    ('rec', r'^recomendar\b'),
    ('rec', r'^recomenda[çc](ões|ão|oes)\b\s*:?'),
    ('ressalva', r'^ressalvas?\b\s*:?'),
    ('det', r'^determina[çc](ões|ão|oes)\b\s*:?'),
    ('det', r'^determinar\b'),
    ('det', r'^(fixar|conceder) (o )?prazo\b.{0,80}(gestor|prefeit|secret[áa]ri|munic)'),
    ('alerta', r'^(alertar|cientificar|advertir)\b'),
]


INTERNO = re.compile(r'(?i)^determinar\b.{0,25}\b(à|a|ao)\s+(secretaria (geral )?(das sess|da (primeira |segunda )?c[âa]mara(?! municipal)|do pleno)|coordenadoria|cart[óo]rio|diretoria|seges|sepl|copro|cocar|publica[çc][ãa]o|remessa|envio|encaminhamento|ci[êe]ncia|intima)|^determinar,? (ainda,? )?(a|que (seja|se) )?(publica|d[êe] ci[êe]ncia|encaminh|remet|arquiv|intim)')
MARCA = re.compile(r'^\s*(\d{1,2}\.\d{1,2}(?:\.\d{1,2})*\.?|[IVX]{1,4}\s*[.)\-–]|[a-z]\)|[ivx]{1,4}[.)])\s*')


def itens(dec):
    linhas = [l.strip() for l in dec.split('\n') if l.strip()]
    blocos = []
    for l in linhas:
        m = MARCA.match(l)
        resto = l[m.end():] if m else l
        sub = bool(m) and re.match(r'^[a-z]\)|^[ivx]{1,4}[.)]|^\d{1,2}\.\d{1,2}\.\d', m.group(1)) is not None
        verbo = any(re.search(rx, resto, re.I) for _, rx in TIPOS)
        if blocos and (sub or not (m or verbo)):
            blocos[-1] += ' ' + l
        else:
            blocos.append(resto)
    out = []
    for tx in blocos:
        tx = limpa(tx)
        if INTERNO.search(tx) or re.search(r'(?i):\s*n[ãa]o h[áa]\.?$', tx):
            continue
        tipo = None
        for k, rx in TIPOS:
            if re.search(rx, tx, re.I):
                tipo = k
                break
        if tipo:
            partes = re.split(r'[\s;](?=(?:[a-z]|[ivx]{1,4}|\d{1,2}) ?\)\s)|\s(?=\d{1,2}\.\s+[A-ZÁÉÍÓÚÀÂÊÔÃÕ])', tx)
            cab, subs = partes[0], [re.sub(r'^(?:[a-z]|[ivx]{1,4}|\d{1,2}) ?\)\s*|^\d{1,2}\.\s*', '', x).strip(' ;') for x in partes[1:]]
            cab = re.sub(r'^(RESSALVAS?|RECOMENDA[ÇC](ÕES|ÃO)|DETERMINA[ÇC](ÕES|ÃO))\s*:?\s*', '', cab).strip()
            corta = lambda z, n: z if len(z) <= n else z[:n].rsplit(' ', 1)[0] + '…'
            out.append([tipo, corta(cab, 700), [corta(z, 520) for z in subs if len(z) > 3][:12]])
    return out


def resultado(cls, ementa, its):
    its = [[k, t + ' ' + ' '.join(sb)] for k, t, sb in its]
    tx = ' '.join(t for _, t in its).lower() + ' ' + ementa.lower()
    for k, t in its:
        tl = t.lower()
        if k == 'parecer':
            if 'rejei' in tl:
                return 'Contas rejeitadas (parecer)'
            if 'ressalva' in tl:
                return 'Contas aprovadas com ressalvas (parecer)'
            if 'aprova' in tl:
                return 'Contas aprovadas (parecer)'
    for k, t in its:
        tl = t.lower()
        if k == 'julg':
            if 'irregular' in tl:
                return 'Contas julgadas irregulares'
            if 'ressalva' in tl:
                return 'Contas regulares com ressalvas'
            if 'regular' in tl:
                return 'Contas regulares'
            if 'improcedente' in tl:
                return 'Denúncia/representação improcedente'
            if 'procedente' in tl:
                return 'Denúncia/representação procedente'
    if re.search(r'\bimprocedente', tx):
        return 'Improcedente'
    if re.search(r'\bprocedente', tx):
        return 'Procedente'
    if 'provimento negado' in tx or 'negar provimento' in tx:
        return 'Recurso negado'
    if re.search(r'dar(-lhe)? provimento|provimento (parcial|integral)', tx):
        return 'Recurso aceito'
    return ''


def ementa_curta(e):
    e = limpa(e)
    m = re.match(r'(.*?\.)\s+\d\.\s', e)
    cab = m.group(1) if m else e
    return cab[:400]




MES = dict(janeiro=1, fevereiro=2, março=3, marco=3, abril=4, maio=5, junho=6, julho=7, agosto=8, setembro=9, outubro=10, novembro=11, dezembro=12)


def grupo(assunto_, orgao):
    if assunto_ == "Prestação de contas do prefeito": return "prefeito"
    if "câmara municipal" in orgao.lower(): return "camara"
    return "pref"


def registro(i, b):
    """Lê o HTML de uma decisão. Devolve a linha do site, ou {"fora": origem} se não é de Araguaína."""
    r = ler_doc(b)
    t = texto(b)
    vinc = campo(t[:6000], 0, "Órgão vinculante")
    if not de_araguaina(r["origem"]) and de_araguaina(vinc): r["origem"] = vinc
    if not de_araguaina(r["origem"]): return {"fora": r["origem"][:80]}
    mt = re.search(r"(AC[ÓO]RD[ÃA]O|RESOLU[ÇC][ÃA]O|PARECER PR[ÉE]VIO)\s+(?:TCE/TO\s+)?N[ºo°]?\s*(\d+/\d{4})\s*-\s*([^\n]+)", t)
    its = itens(r["decisao"])
    base, resto = assunto(r["classe"])
    data = ""
    md = re.search(r"(?i)aos?\s+(?:\d+\s*\(.*?\)\s*)?(?:dias?\s+)?(\d{1,2})\s*(?:\(.*?\)\s*)?(?:do\s+m[êe]s\s+)?de\s+([a-zç]+)\s+de\s+(\d{4})", t)
    if md and md.group(2).lower() in MES:
        data = "%s-%02d-%02d" % (md.group(3), MES[md.group(2).lower()], int(md.group(1)))
    else:
        ma = re.search(r"em (\d{2})/(\d{2})/(\d{4}) às", t)
        if ma: data = "%s-%s-%s" % (ma.group(3), ma.group(2), ma.group(1))
    if not mt or not data: return {"fora": "sem número ou data"}
    tipo = {"ACÓRDÃO": "Acórdão", "ACORDAO": "Acórdão", "RESOLUÇÃO": "Resolução", "RESOLUCAO": "Resolução"}.get(mt.group(1).upper(), "Parecer prévio")
    orgao = orgao_nome(r["origem"])
    return [data, f"{tipo} nº {mt.group(2)}", mt.group(3).strip(" -").title(), orgao, base, limpa(resto)[:300].capitalize(),
            resultado(base, r["ementa"], its), its, ementa_curta(r["ementa"]), str(i), grupo(base, orgao)]


# ---------- coleta ----------
def _abre(op, req, tentativas=4):
    for k in range(tentativas):
        try: return op.open(req, timeout=120).read()
        except Exception as e:
            if k == tentativas - 1: raise Ruim(f"TCE-TO não respondeu: {type(e).__name__}")
            time.sleep(10 * (k + 1))


def _un(v):
    return v[0] if isinstance(v, list) and len(v) == 2 and isinstance(v[1], dict) and v[1].get("s") == "arr" else v


def buscar_tce():
    """Lista (id, data) das decisões das buscas, de DESDE em diante."""
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    h = _abre(op, urllib.request.Request(BASE + "/pesquisa-decisoes", headers=UA)).decode("utf-8", "ignore")
    tok = re.search(r'name="csrf-token" content="([^"]+)"', h)
    snaps = [html.unescape(s) for s in re.findall(r'wire:snapshot="([^"]+)"', h)]
    snaps = [s for s in snaps if '"pages.pesquisa-decisoes"' in s]
    if not tok or not snaps: raise Ruim("a página de pesquisa do TCE-TO mudou")
    def post(snap, updates, calls):
        body = json.dumps({"_token": tok.group(1), "components": [{"snapshot": snap, "updates": updates, "calls": calls}]}).encode()
        hd = dict(UA, **{"Content-Type": "application/json", "X-Livewire": "", "Referer": BASE + "/pesquisa-decisoes", "X-CSRF-TOKEN": tok.group(1)})
        try: return json.loads(_abre(op, urllib.request.Request(BASE + "/livewire/update", data=body, headers=hd)))["components"][0]["snapshot"]
        except (ValueError, KeyError, IndexError): raise Ruim("a pesquisa do TCE-TO respondeu num formato novo")
    achados = {}
    for q in BUSCAS:
        s = post(snaps[0], {"searchField": q, "sizePage": 50}, [{"path": "", "method": "search", "params": []}])
        for pg in range(1, 41):
            d = json.loads(s)["data"]
            ds = [_un(x) for x in _un(d["decisoes"])]
            if pg == 1 and d["totalItems"] <= 0: raise Ruim(f"a busca do TCE-TO voltou vazia ({q[:40]})")
            novos = 0
            for x in ds:
                m = re.search(r"IdDocLer=(\d+)", x.get("linkDecisao") or "")
                dj = (x.get("dataJulgamento") or "")[:10]
                if m and dj >= DESDE: achados[m.group(1)] = dj; novos += 1
            if not novos or d["page"] >= d["lastPage"]: break
            time.sleep(.5)
            s = post(s, {}, [{"path": "", "method": "__dispatch", "params": ["next-page-search", {}]}])
    if len(achados) < 20: raise Ruim(f"a busca do TCE-TO trouxe só {len(achados)} decisões")
    return achados


def buscar_tcu(guard):
    q = urllib.parse.urlencode({"termo": 'ENTIDADE:"Município de Araguaína/TO"', "ordenacao": "DTRELEVANCIA desc, NUMACORDAOINT desc", "quantidade": 100, "inicio": 0, "sinonimos": "true"})
    try: L = json.loads(urllib.request.urlopen(urllib.request.Request(TCU + "documentosResumidos?" + q, headers=UA), timeout=120).read())["documentos"]
    except Exception as e: raise Ruim(f"TCU não respondeu: {type(e).__name__}")
    if len(L) < 10: raise Ruim("a busca do TCU veio quase vazia")
    out = []
    for x in L:
        if int(x["ANOACORDAO"]) < 2021: continue
        k = "tcu:" + x["KEY"]
        if k not in guard:
            u = TCU + "documento?" + urllib.parse.urlencode({"termo": "KEY:" + x["KEY"], "quantidade": 1, "inicio": 0})
            try: d = json.loads(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=120).read())["documentos"][0]
            except Exception as e: raise Ruim(f"TCU não respondeu: {type(e).__name__}")
            time.sleep(.5)
            tx = lambda c: " ".join(html.unescape(re.sub(r"<[^>]+>", " ", d.get(c) or "")).split())
            if "Araguaína" not in tx("ENTIDADE"): guard[k] = {"fora": tx("ENTIDADE")[:80]}; continue
            ds = d["DATASESSAO"]; ac = re.sub(r"\s(?=\d\.\d{1,2}\.\s)", "\n", tx("ACORDAO")); its = itens(ac)
            res = resultado("", tx("SUMARIO"), its) or ("Representação improcedente" if "improcedente" in ac.lower() else "")
            guard[k] = [ds[6:] + "-" + ds[3:5] + "-" + ds[:2], d["TITULO"].split(" ATA")[0].title().replace("Acórdão De Relação", "Acórdão de Relação"),
                        d["TIPOPROCESSO"].split(" (")[0].capitalize(), limpa(tx("SUMARIO"))[:400], res, its, d["URLARQUIVOPDF"], limpa(ac)[:600]]
        if isinstance(guard[k], list): out.append(guard[k])
    return sorted(out, reverse=True)


def coletar(hoje, anterior=None):
    try: guard = json.loads(GUARDADO.read_text(encoding="utf-8"))
    except (OSError, ValueError): guard = {}
    achados = buscar_tce()
    novos = [i for i in sorted(achados, key=achados.get, reverse=True) if i not in guard][:NOVOS_POR_DIA]
    for i in novos:
        b = _abre(urllib.request.build_opener(), urllib.request.Request(DOC.format(i), headers=UA))
        guard[i] = registro(i, b); time.sleep(.3)
    print(f"tribunais: {len(achados)} decisões nas buscas do TCE-TO, {len(novos)} lidas hoje")
    tcu = buscar_tcu(guard)
    tce = sorted((v for k, v in guard.items() if not k.startswith("tcu:") and isinstance(v, list) and v[0] >= DESDE), key=lambda x: (x[0], x[9]), reverse=True)
    GUARDADO.write_text(json.dumps(guard, ensure_ascii=False, sort_keys=True, indent=0), encoding="utf-8")
    return dict(quando=hoje.strftime("%d/%m/%Y"), tce=tce, tcu=tcu)


# ---------- conferência antes de publicar ----------
TEM_CPF = re.compile(r"\d{3}\.\d{3}\.\d{3}-\d{2}|CPF\s*(n[ºo°.]*)?\s*:?\s*\d{3}|\b\d{11}\b")


def conferir(d, hoje):
    """None se está bom; senão, o motivo para não publicar."""
    try:
        tce, tcu = d["tce"], d["tcu"]
        if len(tce) < 20: return f"só {len(tce)} decisões do TCE-TO"
        if not all(isinstance(r, list) and len(r) == 11 for r in tce): return "decisão do TCE-TO com formato errado"
        if not all(len(r) == 8 for r in tcu): return "decisão do TCU com formato errado"
        if any(not (DESDE <= r[0] <= hoje.isoformat()) for r in tce): return "decisão com data fora do período"
        if [r[0] for r in tce] != sorted((r[0] for r in tce), reverse=True): return "decisões fora de ordem"
        if any("aragua" not in r[3].lower() for r in tce): return "decisão de órgão que não é de Araguaína"
        if sum(r[10] == "prefeito" for r in tce) < 1: return "sumiram os pareceres das contas do prefeito"
        if sum(len(r[7]) > 0 for r in tce) < len(tce) * .5: return "a maioria das decisões veio sem itens"
        if TEM_CPF.search(json.dumps(d, ensure_ascii=False)): return "CPF nos dados"
    except (KeyError, TypeError, IndexError) as e: return f"formato estranho ({type(e).__name__})"
    return None
