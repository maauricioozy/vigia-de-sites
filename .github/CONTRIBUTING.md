# Como contribuir

Toda ajuda vale: contar o que não funcionou, sugerir uma ideia, corrigir um texto ou escrever código.

## Contar um problema ou dar uma ideia

Abra uma [issue](https://github.com/maauricioozy/vigia-de-sites/issues/new/choose) e escolha o formulário. Escreva com as suas palavras. Um print ajuda, desde que você cubra endereços de clientes e dados pessoais. Falha de segurança tem um caminho próprio, em [SECURITY.md](SECURITY.md).

Os relatos mais úteis são os de aviso errado: a página estava no ar e ele avisou, ou a página caiu e ele ficou calado. Conte o que aparecia na tela naquela hora.

## Mudar o código

1. Faça um fork e crie um ramo.
2. Tenha o Python 3.11 ou mais novo. Não há mais nada para instalar.
3. Faça a mudança e veja funcionando. `python -m vigia --demo` abre a demonstração sem tocar no seu vigia de verdade, e `python -m vigia --pasta dados` usa uma pasta de dados só para o teste.
4. Rode os testes: `python -m unittest`. São cerca de 200 e levam perto de um minuto.
5. Abra o pull request contando o que muda para quem usa.

Para o Vigia continuar simples e confiável:

- **Só a biblioteca padrão do Python.** É o que permite instalar com dois cliques.
- **Aviso errado custa caro.** Quem recebe três alarmes falsos para de ler o quarto. Mudou a regra que decide se uma página caiu? Junte um teste com a página que motivou a mudança.
- **O nome e o texto são em português.** As frases sobre cada problema ficam juntas em `vigia/frases.py`.
- **Teste não sai do computador.** Tudo acontece em `127.0.0.1`, com sites e serviços de mentira. Nenhum teste acessa a internet nem manda mensagem a alguém.
- **Exemplos são inventados.** Nada de endereço, nome ou número de verdade.

### Acrescentar um lugar para receber avisos

1. Os campos dele entram em `CANAIS`, no `vigia/config.py`.
2. O envio entra em `ENTREGA`, no `vigia/avisos.py`.
3. O formulário e o passo a passo entram em `CANAL`, no `vigia/tela/janelas.js`.
4. O teste entra em `testes/test_avisos.py`, com um receptor de mentira que confere o formato pedido pela documentação do serviço.

Ao participar, você concorda com o [código de conduta](CODE_OF_CONDUCT.md).
