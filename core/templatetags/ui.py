"""
Filtros de template usados nas páginas. Para usar:  {% load ui %}

- {{ campo|acessivel }}  desenha o campo já ligado ao texto de ajuda e às
  mensagens de erro (aria-describedby) e marcado como inválido (aria-invalid)
  quando há erro. Assim o leitor de tela lê o erro junto com o campo.
- {{ valor|reais }}      mostra 150.5 como "R$ 150,50".
"""
from django import template

register = template.Library()


@register.filter
def acessivel(campo):
    descritores = []
    atributos = {}
    if campo.help_text:
        descritores.append(f"{campo.auto_id}_helptext")
    if campo.errors:
        descritores.append(f"{campo.auto_id}_erro")
        atributos["aria-invalid"] = "true"
    if descritores:
        atributos["aria-describedby"] = " ".join(descritores)
    return campo.as_widget(attrs=atributos)


@register.filter
def reais(valor):
    if valor is None or valor == "":
        return "Valor informado pela clínica"
    inteiro, _, centavos = f"{valor:,.2f}".partition(".")
    return f"R$ {inteiro.replace(',', '.')},{centavos}"
