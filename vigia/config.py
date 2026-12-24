"""Lê, confere e grava o arquivo config.toml.

O arquivo pode ser editado à mão ou pelo painel. Quando ele tem um erro, quem chama recebe ErroDeConfig com a frase
pronta para mostrar. Um arquivo com erro nunca vira uma lista vazia de sites: isso deixaria tudo sem vigia, em silêncio.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import tomllib
from dataclasses import dataclass, field, replace
from pathlib import Path
from urllib.parse import urlsplit

ANUNCIOS = ("google", "meta", "os-dois", "nao")
APARELHOS = ("celular", "computador")

# campos de cada canal: (nome, obrigatório, é segredo)
CANAIS = {
    "telegram": (("robo", True, True), ("conversa", True, False), ("servidor", False, False)),
    "discord": (("endereco", True, True),),
    "slack": (("endereco", True, True),),
    "email": (("servidor", True, False), ("porta", False, False), ("usuario", False, False), ("senha", False, True),
              ("de", True, False), ("para", True, False)),
    "ntfy": (("assunto", True, True), ("servidor", False, False), ("chave", False, True)),
    "whatsapp": (("servidor", True, False), ("instancia", True, False), ("chave", True, True), ("numero", True, False)),
    "webhook": (("endereco", True, True),),
}
NOMES = {"whatsapp": "WhatsApp", "email": "E-mail", "ntfy": "ntfy"}


class ErroDeConfig(Exception):
    """Mensagem pronta para a pessoa, sem termo de programação."""


@dataclass(frozen=True)
class Site:
    nome: str
    endereco: str
    anuncio: str = "google"
    verba_por_dia: float = 0.0
    precisa_ter: str = ""
    aparelho: str = "celular"
    avisos: tuple[str, ...] = ()
    ligado: bool = True

    @property
    def id(self) -> str:
        return id_do_endereco(self.endereco)

    @property
    def tem_anuncio(self) -> bool:
        return self.anuncio != "nao"


@dataclass(frozen=True)
class Canal:
    nome: str
    tipo: str
    dados: dict = field(default_factory=dict)

    def valor(self, campo: str, padrao: str = "") -> str:
        """Aceita env:NOME no lugar do valor, para quem prefere guardar o segredo numa variável de ambiente."""
        v = str(self.dados.get(campo, padrao) or padrao)
        if v.startswith("env:"):
            real = os.environ.get(v[4:].strip(), "")
            if not real:
                raise ErroDeConfig(f"O aviso \"{self.nome}\" usa a variável de ambiente {v[4:].strip()}, que está vazia.")
            return real
        return v


@dataclass(frozen=True)
class Config:
    sites: tuple[Site, ...] = ()
    canais: tuple[Canal, ...] = ()
    conferir_a_cada_minutos: float = 5
    confirmar_por_minutos: float = 5
    reconferir_a_cada_segundos: float = 60
    lento_a_partir_de_segundos: float = 8
    desistir_em_segundos: float = 20
    lembrar_a_cada_horas: float = 0
    avisar_se_ficou_parado: bool = False
    vigiar_dominio: bool = True
    moeda: str = "R$"
    porta: int = 8765
    sinal_de_vida: str = ""

    def canal(self, nome: str) -> Canal | None:
        return next((c for c in self.canais if c.nome == nome), None)

    def canais_do_site(self, site: Site) -> list[Canal]:
        return [c for c in self.canais if not site.avisos or c.nome in site.avisos]


# (campo, tipo, mínimo, máximo)
GERAIS = (
    ("conferir_a_cada_minutos", float, 1, 1440), ("confirmar_por_minutos", float, 0, 120),
    ("reconferir_a_cada_segundos", float, 15, 600), ("lento_a_partir_de_segundos", float, 1, 60),
    ("desistir_em_segundos", float, 5, 60), ("lembrar_a_cada_horas", float, 0, 168),
    ("avisar_se_ficou_parado", bool, None, None), ("vigiar_dominio", bool, None, None), ("moeda", str, None, None),
    ("porta", int, 1024, 65535), ("sinal_de_vida", str, None, None),
)


def id_do_endereco(endereco: str) -> str:
    return hashlib.sha1(endereco.strip().encode("utf-8")).hexdigest()[:12]


def _limpo(v) -> str:
    return re.sub(r"[\x00-\x1f\x7f]", " ", str(v)).strip()


def _erro(onde: str, frase: str) -> ErroDeConfig:
    """No arquivo, diz em qual bloco está o erro. No painel a pessoa já está olhando para o campo, e `onde` vem vazio."""
    return ErroDeConfig(f"{onde}: {frase}" if onde else frase[:1].upper() + frase[1:])


def conferir_endereco(endereco: str, onde: str) -> str:
    e = _limpo(endereco)
    if not e:
        raise _erro(onde, "falta o endereço da página.")
    if "://" not in e:
        e = "https://" + e
    try:
        p = urlsplit(e)
        p.port  # noqa: B018  (levanta ValueError se a porta for inválida)
    except ValueError:
        raise _erro(onde, f"não entendi o endereço \"{e}\".") from None
    if p.scheme not in ("http", "https") or not p.hostname or " " in e:
        raise _erro(onde, "o endereço precisa ser de um site, como seusite.com.br/promocao.")
    if "." not in p.hostname and p.hostname != "localhost" and ":" not in p.hostname:
        raise _erro(onde, f"\"{p.hostname}\" não parece um site. Confira o endereço.")
    return e


def _numero(valor, tipo, minimo, maximo, onde: str, nome: str):
    if isinstance(valor, bool) or not isinstance(valor, (int, float)):
        raise _erro(onde, f"{nome} precisa ser um número, sem aspas.")
    if not minimo <= valor <= maximo:
        raise _erro(onde, f"{nome} precisa ficar entre {minimo} e " + f"{maximo:,}".replace(",", ".") + ".")
    return tipo(valor)


def montar_site(d: dict, onde: str = "Site") -> Site:
    if not isinstance(d, dict):
        raise _erro(onde, "escreva cada site num bloco [[site]].")
    sobra = set(d) - {"nome", "endereco", "anuncio", "verba_por_dia", "precisa_ter", "aparelho", "avisos", "ligado"}
    if sobra:
        raise _erro(onde, f"não conheço o campo \"{sorted(sobra)[0]}\".")
    endereco = conferir_endereco(d.get("endereco", ""), onde)
    nome = _limpo(d.get("nome", ""))[:80] or urlsplit(endereco).hostname
    onde = onde and f"{onde} ({nome})"
    anuncio = _limpo(d.get("anuncio", "google")).lower().replace("não", "nao").replace(" ", "-") or "nao"
    if anuncio not in ANUNCIOS:
        raise _erro(onde, "em anuncio, use google, meta, os-dois ou nao.")
    aparelho = _limpo(d.get("aparelho", "celular")).lower()
    if aparelho not in APARELHOS:
        raise _erro(onde, "em aparelho, use celular ou computador.")
    avisos = d.get("avisos", [])
    if not isinstance(avisos, (list, tuple)) or not all(isinstance(a, str) for a in avisos):
        raise _erro(onde, "em avisos, use uma lista de nomes, como [\"Meu Telegram\"].")
    ligado = d.get("ligado", True)
    if not isinstance(ligado, bool):
        raise _erro(onde, "em ligado, use true ou false.")
    return Site(nome=nome, endereco=endereco, anuncio=anuncio, aparelho=aparelho, ligado=ligado,
                verba_por_dia=_numero(d.get("verba_por_dia", 0), float, 0, 10_000_000, onde, "verba_por_dia" if onde else "a verba por dia"),
                precisa_ter=_limpo(d.get("precisa_ter", ""))[:200], avisos=tuple(_limpo(a) for a in avisos))


def montar_canal(d: dict, onde: str = "Aviso") -> Canal:
    if not isinstance(d, dict):
        raise _erro(onde, "escreva cada aviso num bloco [[aviso]].")
    tipo = _limpo(d.get("tipo", "")).lower()
    if tipo not in CANAIS:
        raise _erro(onde, f"em tipo, use {', '.join(CANAIS)}.")
    nome = _limpo(d.get("nome", ""))[:60] or NOMES.get(tipo, tipo.capitalize())
    onde = onde and f"{onde} ({nome})"
    dados = {k: _limpo(v) for k, v in d.items() if k not in ("nome", "tipo") and _limpo(v)}
    campos = {c[0]: c for c in CANAIS[tipo]}
    sobra = set(dados) - set(campos)
    if sobra:
        raise _erro(onde, f"não conheço o campo \"{sorted(sobra)[0]}\".")
    for campo, obrigatorio, _ in campos.values():
        if obrigatorio and not dados.get(campo):
            raise _erro(onde, f"falta preencher \"{campo}\".")
    for campo in ("endereco", "servidor"):
        v = dados.get(campo, "")
        if v and tipo != "email" and not v.startswith(("https://", "http://", "env:")):
            raise _erro(onde, f"o endereço{' do servidor' if campo == 'servidor' else ''} precisa começar com https://.")
    if dados.get("porta") and not dados["porta"].isdigit():
        raise _erro(onde, "a porta precisa ser um número.")
    return Canal(nome=nome, tipo=tipo, dados=dados)


# como cada ajuste se chama na tela, para o painel não responder com o nome de um campo que a pessoa nunca viu
NA_TELA = {"conferir_a_cada_minutos": "o intervalo entre as visitas", "confirmar_por_minutos": "o tempo até avisar",
           "lento_a_partir_de_segundos": "o tempo de página lenta", "sinal_de_vida": "o endereço do sinal de vida"}


def montar_geral(geral, onde: str = "Bloco [vigia]") -> dict:
    if not isinstance(geral, dict):
        raise ErroDeConfig("Escreva os ajustes gerais num bloco [vigia].")
    sobra = set(geral) - {g[0] for g in GERAIS}
    if sobra:
        raise _erro(onde, f"não conheço o campo \"{sorted(sobra)[0]}\".")
    valores = {}
    for campo, tipo, minimo, maximo in GERAIS:
        if campo not in geral:
            continue
        v, nome = geral[campo], campo if onde else NA_TELA.get(campo, campo)
        if tipo in (int, float):
            valores[campo] = _numero(v, tipo, minimo, maximo, onde, nome)
        elif not isinstance(v, tipo):
            raise _erro(onde, f"{nome} precisa ser " + ("true ou false." if tipo is bool else "um texto entre aspas."))
        else:
            valores[campo] = _limpo(v) if tipo is str else v
        if campo == "sinal_de_vida" and valores[campo] and not valores[campo].startswith(("https://", "http://", "env:")):
            raise _erro(onde, f"{nome} precisa começar com https://.")
    return valores


def montar(dados: dict) -> Config:
    sobra = set(dados) - {"vigia", "aviso", "site"}
    if sobra:
        raise ErroDeConfig(f"Não conheço o bloco [{sorted(sobra)[0]}]. Os blocos são [vigia], [[aviso]] e [[site]].")
    valores = montar_geral(dados.get("vigia", {}))
    for chave, bloco in (("aviso", "[[aviso]]"), ("site", "[[site]]")):
        if not isinstance(dados.get(chave, []), list):
            raise ErroDeConfig(f"Use colchetes duplos: {bloco}.")
    canais = tuple(montar_canal(c, f"Aviso {i}") for i, c in enumerate(dados.get("aviso", []), 1))
    sites = tuple(montar_site(s, f"Site {i}") for i, s in enumerate(dados.get("site", []), 1))
    nomes = [c.nome for c in canais]
    repetido = next((n for n in nomes if nomes.count(n) > 1), None)
    if repetido:
        raise ErroDeConfig(f"Há dois avisos com o nome \"{repetido}\". Dê um nome diferente a cada um.")
    ids = [s.id for s in sites]
    repetido = next((s for s in sites if ids.count(s.id) > 1), None)
    if repetido:
        raise ErroDeConfig(f"A página {repetido.endereco} aparece duas vezes.")
    for s in sites:
        falta = next((a for a in s.avisos if a not in nomes), None)
        if falta:
            raise ErroDeConfig(f"O site \"{s.nome}\" usa o aviso \"{falta}\", que não existe.")
    return Config(sites=sites, canais=canais, **valores)


def ler_texto(texto: str) -> Config:
    try:
        dados = tomllib.loads(texto.lstrip("\ufeff"))
    except tomllib.TOMLDecodeError as e:
        m = re.search(r"line (\d+)", str(e))
        onde = f" perto da linha {m.group(1)}" if m else ""
        raise ErroDeConfig(f"O arquivo config.toml tem um erro de escrita{onde}. Confira aspas e colchetes.") from None
    return montar(dados)


def ler(caminho: Path) -> Config:
    try:
        texto = caminho.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        raise ErroDeConfig("O arquivo config.toml não está em UTF-8. Salve de novo escolhendo UTF-8.") from None
    return ler_texto(texto)


# ------------------------------------------------------------------ gravação

def _t(v) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return f"{v:g}" if float(v) == int(v) and abs(v) < 1e15 else repr(float(v))
    if isinstance(v, (list, tuple)):
        return "[" + ", ".join(_t(x) for x in v) + "]"
    return json.dumps(str(v), ensure_ascii=False)


COMENTARIO = {
    "conferir_a_cada_minutos": "intervalo entre uma visita e outra a cada página",
    "confirmar_por_minutos": "só avisa se a página continuar com problema por este tempo; com 0, avisa já na primeira falha",
    "reconferir_a_cada_segundos": "enquanto há suspeita ou queda, visita com mais frequência",
    "lento_a_partir_de_segundos": "demora que vira aviso de lentidão, se acontecer três vezes seguidas",
    "desistir_em_segundos": "tempo máximo de espera por uma página",
    "lembrar_a_cada_horas": "repete o aviso enquanto a página estiver fora; 0 não repete",
    "avisar_se_ficou_parado": "manda aviso quando o computador passou um tempo desligado",
    "vigiar_dominio": "consulta uma vez por dia quando o domínio vence",
    "moeda": "aparece no cálculo da verba",
    "porta": "número no fim do endereço do painel",
    "sinal_de_vida": "endereço chamado a cada 5 minutos, para um serviço de fora avisar se o vigia parar",
}


def escrever(c: Config) -> str:
    linhas = ["# Vigia de Sites", "# Você pode editar este arquivo ou usar o painel. O painel regrava o arquivo inteiro.", "",
              "[vigia]"]
    for campo, *_ in GERAIS:
        linhas.append(f"{campo} = {_t(getattr(c, campo))}  # {COMENTARIO[campo]}")
    for canal in c.canais:
        linhas += ["", "[[aviso]]", f"nome = {_t(canal.nome)}", f"tipo = {_t(canal.tipo)}"]
        linhas += [f"{k} = {_t(canal.dados[k])}" for k, *_ in CANAIS[canal.tipo] if canal.dados.get(k)]
    for s in c.sites:
        linhas += ["", "[[site]]", f"nome = {_t(s.nome)}", f"endereco = {_t(s.endereco)}", f"anuncio = {_t(s.anuncio)}",
                   f"verba_por_dia = {_t(s.verba_por_dia)}"]
        if s.precisa_ter:
            linhas.append(f"precisa_ter = {_t(s.precisa_ter)}")
        if s.aparelho != "celular":
            linhas.append(f"aparelho = {_t(s.aparelho)}")
        if s.avisos:
            linhas.append(f"avisos = {_t(s.avisos)}")
        if not s.ligado:
            linhas.append("ligado = false")
    return "\n".join(linhas) + "\n"


def gravar(caminho: Path, c: Config) -> None:
    """Confere o texto antes de gravar, guarda a versão anterior e troca o arquivo de uma vez só."""
    texto = escrever(c)
    if ler_texto(texto) != c:
        raise ErroDeConfig("Não consegui gravar a configuração sem perder informação. Nada foi alterado.")
    caminho.parent.mkdir(parents=True, exist_ok=True)
    novo = caminho.with_name(caminho.name + ".novo")
    with open(novo, "w", encoding="utf-8", newline="\n") as f:
        f.write(texto)
        f.flush()
        os.fsync(f.fileno())
    if caminho.exists():
        caminho.with_name("config.anterior.toml").write_bytes(caminho.read_bytes())
    os.replace(novo, caminho)


def trocar_site(c: Config, antigo_id: str | None, novo: Site) -> Config:
    """Troca o site de mesmo id, ou acrescenta no fim."""
    if any(s.id == novo.id and s.id != antigo_id for s in c.sites):
        raise ErroDeConfig("Esta página já está na lista.")
    if antigo_id and any(s.id == antigo_id for s in c.sites):
        return replace(c, sites=tuple(novo if s.id == antigo_id else s for s in c.sites))
    return replace(c, sites=c.sites + (novo,))


def tirar_site(c: Config, id_: str) -> Config:
    return replace(c, sites=tuple(s for s in c.sites if s.id != id_))


def trocar_canal(c: Config, antigo: str | None, novo: Canal) -> Config:
    if any(x.nome == novo.nome and x.nome != antigo for x in c.canais):
        raise ErroDeConfig(f"Já existe um aviso com o nome \"{novo.nome}\".")
    if antigo and c.canal(antigo):
        canais = tuple(novo if x.nome == antigo else x for x in c.canais)
        sites = tuple(replace(s, avisos=tuple(novo.nome if a == antigo else a for a in s.avisos)) for s in c.sites)
        return replace(c, canais=canais, sites=sites)
    return replace(c, canais=c.canais + (novo,))


def tirar_canal(c: Config, nome: str) -> Config:
    sites = tuple(replace(s, avisos=tuple(a for a in s.avisos if a != nome)) for s in c.sites)
    return replace(c, canais=tuple(x for x in c.canais if x.nome != nome), sites=sites)


def mascarar(valor: str) -> str:
    """Mostra só o final de um segredo, para a pessoa reconhecer sem expor."""
    if valor.startswith("env:"):
        return valor
    return "•••• " + valor[-4:] if len(valor) > 8 else "••••"
