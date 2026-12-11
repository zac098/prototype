# Histórico de alterações

## 4.7.1 - Planilha dos nomes: você escolhe as colunas

### Novidades
- **Ao gerar a planilha, uma janela mostra como ela vai ficar.** Marque Matrícula, Nome e Mês (uma, duas ou as três) e a prévia muda na hora. A escolha não depende do que está marcado para o nome dos arquivos, e a próxima planilha já vem com a mesma escolha.
- A planilha agora tem só essas colunas: saíram Status, Arquivo original e Novo nome.
- Se alguma folha ainda estiver a revisar, a janela avisa antes de gerar: os dados dela entram como foram lidos.

### Correções
- Nomes longos não ficam mais cortados na planilha: a largura das colunas acompanha o nome mais longo.

## 4.7.0 - Planilha com os nomes identificados

### Novidades
- **Renomear folhas: botão "Planilha".** Gera uma planilha do Excel (.xlsx) com a matrícula, o nome, o mês, o status, o arquivo original e o novo nome de cada folha de ponto com nome identificado, em ordem alfabética, com filtro e cabeçalho fixo. As correções feitas à mão já entram corrigidas, e as folhas a revisar aparecem marcadas na coluna Status. Atestados, declarações e arquivos não lidos ficam de fora.
- As matrículas saem como texto: zeros à esquerda são mantidos.
- Se a planilha já estiver aberta no Excel, o arquivo antigo fica intacto e o aviso pede para fechá-la e tentar de novo.

## 4.6.0 - Renomeador mais rápido de revisar e telas sem nada cortado

### Novidades
- **O primeiro arquivo a revisar já vem aberto.** Ao fim da análise, o renomeador seleciona sozinho o primeiro arquivo que precisa de revisão (ou o primeiro da lista) e mostra a página na prévia. Antes a prévia ficava em "Página 0 de 0" até um clique. Se você já tinha selecionado algo, ou está usando a busca ou um filtro, isso é respeitado.
- **Passo 3 mais claro:** "Aprovar os selecionados como" Folha, Atestado ou Declaração. Os três botões só ficam ativos com arquivos selecionados.
- **Na tabela do renomeador, o mês não some mais.** Nomes longos agora são encurtados no meio, e não no fim: a matrícula e o mês, que são o que se confere, continuam à vista.
- Na tela inicial, se a busca só acha ferramentas em outra categoria, a mensagem diz qual filtro está ativo e como buscar em todas.

### Correções
- Em alguns computadores, a análise das folhas terminava com todos os arquivos em "Tempo esgotado". Agora cada leitura usa só o que precisa do processador, e o lote é lido normalmente.
- PDFs de alguns scanners, com bytes antes do início do arquivo, eram recusados como "não é um PDF válido", embora abrissem em qualquer leitor. Agora são aceitos.
- Na janela pequena, nada fica cortado: os botões da barra de cima do renomeador se ajustam em vez de cortar o texto, a mensagem do rodapé quebra a linha e Cancelar e a barra de progresso só aparecem durante a análise.
- Os filtros por categoria da tela inicial não somem mais na janela estreita (escondidos, o filtro continuava valendo e a busca parecia não achar nada).
- Em Remover, Extrair, Organizar, Girar e Dividir páginas, a janela mínima agora mostra uma fileira inteira de miniaturas. Nas ferramentas de um arquivo só, um único botão "Remover" no lugar de "Remover" e "Limpar tudo", que faziam a mesma coisa.

## 4.5.0 - Marca d'água, números, girar e dividir vendo o resultado

### Novidades
- **Marca d'água com prévia ao vivo.** A página aparece grande, já com a marca d'água exatamente como vai sair. Ela muda enquanto você troca o texto, a direção, a cor, o tamanho e a intensidade. A prévia é desenhada pelo mesmo código que grava o PDF.
- **Números de página: clique onde o número vai.** Seis pontos em volta da página (cantos e meio, em cima e embaixo) escolhem a posição com um clique, e a página já mostra o número no formato e no tamanho escolhidos. A página mostrada é a primeira numerada.
- **Girar PDF pelas miniaturas.** As páginas aparecem já giradas como vão ficar. Escolha algumas e gire com ↺ ↻ (sem escolher nenhuma, gira todas; duplo clique gira uma), e cada página pode ter o seu próprio giro. As opções se preenchem sozinhas.
- **Dividir PDF clicando nas páginas.** Clique na página onde começa cada parte: cada parte ganha uma cor e vira um arquivo, e os intervalos se preenchem sozinhos. "A cada N páginas" e "Uma página por arquivo" também mostram as partes nas cores.
- A prévia da marca d'água e dos números também tem zoom (Ctrl + roda do mouse).

### Correções
- Girar PDF com "Só algumas páginas" e o campo de páginas vazio girava todas as páginas. Agora pede para escolher as páginas.

## 4.4.0 - Zoom na página e telas que se ajustam à janela

### Novidades
- **Zoom no Cortar margens e no Tarjar dados.** Amplie a página para acertar o corte rente a um detalhe ou marcar um CPF pequeno: botões − e +, ou Ctrl + roda do mouse, que amplia onde está o ponteiro. "Ajustar" (ou Ctrl+0) volta à página inteira. Ampliada, a página rola com a roda do mouse (com Shift, para os lados) ou arrastando com o botão do meio, e é desenhada de novo com mais detalhe para não ficar borrada. Na Tarja, o zoom continua ao trocar de página: em formulários iguais, o campo a tarjar fica no mesmo lugar.
- **Miniaturas em quatro tamanhos** em Remover, Extrair e Organizar páginas: lupas na barra, ou Ctrl + roda do mouse sobre as páginas. O RDF lembra o tamanho escolhido.
- **A prévia do arquivo cresce com a janela.** Antes ela ficava sempre pequena, sobrando espaço embaixo.

### Correções
- **Renomear folhas: cancelar agora é na hora.** Antes, o cancelamento esperava terminar a leitura de cada arquivo em andamento, o que podia levar mais de dois minutos (com a janela presa no cursor de espera ao sair da tela). Agora as leituras em andamento são interrompidas na hora, e esses arquivos continuam pendentes.
- **Renomear folhas: um arquivo que não é folha de ponto não prende mais a análise.** Ele passava por todas as tentativas de leitura e levava de 2 a 3 minutos. Agora cada arquivo tem até 30 segundos de leitura (as folhas de verdade levam poucos segundos); passou disso, fica como "Não identificado" (leitura: "Tempo esgotado") para conferir à mão. "Verificar selecionados" dá até 2 minutos para um arquivo difícil.
- Renomear folhas: a leitura (Tesseract) roda com prioridade baixa, então a janela continua respondendo mesmo com todos os núcleos ocupados.
- **Tarjar dados: a tecla Delete tirava o arquivo da lista** em vez de apagar a área escolhida. E no Organizar páginas o Delete não tirava a página. Agora o Delete age no que está em foco: a área, a página ou, na lista, o arquivo.
- Numa janela pequena, os botões do Unir PDF e do Imagem para PDF ficavam uns por cima dos outros. Agora eles quebram de linha.
- Na Tarja e nas miniaturas, a dica ao lado dos botões virava uma coluna estreita, cortada embaixo, e o botão "Limpar áreas" aparecia como "impar área". A dica agora sobe para a própria linha quando não cabe ao lado.
- Numa janela baixa, a parte de baixo da página do corte e da tarja sumia, junto com as alças do corte. Agora a página encolhe e aparece inteira, e a descrição da ferramenta sai do caminho (continua ao passar o mouse sobre o nome).
- A lista de arquivos acima da página mostrava a segunda linha cortada ao meio. Agora mostra só linhas inteiras.
- Renomeador: numa janela média, o título "Arquivos do lote" e o botão "Próximo a revisar" apareciam cortados. Numa janela baixa (da mínima até uns 700 px de altura), a lista vazia mostrava o ícone, os textos e os botões uns por cima dos outros: agora ela mostra o que cabe, sempre com o título e os botões.

## 4.3.0 - Corte e tarja escolhidos com o mouse

### Novidades
- **Cortar margens com o mouse.** A primeira página aparece grande, com um retângulo por cima: arraste os cantos ou as bordas para escolher o que fica, ou arraste o meio para mover. O que vai ser cortado fica escurecido, e os campos em milímetros se preenchem sozinhos. Digitar nos campos também move o retângulo. O corte vale para todas as páginas.
- **Tarjar dados com o mouse.** Arraste sobre a página para marcar o que esconder (nome, assinatura, carimbo...); dá para marcar várias áreas, mover, mudar o tamanho pelos cantos e apagar no X (ou Delete), e as setas trocam de página. O que estiver embaixo é apagado de verdade do arquivo, texto e imagem, então funciona também em folhas **escaneadas**, que antes precisavam do OCR. As buscas por CPF, e-mail e textos continuam valendo junto.

### Correções
- Em Remover, Extrair e Organizar páginas, estreitar e depois alargar a janela trazia de volta a prévia pequena ao lado das miniaturas.

## 4.2.0 - Arraste os arquivos para a tela inicial e veja as novidades ao atualizar

### Novidades
- **Arraste arquivos direto para a tela inicial.** Ao soltar, o RDF pergunta o que fazer com eles e já abre a ferramenta escolhida com os arquivos. Vários PDFs sugerem Unir PDF, Imprimir e Renomear folhas de ponto; fotos sugerem Imagem para PDF; um PDF sozinho sugere Imprimir, Comprimir, Dividir, Remover páginas e Girar. As outras ferramentas que aceitam os arquivos ficam em "Outras ferramentas". Pastas também valem (entram os arquivos de dentro, sem as subpastas). Sem arrastar, o **Ctrl+O** na tela inicial escolhe os arquivos e mostra o mesmo menu.
- **"RDF atualizado para a versão X"**: na primeira vez que o RDF abre depois de uma atualização, a tela inicial avisa e mostra as novidades da versão. Elas também ficam em Ajuda > Novidades desta versão.

### Correções
- **Imagem para PDF** falhava com "não é uma imagem válida": a foto era convertida em PDF antes de chegar à ferramenta, que então recebia um PDF no lugar da imagem. Agora ela recebe as próprias imagens.
- No Windows, soltar arquivos no RDF deixava o Explorer travado enquanto o RDF conferia os arquivos ou esperava uma resposta (por exemplo, a pergunta sobre PDF com várias páginas no renomeador). Agora o RDF aceita os arquivos na hora e continua logo depois.

### Por dentro
- O histórico de alterações vai junto no executável, e o autoteste do build confere que as novidades da versão estão lá antes de publicar.

## 4.1.0 - Abre mais rápido, atualiza sozinho e visual mais limpo

### Mais rápido e mais leve
- **Abre bem mais rápido.** O RDF instalado agora é uma pasta, e não mais um arquivo único de 200 MB que era descompactado inteiro a cada abertura. A tela inicial também deixou de carregar o OCR, o OpenCV e o PyMuPDF: eles são preparados em segundo plano logo depois que a janela aparece, e a primeira ferramenta abre sem espera.
- **Renomeador mais rápido em computadores com mais núcleos**: lê até 8 folhas ao mesmo tempo (antes, sempre 4), deixando um núcleo livre para a janela. Nas 20 folhas de teste, cada leitura a mais em paralelo encurta o tempo quase na mesma proporção (1 de cada vez: 67 s; 4: 20 s).
- **Download bem menor**: o instalador caiu de 197 MB para 77 MB, e a versão portátil de 206 MB para 109 MB. Saíram do pacote cópias repetidas das bibliotecas do Tesseract, programas de treino do Tesseract, OpenGL por software, vídeo do OpenCV, suporte a AVIF, traduções que não são pt-BR e arquivos de desenvolvimento.

### Atualização dentro do app
- O RDF avisa na tela inicial quando sai uma versão nova. **Atualizar…** mostra as novidades, baixa o instalador, confere que ele chegou inteiro (soma SHA-256 publicada na versão), fecha o RDF com as perguntas de sempre e instala, abrindo o app de novo no fim, com as mesmas configurações. Também em Ajuda > Procurar atualizações, no Sobre e nas Configurações, onde a procura automática pode ser desligada. A procura só consulta o GitHub do RDF: nada seu é enviado. Na versão portátil, o aviso abre a página da versão.

### Imprimir
- **Imprimir** (no "Unir PDF") abre o Edge já pedindo a janela de impressão: é só escolher a impressora e imprimir. Se ela não abrir sozinha, o Ctrl+P continua valendo. O pedido vai só na cópia temporária: os seus arquivos e o PDF salvo pelo "Unir PDF" ficam como estão.

### Visual mais limpo
- **Ícones novos**, desenhados para o RDF: nítidos em qualquer escala de tela e iguais em qualquer Windows.
- Cada ferramenta mostra no topo **o ícone, o nome e a descrição** (antes o nome sumia ao adicionar arquivos). O botão Voltar ficou discreto e a tela vazia ganhou um convite para arrastar os arquivos.
- O contorno de foco só aparece quando você usa o teclado (Tab), e não mais ao clicar.
- Os botões padrão (Sim/Não) e o menu de copiar e colar dos campos de texto agora em português.

### Correções
- Depois de vários "Imprimir com o RDF" seguidos, a janela do RDF podia **fechar sozinha**: o canal entre os processos reaproveitava um objeto já apagado.
- A janela de Configurações cortava os textos e espremia o botão Fechar.
- Corrigir dados (renomeador): um mês fora da lista ("MARCO" sem cedilha, de uma sessão antiga) aparecia em branco e era apagado ao salvar a correção do nome. E uma correção com todos os campos vazios virava "CORRIGIDO" com o nome original: agora "Salvar correção" só funciona com algum campo preenchido.
- Na tela vazia do renomeador, o título ficava por cima da dica.
- **Comprimir PDF** nunca entrega um arquivo maior que o original: um PDF que já estava otimizado podia sair um pouco maior. Agora, se não der para reduzir, o resultado é uma cópia exata do original.
- **Exportar** (renomeador): numa pasta funda, nome + pasta passavam do limite de 260 caracteres do Windows e o arquivo não era gravado; agora o nome encolhe para caber (mantendo a matrícula no começo). Um erro numa subpasta ou num PDF danificado não interrompe mais a exportação dos outros arquivos.
- Os campos de número (cópias, margens, tamanho da letra) mostravam o número colado na borda.
- Imprimir pela tela do RDF (sem o Edge) deixava a cópia temporária para trás no Windows, porque o PDF da prévia ficava aberto.
- Salvar a sessão do renomeador falhava se a pasta de dados fosse apagada com o app aberto.
- Fechar o RDF nunca espera a rede (uma procura de atualização lenta não segura o fechamento).
- Os textos do "Unir PDF" ainda falavam da janela de impressão do Windows.
- Numa janela média, os botões do "Unir PDF" e do "Imagem para PDF" apareciam cortados ("Adicion", "Limpar tu"). Agora eles descem para a linha de baixo quando não cabem ao lado do contador.
- **Biblioteca da interface (PySide6) de volta à versão 6.11.3.** A 6.12.0 tinha dois defeitos de memória. Num deles, os botões e textos montados em linhas separadas não passavam a pertencer à janela, e a limpeza no fechamento podia apagá-los duas vezes e derrubar o processo. No outro, só no Python 3.11, cada aviso entre as partes da tela gastava uma referência interna do Python, e depois de muito uso o app fechava sozinho. Os testes acusam os dois se voltarem.

### Por dentro
- **Autoteste do executável** (`RDF.exe --autoteste resultado.json`): confere as bibliotecas, uma leitura real do Tesseract embutido, as ferramentas de PDF, a conexão segura e todas as telas. Roda no build de cada versão; se falhar, a versão não é publicada.
- O CI do Windows escondia falhas dos testes (no PowerShell só o último comando contava). Agora o lint e os testes rodam em bash nos dois sistemas, e os testes da impressão não abrem mais o Microsoft Edge de verdade.
- O CI caía de vez em quando no fim dos testes, com todos aprovados: era o PySide6 6.12.0 (veja Correções). A barra de botões das ferramentas também passou a decidir onde fica pela largura do próprio cartão, que no Windows pode mudar depois da janela.
- Receita do PyInstaller em `packaging/rdf.spec`, com o que fica de fora explicado em `packaging/bundle_rules.py`. OpenCV na versão sem interface gráfica.

## 4.0.2
- "Unir PDF" > **Imprimir…** abre o PDF juntado direto no Microsoft Edge, para imprimir pela tela de impressão dele (Ctrl+P), com prévia e todas as opções. A cópia fica na pasta temporária do RDF e é apagada ao sair do "Unir PDF" ou fechar o app. Sem o Edge no computador, abre a tela de impressão do próprio RDF.

## 4.0.1
- Removida a ferramenta "Várias páginas por folha": era uma ferramenta de impressão, e imprimir fica no "Unir PDF".
- **Tela de impressão do RDF, com prévia**: a janela moderna do Windows 11 não mostra prévia para o RDF ("este aplicativo não dá suporte à visualização de impressão"). Agora o "Imprimir…" abre uma tela própria com a prévia de cada folha e as opções de sempre: impressora, cópias (agrupar ou não), páginas, orientação, papel (A4, Carta, Ofício, A3), páginas por folha (1, 2, 4, 6 ou 9), escala (ajustar, tamanho real ou personalizada em %), margens, colorido ou preto e branco, frente e verso e qualidade (150, 300 ou 600 dpi), as mesmas opções da tela de impressão do Edge. A prévia é desenhada pelo mesmo código que desenha na impressora: o que aparece é o que sai. A janela do Windows continua a um botão de distância, para os ajustes do driver, e "Abrir no Microsoft Edge" abre o PDF juntado no Edge para quem preferir imprimir por ele (a cópia temporária é apagada ao sair do Unir PDF).
- "Unir PDF": o botão **Imprimir…** fica em destaque, logo abaixo de "Unir PDF". Ele junta a lista na ordem e imprime sem salvar nada: o PDF juntado existe só enquanto a impressão é preparada e é apagado logo depois (impresso, cancelado ou com erro). Para guardar o PDF, use "Unir PDF".

## 4.0.0 - Visual novo, tema escuro e seis ferramentas novas

### Visual e uso
- **Tema claro, escuro ou igual ao Windows**, trocando na hora (botão na tela inicial, Configurações ou Ctrl+Shift+T). No modo "igual ao Windows" o app acompanha a troca do sistema, e a barra de título também escurece. Todas as cores passam pelo tema, com contraste conferido nos dois.
- **Tela inicial nova**: barra com a marca, a versão, a busca e os botões de tema, configurações e ajuda; **favoritas** (estrela em cada ferramenta ou Ctrl+D) e **usadas recentemente** no topo; filtros por categoria; selo "Novo" nas ferramentas desta versão.
- **Busca melhor**: não diferencia acentos nem maiúsculas ("numeros" acha "Números"), acha por começo de palavra e mostra primeiro o mais relevante. Enter abre o primeiro resultado; as setas andam entre as ferramentas.
- **Configurações** (Ctrl+,): tema, abrir a pasta do resultado ao terminar, iniciar com o Windows, situação do Tesseract e pasta de dados. **Sobre** com as versões dos componentes e **lista de atalhos** (F1).
- A janela volta com o **tamanho e a posição** da última vez. As janelas de escolher arquivos lembram a última pasta enquanto o app está aberto (o nome da pasta não é gravado em disco: pode ter o nome ou a matrícula de alguém).

### Ferramentas de PDF
- Novas: **Tarjar dados (LGPD)** (apaga de verdade CPF, CNPJ, e-mail, telefone e textos digitados, com ou sem acento e em qualquer caixa; o texto sai do arquivo e a imagem embaixo fica preta; comentários, campos de formulário, marcadores e as informações do documento com os mesmos dados também são limpos, e páginas escaneadas sem texto são avisadas), **Metadados do PDF** (mostra autor, programa e datas; edite, apague um campo esvaziando-o, ou remova tudo), **PDF para texto** (.txt, em texto corrido ou mantendo as colunas de tabelas), **Escala de cinza**, **Várias páginas por folha** (2, 4, 6 ou 9) e **Ajustar tamanho do papel** (A4, Carta, Ofício, A3).
- **Miniaturas das páginas** em Remover, Extrair e Organizar páginas: clicar nas miniaturas preenche o campo de páginas (e vice-versa), com atalhos para todas, nenhuma, ímpares e pares; em Organizar, arrastar muda a ordem. Em Remover, as páginas marcadas ficam com o número em vermelho.
- Em Unir e Imagem para PDF, **arrastar os arquivos na lista** muda a ordem, e "A→Z" ordena por nome do jeito humano ("folha 2" antes de "folha 10").
- A prévia e as miniaturas são desenhadas em segundo plano: a janela não trava abrindo um PDF grande.
- Ao terminar: "Abrir arquivo", "Abrir pasta" e "Começar de novo".

### Renomear folhas de ponto
- **OCR até 4x mais rápido** com os mesmos resultados: cada Tesseract usa uma thread (com as quatro leituras em paralelo, as threads disputavam a CPU), a leitura do cabeçalho para assim que tem matrícula, nome e mês com boa confiança, e uma folha já reconhecida não tem a página inteira lida à procura de atestado. Nas 20 folhas de teste: 20 de 20 prontas, de 63 s para 16 s, com matrícula, nome e mês idênticos aos da versão anterior.
- Status em **pílulas coloridas**, **busca no lote** (Ctrl+L) por nome, novo nome ou matrícula, e **"Próximo a revisar" (F3)**, que leva direto ao próximo arquivo que precisa de conferência.
- Tempo restante estimado durante a análise, lote vazio com um convite para arrastar os documentos e botão "Abrir pasta exportada" depois de exportar.

### Correções e código
- O PyMuPDF não aceita duas threads ao mesmo tempo: as ferramentas, a prévia, as miniaturas e a impressão passam a usar a mesma trava que o renomeador já usava.
- Exportação do renomeador: cada destino planejado é conferido (a checagem anterior podia pular caminhos), e exportar em imagem nunca sobrescreve um arquivo que surgiu no meio.
- Trocar as opções de nome ou o formato não transforma mais arquivos não reconhecidos ou pendentes em "REVISAR" (passavam a ser exportados com o nome original). Corrigir os dados de um "atestado" o transforma em folha de ponto, em vez de mandá-lo para a subpasta Atestados.
- Impressão: a margem da impressora era contada duas vezes, empurrando a página e cortando a direita e o rodapé.
- Cortar margens de um PDF já cortado corta mais, em vez de trazer de volta o que tinha sido cortado.
- OCR: uma leitura boa não perde mais para uma fraca só porque a fraca achou o mês.
- TIFF com vários quadros conta cada quadro no limite de páginas do lote.
- Sair do renomeador com uma análise ainda terminando não mostra mais um aviso indevido nem impede o app de fechar, e as cópias temporárias são apagadas quando ela termina.
- Erros inesperados não somem mais calados: vão para o log e aparecem num aviso com o caminho dele.
- Documentos do Office: um arquivo com senha falha na hora (antes esperava 180 s por uma janela de senha escondida); se o Office travar, os processos que o RDF abriu são fechados; uma apresentação ou documento que o usuário abrir durante a conversão nunca é fechado à força; o PowerPoint também abre com as macros desligadas; o "Office ocupado" 0x8001010A é repetido em vez de falhar.
- Textos em UTF-16 (o "Unicode" do Bloco de Notas e do Excel) são convertidos corretamente, sem letras trocadas.
- "Imprimir…" em Unir PDF converte os documentos do Office sem congelar a janela, e arquivos que chegam do botão direito no meio da preparação não entram na impressão em curso.
- `Iniciar RDF.bat`: se a primeira instalação falhar no meio, a próxima abertura tenta de novo (antes ficava quebrado para sempre), e uma versão nova com outras bibliotecas instala o que falta.
- Início automático: se a bandeja do Windows ainda não existir logo depois do login, o RDF espera por ela em vez de abrir a janela sem ninguém pedir.
- Nomes de atestados e declarações mantêm os acentos ("MARIA JOSÉ - ATESTADO").
- O mínimo passa a ser o **Python 3.11** (o Pillow fixado não instala no 3.10, que o projeto dizia aceitar); `Iniciar RDF.bat` e o build deixam de procurar o 3.10.
- Preferências do usuário em `preferencias.json` (só escolhas de uso, nada dos documentos), gravadas sem nunca ficar pela metade.
- CI também no Linux com o Python mínimo; regras extras do ruff (bugbear, pyupgrade); a suíte de testes caiu de 145 s para cerca de 50 s mesmo com mais de 130 testes novos (as janelas dos testes passam a ser apagadas de verdade e a folha de estilo só é reaplicada quando o tema muda).


## Imprimir passou para "Unir PDF"
- A ferramenta "Imprimir arquivos" foi removida. No lugar, "Unir PDF" ganhou o botão **Imprimir…** (atalho Ctrl+P): ele junta a lista, na ordem, e abre a janela de impressão do Windows, onde se escolhe impressora, papel, cópias, páginas, cor e frente e verso. Não precisa unir antes, e com um arquivo só ele é impresso sozinho. Aceita os mesmos tipos de arquivo das outras ferramentas (imagens, textos, Office).
- "Imprimir com o RDF" (botão direito) e "RDF - Imprimir arquivos" (Enviar para) agora abrem "Unir PDF" com os arquivos já na lista, prontos para o botão Imprimir. O ícone da bandeja tem "Imprimir ou unir PDFs".
- Corrigido o erro "no such file" com imagens: se o PDF convertido de uma imagem sumir da pasta temporária, o RDF converte de novo a partir do original em vez de falhar.
- A limpeza ao abrir o app só apaga pastas temporárias das ferramentas paradas há mais de 1 hora, para nunca apagar a de uma tela em uso.

## Outros tipos de arquivo nas ferramentas e na impressão
- Todas as ferramentas de PDF, e também "Imprimir PDFs", aceitam agora imagens (JPG, PNG, BMP, GIF, TIFF, WEBP), textos (TXT, MD, CSV, LOG, JSON, XML), HTML, SVG, CBZ e documentos do Word, Excel e PowerPoint (DOC, DOCX, RTF, ODT, XLS, XLSX, PPT, PPTX). Só "Reparar" e "Desbloquear" continuam só com PDF, porque só fazem sentido nele.
- É possível misturar tipos: por exemplo, unir um PDF, uma foto e um documento do Word num único PDF. A lista mostra o tipo de cada arquivo.
- Imagens, texto e HTML são convertidos ao adicionar (a lista já mostra as páginas). Documentos do Office usam o Microsoft Office instalado no computador, em segundo plano e com as macros desligadas, e são convertidos na hora de executar (leva alguns segundos por arquivo). Sem o Office, o app diz qual programa falta.
- As fotos viram páginas que nunca passam de uma folha A4 (a rotação do EXIF é aplicada e a transparência ganha fundo branco); texto e HTML saem em páginas A4 com margem e acentos.
- As conversões ficam numa pasta temporária de cada tela e são apagadas ao remover o arquivo, limpar a lista, sair da ferramenta ou fechar o app. O arquivo original nunca é alterado.
- "Imprimir com o RDF" aparece no botão direito de todos esses formatos (imagens, texto, HTML, Office e PDF), não só do PDF, e também aceita os arquivos na linha de comando. Selecionando tipos misturados (um PDF e uma foto, por exemplo) a opção continua aparecendo. Vale o limite do Windows de 15 arquivos por vez; "Enviar para" não tem limite.

## Fotos e imagens (JPG, PNG...) no renomeador
- A rotação gravada no EXIF é aplicada: a folha de scanner ou de celular que vinha de cabeça para baixo agora é lida de pé (de 15 s para 3 s por arquivo, quando antes dava certo; e arquivos que falhavam passam a funcionar).
- PNG com transparência ganha fundo branco (antes o fundo podia virar preto).
- O tamanho da página criada a partir da imagem acompanha a imagem, com teto para fotos grandes de scanner (o OCR não fica mais lento sem ler melhor).
- A folha inteira de um scanner não é mais cortada na tabela, o que jogava fora o cabeçalho com matrícula e nome.
- O rótulo "Chapa/Nome" lido com erro pelo OCR em imagens de baixa resolução (por exemplo "Chapalioma") é reconhecido, e um "Data de admissão" mal lido encerra o nome.
- Quando o cabeçalho não é lido (ou só lido pela metade), o app tenta uma leitura de resgate: ampliando imagens pequenas, e, em fotos de celular onde a folha não começa no topo da imagem, lendo a página inteira. Só roda nos arquivos que falhariam, então o lote não fica mais lento.
- Nos 5 arquivos de teste (JPG, JPEG e PNG), de 2 lidos passou-se para 5 lidos. Imagens muito pequenas ou borradas ainda podem errar uma letra do nome: o status continua pedindo conferência quando a confiança é baixa.

## Imprimir pelo menu do botão direito
- O instalador (opcional, marcado por padrão) acrescenta "Imprimir com o RDF" ao menu do botão direito dos PDFs e "RDF - Imprimir PDFs" ao menu "Enviar para". Por usuário, sem administrador; o desinstalador remove as duas entradas.
- Selecione os PDFs no Explorer, clique com o botão direito e escolha a opção: o RDF abre direto em "Imprimir PDFs" com todos os arquivos na lista. No Windows 11 a opção fica em "Mostrar mais opções".
- O Explorer abre o programa uma vez por arquivo (e só mostra a opção com até 15 arquivos selecionados). Por isso o RDF passou a ter uma única janela: o primeiro processo recebe os arquivos dos seguintes, que fecham sozinhos. "Enviar para" não tem esse limite de 15.
- Abrir o RDF de novo com ele já aberto traz a janela existente para a frente, em vez de abrir outra.

## Imprimir PDFs em lote (substituído: ver "Imprimir passou para Unir PDF")
- Nova ferramenta "Imprimir PDFs" (categoria Folha de ponto): jogue vários PDFs, ajuste a ordem, escolha a impressora e imprima tudo de uma vez. Cada arquivo vira um documento na fila da impressora.
- Opções: cópias, frente e verso, colorido ou preto e branco, páginas de cada arquivo (ex.: só a 1) e ajustar à área de impressão. Antes de imprimir, o app mostra um resumo com o total de páginas e pede confirmação.
- As páginas são desenhadas pelo próprio app (não depende do programa que abre PDF no Windows) e mantêm a orientação de cada uma. Dá para cancelar: o documento que estava saindo não é enviado; os já enviados continuam na fila da impressora.

## Sair da ferramenta com segurança
- Durante uma tarefa, Voltar, Esc e a busca (Ctrl+F) perguntam antes de sair: sair cancela a tarefa. O padrão da pergunta é "Continuar aqui".
- Com arquivos escolhidos e ainda não processados (ou, no renomeador, um lote não exportado), a saída avisa que o trabalho será descartado. No renomeador dá para "Exportar agora" ali mesmo.
- Ao sair, a ferramenta é zerada: ao voltar, ela abre vazia (no renomeador, a sessão salva e os arquivos temporários também são apagados).
- Nas ferramentas de PDF, o botão de ação vira "Cancelar tarefa" enquanto trabalha; o cancelamento interrompe a operação sem deixar arquivo pela metade e mantém o que já estava concluído.
- Atalhos: Ctrl+O (adicionar arquivos), Ctrl+Enter (executar) e Delete (remover da lista). As janelas de escolher arquivos lembram a última pasta usada.

## Organização
- Removida a interface antiga em Tkinter (`rdf/ui`, `python -m rdf.ui`) e os testes dela; o `requirements-legacy.txt` deixou de existir. O app é só Qt.
- A regra de uma thread do OpenCV por worker (`cv2.setNumThreads(1)`) morava no pacote Tkinter e o Qt não a aplicava; agora está em `rdf/core/imaging.py`.
- `iniciar_rdf.py` virou `rdf_app.py`, para não se confundir com o `Iniciar RDF.bat` (o `.bat` é o que o usuário abre; o `.py` é o ponto de entrada usado por ele e pelo PyInstaller).

## 3.0.0 - RDF vira uma caixa de ferramentas de PDF
- O app agora abre no novo visual em Qt (PySide6), com bordas suaves e animações: `python -m rdf`; o instalador gera esta versão (sem Tkinter). A versão antiga continua em `python -m rdf.ui`. Tem a tela inicial, as ferramentas de PDF e o renomeador de folhas de ponto, com as mesmas regras do app atual (leitura por OCR, revisão, correção manual, exportação com atestados e declarações separados, sessão recuperável, arrastar e soltar, prévia com zoom).
- Regras do renomeador separadas da interface, em `rdf.core`: `batch` (lote, nomes, status, sessão), `inputs` (limites, conversão de imagens, separação de páginas), `analysis_runner` (leitura em paralelo com cancelamento) e `exporter`.
- `rdf.pdftools.jobs`: planejamento e execução das ferramentas separados da interface (destinos sem colisão, valores das opções, resumo do resultado).
- Novo layout: tela inicial com as ferramentas agrupadas por categoria e uma busca no topo; o app se adapta a telas de 800x600 até 4K; cada ferramenta abre numa tela própria, com lista de arquivos, prévia, opções e um botão de ação.
- "Renomear folhas de ponto" (a função original do RDF) passa a ser uma das ferramentas, sem mudar de comportamento.
- Novas ferramentas, todas offline: Unir, Dividir, Remover páginas, Extrair páginas, Organizar páginas, Comprimir, Reparar, OCR (PDF pesquisável), Imagem para PDF, PDF para imagem, Girar, Cortar margens, Números de página, Marca d'água, Proteger e Desbloquear PDF.
- Arquivos gerados são gravados com segurança: um erro no meio nunca deixa um PDF pela metade e nada é sobrescrito sem o usuário escolher o nome.
- Organização do projeto: `rdf/pdftools` (operações e catálogo, sem interface), `rdf/ui/renamer` (tela de renomear), `docs/`, `assets/` e `packaging/` (instalador e script de build). Removidos arquivos obsoletos (lista de arquivos desatualizada, caches).

## Correções após a organização interna
- A prévia passa a aplicar a página renderizada pela thread principal, por meio de uma fila, como já acontecia na análise.
- A mensagem "Formato de exportação: ..." volta a aparecer ao trocar o formato (antes era sobrescrita na hora pelo status do filtro).
- O `BUILD_RDF_PACKAGE.bat` aponta o Tcl/Tk do Python base para o PyInstaller, que antes deixava o tkinter fora do `RDF.exe`.

## Organização interna (sem mudança de comportamento)
- Código dividido no pacote `rdf/`: `rdf/core` (leitura, OCR, classificação e nomes) e `rdf/ui` (janela, um módulo por área).
- O aplicativo abre com `python -m rdf` ou `iniciar_rdf.py`; a versão fica só em `rdf/__init__.py`.
- Importar o código não cria pastas nem procura o Tesseract; isso acontece apenas ao abrir o aplicativo.
- Testes que liam o código-fonte como texto foram trocados por testes de comportamento, incluindo a janela real.
- Adicionados `pyproject.toml`, ruff (lint e formatação) e `README.md` para desenvolvimento.

## 2.1.0
- Mantém o acesso ao Tkinter na thread principal e recebe resultados do OCR e atualizações de progresso por meio de uma fila segura para uso entre threads.
- Reconhece erros comuns de leitura do cabeçalho Chapa/Nome pelo OCR, incluindo "Chupa/Nomo" e "Chiupa/Nomo".
- Registra o formato de saída selecionado antes de iniciar a análise em segundo plano.
- Permite deixar campos de correção manual em branco, oferece uma lista de meses em letras maiúsculas e posiciona as janelas de diálogo na área de trabalho virtual do Windows.
- Adiciona à barra de ferramentas a reanálise dos arquivos selecionados, além de propriedades do arquivo e ações organizadas no menu de contexto.
- Exporta os arquivos renomeados com nomes, extensões e marcadores de páginas em letras maiúsculas.

## 2.0.4
- Deixa de usar nomes de arquivos originais como evidência para o OCR ou para identificar a matrícula.
- Calcula a confiança somente com base na linha do cabeçalho Chapa/Nome.
- Usa o mesmo percentual arredondado na exibição e na decisão entre OK e REVISAR.
- Interrompe a captura do nome ao encontrar variações de OCR de rótulos como admissão, função, horário, lotação e contrato.

## 2.0.3
- Corrige a perspectiva e remove margens escuras de folhas fotografadas quando identifica um contorno confiável da página.
- Usa o nome original do arquivo na interpretação do OCR, permitindo que um nome de arquivo numérico confirme a matrícula em vez do nome de um PDF temporário.
- Mantém os caminhos de OCR otimizado e abrangente introduzidos na versão 2.0.2.

## 2.0.2
- Restaura a rotina abrangente de OCR, já testada, como alternativa de compatibilidade somente para arquivos que os caminhos otimizados não conseguem reconhecer.
- Mantém o processamento rápido para folhas de ponto comuns e documentos nítidos, sem deixar de recuperar digitalizações difíceis reconhecidas pela versão 2.0.0.

## 2.0.1
- Prioriza o caminho rápido de reconhecimento de folhas de ponto antes do OCR mais custoso da página inteira.
- Reduz o OCR de documentos de até doze tentativas de orientação e layout por página para duas tentativas principais e, raramente, uma alternativa com a página girada.
- Reduz a renderização da página inteira de 2,4x para 1,8x e interrompe o processamento assim que há evidências suficientes para a classificação.

## 2.0.0
- Versão final do código-fonte institucional após o protótipo validado.
- Mantém os limites operacionais de 300 arquivos, 1.000 páginas, 100 MB por arquivo, aviso para arquivos acima de 30 MB e quatro tarefas paralelas.
- Preserva o lote atual ao adicionar mais arquivos ou selecionar outra pasta.
- Limpa o lote exibido junto com os dados locais da sessão para evitar referências desatualizadas.
- Padroniza os textos finais da interface em português e remove estilos não utilizados.

## 1.8.5
- Centraliza cada janela modal personalizada sobre a janela principal e mantém-na dentro da área visível da tela.

## 1.8.4
- Padroniza as mensagens restantes da interface em português.
- Substitui os textos de exportação que mencionavam somente PDF por mensagens compatíveis com outros formatos.
- Corrige o histórico de versões e os metadados do repositório.

## 1.8.3
- Usa o nome original do arquivo para nomear automaticamente ou manualmente atestados e declarações.
- Padroniza os títulos das etapas, os contadores e a acentuação em português na interface.

## 1.8.2
- Diferencia arquivos com o mesmo nome original quando estão em pastas distintas.
- Exibe N/D para atestados e declarações classificados, em vez de apresentar um percentual de confiança artificial.
- Abre a pasta de origem do arquivo e informa os nomes originais em caso de erro na exportação.

## 1.8.1
- Mantém os atestados e as declarações prontos quando as opções de nomenclatura são alteradas.
- Desvincula as opções de nomenclatura da confiança do OCR.
- Permite analisar arquivos sem selecionar campos para compor o nome.

## 1.8.0
- Aceita imagens válidas e decodificáveis mesmo quando a extensão do arquivo não corresponde ao formato identificado.
- Usa o nome original do arquivo, sem extensão, quando todos os campos de nomenclatura estão desativados.

## 1.7.9
- Valida as assinaturas reais dos arquivos e rejeita arquivos renomeados ou corrompidos, inclusive arquivos MP4 com extensão PDF.

## 1.7.8
- Preserva o nome e a extensão originais na coluna Arquivo original.
- Faz com que a extensão em Novo nome corresponda ao formato de exportação selecionado.

## 1.7.7 — versão-base institucional
- Remove o atualizador automático e a dependência de um repositório pessoal.
- Preserva a indicação de progresso do OCR.
- Adiciona as pastas `TERMS` e `DOCUMENTATION`.
- Substitui o script de publicação no GitHub por `BUILD_RDF_PACKAGE.bat`.
