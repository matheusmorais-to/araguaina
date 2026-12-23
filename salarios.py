"""Salários pagos aos vereadores, somados da folha de pagamento da Câmara de Araguaína.

A folha fica no portal da transparência da Câmara (acessoainformacao.araguaina.to.leg.br, aba Recursos Humanos >
Folha de Pagamento), que mostra os dados do sistema Megasoft. Consulta pública, sem senha.
Entra cada mês com cargo VEREADOR e pagamento marcado como PAGO, valor bruto (proventos).
O portal mostra a folha mensal; não mostra 13º nem férias em linha separada, então eles só entram se já estiverem
somados nos proventos do mês. Só o total sai daqui. Nenhum dado pessoal é guardado.
"""
import calendar, collections, json, subprocess, time, urllib.parse

API = "https://acessoainformacao.araguaina.to.leg.br/api"
PAGINA = "https://acessoainformacao.araguaina.to.leg.br/cidadao/transparencia/mgservidores"
VAGAS = 19          # cadeiras da Câmara de Araguaína no mandato 2025-2028

class Ruim(Exception): pass

def mes_da_folha(ano, mes):
    fim = calendar.monthrange(ano, mes)[1]
    p = {"a": dict(pagina=1, tamanhoDaPagina=1000, acao="megasoft/servidores", ano=str(ano), mes=f"{mes:02d}",
                   periodo_inicial=f"{ano}-{mes:02d}-01", periodo_final=f"{ano}-{mes:02d}-{fim}",
                   matriculaDoFuncionario="", nomeDoFuncionario="", nomeDoDepartamento="", carga_horaria="")}
    corpo = urllib.parse.urlencode(dict(multi_request="true", params=json.dumps(p)))
    for n in range(4):
        if n: time.sleep(20 * n)
        r = subprocess.run(["curl", "-s", "-m", "120", "-w", "\n%{http_code}", "-A", "Mozilla/5.0", "-H", "X-NucleoGov-Services: true",
                            "--data", corpo, API], capture_output=True)
        saida, _, cod = r.stdout.rpartition(b"\n"); cod = cod.decode(errors="replace")
        if cod in ("401", "403"): raise Ruim(f"o portal da transparência da Câmara recusou o acesso (código {cod})")
        try: d = json.loads(saida)["a"] if cod == "200" else None
        except (ValueError, KeyError, TypeError): d = None
        if not isinstance(d, dict) or not isinstance(d.get("total"), int): continue
        l = d.get("registros") or []
        if len(l) == d["total"]: return [x for x in l if (x.get("cargo") or "").strip().upper() == "VEREADOR"]
    raise Ruim(f"a folha de pagamento de {mes}/{ano} não veio completa")

def coletar(hoje):
    """Soma todos os meses já fechados, de janeiro de 2025 até o mês passado."""
    linhas, ate, a, m = [], None, 2025, 1
    while (a, m) < (hoje.year, hoje.month):
        l = mes_da_folha(a, m)
        if not any(x.get("situacaoPagamento") == "PAGO" for x in l):
            if (hoje.year - a) * 12 + hoje.month - m > 3: raise Ruim(f"a folha de {m}/{a} está vazia")
            break       # o mês passado ainda não foi publicado: o contador segue pela estimativa
        linhas += l; ate = f"{a}-{m:02d}"
        a, m = (a + 1, 1) if m == 12 else (a, m + 1)
        time.sleep(.5)
    return somar(linhas, ate)

def somar(linhas, ate):
    cent = lambda v: round(float(v or 0) * 100)
    pagos = [x for x in linhas if x.get("situacaoPagamento") == "PAGO" and x.get("proventos")]
    if len({(x["matricula"], x["ano"], x["mes"]) for x in pagos}) != len(pagos): raise Ruim("a folha veio com pagamentos repetidos")
    por_mes = collections.Counter((x["ano"], x["mes"]) for x in pagos)
    for k, n in por_mes.items():
        if not 5 <= n <= 30: raise Ruim(f"a folha de {k[1]}/{k[0]} tem {n} vereadores pagos")
    total = sum(cent(x["proventos"]) for x in pagos)
    ult = [cent(x["proventos"]) for x in pagos if f"{x['ano']}-{int(x['mes']):02d}" == ate]
    mensal = collections.Counter(ult).most_common(1)[0][0]       # o valor que a maioria recebeu no último mês
    return dict(total=total / 100, ate=ate, mensal=mensal / 100, vagas=VAGAS, pessoas=len({x["matricula"] for x in pagos}))

def estranho(antes, agora):
    """Compara com a última versão boa."""
    e = []
    if not antes: return e
    folha = antes["mensal"] * VAGAS
    n = lambda s: int(s[:4]) * 12 + int(s[5:])
    d = n(agora["ate"]) - n(antes["ate"]); dif = agora["total"] - antes["total"]
    if d < 0: e.append("a folha de pagamento perdeu meses")
    elif d == 0 and abs(dif) > folha * .25: e.append(f"o total de salários mudou R$ {dif:,.2f} sem mês novo")
    elif d > 0 and not folha * .5 * d <= dif <= folha * (d + 2.5): e.append(f"o total de salários subiu R$ {dif:,.2f} em {d} mês(es)")
    if abs(agora["mensal"] / antes["mensal"] - 1) > .15: e.append(f"o salário mudou de R$ {antes['mensal']:,.2f} para R$ {agora['mensal']:,.2f}")
    return e
