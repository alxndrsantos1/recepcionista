"""Testes das clínicas: horários em lote, regras da agenda, páginas públicas e gestão."""
from datetime import time, timedelta

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from agendamentos import regras
from core.fabrica_testes import (
    SENHA,
    Cenario,
    criar_clinica,
    criar_horario,
    criar_paciente,
    criar_profissional,
    criar_servico,
    especialidade,
    momento,
)
from usuarios.models import Usuario

from .agenda import gerar_horarios
from .forms import AbrirHorariosForm, ServicoForm
from .models import Clinica, Horario, Profissional


class GerarHorariosTests(TestCase):
    def setUp(self):
        self.clinica = criar_clinica()
        self.prof = criar_profissional(self.clinica)
        self.amanha = timezone.localdate() + timedelta(days=1)

    def gerar(self, **mudancas):
        parametros = dict(
            data_inicio=self.amanha, data_fim=self.amanha, dias_semana=range(7),
            hora_inicio=time(8, 0), hora_fim=time(12, 0), duracao_minutos=30, pausa_minutos=0,
        )
        parametros.update(mudancas)
        return gerar_horarios(self.prof, **parametros)

    def test_cria_a_quantidade_certa(self):
        self.assertEqual(self.gerar(), (8, 0))  # 8h às 12h, de 30 em 30 minutos
        self.assertEqual(Horario.objects.count(), 8)

    def test_intervalo_entre_horarios(self):
        criados, _ = self.gerar(duracao_minutos=50, pausa_minutos=10)  # 8:00, 9:00, 10:00, 11:00
        self.assertEqual(criados, 4)

    def test_rodar_duas_vezes_nao_duplica(self):
        self.gerar()
        self.assertEqual(self.gerar(), (0, 8))
        self.assertEqual(Horario.objects.count(), 8)

    def test_nao_cria_horario_que_se_sobrepoe_a_outro(self):
        criar_horario(self.prof, dias=1, hora=9, minuto=15, duracao=30)  # 9:15 às 9:45
        criados, pulados = self.gerar()
        self.assertEqual((criados, pulados), (6, 2))  # pula 9:00 e 9:30

    def test_respeita_os_dias_da_semana(self):
        semana = [self.amanha + timedelta(days=i) for i in range(7)]
        segunda = next(d for d in semana if d.weekday() == 0)
        criados, _ = self.gerar(data_inicio=self.amanha, data_fim=self.amanha + timedelta(days=6), dias_semana=[0])
        self.assertEqual(criados, 8)
        self.assertTrue(all(timezone.localtime(h.inicio).date() == segunda for h in Horario.objects.all()))

    def test_nao_cria_no_passado(self):
        ontem = timezone.localdate() - timedelta(days=1)
        self.assertEqual(self.gerar(data_inicio=ontem, data_fim=ontem), (0, 0))


class AbrirHorariosFormTests(TestCase):
    def setUp(self):
        self.clinica = criar_clinica()
        self.prof = criar_profissional(self.clinica)
        self.amanha = timezone.localdate() + timedelta(days=1)

    def form(self, **mudancas):
        dados = {
            "profissional": self.prof.pk, "data_inicio": self.amanha, "data_fim": self.amanha + timedelta(days=6),
            "dias_semana": [0, 1, 2, 3, 4], "hora_inicio": "08:00", "hora_fim": "12:00",
            "duracao_minutos": 30, "pausa_minutos": 0,
        }
        dados.update(mudancas)
        return AbrirHorariosForm(dados, clinica=self.clinica)

    def test_dados_corretos(self):
        self.assertTrue(self.form().is_valid())

    def test_recusa_data_no_passado_e_fim_antes_do_inicio(self):
        self.assertFalse(self.form(data_inicio=timezone.localdate() - timedelta(days=2)).is_valid())
        self.assertFalse(self.form(data_fim=self.amanha - timedelta(days=1)).is_valid())

    def test_recusa_periodo_longo_e_horarios_demais(self):
        self.assertFalse(self.form(data_fim=self.amanha + timedelta(days=90)).is_valid())
        form = self.form(data_fim=self.amanha + timedelta(days=59), dias_semana=list(range(7)),
                         hora_inicio="00:00", hora_fim="23:00", duracao_minutos=15)
        self.assertFalse(form.is_valid())

    def test_recusa_termino_antes_do_inicio(self):
        self.assertFalse(self.form(hora_inicio="12:00", hora_fim="08:00").is_valid())

    def test_nao_aceita_profissional_de_outra_clinica(self):
        outra = criar_clinica(email="outra@teste.com", nome="Outra")
        prof_outra = criar_profissional(outra)
        self.assertFalse(self.form(profissional=prof_outra.pk).is_valid())


class HorarioModeloTests(TestCase):
    def setUp(self):
        self.c = Cenario()

    def test_clean_detecta_sobreposicao(self):
        inicio = self.c.h1.inicio + timedelta(minutes=10)
        novo = Horario(profissional=self.c.prof, inicio=inicio, fim=inicio + timedelta(minutes=30))
        with self.assertRaises(ValidationError):
            novo.full_clean()

    def test_banco_recusa_fim_antes_do_inicio(self):
        inicio = momento(5, 9)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Horario.objects.create(profissional=self.c.prof, inicio=inicio, fim=inicio - timedelta(minutes=5))

    def test_situacao_do_horario(self):
        self.assertEqual(self.c.h1.situacao(), "livre")
        regras.solicitar(usuario=self.c.paciente, paciente=self.c.paciente, servico=self.c.servico, horario=self.c.h1)
        self.assertEqual(self.c.h1.situacao(), "reservado")
        self.c.h2.bloqueado = True
        self.assertEqual(self.c.h2.situacao(), "bloqueado")
        self.assertEqual(criar_horario(self.c.prof, dias=-1).situacao(), "passou")


class PaginasPublicasTests(TestCase):
    def setUp(self):
        self.c = Cenario()
        self.escondida = criar_clinica(email="nova@teste.com", nome="Clínica Escondida", aprovada=False)

    def test_lista_mostra_so_clinicas_aprovadas(self):
        resposta = self.client.get(reverse("clinicas:lista"))
        self.assertContains(resposta, "Clínica Teste")
        self.assertNotContains(resposta, "Clínica Escondida")

    def test_filtros(self):
        esp_dente = especialidade("Odontologia")
        outra = criar_clinica(email="dente@teste.com", nome="Sorriso", cidade="Campinas")
        criar_servico(outra, [criar_profissional(outra, esp=esp_dente)], esp=esp_dente, modalidade="online")
        url = reverse("clinicas:lista")
        self.assertEqual(list(self.client.get(url, {"especialidade": esp_dente.pk}).context["pagina"]), [outra])
        self.assertEqual(list(self.client.get(url, {"cidade": "Campinas"}).context["pagina"]), [outra])
        self.assertEqual(list(self.client.get(url, {"modalidade": "online"}).context["pagina"]), [outra])
        self.assertEqual(list(self.client.get(url, {"busca": "teste"}).context["pagina"]), [self.c.clinica])

    def test_detalhe_mostra_servico_e_proximo_horario(self):
        resposta = self.client.get(reverse("clinicas:detalhe", args=[self.c.clinica.pk]))
        self.assertContains(resposta, "Consulta de teste")
        self.assertContains(resposta, "Próximo horário livre")

    def test_clinica_nao_aprovada_so_aparece_para_a_dona(self):
        url = reverse("clinicas:detalhe", args=[self.escondida.pk])
        self.assertEqual(self.client.get(url).status_code, 404)
        self.client.login(email="nova@teste.com", password=SENHA)
        self.assertContains(self.client.get(url), "ainda não foi aprovada")

    def test_cadastro_de_clinica_cria_conta_e_clinica_aguardando_aprovacao(self):
        resposta = self.client.post(reverse("clinicas:cadastrar"), {
            "nome": "Joana Lima", "email": "joana@clinica.com",
            "password1": "Girassol-azul-77", "password2": "Girassol-azul-77",
            "nome_clinica": "Clínica Nova", "telefone_clinica": "(11) 3333-1234",
            "endereco": "Rua B, 2", "bairro": "Centro", "cidade": "Santos", "uf": "SP", "aceite_termos": "on",
        })
        self.assertRedirects(resposta, reverse("core:painel"))
        usuario = Usuario.objects.get(email="joana@clinica.com")
        self.assertEqual(usuario.tipo, Usuario.Tipo.CLINICA)
        self.assertFalse(usuario.clinica.aprovada)

    def test_cadastro_de_clinica_recusa_telefone_invalido(self):
        resposta = self.client.post(reverse("clinicas:cadastrar"), {
            "nome": "Joana Lima", "email": "joana@clinica.com",
            "password1": "Girassol-azul-77", "password2": "Girassol-azul-77",
            "nome_clinica": "Clínica Nova", "telefone_clinica": "123",
            "endereco": "Rua B, 2", "bairro": "Centro", "cidade": "Santos", "uf": "SP", "aceite_termos": "on",
        })
        self.assertEqual(resposta.status_code, 200)
        self.assertFalse(Clinica.objects.filter(nome="Clínica Nova").exists())


class GestaoTests(TestCase):
    def setUp(self):
        self.c = Cenario()
        self.client.login(email=self.c.clinica.responsavel.email, password=SENHA)

    def test_paciente_nao_entra_na_gestao_e_anonimo_vai_para_o_login(self):
        self.client.logout()
        url = reverse("clinicas:horarios")
        self.assertRedirects(self.client.get(url), f"{reverse('usuarios:entrar')}?next={url}")
        self.client.login(email=self.c.paciente.email, password=SENHA)
        self.assertEqual(self.client.get(url).status_code, 403)

    def test_clinica_nao_edita_profissional_de_outra(self):
        outra = criar_clinica(email="outra@teste.com", nome="Outra")
        prof_outra = criar_profissional(outra, nome="Dr. Alheio")
        resposta = self.client.get(reverse("clinicas:profissional_editar", args=[prof_outra.pk]))
        self.assertEqual(resposta.status_code, 404)

    def test_cadastra_profissional(self):
        self.client.post(reverse("clinicas:profissional_novo"), {
            "nome": "Dr. Novo Silva", "registro": "CRM 1", "especialidade": self.c.esp.pk, "ativo": "on",
        })
        self.assertTrue(Profissional.objects.filter(clinica=self.c.clinica, nome="Dr. Novo Silva").exists())

    def test_servico_so_aceita_profissionais_da_clinica_e_da_mesma_especialidade(self):
        outra = criar_clinica(email="outra@teste.com", nome="Outra")
        prof_outra = criar_profissional(outra, esp=self.c.esp)
        form = ServicoForm({"nome": "X", "especialidade": self.c.esp.pk, "duracao_minutos": 30,
                            "modalidade": "presencial", "profissionais": [prof_outra.pk]}, clinica=self.c.clinica)
        self.assertFalse(form.is_valid())
        esp2 = especialidade("Nutrição")
        form = ServicoForm({"nome": "X", "especialidade": esp2.pk, "duracao_minutos": 30,
                            "modalidade": "presencial", "profissionais": [self.c.prof.pk]}, clinica=self.c.clinica)
        self.assertFalse(form.is_valid())
        self.assertIn("outra especialidade", str(form.errors))

    def test_abrir_horarios_pela_pagina(self):
        amanha = timezone.localdate() + timedelta(days=1)
        self.client.post(reverse("clinicas:abrir_horarios"), {
            "profissional": self.c.prof.pk, "data_inicio": amanha, "data_fim": amanha,
            "dias_semana": list(range(7)), "hora_inicio": "14:00", "hora_fim": "16:00",
            "duracao_minutos": 30, "pausa_minutos": 0,
        })
        self.assertEqual(Horario.objects.filter(profissional=self.c.prof, inicio__date=amanha).count(), 4)

    def test_bloquear_e_apagar_horarios(self):
        regras.solicitar(usuario=self.c.paciente, paciente=self.c.paciente, servico=self.c.servico, horario=self.c.h1)
        self.client.post(reverse("clinicas:horario_acao", args=[self.c.h1.pk, "bloquear"]))
        self.c.h1.refresh_from_db()
        self.assertFalse(self.c.h1.bloqueado)  # tem consulta: não bloqueia
        self.client.post(reverse("clinicas:horario_acao", args=[self.c.h1.pk, "apagar"]))
        self.assertTrue(Horario.objects.filter(pk=self.c.h1.pk).exists())  # tem histórico: não apaga
        self.client.post(reverse("clinicas:horario_acao", args=[self.c.h2.pk, "bloquear"]))
        self.c.h2.refresh_from_db()
        self.assertTrue(self.c.h2.bloqueado)
        self.client.post(reverse("clinicas:horario_acao", args=[self.c.h3.pk, "apagar"]))
        self.assertFalse(Horario.objects.filter(pk=self.c.h3.pk).exists())

    def test_nao_mexe_em_horario_de_outra_clinica(self):
        outra = criar_clinica(email="outra@teste.com", nome="Outra")
        h_outra = criar_horario(criar_profissional(outra), dias=4)
        resposta = self.client.post(reverse("clinicas:horario_acao", args=[h_outra.pk, "apagar"]))
        self.assertEqual(resposta.status_code, 404)
        self.assertTrue(Horario.objects.filter(pk=h_outra.pk).exists())

    def test_paginas_de_gestao_abrem(self):
        for nome in ("dados", "profissionais", "profissional_novo", "servicos", "servico_novo", "horarios", "abrir_horarios"):
            self.assertEqual(self.client.get(reverse(f"clinicas:{nome}")).status_code, 200, nome)
