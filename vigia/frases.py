"""Todas as frases que a pessoa lê sobre um problema: o que aconteceu e o que fazer.

Ficam juntas para que dê para melhorar o texto, ou traduzir, sem mexer na lógica.
"""
from __future__ import annotations

from datetime import datetime

CHAME = "Chame quem cuida do site."

# causa: (o que aconteceu, o que fazer)
CAUSAS: dict[str, tuple[str, str]] = {
    # não chegou a responder
    "dns": ("O endereço {host} não foi encontrado.", "Veja se o domínio venceu ou se alguém mexeu no DNS."),
    "dns-demorou": ("Não consegui descobrir onde fica {host}.", "O serviço de DNS do domínio pode estar fora. " + CHAME),
    "conexao": ("O servidor de {host} recusou a visita.", "A hospedagem pode estar fora. Veja o painel dela ou chame o suporte."),
    "tempo": ("A página não abriu em {limite} segundos.", "O servidor pode estar sobrecarregado. Chame o suporte da hospedagem."),
    "fechou": ("O servidor desligou antes de mandar a página.", "Chame o suporte da hospedagem."),
    "certificado-vencido": ("O certificado de segurança venceu em {data}. O navegador mostra uma tela de perigo no lugar da página.",
                            "Peça à hospedagem para renovar o certificado (SSL)."),
    "certificado-futuro": ("O certificado de segurança só começa a valer em {data}. O navegador mostra uma tela de perigo.",
                           "Peça à hospedagem para conferir o certificado (SSL)."),
    "certificado-nome": ("O certificado de segurança é de outro endereço. O navegador mostra uma tela de perigo no lugar da página.",
                         "Peça à hospedagem um certificado (SSL) para {host}."),
    "certificado-desconhecido": ("O navegador não confia no certificado de segurança do site e mostra uma tela de perigo.",
                                 "Peça à hospedagem para reinstalar o certificado (SSL), com a cadeia completa."),
    "tls": ("O site e o navegador não conseguiram abrir uma conexão segura.", "Peça à hospedagem para atualizar a segurança (TLS) do servidor."),
    "redirecionamentos": ("A página fica pulando de um endereço para outro sem parar.", "Confira as regras de redirecionamento. " + CHAME),
    "resposta-invalida": ("O servidor mandou uma resposta que o navegador não consegue ler.", CHAME),
    "rede-interna": ("A página manda o visitante para um endereço que só existe numa rede interna.", CHAME),
    # respondeu com erro
    "http": ("O site respondeu com o erro {status}.", CHAME),
    "http-401": ("A página está pedindo usuário e senha.", "Tire a proteção por senha da página."),
    "http-402": ("A hospedagem respondeu com o erro 402, usado para conta com pagamento pendente.", "Confira a fatura da hospedagem."),
    "http-404": ("A página não existe mais (erro 404).", "Veja se ela foi apagada ou se mudou de endereço."),
    "http-410": ("A página foi removida de vez (erro 410).", "Troque o endereço do anúncio."),
    "http-451": ("A página foi bloqueada por ordem legal (erro 451).", CHAME),
    "http-500": ("O servidor travou ao montar a página (erro 500).", "Costuma ser um plugin ou uma atualização recente. " + CHAME),
    "http-502": ("O servidor do site não respondeu à hospedagem (erro 502).", "Chame o suporte da hospedagem."),
    "http-503": ("O site se declarou fora do ar ou em manutenção (erro 503).", "Se ninguém está mexendo nele, chame o suporte da hospedagem."),
    "http-504": ("O servidor do site demorou demais (erro 504).", "Chame o suporte da hospedagem."),
    "http-508": ("A conta de hospedagem estourou o limite de recursos (erro 508).", "Veja o consumo no painel da hospedagem."),
    "http-509": ("A conta de hospedagem estourou o limite de tráfego (erro 509).", "Veja o consumo no painel da hospedagem."),
    "cloudflare": ("A Cloudflare não conseguiu falar com o servidor do site (erro {status}).", "O problema está na hospedagem, atrás da Cloudflare."),
    # respondeu 200, mas está quebrada
    "em-branco": ("A página abre em branco.", "Costuma ser um erro de plugin ou de tema. " + CHAME),
    "cortada": ("A página está vindo pela metade.", "O servidor para no meio da montagem. " + CHAME),
    "encolheu": ("O conteúdo da página sumiu quase todo.", "Abra a página e veja o que aparece no lugar."),
    "virou-codigo": ("No lugar da página, o visitante vê um arquivo de código.", CHAME),
    "virou-arquivo": ("No lugar da página, o site manda um arquivo para baixar.",
                      "Costuma ser a versão do PHP trocada na hospedagem. Chame o suporte dela."),
    "banco-de-dados": ("O site não consegue falar com o banco de dados.", "Chame o suporte da hospedagem."),
    "wordpress": ("O WordPress mostra uma tela de erro crítico.", "Costuma ser um plugin ou um tema atualizado há pouco. " + CHAME),
    "php": ("A página mostra uma mensagem de erro do PHP no lugar do conteúdo.", CHAME),
    "erro-na-tela": ("A página abre com uma mensagem de erro do servidor.", CHAME),
    "nao-encontrada": ("A página abre com o aviso de \"página não encontrada\".", "Veja se ela foi apagada ou se mudou de endereço."),
    "a-venda": ("O domínio aparece à venda ou estacionado.", "Veja se o registro do domínio venceu."),
    "suspensa": ("A hospedagem suspendeu a conta do site.", "Confira a fatura e os avisos da hospedagem."),
    "pasta-aberta": ("No lugar da página aparece uma lista de arquivos do servidor.", "O arquivo inicial do site sumiu. " + CHAME),
    "pagina-padrao": ("No lugar do site aparece a página de fábrica do servidor.", CHAME),
    "manutencao": ("O site está com a página de manutenção no ar.", "Se a manutenção acabou, desligue esse aviso no site."),
    "outro-site": ("O endereço agora leva para outro site: {destino}.", "Confira se a mudança foi proposital. Pode ser domínio vencido ou invasão."),
    "foi-para-a-inicial": ("A página do anúncio sumiu e o visitante cai na página inicial.", "Veja se ela foi apagada ou se mudou de endereço."),
    "pede-login": ("A página pede login para abrir.", "Veja se o site ficou em modo privado ou de construção."),
    "texto-sumiu": ("O texto \"{texto}\" não está mais na página.", "Abra a página e confira. Se a mudança foi sua, atualize o texto no vigia."),
    "script-sumiu": ("O arquivo que monta a página não carrega, e ela fica em branco.", "Costuma acontecer depois de publicar uma versão nova. " + CHAME),
    # não dá para conferir
    "robo": ("O site barrou o vigia por achar que é um robô.", "Abra a página no celular. Se ela abre, libere o vigia na proteção do site ou marque \"é assim mesmo\"."),
    "http-403": ("O site recusou a visita do vigia (erro 403).", "Abra a página no celular. Se ela não abrir, o problema é de verdade."),
    "http-406": ("O site recusou a visita do vigia (erro 406).", "Abra a página no celular. Se ela não abrir, o problema é de verdade."),
    "http-429": ("O site limitou as visitas do vigia (erro 429).", "Abra a página no celular. Se ela abre, aumente o intervalo entre as visitas."),
    # abre, mas merece atenção
    "lenta": ("A página está levando {segundos} segundos para abrir.", "Muita gente desiste antes. Veja com quem cuida do site."),
    "sinal-whatsapp": ("O link do WhatsApp sumiu da página.", "Abra a página e confira o botão."),
    "sinal-formulario": ("O formulário sumiu da página.", "Abra a página e confira o formulário."),
    "sinal-telefone": ("O link de telefone sumiu da página.", "Abra a página e confira o número."),
    "sinal-google": ("A tag do Google sumiu da página.", "Sem ela, o Google Ads e o Analytics deixam de contar."),
    "sinal-meta": ("O pixel da Meta sumiu da página.", "Sem ele, a Meta deixa de contar visitas e contatos."),
}

ESTADOS = {"ok": "No ar", "fora": "Fora do ar", "quebrada": "Quebrada", "bloqueada": "Sem conferir", "lenta": "Lenta",
           "atencao": "Atenção"}
SO_PARA = {"clique": "Só acontece para quem chega pelo anúncio. Sem o código que o clique acrescenta ao endereço, a página abre.",
           "celular": "Só acontece no celular. No computador, a página abre."}
SINAIS = {"whatsapp": "link do WhatsApp", "telefone": "link de telefone", "formulario": "formulário", "google": "tag do Google",
          "meta": "pixel da Meta"}
ANUNCIO = {"google": "Anúncio do Google", "meta": "Anúncio da Meta", "os-dois": "Anúncios do Google e da Meta"}


def da_causa(causa: str, **dados) -> tuple[str, str]:
    chave = causa
    if chave not in CAUSAS and chave.startswith("http-"):
        codigo = int(chave[5:])
        chave = "cloudflare" if 520 <= codigo <= 530 else "http"
        dados.setdefault("status", codigo)
    frase, dica = CAUSAS[chave]
    seguro = {"host": "o site", "limite": "", "data": "", "status": "", "destino": "", "texto": "", "segundos": "", **dados}
    return frase.format(**seguro), dica.format(**seguro)


# ------------------------------------------------------------------ datas, duração e dinheiro

def quando(ts: float, agora: float, preposicao: bool = False) -> str:
    """14:32 | ontem às 14:32 | 22/12 às 14:32. Sem o dia, um aviso lido na manhã seguinte engana."""
    d, h = datetime.fromtimestamp(ts), datetime.fromtimestamp(agora)
    hora = d.strftime("%H:%M")
    dias = (h.date() - d.date()).days
    if dias == 0:
        return f"às {hora}" if preposicao else hora
    if dias == 1:
        return f"ontem às {hora}"
    return f"{'em ' if preposicao else ''}{d.strftime('%d/%m' if d.year == h.year else '%d/%m/%Y')} às {hora}"


def data(ts: float) -> str:
    return datetime.fromtimestamp(ts).strftime("%d/%m/%Y")


def duracao(segundos: float) -> str:
    m = round(segundos / 60)
    if m < 1:
        return "menos de 1 min"
    if m < 60:
        return f"{m} min"
    h, m = divmod(m, 60)
    if h < 48:
        return f"{h}h{m:02d}" if m else f"{h}h"
    d, h = divmod(h, 24)
    return f"{d} dias" + (f" e {h}h" if h else "")


def dinheiro(valor: float, moeda: str = "R$") -> str:
    inteiro, centavos = f"{valor:,.2f}".split(".")
    return f"{moeda} {inteiro.replace(',', '.')},{centavos}"


def numero(valor: float, casas: int = 1) -> str:
    t = f"{valor:.{casas}f}"
    return (t.rstrip("0").rstrip(".") if casas else t).replace(".", ",")


def dias(n: int) -> str:
    return "1 dia" if n == 1 else f"{n} dias"


def vezes(n: int) -> str:
    return "1 vez" if n == 1 else f"{n} vezes"


def certificado_vencendo(host: str, falta: int, ts: float) -> str:
    quando_ = "vence hoje" if falta <= 0 else "vence amanhã" if falta == 1 else f"vence em {dias(falta)}"
    return f"O certificado de segurança de {host} {quando_} ({data(ts)}). Peça à hospedagem para renovar."


def dominio_vencendo(dominio: str, falta: int, ts: float) -> str:
    if falta < 0:
        return f"O registro do domínio {dominio} venceu há {dias(-falta)} ({data(ts)}). Renove já: ele pode sair do ar ou ser perdido."
    quando_ = "vence hoje" if falta == 0 else "vence amanhã" if falta == 1 else f"vence em {dias(falta)}"
    return f"O registro do domínio {dominio} {quando_} ({data(ts)}). Confira se a renovação está paga."
