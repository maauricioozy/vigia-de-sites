"""Vigia de Sites: avisa quando a página do seu anúncio cai ou quebra."""
import sys

__version__ = "1.0.2"

# aqui, antes de qualquer outro arquivo: o Mac e alguns Linux trazem um Python antigo, que pararia num erro sem explicação
if sys.version_info < (3, 11):
    sys.exit("O Vigia de Sites precisa do Python 3.11 ou mais novo. Baixe em python.org/downloads e tente de novo.")
