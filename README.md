# Radar Araguaína (rascunho)

Site com as propostas apresentadas pelos vereadores de Araguaína (TO), feito com dados do [sistema da Câmara](https://araguaina.n2gov.com.br). Site independente: não é da Câmara nem da Prefeitura. Feito a partir do código do Radar Palmas.

Todo dia, de madrugada, um robô baixa os dados de novo, confere e publica. Se a coleta vier incompleta ou estranha, ele não publica e o site fica com a última versão boa.

- `camara.py`: propostas e vereadores do sistema da Câmara (n2gov); guarda o detalhe de cada proposta em `propostas-detalhes.json`
- `robo.py`: coleta e travas
- `testar_travas.py`: prova que as travas barram coletas ruins
- `salarios.py`: soma os salários na folha de pagamento da Câmara (portal da transparência, Megasoft)
- `licitacoes.py`, `punicoes.py`: compras da Prefeitura no PNCP (CNPJ 01.830.793/0001-39)
- `tribunais.py`: decisões do TCE-TO e do TCU sobre órgãos de Araguaína
- `montar.py`, `grupos.py`, `temas.py`, `lugares.py`: montam o site
- `.github/workflows/robo.yml`: horário do robô (ainda não publicado: falta criar o repositório)

Não tem aba de Emendas: a Prefeitura de Araguaína não publica em dados os pagamentos das emendas dos vereadores.
