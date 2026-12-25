# Histórico de mudanças

## 1.0.1 (24/12/2026)

- Página que caía e voltava e depois cai de vez ganha um aviso próprio, depois de 1 hora sem abrir nenhuma vez. Antes, a última mensagem continuava dizendo que ela ora abria, ora falhava.
- Página que passa a mostrar um arquivo de código (JSON, JavaScript ou CSS) no lugar do conteúdo conta como quebrada.
- Página que passa a mandar um arquivo para baixar também. É o que acontece quando a hospedagem para de rodar o PHP do site.

## 1.0.0 (23/12/2026)

Primeira versão pública.

- Visita cada página como quem clicou no anúncio: pelo celular e com o código que o Google ou a Meta põe no endereço.
- Percebe página fora do ar e também página que abre quebrada: em branco, com erro do WordPress ou do PHP, domínio à venda, conta suspensa, desvio para outro site.
- Descobre quando a página só quebra para quem chega pelo anúncio, ou só no celular.
- Confirma a queda antes de avisar e manda uma mensagem quando cai e outra quando volta, sem repetir.
- Avisos por Telegram, Discord, Slack, e-mail, ntfy, WhatsApp (Evolution API) e webhook. Mensagem que não sai fica na fila e é tentada de novo.
- Painel com a verba de anúncio em risco, o tempo de resposta em 24 horas e os últimos 30 dias de cada página.
- Aviso antes de o certificado de segurança e o registro do domínio vencerem, quando a página fica lenta e quando some o link do WhatsApp, o formulário, a tag do Google ou o pixel da Meta.
- Sinal de vida, para um serviço de fora avisar se o próprio vigia parar.
- Demonstração com sites inventados, para ver uma queda e uma volta em menos de um minuto.
