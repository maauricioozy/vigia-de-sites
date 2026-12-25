# Histórico de mudanças

## 1.0.2 (25/12/2026)

- Página com um texto enorme não prende mais o vigia por alguns segundos. No pior caso medido, comparar o texto leva menos da metade do tempo.

## 1.0.1 (25/12/2026)

- Página que caía e voltava e depois cai de vez ganha um aviso próprio, depois de 1 hora em que todas as visitas falharam. Antes, a última mensagem continuava dizendo que ela ora abria, ora falhava. No webhook, esse aviso chega com `de_vez`.
- Página que passa a mostrar código no lugar do conteúdo conta como quebrada: JSON, JavaScript, CSS ou o próprio código do site.
- Página que passa a mandar um arquivo para baixar também. É o que acontece quando a hospedagem para de rodar o PHP do site.
- Página que cai, volta lenta e cai de novo continua em um aviso só, e o aviso da volta não se perde mais.
- O tempo com o computador dormindo, desligado ou sem internet deixou de contar como página fora, nos avisos e nos números do painel.
- A internet daqui que cai no meio das visitas não vira aviso de página fora. Antes, bastava outra página ter aberto há menos de um minuto e meio.
- Página que alterna erro e bloqueio fica em um aviso só, e quem cai e já voltou não aparece mais na conta das páginas com problema.
- Página que manda direto para o WhatsApp ou para o telefone conta como no ar. Antes, aparecia como "erro 302".
- O texto obrigatório também vale em endereço que responde JSON ou texto puro, mesmo quando o acento vem escrito em código.
- O botão Testar agora e o painel passaram a dar a mesma resposta.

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
