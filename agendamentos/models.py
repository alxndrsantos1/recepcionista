"""
Tabelas de agendamento: Agendamento, HistoricoAgendamento e Notificacao.

Ciclo de vida de um agendamento (os "status"):

    solicitado ──(clínica confirma)──> confirmado ──(clínica registra)──> concluido
        │   └──(clínica recusa)──> recusado
        ├──(alguém cancela)──> cancelado   <──(alguém cancela)── confirmado
        └──(paciente remarca)──> remarcado (e nasce um agendamento novo)

Regra principal: um horário só pode ter UM agendamento ATIVO (solicitado ou
confirmado). Essa regra é garantida duas vezes:
1. em agendamentos/regras.py, que confere antes de salvar;
2. no próprio banco de dados, pela restrição "um_agendamento_ativo_por_horario".
   Mesmo que duas pessoas cliquem no mesmo segundo, o banco recusa a segunda.

As regras de quem pode fazer o quê estão em agendamentos/regras.py.
"""
from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone

from clinicas.models import Horario, Servico


class Agendamento(models.Model):
    class Status(models.TextChoices):
        SOLICITADO = "solicitado", "Aguardando a clínica"
        CONFIRMADO = "confirmado", "Confirmada"
        RECUSADO = "recusado", "Não aceita pela clínica"
        CANCELADO = "cancelado", "Cancelada"
        REMARCADO = "remarcado", "Remarcada para outro horário"
        CONCLUIDO = "concluido", "Realizada"

    STATUS_ATIVOS = (Status.SOLICITADO, Status.CONFIRMADO)

    paciente = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="agendamentos",
    )
    horario = models.ForeignKey(Horario, on_delete=models.PROTECT, related_name="agendamentos")
    servico = models.ForeignKey(Servico, on_delete=models.PROTECT, related_name="agendamentos")
    # Quem fez o pedido: o próprio paciente ou um familiar autorizado.
    criado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="agendamentos_criados",
    )
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.SOLICITADO)
    observacao = models.CharField(
        "recado para a clínica", max_length=300, blank=True,
        help_text="Opcional. Ex.: preciso de ajuda para subir escadas. Não escreva sintomas nem diagnósticos.",
    )
    mensagem_clinica = models.CharField("mensagem da clínica", max_length=300, blank=True)
    remarcado_de = models.OneToOneField(
        "self", on_delete=models.SET_NULL, null=True, blank=True, related_name="remarcado_para",
    )
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "agendamento"
        verbose_name_plural = "agendamentos"
        ordering = ["horario__inicio"]
        constraints = [
            models.UniqueConstraint(
                fields=["horario"],
                condition=Q(status__in=["solicitado", "confirmado"]),
                name="um_agendamento_ativo_por_horario",
            ),
        ]

    def __str__(self):
        return f"{self.paciente.nome} — {self.servico.nome} — {self.horario}"

    @property
    def clinica(self):
        return self.servico.clinica

    @property
    def profissional(self):
        return self.horario.profissional

    @property
    def esta_ativo(self):
        return self.status in self.STATUS_ATIVOS

    @property
    def ja_passou(self):
        return self.horario.inicio <= timezone.now()

    def status_para_exibir(self):
        """Texto do status. Um pedido que nunca foi respondido e cujo dia já passou
        aparece como "sem resposta", para ninguém achar que ainda vai acontecer."""
        if self.status == self.Status.SOLICITADO and self.ja_passou:
            return "Sem resposta da clínica"
        return self.get_status_display()

    def classe_status(self):
        """Nome usado no CSS para dar cor à etiqueta (a cor nunca vem sozinha: o texto também muda)."""
        if self.status == self.Status.SOLICITADO and self.ja_passou:
            return "expirado"
        return self.status


class HistoricoAgendamento(models.Model):
    """Cada mudança de status fica registrada: quem fez, quando e o que mudou."""

    agendamento = models.ForeignKey(Agendamento, on_delete=models.CASCADE, related_name="historico")
    status_anterior = models.CharField(max_length=10, blank=True)
    status_novo = models.CharField(max_length=10, choices=Agendamento.Status.choices)
    autor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="+",
    )
    observacao = models.CharField(max_length=300, blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "histórico do agendamento"
        verbose_name_plural = "históricos dos agendamentos"
        ordering = ["criado_em", "pk"]

    def __str__(self):
        return f"{self.agendamento_id}: {self.status_anterior or '—'} → {self.status_novo}"

    def status_novo_display(self):
        return Agendamento.Status(self.status_novo).label


class Notificacao(models.Model):
    """Aviso que aparece dentro da plataforma (não enviamos e-mail nem SMS)."""

    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notificacoes",
    )
    texto = models.CharField(max_length=300)
    agendamento = models.ForeignKey(
        Agendamento, on_delete=models.CASCADE, null=True, blank=True, related_name="notificacoes",
    )
    link = models.CharField(max_length=200, blank=True)
    lida = models.BooleanField(default=False)
    criada_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "aviso"
        verbose_name_plural = "avisos"
        ordering = ["-criada_em", "-pk"]

    def __str__(self):
        return self.texto
