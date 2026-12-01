"""
Formulários de conta.

Um formulário do Django faz três coisas:
1. desenha os campos na página;
2. VALIDA os dados no servidor (nunca confiamos só no navegador);
3. salva os dados no banco quando estão corretos.
"""
from django import forms
from django.contrib.auth.forms import AuthenticationForm, BaseUserCreationForm, PasswordChangeForm
from django.utils import timezone

from .models import Autorizacao, Usuario
from .seguranca import BLOQUEIO_SEGUNDOS, esta_bloqueado


class EntrarForm(AuthenticationForm):
    """Formulário de login com e-mail e senha."""

    error_messages = {
        **AuthenticationForm.error_messages,
        "invalid_login": "E-mail ou senha incorretos. Confira e tente de novo.",
        "inactive": "Esta conta está desativada. Fale com o administrador.",
        "bloqueado": (
            "Por segurança, o login deste e-mail ficou pausado por "
            f"{BLOQUEIO_SEGUNDOS // 60} minutos depois de várias tentativas erradas. "
            "Espere um pouco e tente de novo."
        ),
    }

    def __init__(self, request=None, *args, **kwargs):
        super().__init__(request, *args, **kwargs)
        # O Django chama o campo de login de "username"; aqui ele recebe o e-mail.
        self.fields["username"].label = "E-mail"
        self.fields["username"].widget = forms.EmailInput(
            attrs={"autocomplete": "email", "autofocus": True}
        )
        self.fields["password"].label = "Senha"
        self.fields["password"].widget.attrs["autocomplete"] = "current-password"

    def clean(self):
        email = self.cleaned_data.get("username")
        if email and esta_bloqueado(self.request, email):
            raise forms.ValidationError(self.error_messages["bloqueado"], code="bloqueado")
        return super().clean()


class CadastroForm(BaseUserCreationForm):
    """Cadastro de uma nova conta de paciente ou de familiar."""

    TIPOS = [
        (Usuario.Tipo.PACIENTE, "Para marcar as minhas consultas"),
        (Usuario.Tipo.FAMILIAR, "Para ajudar um familiar a marcar as consultas dele"),
    ]

    tipo = forms.ChoiceField(
        label="Para que você vai usar a conta?",
        choices=TIPOS,
        widget=forms.RadioSelect,
        initial=Usuario.Tipo.PACIENTE,
        required=False,
    )
    aceite_termos = forms.BooleanField(
        required=True,
        label="Li e concordo com a política de privacidade.",
        error_messages={
            "required": "Para criar a conta, marque que você concorda com a política de privacidade."
        },
    )

    class Meta:
        model = Usuario
        fields = ("nome", "email", "telefone")
        help_texts = {
            "email": "Você vai usar este e-mail para entrar.",
            "telefone": "Com DDD, por exemplo: (11) 91234-5678.",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["nome"].widget.attrs.update({"autocomplete": "name", "autofocus": True})
        self.fields["email"].widget.attrs.update({"autocomplete": "email"})
        self.fields["email"].widget.attrs.pop("autofocus", None)
        self.fields["telefone"].widget.attrs.update({"autocomplete": "tel", "inputmode": "tel"})
        self.fields["password1"].label = "Crie uma senha"
        self.fields["password1"].widget.attrs["autocomplete"] = "new-password"
        self.fields["password2"].label = "Digite a senha de novo"
        self.fields["password2"].widget.attrs["autocomplete"] = "new-password"
        self.fields["password2"].help_text = "Para confirmar que não houve erro de digitação."

    def clean_nome(self):
        return " ".join(self.cleaned_data["nome"].split())

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if Usuario.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError(
                "Já existe uma conta com este e-mail. Tente entrar com ele."
            )
        return email

    def clean_tipo(self):
        # Se nada vier marcado, a conta é de paciente.
        return self.cleaned_data.get("tipo") or Usuario.Tipo.PACIENTE

    def save(self, commit=True):
        usuario = super().save(commit=False)  # já transforma a senha em hash
        usuario.tipo = self.cleaned_data["tipo"]
        usuario.termos_aceitos_em = timezone.now()  # registro do consentimento (LGPD)
        if commit:
            usuario.save()
        return usuario


# Nome antigo, mantido para não quebrar quem já usava (Etapa 1).
CadastroPacienteForm = CadastroForm


class MeusDadosForm(forms.ModelForm):
    """A pessoa corrige os próprios dados (direito de correção, LGPD art. 18)."""

    class Meta:
        model = Usuario
        fields = ("nome", "email", "telefone", "personalidade")
        labels = {"personalidade": "Jeito de falar da assistente virtual"}
        help_texts = {
            "email": "É o e-mail que você usa para entrar.",
            "telefone": "Com DDD, por exemplo: (11) 91234-5678.",
            "personalidade": "Muda só o jeito de escrever. As informações são as mesmas.",
        }
        widgets = {"personalidade": forms.RadioSelect}

    def clean_nome(self):
        return " ".join(self.cleaned_data["nome"].split())

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if Usuario.objects.filter(email__iexact=email).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError("Este e-mail já é usado por outra conta.")
        return email


class TrocarSenhaForm(PasswordChangeForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["old_password"].label = "Senha atual"
        self.fields["new_password1"].label = "Nova senha"
        self.fields["new_password2"].label = "Digite a nova senha de novo"
        self.fields["old_password"].widget.attrs.pop("autofocus", None)


class ExcluirContaForm(forms.Form):
    """Confirmação forte antes de apagar a conta: senha + caixa marcada."""

    senha = forms.CharField(
        label="Digite sua senha para confirmar",
        widget=forms.PasswordInput(attrs={"autocomplete": "current-password"}),
    )
    entendo = forms.BooleanField(
        label="Entendo que a conta e o histórico de consultas serão apagados e que isso não pode ser desfeito.",
        error_messages={"required": "Marque a caixa para confirmar que entendeu."},
    )

    def __init__(self, usuario, *args, **kwargs):
        self.usuario = usuario
        super().__init__(*args, **kwargs)

    def clean_senha(self):
        senha = self.cleaned_data["senha"]
        if not self.usuario.check_password(senha):
            raise forms.ValidationError("Senha incorreta.")
        return senha


class PedidoAcessoForm(forms.Form):
    """O familiar pede para acompanhar as consultas de um paciente."""

    email_paciente = forms.EmailField(
        label="E-mail da conta do seu familiar",
        help_text="É o e-mail que a pessoa usa para entrar no A Recepcionista.",
        widget=forms.EmailInput(attrs={"autocomplete": "off"}),
    )
    parentesco = forms.ChoiceField(
        label="Qual é o seu parentesco?", choices=Autorizacao.Parentesco.choices,
    )

    def clean_email_paciente(self):
        return self.cleaned_data["email_paciente"].strip().lower()


class PermissoesForm(forms.ModelForm):
    """O paciente escolhe o que o familiar pode fazer."""

    class Meta:
        model = Autorizacao
        fields = ("pode_agendar", "pode_cancelar")
        labels = {
            "pode_agendar": "Pode marcar consultas para mim",
            "pode_cancelar": "Pode cancelar minhas consultas",
        }
        help_texts = {
            "pode_cancelar": "Com as duas permissões, o familiar também pode remarcar.",
        }


class UsuarioCriacaoAdminForm(BaseUserCreationForm):
    """Formulário usado no painel administrativo para criar contas."""

    class Meta:
        model = Usuario
        fields = ("email", "nome", "tipo")
