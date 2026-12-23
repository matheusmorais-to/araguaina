"""Regra única que separa as propostas em grupos. Vale igual para todos os vereadores:
a regra lê só o tipo oficial e o texto; nunca olha quem assinou.
As perguntas são feitas em ordem e a primeira que der "sim" decide."""
import re, unicodedata

def limpo(s):
    s = unicodedata.normalize("NFD", s or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9/]+", " ", s).strip()

R = lambda *p: re.compile("|".join(p))
# tipos do sistema da Câmara de Araguaína (n2gov): projetos de lei, de lei complementar, de resolução,
# de decreto legislativo, emenda à Lei Orgânica e emendas a projetos
TIPOS_LEI = {1, 4, 2, 3, 37, 31, 44, 45, 46}
EMENDA_ORCAMENTO = 42      # emenda impositiva ao orçamento: diz para onde vai o dinheiro, não é lei

# 1. HOMENAGENS
NAO_HOMENAGEM = R(r"proibi\w+ d\w+ (homenage|denomina)", r"criterios para (a )?(denomina|concess|homenage)", r"atualizar a denominacao", r"nela declarada de utilidade", r"tempo de servico")
HOMENAGEM = [
 ("Título ou medalha", R(r"titulo (de |honorifico |de honra )*(de )?(cidada|honor|merito)", r"\bcidada(o)? (honorari|palmense|araguainense)", r"titulo de empresari\w+ pioneir", r"\b(medalha|comenda|honraria)\b")),
 ("Pesar", R(r"\b(voto|mocao|nota)s? de pesar", r"\bpesar pel")),
 ("Sessão ou outra homenagem", R(r"congratula", r"\b(voto|mocao|mocoes)\w* de (aplauso|louvor|apoio|reconhecimento|parabe)", r"\bmocao\b", r"sessao solene", r"sessao especial em homenagem", r"\bhomenage(m|ar|ando)\b")),
 ("Nome de rua ou lugar", R(r"^(dispoe sobre |altera |fica )?(a |o )?(re)?denomin", r"(altera|alteracao|mudanca|muda) (a |da |de |na )*(denominacao|nome) (d\w+ )?(rua|avenida|praca|alameda|parque|quadra|escola|unidade|via|rodovia|logradouro|feira|setor|ginasio|centro)", r"dispoe sobre (a )?(denominacao|nomeacao) ", r"altera\w* d?a denominacao d", r"para denominar o trecho", r"\bda nome a", r"que passa a (se )?(chamar|denominar)")),
 ("Data comemorativa", R(r"calendario (municipal )?(oficial|do municipio|de eventos|municipal|cultural|escolar|turistico|esportivo)", r"data comemorativa", r"^(dispoe sobre |cria |fica )?(a )?(institu\w+|inclu\w+|cria\w*)( a instituicao)?( d[oae])?( no| na| em| ambito| do| da| de| municipio| municipal| palmas| do tocantins| to| o| a)* (dia|semana|mes|campanha (abril|maio|junho|julho|agosto|setembro|outubro|novembro|dezembro|janeiro|fevereiro|marco)|(abril|maio|junho|julho|agosto|setembro|outubro|novembro|dezembro|janeiro|fevereiro|marco) )\b", r"\bdia municipal d", r"\bsemana municipal d")),
]
# 2. PERGUNTAS E COBRANÇAS (só pedidos)
PERGUNTA = R(r"(?<!contendo )(?<!divulgacao de )(?<!central de )(?<!centro de )(?<!posto de )(?<!ponto de )(?<!com )\b(informacoes|infromacoes)\b(?! turistic)", r"\besclarecimento", r"\bexplicac(ao|oes) (sobre|acerca|quanto|a respeito|do|da|referente)", r"\bcopias? (integra|do|da|dos|das|de)", r"prestacao de contas", r"\brelatorio", r"\bconvoca(r|cao) (o |a |do |da |de )?(secretari|senhor|sr\b|gestor|superintend|comparec|convite)", r"\bauditoria\b", r"(?<!sobre o )(?<!sobre )\bcumpr(a|ir|imento) (d\w |a |o |as |da |do |de |efetivo |integral )*(lei|legislacao|decisao|emenda|acordo|contrato)\b", r"\binforme (a |o |se |sobre|qua)", r"quais (as |os )?(medidas|providencias|motivos)", r"providencias (\w+ ){0,3}(quanto|sobre|acerca|referente)( a| ao| da| do)? (falta|atraso|ausencia|descumpr|mau|ma |demora|frequentes)")
# cobrança mais fraca: só vale se o pedido não falar de obra ou serviço de bairro
PERGUNTA_FRACA = R(r"(?<!controle e )\bfiscalizac?a?r?(cao)?\b", r"\b(vistoria|apuracao|investigacao)\b", r"\bjustificativa")
# 3. PROPOSTAS DE LEI
SUGERE_LEI = R(r"\b(ante ?projeto|minuta de projeto|projeto de lei)\b")
# 4. MELHORIA NOS BAIRROS
BAIRRO = R(
 # luz, rua e trânsito
 r"lampada|luminaria|lampda|lapada|ilumina|\bpostes?\b|\bled\b|rede eletrica|energia (eletrica|solar)|refletor|fiacao",
 r"buraco|\btapa\b|\buracos\b|recap|asfalt|\basfal|paviment|\bmalha\b|\bbolsao|bolsoes|cascalh|patrol|\bestradas?\b|\bpontes?\b|duplica|rotatoria|\bretornos?\b|meio ?fio|calcad|calcament|passarela|\bacostamento|bloquete|rampas?\b|acessibilidade (na|no|em)|abertura d\w+ (rua|via|avenida)|prolongament|\balargamento|\bmao (unica|dupla)|sentido unico|\btrevo\b|\bvias?\b|\btrilha",
 r"sinaliza|faixas? d|faixa elevada|quebra ?mola|lombada|redutor|\bpardal\b|\bradar|semaf|seamforo|barreira eletronica|medidor de velocidade|ondulac|\btransito\b|estacionament|\bvagas? (de|para) (estaciona|carro|moto|veicul|idos|pcd)|ciclovia|ciclofaixa|\bplacas?\b|mobilidade (na|no)",
 # limpeza e verde
 r"\broca|\brocad|limpeza|limpar|entulho|galhad|\blixo|lixeira|contei?ner|contai?ner|contener|cacamba|coleta (seletiva|de (lixo|residuo|galhada))|\bpodas?\b|arvore|arboriza|\bplantio|jardinagem|paisagis|capina|terreno baldio|lotes? baldio|varricao|dedetiza|\bfumace",
 r"drenag|bueiro|boca de lobo|bocas de lobo|galerias? (pluvia|de agua)|esgoto|saneamento|agua (potavel|pluvia|tratada)|aguas pluviais|abastecimento|\bpoco|alagament|erosao|rede de agua|caixa d",
 # lugares públicos
 r"\bpracas?\b|parquinho|playground|brinquedo|\bparque\b|academia (ao ar|da saude|publica|popular|comunit)|\bacademias?\b|quadra (poli|de esport|esport|de areia|de volei|coberta|de beach|de tenis|de fut)|quadras (poli|esport)|poliesportiv|campo (de|societ|sint|socaite|de areia)|\bcampinho|gramado|ginasio|complexo esportivo|centro (esportivo|comunitario|de convivencia|cultural|de referencia|de especialidade|de atencao|municipal de educacao)|espaco (publico|de lazer|de convivencia|pet)|\bpet ?place|parcao|area(s)? (verde|de lazer|publica|de caminhada)|pista de|\bquiosque|\bfeiras?\b|\bmercado municipal|banheiro|bebedouro|cemiterio|\bpraias?\b|\borla\b|\bhortas?\b|capela|\bponto(s)? de apoio|cacto|monument|letreiro|\bportal\b|\bmuro\b|alambrado",
 # ônibus e segurança
 r"ponto(s)? de onibus|parada(s)? de onibus|onibus|abrigo(s)? (de|para|em)|transporte (coletivo|publico|escolar)|linhas? de (onibus|transporte)|terminal|\bestacao\b|guarda (metropolitana|municipal|civil|ambiental)|patrulh|\bronda|policiament|camera|videomonitor|\bposto policial",
 r"regulariza\w* (fundiaria|de lotes)|castramovel|ecoponto|residuos solidos|\btorre de telef|telefonia|biblioteca",
 # verbos de obra
 r"\brevitaliza|\breforma(r|s)?\b|\bconstru|\bcontruc|\bmanutenc|\breparo|\bconsert|\bpintura|\brestaura|\brecupera(r|cao)|terraplan|\baterro|nivelament|\bedifica|infra ?estrutura (urbana|basica|essencial|no|na|para)|melhoria(s)? (d|n)")
OUTRO = R(r"\b(reajuste|salari|gratificac|insalubridade|data ?base|concurso publico|piso (salarial|nacional)|plano de (cargo|carreira)|progress(ao|oes)|adicional de|auxilio|vencimentos)", r"audiencia publica", r"sessao (extraordinaria|especial|itinerante|ordinaria)", r"\b(retirada|arquivamento|desarquivamento|tramitacao|vista) d\w (pauta|tramitacao|projeto|materia|proposic|requerimento|pl)\b", r"frente parlamentar|comissao (especial|parlamentar)", r"licenca (para|de) (trat|inter|sau|o|a)")
PROGRAMA = R(r"\b(criacao|implantacao|implementacao|instituicao|realizacao|promocao|desenvolvimento|elaboracao)\b (d\w+ |um |uma |o |a |do |da )*(programa|campanha|politica|plano|curso|capacitac|oficina|protocolo|cartilha|cadastro|aplicativo|selo)")
LUGAR = R(r"\bquadra \d|\bquadra ar|\b\d{3,4} (sul|norte)|\bsetor\b|\bbairro|\bjardim\b|\baureny|\balameda|\bavenida|\bav\b|\brua\b|taquaruc|taquaralto|taquari|assentament|zona rural|\bdistrito|\blote\b|\bregiao\b|chacara")

SERVICO = R(r"\bubs|\busf\b|unidades? (basica|de saude|de pronto|escolar|de ensino|mista)|\bupa|postos? de (saude|vacina)|farmacia|hospital|\bsamu\b|ambulancia|\bcaps\b|centro de atencao|\bcmei|centros? municipa\w+ de educacao|\beti\b|\bescola|creche|\bcras\b|\bcreas\b|restaurante (popular|comunit)|casa de apoio|consultorio|casa da mulher|centro de")
INSTALAR = R(r"\b(constru|contruc|reforma|ampliac\w+ d\w+ (ubs|usf|upa|unidade|escola|cmei|predio)|instala|implantac\w+ d\w+ (uma |um )?(nov\w |ubs|usf|upa|unidade|escola|cmei|eti|creche|base|posto|centro|farmacia|restaurante|caps|cras)|climatiza|ar condicionado|reabertura|unidade movel)")
# nomes de secretarias não contam como assunto
SECRETARIA = R(r"zeladoria urbana", r"(desenvolvimento urbano e )?regularizacao fundiaria(?= (a |as |o |que |venha|seja|para))", r"regiao metropolitana", r"controle e fiscalizacao", r"(infra ?estrutura|infra estrutura) e (obras|servicos) publicos?as?", r"(seguranca e )?mobilidade urbana( e transporte)?")
GRUPOS = ["bairro", "pergunta", "homenagem", "lei", "outro"]

def grupo(tipo_id, ementa):
    """devolve (grupo, detalhe, motivo)"""
    t = limpo(ementa).replace("situacao de rua", "").replace("populacao de rua", "")
    t = SECRETARIA.sub("", t)
    if tipo_id == EMENDA_ORCAMENTO: return "outro", "Emenda ao orçamento", "tipo oficial"
    lei = tipo_id in TIPOS_LEI
    if lei and t.startswith(("requer", "solicit", "olicit", "nos termos do regimento")): lei = False   # pedido cadastrado como lei
    if not lei and re.match(r"(dispoe|dispos|institui|altera|autoriza|declara|estabelece|concede) ", t): lei = True   # lei cadastrada como pedido
    pedido = not lei
    if not NAO_HOMENAGEM.search(t):
        for nome, r in HOMENAGEM:
            if nome == "Data comemorativa" and pedido: continue
            m = r.search(t)
            if m: return "homenagem", nome, m.group().strip()
    if not pedido: return "lei", "", "tipo oficial"
    m = PERGUNTA.search(t)
    if m: return "pergunta", "", m.group().strip()
    m = SUGERE_LEI.search(t)
    if m: return "lei", "", m.group()
    m = OUTRO.search(t) or PROGRAMA.search(t)
    if m: return "outro", "", m.group().strip()
    m = BAIRRO.search(t) or (SERVICO.search(t) and INSTALAR.search(t))
    if m: return "bairro", "", m.group().strip()
    m = PERGUNTA_FRACA.search(t)
    if m: return "pergunta", "", m.group().strip()
    m = LUGAR.search(t)
    if m: return "bairro", "", m.group().strip()
    return "outro", "", "nenhuma palavra da lista"
