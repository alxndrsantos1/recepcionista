"""
Criação de horários em lote ("abrir a agenda").

Em vez de cadastrar horário por horário, a clínica diz:
  "Dra. Ana, de 01/12 a 15/12, segundas e quartas, das 8h às 12h, de 30 em 30 minutos"
e o sistema cria todos os horários de uma vez.

Regras:
- não cria horários no passado;
- não cria horários que se sobrepõem a outros do mesmo profissional;
- no máximo 60 dias e 500 horários por vez (para evitar erro de digitação
  gerar milhares de horários).
"""
from datetime import datetime, timedelta

from django.utils import timezone

from .models import Horario

MAXIMO_DIAS = 60
MAXIMO_HORARIOS = 500

DIAS_DA_SEMANA = [
    (0, "Segunda-feira"),
    (1, "Terça-feira"),
    (2, "Quarta-feira"),
    (3, "Quinta-feira"),
    (4, "Sexta-feira"),
    (5, "Sábado"),
    (6, "Domingo"),
]


def montar_intervalos(data_inicio, data_fim, dias_semana, hora_inicio, hora_fim, duracao_minutos, pausa_minutos=0):
    """Calcula (sem salvar) a lista de pares (início, fim) com fuso horário."""
    fuso = timezone.get_current_timezone()
    duracao = timedelta(minutes=duracao_minutos)
    passo = duracao + timedelta(minutes=pausa_minutos)
    dias_semana = {int(d) for d in dias_semana}
    intervalos = []
    dia = data_inicio
    while dia <= data_fim:
        if dia.weekday() in dias_semana:
            inicio = timezone.make_aware(datetime.combine(dia, hora_inicio), fuso)
            limite = timezone.make_aware(datetime.combine(dia, hora_fim), fuso)
            while inicio + duracao <= limite:
                intervalos.append((inicio, inicio + duracao))
                inicio += passo
        dia += timedelta(days=1)
    return intervalos


def gerar_horarios(profissional, **parametros):
    """Cria os horários e devolve (quantos_criados, quantos_pulados)."""
    agora = timezone.now()
    intervalos = [(i, f) for i, f in montar_intervalos(**parametros) if i > agora]
    if not intervalos:
        return 0, 0

    # Busca de uma vez os horários que já existem nesse período, para comparar.
    existentes = list(
        Horario.objects.filter(
            profissional=profissional,
            inicio__lt=intervalos[-1][1],
            fim__gt=intervalos[0][0],
        ).values_list("inicio", "fim")
    )

    novos = []
    pulados = 0
    for inicio, fim in intervalos:
        conflita = any(i < fim and f > inicio for i, f in existentes)
        if conflita:
            pulados += 1
            continue
        novos.append(Horario(profissional=profissional, inicio=inicio, fim=fim))
        existentes.append((inicio, fim))

    Horario.objects.bulk_create(novos)
    return len(novos), pulados
