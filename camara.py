"""Propostas e vereadores da Câmara de Araguaína, do sistema legislativo público (n2gov / Legiflow).

Consultas públicas, sem senha (as mesmas que o site araguaina.n2gov.com.br usa):
- parlamentares                         : vereadores do mandato atual, com foto e partido
- proposicoes?ano=AAAA&limit=100&offset : lista de propostas (sem data e sem situação)
- proposicao/ID?tramitacao_completa=true : uma proposta com todos os passos (datas e situação)
A lista não diz o total, então a coleta pagina até vir uma página incompleta e confere com a última coleta.
O detalhe de cada proposta é guardado em propostas-detalhes.json e só é lido de novo quando a
proposta muda (campo updated_at) ou quando ainda não terminou de tramitar.
"""
import json, subprocess, time, re, sys, tempfile
from pathlib import Path

API = "https://api_araguaina.n2gov.com.br/"
SITE_CAMARA = "https://araguaina.n2gov.com.br/processo/{}"
GUARDADO = Path(__file__).resolve().parent / "propostas-detalhes.json"
LOTE = 100
# tipos que os vereadores apresentam (o resto é ata, autógrafo, veto, documento da Secretaria...)
TIPOS = {5: "Requerimento", 7: "Indicação", 8: "Moção", 1: "Projeto de Lei", 4: "Projeto de Lei Complementar",
         2: "Projeto de Resolução", 3: "Projeto de Decreto Legislativo", 37: "Proposta de Emenda à Lei Orgânica",
         42: "Emenda Impositiva ao Orçamento", 31: "Emenda Modificativa", 44: "Emenda Aditiva", 45: "Emenda Supressiva", 46: "Emenda Substitutiva"}
FINAL = re.compile(r"(?i)^(aprovad|rejeitad|arquivad|retirad|prejudicad|sancionad|promulgad|vetad|transformad|enviado ao executivo|devolvid)")

class Ruim(Exception): pass

def pedir(caminho, tentativas=4):
    erro = ""
    for n in range(tentativas):
        if n: time.sleep(15 * n)
        r = subprocess.run(["curl", "-s", "-m", "90", "-w", "\n%{http_code}", API + caminho], capture_output=True)
        corpo, _, cod = r.stdout.rpartition(b"\n"); cod = cod.decode(errors="replace")
        if cod in ("401", "403"): raise Ruim(f"a Câmara recusou o acesso (código {cod}) em {caminho}")
        if cod == "200":
            try: return json.loads(corpo)
            except ValueError: erro = "a resposta não veio como dado"
        else: erro = f"código {cod}"
    raise Ruim(f"a Câmara não respondeu direito: {erro} em {caminho}")

def lista(ano):
    for _ in range(2):        # se entrar proposta nova no meio da coleta, recomeça uma vez
        itens, off = [], 0
        while True:
            d = pedir(f"proposicoes?limit=100&offset={off}&order_by=default&docadm=N&norma=N&ano={ano}")
            if not isinstance(d, list): raise Ruim(f"formato diferente do esperado nas propostas de {ano}")
            itens += d; off += len(d)
            if len(d) < 100: break
            time.sleep(.4)
        if len({x["ID"] for x in itens}) == len(itens): return itens
    raise Ruim(f"as propostas de {ano} vieram com repetidas (a lista mudou durante a coleta)")

def parlamentares():
    d = pedir("parlamentares")
    if not isinstance(d, list): raise Ruim("a lista de vereadores veio num formato novo")
    return [x for x in d if (x.get("cargo") or "").lower().startswith("vereador")]

def detalhe(i):
    return resumo(i, pedir(f"proposicao/{i}?tramitacao_completa=true"))

def resumo(i, d):
    if not isinstance(d, dict) or d.get("ID") != i: raise Ruim(f"a proposta {i} veio torta")
    passos = sorted(((t.get("data_tramitacao") or t.get("data_evento") or (t.get("data_publicacao") or "")[:10], t.get("ID") or 0, (t.get("nome_tramitacao") or "").strip())
                     for t in d.get("tramitacao") or []), key=lambda p: (p[0] or "9", p[1]))
    passos = [p for p in passos if re.fullmatch(r"\d{4}-\d\d-\d\d", p[0] or "")]
    return dict(data=passos[0][0] if passos else "", ultima=passos[-1][2] if passos else "", data_ultima=passos[-1][0] if passos else "")

def detalhes(itens, hoje, limite=None, fios=4):
    """Lê o detalhe só do que é novo, mudou ou ainda está tramitando (estes no máximo uma vez por semana)."""
    try: g = json.loads(GUARDADO.read_text(encoding="utf-8"))
    except (OSError, ValueError): g = {}
    semana = hoje.toordinal() - 7
    def precisa(x):
        k = g.get(str(x["ID"]))
        if not k or k.get("upd") != x.get("updated_at"): return True
        if "falhou" in k: return k["falhou"] < semana          # a Câmara não respondeu: tenta de novo uma vez por semana
        return not FINAL.match(k.get("ultima") or "") and k.get("lido", 0) < semana
    fila = [x for x in itens if precisa(x)]
    fila.sort(key=lambda x: str(x["ID"]) in g)          # nunca lidas primeiro
    if limite: fila = fila[:limite]
    print(f"câmara: {len(fila)} propostas para ler o detalhe", flush=True)
    # Pede em lotes, num só curl (reaproveita a conexão), 4 ao mesmo tempo. Algumas propostas travam do lado da
    # Câmara (a própria página oficial fica em "Carregando..."): essas ficam sem data e sem situação e são tentadas de novo uma vez por semana.
    feitos = falhas = 0
    with tempfile.TemporaryDirectory() as tmp:
        for k in range(0, len(fila), LOTE):
            lote = fila[k:k + LOTE]
            cfg = Path(tmp) / "lote.cfg"
            cfg.write_text("\n".join(f'url = "{API}proposicao/{x["ID"]}?tramitacao_completa=true"\noutput = "{Path(tmp).as_posix()}/{x["ID"]}.json"' for x in lote), encoding="utf-8")
            subprocess.run(["curl", "-s", "-Z", "--parallel-max", str(fios), "-m", "8", "-K", str(cfg)], capture_output=True)
            for x in lote:
                f = Path(tmp) / f"{x['ID']}.json"
                try: d = resumo(x["ID"], json.loads(f.read_bytes()))
                except (OSError, ValueError, Ruim):
                    falhas += 1; velho = g.get(str(x["ID"])) or {}
                    g[str(x["ID"])] = dict({k: v for k, v in velho.items() if k != "falhou"} if velho.get("upd") == x.get("updated_at") else {}, upd=x.get("updated_at"), falhou=hoje.toordinal())
                    continue
                finally: f.unlink(missing_ok=True)
                g[str(x["ID"])] = dict(d, upd=x.get("updated_at"), lido=hoje.toordinal()); feitos += 1
            GUARDADO.write_text(json.dumps(g, ensure_ascii=False, sort_keys=True, indent=0), encoding="utf-8")
            print(f"  {k + len(lote)} de {len(fila)} ({falhas} sem resposta)", flush=True)
    return g

if __name__ == "__main__":      # python camara.py : só baixa e guarda os detalhes (primeira carga demora)
    import datetime
    sys.stdout.reconfigure(encoding="utf-8")
    hoje = datetime.date.today()
    it = [x for a in range(2025, hoje.year + 1) for x in lista(a) if x.get("id_especie") in TIPOS]
    print(len(it), "propostas de vereadores")
    detalhes(it, hoje)
