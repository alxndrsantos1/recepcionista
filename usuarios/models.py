"""
Modelo de usuário do A Recepcionista.

Um "modelo" é a descrição de uma tabela do banco de dados escrita em Python.
Cada atributo com models.<Algo>Field vira uma coluna da tabela.

Diferenças em relação ao usuário padrão do Django:
- o login é feito com o E-MAIL (mais fácil de lembrar do que um "nome de usuário");
- guardamos o NOME COMPLETO num campo só;
- cada conta tem um TIPO: paciente, clínica, familiar ou administrador;
- registramos QUANDO a pessoa aceitou a política de privacidade (LGPD).

A senha nunca é guardada como texto: o Django salva apenas o hash dela.

Este arquivo também tem a tabela Autorizacao: é ela que diz se um familiar
pode acompanhar (e até marcar ou cancelar) as consultas de um paciente.
"""
from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models
from django.db.models import Q

from core.validadores import validar_nome_pessoa, validar_telefone


class UsuarioManager(BaseUserManager):
    """Sabe criar usuários e administradores usando o e-mail como login."""

    use_in_migrations = True

    def _criar_usuario(self, email, password, **campos_extras):
        if not email:
            raise ValueError("O e-mail é obrigatório.")
        email = self.normalize_email(email).lower()
        usuario = self.model(email=email, **campos_extras)
        usuario.set_password(password)  # transforma a senha em hash
        usuario.save(using=self._db)
        return usuario

    def create_user(self, email, password=None, **campos_extras):
        campos_extras.setdefault("is_staff", False)
        campos_extras.setdefault("is_superuser", False)
        return self._criar_usuario(email, password, **campos_extras)

    def create_superuser(self, email, password=None, **campos_extras):
        campos_extras.setdefault("is_staff", True)
        campos_extras.setdefault("is_superuser", True)
        campos_extras.setdefault("tipo", self.model.Tipo.ADMIN)
        if campos_extras.get("is_staff") is not True:
            raise ValueError("O administrador precisa ter is_staff=True.")
        if campos_extras.get("is_superuser") is not True:
            raise ValueError("O administrador precisa ter is_superuser=True.")
        return self._criar_usuario(email, password, **campos_extras)

    def get_by_natural_key(self, email):
        # Permite entrar com "Maria@Email.com" ou "maria@email.com":
        # a busca ignora maiúsculas e minúsculas.
        return self.get(**{f"{self.model.USERNAME_FIELD}__iexact": email})


class Usuario(AbstractUser):
    class Tipo(models.TextChoices):
        PACIENTE = "paciente", "Paciente"
        CLINICA = "clinica", "Clínica"
        FAMILIAR = "familiar", "Familiar"
        ADMIN = "admin", "Administrador do sistema"

    # Removemos campos do usuário padrão que não usamos.
    username = None
    first_name = None
    last_name = None

    class Personalidade(models.TextChoices):
        """O "jeito de falar" da assistente virtual, escolhido pela pessoa."""
        ACOLHEDORA = "acolhedora", "Acolhedora"
        OBJETIVA = "objetiva", "Objetiva"
        DESCONTRAIDA = "descontraida", "Descontraída"
        FORMAL = "formal", "Formal"

    email = models.EmailField("e-mail", unique=True)
    nome = models.CharField("nome completo", max_length=150, validators=[validar_nome_pessoa])
    telefone = models.CharField("telefone", max_length=20, blank=True, validators=[validar_telefone])
    tipo = models.CharField(
        "tipo de conta",
        max_length=10,
        choices=Tipo.choices,
        default=Tipo.PACIENTE,
    )
    termos_aceitos_em = models.DateTimeField(
        "aceitou a política de privacidade em",
        null=True,
        blank=True,
    )
    personalidade = models.CharField(
        "jeito da assistente",
        max_length=12,
        choices=Personalidade.choices,
        default=Personalidade.ACOLHEDORA,
    )

    USERNAME_FIELD = "email"      # o campo usado para entrar
    REQUIRED_FIELDS = ["nome"]    # pedido também ao criar o administrador

    objects = UsuarioManager()

    class Meta:
        verbose_name = "usuário"
        verbose_name_plural = "usuários"
        ordering = ["nome"]

    def __str__(self):
        return f"{self.nome} ({self.email})"

    def save(self, *args, **kwargs):
        # Guarda o e-mail sempre em letras minúsculas, para evitar contas
        # duplicadas como "Ana@x.com" e "ana@x.com".
        if self.email:
            self.email = self.email.strip().lower()
        super().save(*args, **kwargs)

    def get_full_name(self):
        return self.nome

    def get_short_name(self):
        """Primeiro nome, usado nas saudações ("Olá, Maria")."""
        return self.nome.split()[0] if self.nome else self.email

    @property
    def eh_paciente(self):
        return self.tipo == self.Tipo.PACIENTE

    @property
    def eh_clinica(self):
        return self.tipo == self.Tipo.CLINICA

    @property
    def eh_familiar(self):
        return self.tipo == self.Tipo.FAMILIAR

    @property
    def eh_admin(self):
        return self.tipo == self.Tipo.ADMIN or self.is_superuser

    @property
    def pode_marcar_consultas(self):
        """Só pacientes e familiares marcam consultas. Clínicas e administradores não."""
        return self.tipo in (self.Tipo.PACIENTE, self.Tipo.FAMILIAR)


class Autorizacao(models.Model):
    """Permissão que um PACIENTE dá a um FAMILIAR.

    Como funciona:
    1. O familiar pede acesso digitando o e-mail do paciente (status "pendente").
    2. O paciente vê o pedido no painel e decide: autoriza ou recusa.
       Ao autorizar, escolhe o que o familiar pode fazer (ver, marcar, cancelar).
    3. O paciente pode mudar as permissões ou retirar a autorização quando quiser.

    Guardamos as datas de cada passo: é o registro do consentimento (LGPD).
    """

    class Status(models.TextChoices):
        PENDENTE = "pendente", "Aguardando resposta do paciente"
        ATIVA = "ativa", "Autorizado"
        RECUSADA = "recusada", "Recusado pelo paciente"
        REVOGADA = "revogada", "Autorização encerrada"

    class Parentesco(models.TextChoices):
        FILHO = "filho", "Filho ou filha"
        NETO = "neto", "Neto ou neta"
        CONJUGE = "conjuge", "Marido, esposa ou companheiro(a)"
        IRMAO = "irmao", "Irmão ou irmã"
        SOBRINHO = "sobrinho", "Sobrinho ou sobrinha"
        CUIDADOR = "cuidador", "Cuidador ou cuidadora"
        OUTRO = "outro", "Outro"

    paciente = models.ForeignKey(
        Usuario,
        on_delete=models.CASCADE,
        related_name="autorizacoes_dadas",
        limit_choices_to={"tipo": Usuario.Tipo.PACIENTE},
    )
    familiar = models.ForeignKey(
        Usuario,
        on_delete=models.CASCADE,
        related_name="autorizacoes_recebidas",
        limit_choices_to={"tipo": Usuario.Tipo.FAMILIAR},
    )
    parentesco = models.CharField("parentesco", max_length=10, choices=Parentesco.choices)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDENTE)
    # "Ver as consultas" vem junto com qualquer autorização ativa.
    pode_agendar = models.BooleanField("pode marcar consultas", default=False)
    pode_cancelar = models.BooleanField("pode cancelar consultas", default=False)

    pedida_em = models.DateTimeField("pedida em", auto_now_add=True)
    respondida_em = models.DateTimeField("respondida em", null=True, blank=True)
    encerrada_em = models.DateTimeField("encerrada em", null=True, blank=True)

    class Meta:
        verbose_name = "autorização de familiar"
        verbose_name_plural = "autorizações de familiares"
        ordering = ["-pedida_em"]
        constraints = [
            # Entre o mesmo paciente e o mesmo familiar só pode existir UMA
            # autorização pendente ou ativa de cada vez.
            models.UniqueConstraint(
                fields=["paciente", "familiar"],
                condition=Q(status__in=["pendente", "ativa"]),
                name="uma_autorizacao_aberta_por_par",
            ),
        ]

    def __str__(self):
        return f"{self.familiar.nome} → {self.paciente.nome} ({self.get_status_display()})"

    @property
    def esta_ativa(self):
        return self.status == self.Status.ATIVA

    def permissoes_em_texto(self):
        itens = ["ver as consultas"]
        if self.pode_agendar:
            itens.append("marcar")
        if self.pode_cancelar:
            itens.append("cancelar")
        if len(itens) == 1:
            return "Pode ver as consultas."
        return "Pode " + ", ".join(itens[:-1]) + " e " + itens[-1] + "."
