"""Descobre rua, quadra, bairro e tipo de serviço no texto de um pedido, e cruza os repetidos.
A mesma regra vale para todos. Na dúvida sobre o lugar, o pedido fica fora do cruzamento
(mas continua aparecendo na busca)."""
import re, collections
from grupos import limpo, SECRETARIA

COM_NUM = r"(morada do sol|lago azul|monte sinai|bela vista|jardim dos ipes|parque do lago|vila norte)"
ROM = {"i": "1", "ii": "2", "iii": "3", "lll": "3", "iv": "4", "v": "5"}
def norma(s):
    """Texto simples, com o mesmo jeito de escrever para todos (av -> avenida, III -> 3, 02 -> 2)."""
    t = limpo(s).replace("/", " ")
    t = re.sub(r"aureny(iii|iv|ii|i)\b", r"aureny \1", t)
    t = re.sub(r"\b([a-z]+)(\d+)\b", r"\1 \2", t)
    t = re.sub(r"\b(\d+)([a-z])\b", r"\1 \2", t)
    t = re.sub(r"\b0+(?=\d)", "", t)
    t = re.sub(COM_NUM + r" (iii|lll|ii|iv|i|v)\b", lambda m: m[1] + " " + ROM[m[2]], t)
    t = re.sub(r"\b(av|aven|avenia|avenda)\b", "avenida", t)
    t = re.sub(r"\b(qd|quandra|qadra)\b", "quadra", t)
    t = re.sub(r"\bal (?=\d)", "alameda ", t)
    t = re.sub(r"\b(rua|quadra|alameda|avenida|lote) (n|no|num|numero) (?=\d)", r"\1 ", t)
    for a, b in (("joaquim teotonio", "teotonio"), ("taquarussu", "taquarucu"), ("taqurucu", "taquarucu"), ("berta ville", "bertaville"),
                 ("marli", "marly"), ("chapada de areia", "chapada da areia")): t = t.replace(a, b)
    return re.sub(r" +", " ", t).strip()

# ---------- tipo de serviço (um pedido pode ter mais de um)
TIPOS = [("luz", "Luz na rua", r"lampad|luminaria|lampda|laampad|ilumina|\bpostes? de (luz|energia)|\bled\b"),
 ("asfalto", "Conserto do asfalto", r"buraco|\btapa\b|recap|recuperac\w+ (asf|da malha|do asf)|revitaliz\w+ asf"),
 ("asfaltonovo", "Asfalto novo", r"paviment|asfaltament|(?<!recapeamento )(?<!malha )\basfaltar|bloquete"),
 ("duplica", "Duplicação de avenida", r"duplica"),
 ("terra", "Rua de terra", r"patrol|cascalh|terraplan"),
 ("limpeza", "Limpeza e mato", r"\broca|limpeza|limpar|capina|entulho|galhad|varricao|terreno baldio|lotes? baldio"),
 ("poda", "Árvores", r"\bpodas?\b|arvore|arboriza|\bplantio"),
 ("lixo", "Lixeira e coleta de lixo", r"contei?ner|contai?ner|contener|lixeira|cestos? de lixo|cacamba|coleta (de lixo|seletiva)|ecoponto"),
 ("velocidade", "Quebra-molas e radar", r"quebra ?mola|lombada|redutor|\bpardal|\bradar|ondulac|faixa elevada|barreira eletronica|medidor de velocidade"),
 ("sinal", "Placas, faixas e semáforo", r"sinaliza|faixas? (de|para) ped|\bplacas?\b|semafor|semafar|\bpintura d\w (faixa|meio)"),
 ("onibus", "Ônibus", r"ponto(s)? de onibus|parada(s)? de onibus|onibus|abrigo(s)? de passag|transporte coletivo"),
 ("agua", "Água da chuva e esgoto", r"drenag|bueiro|boca de lobo|bocas de lobo|esgoto|aguas? pluvia|alagament|canalizac"),
 ("calcada", "Calçada e ciclovia", r"calcad|ciclovia|ciclofaixa|meio ?fio|\brampas?\b|passarela"),
 ("retorno", "Retorno e rotatória", r"\bretornos?\b(?! d\w (cargo|servic|atend))|rotatoria|abertura de acesso"),
 ("praca", "Praça, parque e esporte", r"\bpracas?\b|parquinho|playground|parque infantil|academia|quadra (poli|de esport|esport|de areia|de volei|coberta|de beach)|poliesportiv|campo (de fut|societ|sint)|ginasio|area de lazer|pista de"),
 ("saude", "Posto de saúde", r"\bubs|\busf\b|unidades? (basica|de saude)|\bupas?\b|postos? de saude|centro de saude|\bcaps\b|farmacia"),
 ("escola", "Escola e creche", r"\bcmei|\beti\b|\bcreche|(constru|reforma|ampliac)\w* (\w+ ){0,4}escola"),
 ("guarda", "Segurança", r"guarda (metropolitana|municipal)|patrulh|\bronda|policiament|camera|videomonit")]
TIPOS = [(a, b, re.compile(c)) for a, b, c in TIPOS]
def tipos(t):
    t = re.sub(r"em frente (a|ao|à) .*$|proximo (a|ao) .*$|ao lado d.*$|entre (a|o|as|os) .*$|atras d.*$", "", SECRETARIA.sub("", t))
    r = [k for k, _, e in TIPOS if e.search(t)]
    if "asfalto" in r and "asfaltonovo" in r and not re.search(r"pavimentacao (e|completa|da|das|de|do)|asfaltament", t): r.remove("asfaltonovo")
    if "asfaltonovo" in r and "duplica" in r: r.remove("asfaltonovo")
    if "poda" in r and "calcada" in r: r.remove("calcada")
    if "velocidade" in r and "sinal" in r and not re.search(r"sinaliza|placa", t): r.remove("sinal")
    # sinalização/limpeza/luz "da praça" não é obra na praça
    if "praca" in r and len(r) > 1 and not re.search(r"(constru|reforma|revitaliz|instala\w+|implanta\w+|manutencao|melhoria)\w* (\w+ ){0,4}(praca|parquinho|playground|parque|academia|quadra (poli|de esp|esp|de ar|de vo)|campo|ginasio|pista)", t): r.remove("praca")
    return r

# ---------- lugar
# bairros, setores e povoados de Araguaína, como a Câmara escreve nos pedidos (sem acento, já normalizado).
# Lista feita a partir dos próprios pedidos de 2025 e 2026 (nomes citados pelo menos 3 vezes). Os mais longos vêm antes.
BAIRROS = """morada do sol 1|morada do sol 2|morada do sol 3|morada do sol|lago azul 1|lago azul 2|lago azul 3|lago azul 4|lago azul|monte sinai|bela vista 2|bela vista
jardim dos ipes|jardim paulista|jardim filadelfia|jardim das flores|jardim paraiso|jardim monaco|jardim das palmeiras|jardim santa monica|jardim europa|jardim das mangueiras|jardim boa sorte|jardim beira lago|jardim boa vista|mansoes das palmeiras|pedra alta
parque bom viver|parque do lago|park primavera|sonhos dourados|construindo um sonho|tereza hilario ribeiro|dom orione|presidente lula|barra da grota|costa esmeralda|couto magalhaes|martins jorge|novo horizonte|santa terezinha|santa luzia|santa helena|vila santa rita
vila azul|vila norte|vila nova|vila rosario|vila ribeiro|vila goias|vila bragantina|vila alianca|vila santiago|vila cearense|residencial camargo|loteamento panorama|dona nelcia|bairro de fatima|pedro borges|alto bonito|ana maria|sao joao|sao miguel
ceu azul|maracana|cimba|tiuba|raizal|eldorado|coimbra|neblina|itapua|itaipu|patrocinio|carajas|rodoviario|aeroviario|universitario|anhanguera|entroncamento|planalto|itatiaia|topazio|xixebal|brejao|noroeste|central|centro
povoado gurgueia|agua amarela|garimpinho|jk"""
BAIRROS = [b for b in re.split(r"[|\n]", BAIRROS) if b]
IGUAL = {"centro": "central"}
COD = r"(?:(?!(?:na|no|da|do|de|em|km|ou|e|a|o|c|ao|as|os) )[a-z]{1,3} \d+|ns [ab]\b)"
PARE = "araguaina vila parque loteamento residencial povoado no na nas nos em quadra quadras lote lotes setor bairro jardim ao aos a as o os e regiao numero n chacara proximo desta neste nesta deste com ate entre trecho sentido sob sobre que onde para por pela pelo plano municipio localizada localizado situada aureny taquaralto taquari conjunto residencial distrito ate alameda avenida rua visando esquina proporcionar sendo saida publica continua tocantinense capital apm hm arse arso arno arne acse".split()
RUIM = set("na no da do de em entre que e principal publica publicas abaixo ao a o as os com sem lateral central toda todas das dos quadra quadras onde".split())
CURTO = re.compile(r"^(avenida|rua|alameda) (\d+|[a-z]|(?!(ns|lo|tlo|tns) )[a-z]{1,3} \d+|\d+ [a-z]|contorno|perimetral.*|orla|comercial|do lago|lago|brasil|[a-z]{1,3})$")
# rua citada só como limite ou referência ("entre a NS-1 e a NS-3", "até a Rua 5", "perto da Avenida X") não é o lugar do pedido
LIMITE = re.compile(r"(\b(entre|ate|trecho (entre|da|do|de|compreendido)|(da|de acesso) (a|as)|acesso (a|ao|as)|esquina|liga|interliga\w*|proxim\w+|lado|fundos|com|para|frente|sentido|atras|desde|margem|perpendicular|paralela)( a| as| o| os| da| das| do| de| com| ao| aos| e| avenidas?| ruas?| alamedas?| esquina)*|\b(entre|trecho entre|trecho d[ao]s?|desde|que liga) .{1,60}) ?$")
def ruas(t, limites=True):
    out = []
    for m in re.finditer(r"\b(avenida|rua|alameda) ", t):
        if not limites and LIMITE.search(t[max(0, m.start() - 75):m.start()]): continue
        k, resto = m[1], t[m.end():]
        c = re.match(COD, resto)
        if c: out.append(("avenida" if re.match(r"(ns|lo|tlo|tns) \d", c[0]) else k) + " " + c[0]); continue
        c = re.match(r"\d+ de (janeiro|fevereiro|marco|abril|maio|junho|julho|agosto|setembro|outubro|novembro|dezembro)", resto)
        if c: out.append(k + " " + c[0]); continue
        c = re.match(r"(\d{1,3})(?: ([a-z]))?\b(?! (norte|sul)\b)", resto)
        if c: out.append(k + " " + c[1] + (" " + c[2] if c[2] and c[2] not in "eao" else "")); continue
        c = re.match(r"([a-z])(?= (no|na|em|quadra|jardim|setor|aureny|lote|com|entre|do setor|do jardim)\b|$)", resto)
        if c: out.append(k + " " + c[1]); continue
        w, n = [], resto.split()
        if not n or n[0] in RUIM and not re.match(r"(do comercio|dos navegantes|das aroeiras|do contorno|das palmeiras|das arvores|da praia|do lago)\b", resto): continue
        for i, p in enumerate(n[:6]):
            if p in PARE or p.isdigit() and w: break
            if p in ("de", "da", "do", "dos", "das") and (i + 1 >= len(n) or n[i + 1] in PARE): break
            w.append(p)
        while w and w[-1] in ("de", "da", "do", "dos", "das", "palmas", "to", "sul", "norte") and " ".join(w) not in ("perimetral norte",) and len(w) > 1: w.pop()
        if resto.startswith("palmas brasil"): w = ["palmas", "brasil"] + ([n[2]] if len(n) > 2 and n[2] in ("norte", "sul") else [])
        if resto.startswith("teotonio"): w = ["teotonio", "segurado"]
        if resto.startswith("perimetral"): w = n[:2] if len(n) > 1 and (n[1].isdigit() or n[1] in ("norte", "sul")) else ["perimetral"]
        if w and len(w[0]) > 1 and w[0] not in ("publicas", "nesta", "cidade"): out.append(k + " " + " ".join(w[:5]))
    for m in re.finditer(r"(?<!avenida )(?<!rua )\b((?:ns|lo|tlo) \d+)\b", t):
        if limites or not LIMITE.search(t[max(0, m.start() - 75):m.start()]): out.append("avenida " + m[1])
    fim = []
    for x in out:
        for n in BAIRROS + ["ginasio", "galvao da cruz"]:
            if n not in ("bela vista", "sonho meu") and x.endswith(" " + n) or f" {n} " in x:
                x = x[:x.index(" " + n)] + (" galvao" if n == "galvao da cruz" else "")
        x = re.sub("comandante vicente.*|comandante v oliveira", "comandante vicente de paula", x).replace("maralina", "amaralina").replace("aamaralina", "amaralina").replace("rua vinte", "rua 20").replace("pajussara", "pajusara").replace("juscelino kubitschek", "jk")
        if len(x.split()) > 1 and x.split()[1] not in ("interna", "ns", "ne", "se", "so", "nw", "lo", "principal", "morada", "palmas") or x.startswith("avenida palmas brasil") or re.match(r"\w+ (ns|lo) (\d|[ab]$)", x): fim.append(x)
    return list(dict.fromkeys(fim))
def quadras(t):
    q = set()
    for m in re.finditer(r"\b(\d{3,4})((?:(?: e| a| ou)? \d{3,4})*) (norte|sul)\b", t):
        for n in [m[1], *re.findall(r"\d{3,4}", m[2])]: q.add((int(n), m[3]))
    return sorted(q)
ANTIGA = {}
def aprender(textos):
    """Nome antigo -> nome atual da quadra (ARNO 31 = 303 Norte), só quando a própria Câmara escreve os dois juntos."""
    c = collections.defaultdict(collections.Counter)
    for t in textos:
        for p in (r"\b(ar(?:no|ne|se|so)|acs[eo]|acn[eo]|asr se) (\d{2,3}) (?:antiga )?(\d{3,4}) (norte|sul)", r"\b(\d{3,4}) (norte|sul) (?:antiga )?(ar(?:no|ne|se|so)|acs[eo]|acn[eo]|asr se) (\d{2,3})\b"):
            for m in re.finditer(p, t):
                g = m.groups(); a, b = ((g[0], g[1]), (g[2], g[3])) if g[0][0] == "a" else ((g[2], g[3]), (g[0], g[1]))
                c[" ".join(a)][(int(b[0]), b[1])] += 1
    for a, k in c.items():
        (b, n), = k.most_common(1)
        if (a[-2:] if 0 else a.split()[0][2:4]) in (("no", "ne") if b[1] == "norte" else ("so", "se")) and n >= 2 and n / sum(k.values()) >= .75: ANTIGA[a] = b
def lugar(t):
    """(ruas, quadras, bairros)"""
    r = ruas(t)
    q = set(quadras(t))
    for m in re.finditer(r"\b(ar(?:no|ne|se|so)|acs[eo]|acn[eo]|asr se) (\d{2,3})\b", t):
        if m[0] in ANTIGA: q.add(ANTIGA[m[0]])
    s = t
    for x in r: s = s.replace(x, " ; ")
    s = re.sub(r"(ribeirao|corrego|serra d\w|rio) (taquarucu( grande)?|machado|\w+)", " ", s)
    b = []
    for n in BAIRROS:
        if re.search(rf"\b{n}\b", s): b.append(IGUAL.get(n, n)); s = re.sub(rf"\b{n}\b", " ; ", s)
    if len(b) > 1 and "taquaralto" in b: b.remove("taquaralto")
    return r, sorted(q), b

def chaves(t):
    """Chaves de 'mesma rua' e 'mesma quadra'. Rua com nome comum (Rua 10, Avenida C) só vale com o bairro ou a quadra."""
    r, q, b = lugar(t)
    area = "/".join(b) if len(b) == 1 else "+".join(f"{n} {l}" for n, l in q) if not b and 1 <= len(q) <= 3 else ""
    if len(b) > 1: return []           # vários bairros no mesmo pedido: não dá para saber
    todas, r = r, ruas(t, False)
    out = []
    for x in r[:4]:
        if CURTO.match(x) and not area: continue
        out.append(("rua", x, area))
    if not todas and len(q) == 1: out.append(("quadra", f"{q[0][0]} {q[0][1]}", ""))
    return out
