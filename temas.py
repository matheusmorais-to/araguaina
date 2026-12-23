"""Regra única que diz o assunto de cada proposta: Saúde, Educação, Segurança ou Infraestrutura.
Vale igual para todos os vereadores: lê só o texto da proposta; nunca olha quem assinou.
Cada proposta entra em um assunto só: vale a palavra-chave que aparece primeiro no texto, porque
o pedido costuma dizer logo o que quer ("asfalto na rua da escola" é Infraestrutura; "reforma da escola" é Educação).
Nomes de secretarias não contam ("pede à Secretaria de Saúde a limpeza" é Infraestrutura).
Homenagens não entram. O que não for de nenhum dos quatro fica em "outros assuntos"."""
import re
from grupos import limpo, SECRETARIA

R = lambda *p: re.compile("|".join(p))
TEMAS = [
 ("saude", "Saúde", R(
   r"\bsaude\b(?! (mental )?(do|da) (servidor|trabalhador))", r"\bubs|\busf\b|unidades? basicas?|\bupas?\b|pronto (atendimento|socorro)|hospital|\bsamu\b|ambulancia|\bcaps\b",
   r"hemodialis|violencia obstetrica|tratamento (de saude|medico|oncolog)|medic(o|os|a|as|amento|amentos)\b|enfermag|enfermeir|odontolog|dentist|farmacia|vacina|exames?\b|consultas?\b|cirurgi|\bsus\b|doenca|dengue|endemia|zoonose|cancer|diabet|autis|\btea\b|gestante|pre ?natal|maternidade|fisioterap|psicolog|psiquiatr|nutricion|leito")),
 ("educacao", "Educação", R(
   r"\bescola|\bescolar|\bcmei|\beti\b|creche|educacao|educacional|ensino|alun(o|a|os|as)\b|estudant|professor|pedagog|merenda|transporte escolar|alfabetiza|matricula|sala de aula|\buniversi|faculdade|\bbolsas? de estudo")),
 ("seguranca", "Segurança", R(
   r"seguranca publica|guarda (metropolitana|municipal|civil)|\bgmp\b|patrulh|\bronda|policia|policiament|videomonit|cameras? de (seguranca|monitor|video)|monitoramento (por|de) (camera|video)|violencia|criminal|\bcrimes?\b|furtos?\b|roubos?\b|assalto|vandalis|\bdrogas?\b|botao do panico|medida protetiva|defesa civil|bombeir")),
 ("infra", "Infraestrutura", R(
   r"lampada|luminaria|lampda|laampad|ilumina|\bpostes?\b|\bled\b|rede eletrica|energia eletrica",
   r"buraco|\btapa\b|recap|asfalt|paviment|bloquete|cascalh|patrol|terraplan|\bestradas?\b|\bpontes?\b|duplica|rotatoria|\bretornos?\b(?! d\w (cargo|servic|atend))|meio ?fio|calcad|calcament|passarela|ciclovia|ciclofaixa|\brampas?\b|alargamento|prolongamento",
   r"sinaliza|faixas? (de|para) ped|faixa elevada|quebra ?mola|lombada|redutor|semafor|\bplacas?\b|\btransito\b|estacionament",
   r"drenag|bueiro|boca de lobo|bocas de lobo|galerias? pluvia|esgoto|saneamento|aguas? pluvia|alagament|erosao|rede de agua|abastecimento de agua",
   r"\broca|limpeza|limpar|capina|entulho|galhad|\blixo|lixeira|contei?ner|contai?ner|cacamba|coleta (de lixo|seletiva)|\bpodas?\b|arvore|varricao|terreno baldio",
   r"carro ?pipa|molhar as ruas|ponto(s)? de (coletivo|parada)|faixa (de circulacao|exclusiva|preferencial)|quadra de (volei|beach|tenis)",
   r"\bpracas?\b|parquinho|playground|academia (ao ar|da saude|publica)|quadra (poli|de esport|esport|de areia|coberta)|poliesportiv|campo (de fut|societ|sint)|ginasio|ponto(s)? de onibus|abrigo(s)? de passag|pavimentacao|infra ?estrutura|obras? (publica|de)|revitaliza")),
]

ORGAO = R(r"secretari\w* (municipal |municipio )?(de |da |do )?(saude|educacao|seguranca( publica)?( e mobilidade urbana)?|infra ?estrutura( e (obras|servicos) publicos?| e habitacao| servicos publicos e habitacao)?|zeladoria( urbana)?|mobilidade urbana( e defesa civil)?)", r"\bsemus\b|\bsemed\b|fundacao municipal de meio ambiente|agencia de transporte coletivo", r"mobilidade urbana e defesa civil")

def tema(ementa, grupo=None):
    """devolve a chave do assunto ou None"""
    if grupo == "homenagem": return None
    t = SECRETARIA.sub("", limpo(ementa))
    t = ORGAO.sub(" ", t)
    achou = [(m.start(), k) for k, _, e in TEMAS for m in [e.search(t)] if m]
    return min(achou)[1] if achou else None
CHAVES = [k for k, _, _ in TEMAS]
