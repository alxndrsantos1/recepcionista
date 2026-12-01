"""
"Fábrica" de dados para os testes automáticos.

Em vez de cada teste criar clínica, profissional, serviço e horários do zero,
os testes chamam estas funções. Assim cada teste fica curto e fácil de ler.
Este arquivo NÃO é um teste: ele só ajuda os arquivos tests.py.
"""
from datetime import datetime, time, timedelta

from django.utils import timezone

from clinicas.models import Clinica, Especialidade, Horario, Profissional, Servico
from usuarios.models import Autorizacao, Usuario

SENHA = "Senha-de-teste-2026"


def criar_usuario(email, tipo=Usuario.Tipo.PACIENTE, nome="Pessoa Teste", **extras):
    return Usuario.objects.create_user(email=email, password=SENHA, nome=nome, tipo=tipo, **extras)


def criar_paciente(email="paciente@teste.com", nome="Maria Teste"):
    return criar_usuario(email, Usuario.Tipo.PACIENTE, nome)


def criar_familiar(email="familiar@teste.com", nome="Ana Familiar"):
    return criar_usuario(email, Usuario.Tipo.FAMILIAR, nome)


def autorizar(paciente, familiar, agendar=True, cancelar=True):
    return Autorizacao.objects.create(
        paciente=paciente, familiar=familiar, parentesco=Autorizacao.Parentesco.FILHO,
        status=Autorizacao.Status.ATIVA, pode_agendar=agendar, pode_cancelar=cancelar,
        respondida_em=timezone.now(),
    )


def especialidade(nome="Psicologia", palavras="psicolog, terapia"):
    esp, _ = Especialidade.objects.get_or_create(nome=nome, defaults={"palavras_chave": palavras})
    return esp


def criar_clinica(email="clinica@teste.com", nome="Clínica Teste", aprovada=True, cidade="São Paulo"):
    responsavel = criar_usuario(email, Usuario.Tipo.CLINICA, "Responsável Teste")
    return Clinica.objects.create(
        responsavel=responsavel, nome=nome, telefone="(11) 3333-0000", endereco="Rua A, 1",
        bairro="Centro", cidade=cidade, uf="SP", aprovada=aprovada,
    )


def criar_profissional(clinica, nome="Dra. Teste", esp=None):
    return Profissional.objects.create(
        clinica=clinica, nome=nome, registro="CRP 00/000", especialidade=esp or especialidade(),
    )


def criar_servico(clinica, profissionais, esp=None, nome="Consulta de teste", duracao=30, modalidade="presencial"):
    servico = Servico.objects.create(
        clinica=clinica, especialidade=esp or especialidade(), nome=nome,
        duracao_minutos=duracao, modalidade=modalidade,
    )
    servico.profissionais.set(profissionais)
    return servico


def momento(dias=2, hora=10, minuto=0):
    """Data e hora com fuso, daqui a X dias."""
    dia = timezone.localdate() + timedelta(days=dias)
    return timezone.make_aware(datetime.combine(dia, time(hora, minuto)))


def criar_horario(profissional, dias=2, hora=10, minuto=0, duracao=30, bloqueado=False):
    inicio = momento(dias, hora, minuto)
    return Horario.objects.create(
        profissional=profissional, inicio=inicio, fim=inicio + timedelta(minutes=duracao), bloqueado=bloqueado,
    )


class Cenario:
    """Um cenário completo: clínica aprovada, profissional, serviço, horários,
    paciente e familiar autorizado (pode marcar e cancelar)."""

    def __init__(self):
        self.esp = especialidade()
        self.clinica = criar_clinica()
        self.prof = criar_profissional(self.clinica, esp=self.esp)
        self.servico = criar_servico(self.clinica, [self.prof], esp=self.esp)
        self.h1 = criar_horario(self.prof, dias=2, hora=9)
        self.h2 = criar_horario(self.prof, dias=2, hora=10)
        self.h3 = criar_horario(self.prof, dias=3, hora=9)
        self.paciente = criar_paciente()
        self.familiar = criar_familiar()
        self.autorizacao = autorizar(self.paciente, self.familiar)
