"""
Formulários das clínicas: cadastro da clínica, dados, profissionais,
serviços, abertura de horários e a busca pública de clínicas.
"""
from datetime import date, timedelta

from django import forms
from django.contrib.auth.forms import BaseUserCreationForm
from django.db import transaction
from django.utils import timezone

from usuarios.models import Usuario

from .agenda import DIAS_DA_SEMANA, MAXIMO_DIAS, MAXIMO_HORARIOS, montar_intervalos
from .models import Clinica, Especialidade, Profissional, Servico


class CadastroClinicaForm(BaseUserCreationForm):
    """Cria, de uma vez, a conta da pessoa responsável e a clínica."""

    nome_clinica = forms.CharField(label="Nome da clínica ou consultório", max_length=120)
    telefone_clinica = forms.CharField(
        label="Telefone da clínica", max_length=20,
        help_text="Com DDD. Aparece para os pacientes.",
    )
    endereco = forms.CharField(label="Endereço", max_length=200, help_text="Rua e número.")
    bairro = forms.CharField(max_length=80)
    cidade = forms.CharField(max_length=80)
    uf = forms.ChoiceField(label="Estado (UF)", choices=Clinica.UFS, initial="SP")
    aceite_termos = forms.BooleanField(
        required=True,
        label="Li e concordo com a política de privacidade.",
        error_messages={"required": "Para cadastrar, marque que você concorda com a política de privacidade."},
    )

    class Meta:
        model = Usuario
        fields = ("nome", "email")
        labels = {"nome": "Seu nome completo (responsável)", "email": "Seu e-mail"}
        help_texts = {"email": "Você vai usar este e-mail para entrar."}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["nome"].widget.attrs.update({"autocomplete": "name"})
        self.fields["email"].widget.attrs.update({"autocomplete": "email"})
        self.fields["email"].widget.attrs.pop("autofocus", None)
        self.fields["telefone_clinica"].widget.attrs.update({"inputmode": "tel", "autocomplete": "tel"})
        self.fields["password1"].label = "Crie uma senha"
        self.fields["password2"].label = "Digite a senha de novo"
        self.fields["password2"].help_text = "Para confirmar que não houve erro de digitação."

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if Usuario.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("Já existe uma conta com este e-mail. Tente entrar com ele.")
        return email

    def clean_telefone_clinica(self):
        from core.validadores import validar_telefone

        valor = self.cleaned_data["telefone_clinica"].strip()
        validar_telefone(valor)
        return valor

    def save(self, commit=True):
        with transaction.atomic():
            usuario = super().save(commit=False)
            usuario.tipo = Usuario.Tipo.CLINICA
            usuario.termos_aceitos_em = timezone.now()
            usuario.save()
            Clinica.objects.create(
                responsavel=usuario,
                nome=self.cleaned_data["nome_clinica"].strip(),
                telefone=self.cleaned_data["telefone_clinica"],
                endereco=self.cleaned_data["endereco"].strip(),
                bairro=self.cleaned_data["bairro"].strip(),
                cidade=self.cleaned_data["cidade"].strip(),
                uf=self.cleaned_data["uf"],
                aprovada=False,  # o administrador confere antes de aparecer para os pacientes
            )
        return usuario


class ClinicaForm(forms.ModelForm):
    class Meta:
        model = Clinica
        fields = (
            "nome", "descricao", "telefone", "email_contato",
            "endereco", "bairro", "cidade", "uf", "acessibilidade",
        )
        widgets = {"descricao": forms.Textarea(attrs={"rows": 4})}


class ProfissionalForm(forms.ModelForm):
    class Meta:
        model = Profissional
        fields = ("nome", "registro", "especialidade", "apresentacao", "ativo")
        labels = {"ativo": "Atende pela plataforma"}

    def clean_nome(self):
        return " ".join(self.cleaned_data["nome"].split())


class ServicoForm(forms.ModelForm):
    class Meta:
        model = Servico
        fields = (
            "nome", "especialidade", "descricao", "duracao_minutos", "modalidade",
            "preco", "orientacoes", "profissionais", "ativo",
        )
        labels = {"ativo": "Aparece para os pacientes"}
        widgets = {
            "profissionais": forms.CheckboxSelectMultiple,
            "modalidade": forms.RadioSelect,
        }

    def __init__(self, *args, clinica, **kwargs):
        super().__init__(*args, **kwargs)
        self.clinica = clinica
        # A clínica só pode escolher os PRÓPRIOS profissionais.
        self.fields["profissionais"].queryset = clinica.profissionais.filter(ativo=True)
        self.fields["profissionais"].help_text = "Marque quem faz este atendimento."
        self.fields["preco"].widget.attrs.update({"inputmode": "decimal", "step": "0.01", "min": "0"})

    def clean_profissionais(self):
        profissionais = self.cleaned_data["profissionais"]
        if not profissionais:
            raise forms.ValidationError("Marque pelo menos um profissional.")
        return profissionais

    def clean(self):
        dados = super().clean()
        especialidade = dados.get("especialidade")
        profissionais = dados.get("profissionais")
        if especialidade and profissionais:
            diferentes = [p.nome for p in profissionais if p.especialidade_id != especialidade.pk]
            if diferentes:
                self.add_error(
                    "profissionais",
                    "Estes profissionais são de outra especialidade: " + ", ".join(diferentes) + ".",
                )
        return dados


class AbrirHorariosForm(forms.Form):
    DURACOES = [(m, f"{m} minutos") for m in (15, 20, 30, 40, 45, 50, 60, 90, 120)]
    PAUSAS = [(0, "Sem intervalo"), (5, "5 minutos"), (10, "10 minutos"), (15, "15 minutos"), (30, "30 minutos")]

    profissional = forms.ModelChoiceField(queryset=Profissional.objects.none(), label="Profissional")
    data_inicio = forms.DateField(label="A partir do dia", widget=forms.DateInput(attrs={"type": "date"}))
    data_fim = forms.DateField(label="Até o dia", widget=forms.DateInput(attrs={"type": "date"}))
    dias_semana = forms.TypedMultipleChoiceField(
        label="Em quais dias da semana?",
        choices=DIAS_DA_SEMANA, coerce=int, widget=forms.CheckboxSelectMultiple,
        initial=[0, 1, 2, 3, 4],
    )
    hora_inicio = forms.TimeField(label="Começa às", widget=forms.TimeInput(attrs={"type": "time"}, format="%H:%M"))
    hora_fim = forms.TimeField(label="Termina às", widget=forms.TimeInput(attrs={"type": "time"}, format="%H:%M"))
    duracao_minutos = forms.TypedChoiceField(
        label="Duração de cada horário", choices=DURACOES, coerce=int, initial=30,
        help_text="Use a duração do serviço mais longo que este profissional faz.",
    )
    pausa_minutos = forms.TypedChoiceField(
        label="Intervalo entre um horário e outro", choices=PAUSAS, coerce=int, initial=0,
    )

    def __init__(self, *args, clinica, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["profissional"].queryset = clinica.profissionais.filter(ativo=True)
        hoje = timezone.localdate()
        self.fields["data_inicio"].initial = hoje + timedelta(days=1)
        self.fields["data_fim"].initial = hoje + timedelta(days=14)

    def clean(self):
        dados = super().clean()
        inicio, fim = dados.get("data_inicio"), dados.get("data_fim")
        h_inicio, h_fim = dados.get("hora_inicio"), dados.get("hora_fim")
        if inicio and fim:
            if inicio < timezone.localdate():
                self.add_error("data_inicio", "Escolha hoje ou um dia futuro.")
            if fim < inicio:
                self.add_error("data_fim", "O último dia precisa ser igual ou depois do primeiro.")
            elif (fim - inicio).days > MAXIMO_DIAS:
                self.add_error("data_fim", f"Abra no máximo {MAXIMO_DIAS} dias de cada vez.")
        if h_inicio and h_fim and h_fim <= h_inicio:
            self.add_error("hora_fim", "O horário de término precisa ser depois do início.")

        if not self.errors:
            quantidade = len(montar_intervalos(
                inicio, fim, dados["dias_semana"], h_inicio, h_fim,
                dados["duracao_minutos"], dados["pausa_minutos"],
            ))
            if quantidade == 0:
                raise forms.ValidationError(
                    "Com essas escolhas nenhum horário cabe no período. Confira os dias e as horas."
                )
            if quantidade > MAXIMO_HORARIOS:
                raise forms.ValidationError(
                    f"Isso criaria {quantidade} horários. O máximo é {MAXIMO_HORARIOS} de cada vez: "
                    "diminua o período ou os dias."
                )
        return dados


class BuscaClinicasForm(forms.Form):
    """Filtros da página pública "Clínicas". Tudo é opcional."""

    busca = forms.CharField(label="Nome da clínica", required=False, max_length=80)
    especialidade = forms.ModelChoiceField(
        label="Tipo de atendimento", required=False,
        queryset=Especialidade.objects.all(), empty_label="Todos",
    )
    cidade = forms.ChoiceField(label="Cidade", required=False)
    modalidade = forms.ChoiceField(
        label="Como prefere ser atendido", required=False,
        choices=[("", "Tanto faz")] + list(Servico.Modalidade.choices),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        cidades = (
            Clinica.objects.visiveis().order_by("cidade").values_list("cidade", flat=True).distinct()
        )
        self.fields["cidade"].choices = [("", "Todas")] + [(c, c) for c in cidades]
        self.fields["especialidade"].queryset = Especialidade.objects.filter(
            servicos__ativo=True, servicos__clinica__aprovada=True,
        ).distinct()


def segunda_da_semana(dia: date):
    """A segunda-feira da semana de um dia (usada na agenda semanal da clínica)."""
    return dia - timedelta(days=dia.weekday())
