"""Formulários dos agendamentos."""
from django import forms

from usuarios.models import Usuario

AVISO_SAUDE = "Não escreva sintomas, diagnósticos ou remédios: esses dados não são necessários para marcar."


class PedidoForm(forms.Form):
    paciente = forms.ModelChoiceField(
        label="Para quem é a consulta?",
        queryset=Usuario.objects.none(),
        empty_label=None,
        widget=forms.RadioSelect,
    )
    observacao = forms.CharField(
        label="Recado para a clínica",
        required=False,
        max_length=300,
        widget=forms.Textarea(attrs={"rows": 3, "maxlength": 300}),
        help_text="Ex.: preciso de ajuda para subir escadas; vou com acompanhante. " + AVISO_SAUDE,
    )

    def __init__(self, *args, pacientes, usuario, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["paciente"].queryset = pacientes
        self.fields["paciente"].label_from_instance = lambda u: u.nome
        if pacientes.count() == 1:
            self.fields["paciente"].initial = pacientes.first().pk
        # Quando o próprio paciente marca, a única opção é ele mesmo: o campo fica
        # escondido. Para familiares a escolha aparece sempre, para deixar claro
        # para quem é a consulta.
        if usuario.eh_paciente:
            self.fields["paciente"].widget = forms.HiddenInput()


class MensagemForm(forms.Form):
    mensagem = forms.CharField(
        label="Mensagem para o paciente",
        required=False,
        max_length=300,
        widget=forms.Textarea(attrs={"rows": 2, "maxlength": 300}),
    )


class CancelarForm(forms.Form):
    motivo = forms.CharField(
        label="Quer contar o motivo?",
        required=False,
        max_length=300,
        widget=forms.Textarea(attrs={"rows": 2, "maxlength": 300}),
        help_text=AVISO_SAUDE,
    )
