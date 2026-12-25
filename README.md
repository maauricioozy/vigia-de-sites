<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/capa-escuro.png">
    <img src="docs/capa-claro.png" alt="Vigia de Sites. Seu site caiu? Você fica sabendo antes do cliente.">
  </picture>
</p>

Um vigia que roda no seu computador, visita suas páginas **como quem clicou no anúncio** e manda mensagem quando uma delas cai ou quebra. É para quem paga Google Ads ou Meta Ads e não quer descobrir pelo cliente que a verba do dia foi para uma página fora do ar.

<p>
  <a href="LICENSE"><img src="https://img.shields.io/badge/licen%C3%A7a-MIT-0f7b6c?style=flat-square" alt="Licença MIT"></a>
  <img src="https://img.shields.io/badge/Windows%20%C2%B7%20Mac%20%C2%B7%20Linux-141416?style=flat-square" alt="Windows, Mac e Linux">
  <a href="https://github.com/maauricioozy/vigia-de-sites/releases/latest"><img src="https://img.shields.io/github/v/release/maauricioozy/vigia-de-sites?style=flat-square&label=vers%C3%A3o&color=0f7b6c" alt="Versão mais recente"></a>
  <a href="https://github.com/maauricioozy/vigia-de-sites/actions/workflows/testes.yml"><img src="https://img.shields.io/github/actions/workflow/status/maauricioozy/vigia-de-sites/testes.yml?branch=main&style=flat-square&label=testes&color=0f7b6c" alt="Situação dos testes"></a>
</p>

**[Baixar](https://github.com/maauricioozy/vigia-de-sites/releases/latest/download/vigia-de-sites.zip)** · **[Instalar](#instalar)** · **[Como usar](#como-usar)** · **[English](README.en.md)**

<p align="center">
  <img src="docs/demo.gif" alt="O servidor de uma página é derrubado, o painel fica vermelho com a verba em risco, a mensagem chega no celular e outra avisa quando a página volta.">
</p>

## O que ele faz

### Mostra quanto dinheiro está em risco

Você informa a verba por dia de cada página. Quando uma cai, o painel e a mensagem dizem quanto de anúncio continua levando gente para lá.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/telas/painel-escuro.png">
  <img src="docs/telas/painel-claro.png" alt="Painel com uma página fora do ar, a verba por dia que ainda leva gente para ela e a lista das páginas com 24 horas de histórico.">
</picture>

### Chega pelo mesmo caminho do cliente

O Google e a Meta acrescentam um código ao endereço em cada clique, e há página que abre para você e falha com ele. O vigia visita pelo celular e com esse código. Quando o problema é só ali, ele conta.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/telas/clique-escuro.png">
  <img src="docs/telas/clique-claro.png" alt="Página aberta no painel com o aviso de que o problema só acontece para quem chega pelo anúncio.">
</picture>

### Percebe página que abre quebrada

Tela branca, erro crítico do WordPress, domínio à venda, conta suspensa na hospedagem, desvio para outro site. O servidor responde que está tudo bem, e mesmo assim ninguém compra ali.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/telas/quebrada-escuro.png">
  <img src="docs/telas/quebrada-claro.png" alt="À esquerda, o celular de quem clicou no anúncio mostra só o erro crítico do WordPress. À direita, o painel diz que a página está quebrada, o motivo e a verba por dia que vai para ela.">
</picture>

### Avisa uma vez quando cai e uma vez quando volta

Antes de avisar, ele visita a página de novo, para uma falha que passa sozinha não virar susto. Se dez páginas do mesmo servidor caem juntas, chega uma mensagem com as dez.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/telas/mensagens-escuro.png">
    <img src="docs/telas/mensagens-claro.png" width="380" alt="Duas mensagens: a página saiu do ar, com a verba e o que fazer, e a página voltou, com o tempo que ficou fora.">
  </picture>
</p>

### Fala no lugar que você já olha

Telegram, Discord, Slack, e-mail, ntfy (um aplicativo gratuito de notificações), WhatsApp por um servidor Evolution API seu, ou outro sistema por webhook. Cada página pode avisar em um lugar diferente.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/telas/avisos-escuro.png">
  <img src="docs/telas/avisos-claro.png" alt="Janela Onde receber os avisos, com os sete canais.">
</picture>

### Guarda o histórico e olha o que vai vencer

Tempo de resposta das últimas 24 horas, 30 dias de quedas e quanto durou cada uma. Você também é avisado antes de o certificado de segurança ou o registro do domínio vencer.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/telas/historico-escuro.png">
  <img src="docs/telas/historico-claro.png" alt="Página aberta no painel com o gráfico de tempo de resposta, os últimos 30 dias, o certificado e o registro do domínio.">
</picture>

E mais: aviso quando some da página o link do WhatsApp, o formulário, a tag do Google ou o pixel da Meta, aviso de lentidão, tema claro ou escuro e uma demonstração com sites inventados.

## Instalar

### Windows

1. Baixe o [vigia-de-sites.zip](https://github.com/maauricioozy/vigia-de-sites/releases/latest/download/vigia-de-sites.zip).
2. Clique com o botão direito no arquivo, escolha **Propriedades**, marque **Desbloquear** e clique em **OK**. O Windows trava programa que veio da internet, e assim você diz que confia neste.
3. Clique de novo com o botão direito, escolha **Extrair Tudo** e guarde a pasta em um lugar fixo, como Documentos.
4. Abra a pasta e dê dois cliques em **Abrir o Vigia**. Se faltar o Python, a linguagem em que o app foi escrito, ele pergunta se pode instalar.

O painel abre no navegador. Cole o endereço da primeira página, clique em **Testar** e depois em **Vigiar esta página**. Em seguida abra **Avisos**, escolha onde receber as mensagens e clique em **Mandar um teste**.

Pode fechar o navegador: o vigia continua trabalhando. Para ver o painel de novo, dê dois cliques em **Abrir o Vigia**.

> **Quer conhecer antes?** Na primeira tela, clique em **Veja a demonstração**. Ela traz sites inventados que você mesmo derruba para ver o aviso chegar.

> **O Windows não deixou abrir?** Faltou o passo 2. Apague a pasta extraída, desbloqueie o zip e extraia de novo. Se aparecer um aviso azul, clique em **Mais informações** e em **Executar assim mesmo**: ele surge porque o arquivo não tem assinatura digital paga.

### Mac e Linux

Com o [Python](https://www.python.org/downloads/) 3.11 ou mais novo instalado, no terminal:

```sh
git clone https://github.com/maauricioozy/vigia-de-sites
cd vigia-de-sites
python3 -m vigia
```

O painel abre no navegador, e daí em diante é igual ao Windows. Fechar o terminal desliga o vigia: para ele continuar, siga a próxima parte.

### Deixar sempre ligado

O vigia só trabalha com o computador ligado. No Windows, abra **Ajustes** no painel e marque **Abrir junto com o Windows**. Ele passa a começar sozinho, sem janela.

E se o próprio vigia parar? Em **Ajustes**, o campo **Sinal de vida** chama um serviço de fora a cada 5 minutos. Quando o sinal some, é esse serviço que avisa você. O [healthchecks.io](https://healthchecks.io) faz isso de graça: crie uma verificação com período de 5 minutos e tolerância de 15, e cole no vigia o endereço que ela mostrar.

<details>
<summary><b>No Windows, o painel não mostra essa opção</b></summary>

Acontece quando o Python veio da Microsoft Store. Dá para ligar à mão:

1. Aperte `Windows` + `R`, digite `shell:startup` e aperte Enter. Abre a pasta do que começa junto com o Windows.
2. Na pasta do Vigia, clique com o botão direito em **Abrir o Vigia**, depois em **Mostrar mais opções** e **Criar atalho**.
3. Arraste o atalho para a pasta do passo 1.
4. Para ele começar sem abrir o navegador, clique com o botão direito no atalho, escolha **Propriedades** e acrescente ` --sem-navegador` no fim do campo **Destino**.
</details>

<details>
<summary><b>No Mac, com launchd</b></summary>

Se o vigia estiver aberto, desligue em **Ajustes**. No terminal, entre na pasta dele e cole o bloco inteiro:

```sh
mkdir -p ~/Library/LaunchAgents
cat > ~/Library/LaunchAgents/vigia-de-sites.plist <<FIM
<?xml version="1.0" encoding="UTF-8"?>
<plist version="1.0">
<dict>
  <key>Label</key><string>vigia-de-sites</string>
  <key>WorkingDirectory</key><string>$PWD</string>
  <key>ProgramArguments</key>
  <array>
    <string>$(command -v python3)</string>
    <string>-m</string>
    <string>vigia</string>
    <string>--sem-navegador</string>
  </array>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><dict><key>SuccessfulExit</key><false/></dict>
</dict>
</plist>
FIM
launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/vigia-de-sites.plist
```

A pasta do vigia não pode estar em Documentos, Mesa ou Downloads: o macOS costuma impedir que um programa aberto sozinho leia essas pastas.

- **Atualizar:** na pasta, `git pull` e `launchctl kickstart -k gui/$(id -u)/vigia-de-sites`.
- **Voltar atrás:** `launchctl bootout gui/$(id -u)/vigia-de-sites` e apague o arquivo `.plist`.

Os passos seguem a documentação da Apple, mas ninguém os testou em um Mac ainda. [Conte como foi](https://github.com/maauricioozy/vigia-de-sites/issues).
</details>

<details>
<summary><b>No Linux, com systemd</b></summary>

Se o vigia estiver aberto, desligue em **Ajustes**. Crie o arquivo `~/.config/systemd/user/vigia-de-sites.service` e troque a pasta pela sua:

```ini
[Unit]
Description=Vigia de Sites

[Service]
WorkingDirectory=%h/vigia-de-sites
ExecStart=/usr/bin/python3 -m vigia --sem-navegador
Restart=on-failure

[Install]
WantedBy=default.target
```

Depois, no terminal:

```sh
systemctl --user enable --now vigia-de-sites
loginctl enable-linger
```

A segunda linha mantém o vigia ligado depois que você sai da conta.

- **Atualizar:** na pasta, `git pull` e `systemctl --user restart vigia-de-sites`.
- **Voltar atrás:** `systemctl --user disable --now vigia-de-sites`.

Em um servidor, o painel continua fechado para a internet. Para abri-lo do seu computador: `ssh -L 8765:127.0.0.1:8765 voce@servidor` e, no navegador, http://127.0.0.1:8765.
</details>

### Atualizar e desinstalar

- **Atualizar:** em **Ajustes**, clique em **Desligar o vigia** e confirme. Baixe a versão nova, desbloqueie e extraia por cima da pasta antiga. Suas páginas e o histórico ficam em outra pasta e não são tocados.
- **Desinstalar:** em **Ajustes**, desmarque **Abrir junto com o Windows** e clique em **Salvar**. Abra **Ajustes** outra vez, clique em **Desligar o vigia** e confirme. Depois apague a pasta do programa e a pasta `.vigia-de-sites`, que fica na sua pasta de usuário.

## Como usar

| Você quer | Faça assim |
|---|---|
| Vigiar uma página | **Adicionar página**, cole o endereço, **Testar agora**, **Vigiar esta página** |
| Colocar várias de uma vez | **Adicionar página**, **Colar várias de uma vez**, um endereço por linha |
| Saber a verba em risco | Preencha a **Verba por dia** da página |
| Mandar cada cliente para um lugar | Abra a página, **Editar**, **Mais opções**, **Avisar em** |
| Ser avisado se um texto sumir, como o preço | **Mais opções**, **Texto que precisa aparecer na página** |
| Dizer que a página está certa assim | Abra a página e clique em **É assim mesmo** |
| Dar um tempo em uma página | **Pausar**, e depois **Voltar a vigiar** |
| Não esperar a próxima ronda | **Conferir agora** |

<details>
<summary><b>Quando cada aviso sai</b></summary>

Estes são os tempos de fábrica. Os marcados com * mudam em **Ajustes**.

| O que aconteceu | Quando ele avisa |
|---|---|
| Página fora do ar ou quebrada | Depois de 5 minutos* seguidos de problema e pelo menos 3 visitas |
| A página voltou | Depois de 2 visitas boas seguidas |
| Cai e volta o tempo todo | Um aviso só, e outro quando ela passar 30 minutos sem falhar |
| Caía e voltava, e agora caiu de vez | Mais um aviso, depois de 1 hora em que todas as visitas falharam |
| O site barrou o vigia por achar que é um robô | Depois de 30 minutos, como **Não consigo conferir**. Nunca como queda |
| Demora mais de 8 segundos* | Depois de 3 visitas lentas seguidas, no máximo uma vez por dia |
| Sumiu o WhatsApp, o formulário, a tag ou o pixel | Depois de 30 minutos |
| Certificado de segurança | 14, 7, 3 e 1 dia antes de vencer |
| Registro do domínio | 30, 15, 7, 3 e 1 dia antes de vencer, e no dia |
| Sua internet caiu | Nada sobre os sites. Ele espera a conexão voltar |
| O computador ficou desligado | Nada, ou um aviso na volta, se você ligar isso em **Ajustes** |

As visitas acontecem a cada 5 minutos*. Quando uma página falha, ele volta de minuto em minuto até ter certeza.
</details>

## Privacidade

Suas páginas, o histórico e as senhas dos avisos ficam em uma pasta do seu computador, `.vigia-de-sites`. Não há cadastro, conta nem estatística de uso. O vigia só fala com estes endereços:

| Com quem | Para quê | Quando |
|---|---|---|
| As páginas que você cadastrou | Fazer a visita. Ela se identifica como Vigia de Sites, para o dono reconhecer | A cada 5 minutos |
| Os canais de aviso que você ligou | Entregar a mensagem | Quando há aviso |
| Endereços de teste de conexão do Google, da Microsoft e do Firefox | Saber se o problema é na sua internet | Só quando uma página falha |
| A IANA e o registro do domínio | Descobrir quando ele vence. Recebem só o nome do domínio | Uma vez por dia. Dá para desligar |
| O serviço do **Sinal de vida** | Dizer que o vigia está vivo | Só se você preencher |

O painel atende só o próprio computador. As senhas ficam em texto comum no arquivo `config.toml`; se preferir, escreva `env:NOME` no lugar da senha e guarde o valor em uma variável de ambiente.

## Limites

- **Computador desligado não vigia.** Para cobrir a noite toda, deixe-o em uma máquina que fica ligada.
- **Ele não monta a página como o navegador.** Em página feita só com JavaScript, confere se os arquivos que a montam existem, mas não vê um erro dentro deles.
- **Ele olha de um lugar só, a sua internet.** Página que falha apenas em outra cidade ou operadora passa.
- **A verba é uma conta simples:** o valor por dia que você digitou, dividido por 24 horas. Ele não lê a sua conta de anúncios e não pausa campanha.
- **Queda que dura menos de 5 minutos não gera aviso**, a menos que você diminua esse tempo.
- **Alguns finais de endereço não informam o vencimento do domínio.** Nesse caso, o painel diz que não sabe.
- **Cada canal foi testado com um serviço de mentira**, montado a partir da documentação oficial. No Discord, a documentação confirmou o formato da mensagem, mas não o passo a passo na tela. Por isso existe o botão **Mandar um teste**.
- **Se o computador desligar no instante exato do envio**, a mensagem pode chegar duas vezes.
- **Foi testado no Windows 11.** No Mac e no Linux, os testes automáticos rodam no GitHub, mas ninguém testou lá clicando, nem o início automático.
- **Ainda não rodou semanas seguidas.** O teste mais longo em tempo real durou 45 minutos, com 40 páginas. Períodos maiores foram simulados com o relógio adiantado.
- **A instalação automática do Python** não foi testada em um computador zerado.
- A tela está só em português do Brasil.

## Perguntas comuns

<details>
<summary><b>As visitas gastam meu anúncio ou sujam meus relatórios?</b></summary>

Não gastam: ele abre o endereço da página direto, sem clicar no anúncio. E como não executa JavaScript, o Google Analytics e o pixel da Meta não contam a visita. Contador que roda no servidor, como o de alguns plugins do WordPress, pode contar.
</details>

<details>
<summary><b>Quanto tempo leva até o aviso chegar?</b></summary>

De 5 a 11 minutos depois da queda: até 5 para a próxima visita e mais 5 para confirmar. A notícia da volta é mais rápida, de 1 a 4 minutos. Muita falha passa sozinha em menos de 5 minutos, e quem recebe alarme falso para de ler os avisos. Se quiser saber mais cedo, diminua **Avisar depois de** e **Visitar cada página a cada** em **Ajustes**.
</details>

<details>
<summary><b>O que é "Sem conferir"?</b></summary>

O site recusou a visita por achar que é um robô, e o vigia não tem como saber se a página está boa. Abra no seu celular. Se ela abre, peça a quem cuida do site para liberar o vigia ou clique em **É assim mesmo**.
</details>

<details>
<summary><b>Como recebo no WhatsApp?</b></summary>

O WhatsApp não deixa um programa comum mandar mensagem. O vigia usa um servidor [Evolution API](https://github.com/EvolutionAPI/evolution-api) que você já tenha. Ele não é um canal oficial da Meta, então evite o número principal da empresa. Sem esse servidor, o ntfy e o Telegram são os mais simples de ligar.
</details>

<details>
<summary><b>Em que ele é diferente do Uptime Kuma, do Upptime e do Gatus?</b></summary>

Os três são bons e gratuitos, e vigiam muito mais do que página: servidor, banco de dados, porta de rede. Se você cuida de infraestrutura, comece pelo [Uptime Kuma](https://github.com/louislam/uptime-kuma). O Vigia de Sites é para quem anuncia: chega com o código do clique, reconhece página quebrada sem você configurar nada, mostra a verba em risco e abre com dois cliques, sem Docker nem servidor.
</details>

<details>
<summary><b>Como faço uma cópia de segurança ou mudo de computador?</b></summary>

Desligue o vigia em **Ajustes** e copie a pasta `.vigia-de-sites`, que fica na sua pasta de usuário. No computador novo, coloque a pasta no mesmo lugar e abra o vigia. Ela guarda as senhas dos avisos, então não mande para ninguém.
</details>

<details>
<summary><b>Posso configurar por arquivo, sem o painel?</b></summary>

Pode. O [config.exemplo.toml](config.exemplo.toml) traz todas as opções comentadas. Copie para `.vigia-de-sites/config.toml`, e o vigia percebe as mudanças sozinho.
</details>

## Para quem programa

Python com a biblioteca padrão e JavaScript puro. Nada para instalar, nem etapa de build.

```text
vigia/                motor: visita (rede, checagem), diagnóstico (avaliacao), regra de aviso (incidente),
                      canais (avisos), validade de certificado e domínio (validade), ronda (servico)
vigia/tela/           painel: HTML, CSS e JavaScript
testes/               testes com unittest, com sites e serviços de mentira em 127.0.0.1
iniciar.pyw           abre o vigia sem janela; é o que o Abrir o Vigia.cmd chama
config.exemplo.toml   todas as opções, comentadas
```

| Comando | O que faz |
|---|---|
| `python -m unittest` | Roda os testes. São cerca de 270, em um ou dois minutos |
| `python -m vigia --demo` | Abre a demonstração |
| `python -m vigia --conferir https://example.com` | Visita a página uma vez e mostra o resultado no terminal |
| `python -m vigia --pasta dados` | Usa outra pasta de dados, para testar sem tocar na sua |
| `python -m vigia --ajuda` | Mostra todas as opções |

No Mac e no Linux, o comando é `python3`.

O `--conferir` sai com 0 quando a página está no ar, 1 quando caiu ou quebrou e 2 quando abriu com ressalva, o que serve para usar em outra automação. O canal webhook manda um JSON com o título, o texto e os dados de cada acontecimento. Quando uma página que caía e voltava cai de vez, chega um segundo `abriu`, com `de_vez` igual a `true`. O `fechou` continua sendo um só.

Quer melhorar alguma coisa? Comece pelo [CONTRIBUTING.md](.github/CONTRIBUTING.md). Achou uma falha de segurança? Veja o [SECURITY.md](.github/SECURITY.md).

## Licença e créditos

Código aberto sob a [licença MIT](LICENSE): use, mude e distribua, mantendo o aviso de autoria. O app não leva código de terceiros ([de onde vem cada coisa](docs/LICENCAS-DE-TERCEIROS.md)).

Feito por Maurício Ribeiro.

<!-- outros-projetos -->
## Outros projetos

Todos de graça, em português e com o código aberto.

<table>
<tr>
<td width="50%"><a href="https://github.com/maauricioozy/caneta-de-tela"><picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/maauricioozy/caneta-de-tela/main/docs/capa-escuro.png"><img src="https://raw.githubusercontent.com/maauricioozy/caneta-de-tela/main/docs/capa-claro.png" alt="Caneta de tela: Risque, explique e copie qualquer coisa da tela."></picture></a></td>
<td width="50%"><a href="https://github.com/maauricioozy/voz-local"><picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/maauricioozy/voz-local/main/docs/capa-escuro.png"><img src="https://raw.githubusercontent.com/maauricioozy/voz-local/main/docs/capa-claro.png" alt="Voz Local: Fale. O texto aparece onde o cursor está."></picture></a></td>
</tr>
<tr>
<td width="50%"><a href="https://github.com/maauricioozy/limites-das-ias"><picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/maauricioozy/limites-das-ias/main/docs/capa-escuro.png"><img src="https://raw.githubusercontent.com/maauricioozy/limites-das-ias/main/docs/capa-claro.png" alt="Limites das IAs: Quanto ainda resta no Claude, no Codex e no Antigravity."></picture></a></td>
<td width="50%"><a href="https://github.com/maauricioozy/pagina-inteira"><picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/maauricioozy/pagina-inteira/main/docs/capa-escuro.png"><img src="https://raw.githubusercontent.com/maauricioozy/pagina-inteira/main/docs/capa-claro.png" alt="Página Inteira: A página toda em uma imagem só."></picture></a></td>
</tr>
<tr>
<td width="50%"><a href="https://github.com/maauricioozy/dublador-ao-vivo"><picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/maauricioozy/dublador-ao-vivo/main/docs/capa-escuro.png"><img src="https://raw.githubusercontent.com/maauricioozy/dublador-ao-vivo/main/docs/capa-claro.png" alt="Dublador ao Vivo: O vídeo fala inglês. Você ouve em português."></picture></a></td>
<td width="50%"><a href="https://github.com/maauricioozy/kanban-atividades"><picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/maauricioozy/kanban-atividades/main/docs/capa-escuro.png"><img src="https://raw.githubusercontent.com/maauricioozy/kanban-atividades/main/docs/capa-claro.png" alt="Kanban de atividades: Tudo o que você precisa fazer, em um quadro só."></picture></a></td>
</tr>
<tr>
<td width="50%"><a href="https://github.com/maauricioozy/invictus-prospect-template"><picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/maauricioozy/invictus-prospect-template/main/docs/capa-escuro.png"><img src="https://raw.githubusercontent.com/maauricioozy/invictus-prospect-template/main/docs/capa-claro.png" alt="Prospecção B2B (Invictus): Uma lista de empresas da cidade pronta para ligar."></picture></a></td>
<td width="50%"><a href="https://github.com/maauricioozy/negativacao-ia"><picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/maauricioozy/negativacao-ia/main/docs/capa-escuro.png"><img src="https://raw.githubusercontent.com/maauricioozy/negativacao-ia/main/docs/capa-claro.png" alt="Negativação IA: O termo que só gasta sai da campanha com o seu ok."></picture></a></td>
</tr>
<tr>
<td width="50%"><a href="https://github.com/maauricioozy/agent-skills-ptbr"><picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/maauricioozy/agent-skills-ptbr/main/docs/capa-escuro.png"><img src="https://raw.githubusercontent.com/maauricioozy/agent-skills-ptbr/main/docs/capa-claro.png" alt="Skills em português: Métodos prontos para o seu agente trabalhar melhor."></picture></a></td>
</tr>
</table>
<!-- fim-outros-projetos -->
