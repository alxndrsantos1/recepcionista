"""
Tabelas das clínicas: Especialidade, Clinica, Profissional, Servico e Horario.

Como elas se ligam (leia "→" como "pertence a"):

    Profissional → Clinica          (a clínica tem vários profissionais)
    Servico      → Clinica          (a clínica oferece vários serviços)
    Servico      → Especialidade    (ex.: "Consulta de psicologia" → Psicologia)
    Servico     ↔  Profissional     (quais profissionais fazem aquele serviço)
    Horario      → Profissional     (um horário da agenda de um profissional)

Regras importantes que moram aqui:
- Um profissional não pode ter dois horários que se sobrepõem.
- Só clínicas APROVADAS pelo administrador aparecem para os pacientes.
- A situação "reservado" de um horário não é guardada: ela é calculada a
  partir dos agendamentos ativos. Assim nunca fica desatualizada.
"""
from datetime import timedelta

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import F, Q
from django.utils import timezone

from core.validadores import validar_nome_pessoa, validar_telefone


class Especialidade(models.Model):
    """Área de atendimento, como Psicologia ou Odontologia.

    A lista é mantida pelo administrador. As palavras-chave ajudam a
    assistente a entender quando a pessoa escreve "dentista" ou "coração".
    """

    nome = models.CharField(max_length=80, unique=True)
    descricao = models.CharField(
        "explicação simples", max_length=200, blank=True,
        help_text="Uma frase curta, sem termos técnicos. Ex.: Cuida dos dentes e da boca.",
    )
    palavras_chave = models.CharField(
        "palavras-chave", max_length=300, blank=True,
        help_text="Separadas por vírgula. Ex.: dentista, dente, boca, odonto",
    )

    class Meta:
        ordering = ["nome"]

    def __str__(self):
        return self.nome

    def lista_de_palavras(self):
        return [p.strip() for p in self.palavras_chave.split(",") if p.strip()]


class ClinicaQuerySet(models.QuerySet):
    def visiveis(self):
        """Clínicas que os pacientes podem ver: só as aprovadas."""
        return self.filter(aprovada=True)


class Clinica(models.Model):
    UFS = [
        ("AC", "AC"), ("AL", "AL"), ("AP", "AP"), ("AM", "AM"), ("BA", "BA"), ("CE", "CE"),
        ("DF", "DF"), ("ES", "ES"), ("GO", "GO"), ("MA", "MA"), ("MT", "MT"), ("MS", "MS"),
        ("MG", "MG"), ("PA", "PA"), ("PB", "PB"), ("PR", "PR"), ("PE", "PE"), ("PI", "PI"),
        ("RJ", "RJ"), ("RN", "RN"), ("RS", "RS"), ("RO", "RO"), ("RR", "RR"), ("SC", "SC"),
        ("SP", "SP"), ("SE", "SE"), ("TO", "TO"),
    ]

    # Cada clínica tem UMA conta responsável (tipo "clínica"), que a administra.
    responsavel = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="clinica",
        verbose_name="conta responsável",
    )
    nome = models.CharField("nome da clínica", max_length=120)
    descricao = models.TextField(
        "apresentação", max_length=600, blank=True,
        help_text="Conte em poucas linhas como é o atendimento.",
    )
    telefone = models.CharField(max_length=20, validators=[validar_telefone])
    email_contato = models.EmailField("e-mail de contato", blank=True)
    endereco = models.CharField("endereço", max_length=200, help_text="Rua e número.")
    bairro = models.CharField(max_length=80)
    cidade = models.CharField(max_length=80)
    uf = models.CharField("estado (UF)", max_length=2, choices=UFS, default="SP")
    acessibilidade = models.CharField(
        "acessibilidade do local", max_length=200, blank=True,
        help_text="Ex.: rampa na entrada, elevador, banheiro adaptado.",
    )
    aprovada = models.BooleanField(
        "aprovada pelo administrador", default=False,
        help_text="Só clínicas aprovadas aparecem para os pacientes.",
    )
    demonstracao = models.BooleanField(
        "dados fictícios de demonstração", default=False,
        help_text="Marque nas clínicas inventadas para a apresentação do TCC.",
    )
    criada_em = models.DateTimeField(auto_now_add=True)

    objects = ClinicaQuerySet.as_manager()

    class Meta:
        verbose_name = "clínica"
        verbose_name_plural = "clínicas"
        ordering = ["nome"]

    def __str__(self):
        return self.nome

    def endereco_completo(self):
        return f"{self.endereco} — {self.bairro}, {self.cidade}/{self.uf}"

    def especialidades(self):
        return (
            Especialidade.objects.filter(servicos__clinica=self, servicos__ativo=True)
            .distinct()
            .order_by("nome")
        )


class Profissional(models.Model):
    clinica = models.ForeignKey(Clinica, on_delete=models.CASCADE, related_name="profissionais")
    nome = models.CharField(max_length=120, validators=[validar_nome_pessoa])
    registro = models.CharField(
        "registro profissional", max_length=40,
        help_text="Conselho e número. Ex.: CRP 06/123456, CRM-SP 123456, CRO-SP 12345.",
    )
    especialidade = models.ForeignKey(
        Especialidade, on_delete=models.PROTECT, related_name="profissionais",
    )
    apresentacao = models.CharField("apresentação curta", max_length=300, blank=True)
    ativo = models.BooleanField(
        default=True,
        help_text="Desative em vez de apagar: assim o histórico de consultas continua correto.",
    )

    class Meta:
        verbose_name = "profissional"
        verbose_name_plural = "profissionais"
        ordering = ["nome"]

    def __str__(self):
        return f"{self.nome} ({self.especialidade})"


class Servico(models.Model):
    class Modalidade(models.TextChoices):
        PRESENCIAL = "presencial", "Presencial (na clínica)"
        ONLINE = "online", "Online (por vídeo)"

    clinica = models.ForeignKey(Clinica, on_delete=models.CASCADE, related_name="servicos")
    especialidade = models.ForeignKey(Especialidade, on_delete=models.PROTECT, related_name="servicos")
    nome = models.CharField(max_length=120, help_text="Ex.: Consulta de psicologia, Limpeza dos dentes.")
    descricao = models.CharField("explicação simples", max_length=300, blank=True)
    duracao_minutos = models.PositiveSmallIntegerField(
        "duração (minutos)",
        validators=[MinValueValidator(10), MaxValueValidator(240)],
        default=30,
    )
    modalidade = models.CharField(max_length=10, choices=Modalidade.choices, default=Modalidade.PRESENCIAL)
    preco = models.DecimalField(
        "valor (R$)", max_digits=8, decimal_places=2, null=True, blank=True,
        validators=[MinValueValidator(0)],
        help_text="Opcional. Deixe em branco para mostrar 'valor informado pela clínica'.",
    )
    orientacoes = models.CharField(
        "orientações para o paciente", max_length=300, blank=True,
        help_text="Ex.: Chegue 15 minutos antes e traga um documento com foto.",
    )
    profissionais = models.ManyToManyField(
        Profissional, related_name="servicos",
        help_text="Quem faz este atendimento. Só os horários dessas pessoas aparecem para o paciente.",
    )
    ativo = models.BooleanField(default=True)

    class Meta:
        verbose_name = "serviço"
        verbose_name_plural = "serviços"
        ordering = ["nome"]

    def __str__(self):
        return f"{self.nome} — {self.clinica}"

    @property
    def eh_online(self):
        return self.modalidade == self.Modalidade.ONLINE

    def duracao_em_texto(self):
        horas, minutos = divmod(self.duracao_minutos, 60)
        if horas and minutos:
            return f"{horas} h {minutos} min"
        if horas:
            return f"{horas} h"
        return f"{minutos} min"


class HorarioQuerySet(models.QuerySet):
    def futuros(self):
        return self.filter(inicio__gt=timezone.now())

    def sobrepostos(self, profissional, inicio, fim):
        """Horários do mesmo profissional que encostam no intervalo [inicio, fim)."""
        return self.filter(profissional=profissional, inicio__lt=fim, fim__gt=inicio)


class Horario(models.Model):
    """Um pedaço da agenda de um profissional, por exemplo 30/11 das 9h às 9h30."""

    profissional = models.ForeignKey(Profissional, on_delete=models.CASCADE, related_name="horarios")
    inicio = models.DateTimeField("início")
    fim = models.DateTimeField("fim")
    bloqueado = models.BooleanField(
        default=False, help_text="Horário fechado pela clínica (feriado, reunião, imprevisto).",
    )

    objects = HorarioQuerySet.as_manager()

    class Meta:
        verbose_name = "horário"
        verbose_name_plural = "horários"
        ordering = ["inicio"]
        constraints = [
            models.CheckConstraint(condition=Q(fim__gt=F("inicio")), name="horario_fim_depois_do_inicio"),
            models.UniqueConstraint(fields=["profissional", "inicio"], name="horario_unico_por_profissional"),
        ]

    def __str__(self):
        local = timezone.localtime(self.inicio)
        return f"{local:%d/%m/%Y %H:%M} — {self.profissional.nome}"

    @property
    def duracao(self):
        return self.fim - self.inicio

    @property
    def ja_passou(self):
        return self.inicio <= timezone.now()

    def agendamento_ativo(self):
        """O agendamento que ocupa este horário agora (ou None)."""
        from agendamentos.models import Agendamento  # import aqui dentro evita importação circular

        return self.agendamentos.filter(status__in=Agendamento.STATUS_ATIVOS).first()

    def situacao(self):
        """Devolve "passou", "bloqueado", "reservado" ou "livre"."""
        if self.ja_passou:
            return "passou"
        if self.bloqueado:
            return "bloqueado"
        if self.agendamento_ativo():
            return "reservado"
        return "livre"

    def clean(self):
        if self.inicio and self.fim:
            if self.fim <= self.inicio:
                raise ValidationError("O fim precisa ser depois do início.")
            if self.fim - self.inicio > timedelta(hours=4):
                raise ValidationError("Um horário pode durar no máximo 4 horas.")
            if self.profissional_id:
                conflitos = Horario.objects.sobrepostos(self.profissional, self.inicio, self.fim)
                if self.pk:
                    conflitos = conflitos.exclude(pk=self.pk)
                if conflitos.exists():
                    raise ValidationError("Este profissional já tem um horário que se sobrepõe a este.")
