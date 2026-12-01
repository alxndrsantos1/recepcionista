"""
Validadores reutilizáveis.

Um "validador" é uma função que recebe um valor e levanta ValidationError
quando o valor não serve. O Django chama essas funções sozinho quando o
formulário é validado no servidor.
"""
import re

from django.core.exceptions import ValidationError


def somente_digitos(texto):
    return re.sub(r"\D", "", texto or "")


def validar_telefone(valor):
    """Aceita telefones brasileiros com DDD: 10 dígitos (fixo) ou 11 (celular).

    A pessoa pode digitar com ou sem parênteses, espaço e traço:
    "(11) 91234-5678", "11 91234 5678" e "11912345678" valem.
    """
    if not valor:
        return
    digitos = somente_digitos(valor)
    if digitos.startswith("55") and len(digitos) in (12, 13):
        digitos = digitos[2:]  # aceita também o código do país (+55)
    if len(digitos) not in (10, 11):
        raise ValidationError(
            "Digite o telefone com DDD, por exemplo: (11) 91234-5678.",
            code="telefone_invalido",
        )
    if digitos[0] == "0":
        raise ValidationError(
            "O DDD não começa com zero. Exemplo: (11) 91234-5678.",
            code="telefone_invalido",
        )


def validar_nome_pessoa(valor):
    """Nome com pelo menos 2 letras e sem símbolos estranhos como < > { }."""
    texto = (valor or "").strip()
    if len(re.sub(r"[^A-Za-zÀ-ÿ]", "", texto)) < 2:
        raise ValidationError("Digite o nome completo.", code="nome_curto")
    if re.search(r"[<>{}\[\]\\/@#$%^*=+|~`]", texto):
        raise ValidationError(
            "O nome deve ter apenas letras, espaços, pontos, hífens ou apóstrofos.",
            code="nome_invalido",
        )
