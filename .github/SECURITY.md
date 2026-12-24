# Segurança

Encontrou uma falha? Conte em particular: na página do projeto, abra **Security** e clique em [**Report a vulnerability**](https://github.com/maauricioozy/vigia-de-sites/security/advisories/new). Só o autor lê. Informe a versão, o que dá para fazer com a falha e como repetir.

Não coloque senhas, chaves ou endereços de clientes no relato, e não abra uma issue pública sobre o assunto antes da correção.

## O que o app já faz

- O painel atende só o próprio computador, em `127.0.0.1`, e recusa pedidos vindos de outros sites abertos no navegador.
- Senhas e chaves dos avisos não voltam para a tela depois de salvas e não são escritas no registro `vigia.log`.
- O certificado de quem recebe o aviso é conferido antes do envio. Se ele não for confiável, a mensagem não sai.
- Das páginas visitadas ele só lê o texto. Não executa JavaScript nem baixa programas, e para depois de 3 MB.
- Página pública que desvia para um endereço da sua rede interna não é seguida.
- Roda com as permissões do seu usuário, sem administrador, e não usa biblioteca de terceiros.

## O que ele não faz

- As senhas e chaves dos avisos ficam em texto comum no arquivo `config.toml`, na sua pasta de usuário. Quem usa a sua conta consegue ler. Se preferir, escreva `env:NOME` no lugar da senha, e o vigia lê da variável de ambiente com esse nome.
- O painel não tem senha. Em um computador com várias pessoas conectadas ao mesmo tempo, qualquer uma delas consegue abrir o endereço dele.
- O arquivo de abrir não tem assinatura digital. Baixe só da [página de versões](https://github.com/maauricioozy/vigia-de-sites/releases) deste projeto.

A versão mais recente é a que recebe correções.
