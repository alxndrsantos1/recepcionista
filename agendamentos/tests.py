"""
Testes das regras de agendamento: o coração do sistema.
Rode só estes com:  python manage.py test agendamentos
"""
from datetime import timedelta

from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from core.fabrica_testes import (
    SENHA,
    Cenario,
    autorizar,
    criar_clinica,
    criar_familiar,
    criar_horario,
    criar_paciente,
    criar_profissional,
    criar_servico,
    especialidade,
)

from . import regras
from .models import Agendamento, HistoricoAgendamento, Notificacao

S = Agendamento.Status


class HorariosLivresTests(TestCase):
    def setUp(self):
        self.c = Cenario()

    def test_lista_horarios_do_servico(self):
        livres = list(regras.horarios_livres(self.c.servico))
        self.assertEqual(livres, [self.c.h1, self.c.h2, self.c.h3])

    def test_esconde_bloqueado_ocupado_passado_e_curto(self):
        self.c.h1.bloqueado = True
        self.c.h1.save()
        regras.solicitar(usuario=self.c.paciente, paciente=self.c.paciente, servico=self.c.servico, horario=self.c.h2)
        criar_horario(self.c.prof, dias=-1, hora=9)                 # já passou
        criar_horario(self.c.prof, dias=4, hora=9, duracao=15)      # mais curto que o serviço (30 min)
        self.assertEqual(list(regras.horarios_livres(self.c.servico)), [self.c.h3])

    def test_horario_volta_a_ficar_livre_depois_de_cancelado(self):
        ag = regras.solicitar(usuario=self.c.paciente, paciente=self.c.paciente, servico=self.c.servico, horario=self.c.h1)
        self.assertNotIn(self.c.h1, regras.horarios_livres(self.c.servico))
        regras.cancelar(self.c.paciente, ag)
        self.assertIn(self.c.h1, regras.horarios_livres(self.c.servico))

    def test_profissional_inativo_ou_de_fora_do_servico_nao_aparece(self):
        outro = criar_profissional(self.c.clinica, nome="Dr. Fora", esp=self.c.esp)
        criar_horario(outro, dias=5, hora=9)
        self.c.prof.ativo = False
        self.c.prof.save()
        self.assertEqual(list(regras.horarios_livres(self.c.servico)), [])

    def test_sem_conflito_com_esconde_horarios_que_batem_com_outra_consulta(self):
        esp2 = especialidade("Odontologia")
        outra = criar_clinica(email="outra@teste.com", nome="Outra")
        prof2 = criar_profissional(outra, esp=esp2)
        serv2 = criar_servico(outra, [prof2], esp=esp2)
        h_outra = criar_horario(prof2, dias=2, hora=9, minuto=15)  # bate com h1 (9:00-9:30)
        regras.solicitar(usuario=self.c.paciente, paciente=self.c.paciente, servico=serv2, horario=h_outra)
        filtrados = regras.sem_conflito_com(regras.horarios_livres(self.c.servico), self.c.paciente)
        self.assertNotIn(self.c.h1, filtrados)
        self.assertIn(self.c.h2, filtrados)


class SolicitarTests(TestCase):
    def setUp(self):
        self.c = Cenario()

    def pedir(self, horario=None, usuario=None, paciente=None, servico=None):
        return regras.solicitar(
            usuario=usuario or self.c.paciente, paciente=paciente or self.c.paciente,
            servico=servico or self.c.servico, horario=horario or self.c.h1,
        )

    def test_pedido_comeca_como_solicitado_com_historico_e_aviso_para_clinica(self):
        ag = self.pedir()
        self.assertEqual(ag.status, S.SOLICITADO)
        self.assertEqual(ag.criado_por, self.c.paciente)
        self.assertEqual(HistoricoAgendamento.objects.filter(agendamento=ag).count(), 1)
        self.assertTrue(Notificacao.objects.filter(usuario=self.c.clinica.responsavel, agendamento=ag).exists())
        self.assertFalse(Notificacao.objects.filter(usuario=self.c.paciente).exists())  # quem pediu não se avisa
        self.assertTrue(Notificacao.objects.filter(usuario=self.c.familiar).exists())   # familiar autorizado é avisado

    def test_mesmo_horario_nao_pode_ser_pedido_duas_vezes(self):
        self.pedir()
        outro = criar_paciente("outro@teste.com", "Outro Paciente")
        with self.assertRaises(regras.RegraDeAgendamento):
            self.pedir(usuario=outro, paciente=outro)

    def test_banco_de_dados_tambem_impede_dois_agendamentos_ativos_no_mesmo_horario(self):
        self.pedir()
        outro = criar_paciente("outro@teste.com", "Outro Paciente")
        with self.assertRaises(IntegrityError), transaction.atomic():
            Agendamento.objects.create(paciente=outro, horario=self.c.h1, servico=self.c.servico)

    def test_paciente_nao_pode_ter_duas_consultas_no_mesmo_horario_em_clinicas_diferentes(self):
        self.pedir()
        esp2 = especialidade("Odontologia")
        outra = criar_clinica(email="outra@teste.com", nome="Outra")
        prof2 = criar_profissional(outra, esp=esp2)
        serv2 = criar_servico(outra, [prof2], esp=esp2)
        h_igual = criar_horario(prof2, dias=2, hora=9)
        with self.assertRaisesMessage(regras.RegraDeAgendamento, "já tem uma consulta nesse mesmo horário"):
            self.pedir(horario=h_igual, servico=serv2)

    def test_horario_bloqueado_passado_ou_curto_e_recusado(self):
        bloqueado = criar_horario(self.c.prof, dias=5, hora=9, bloqueado=True)
        passado = criar_horario(self.c.prof, dias=-1, hora=9)
        curto = criar_horario(self.c.prof, dias=5, hora=11, duracao=15)
        for horario in (bloqueado, passado, curto):
            with self.assertRaises(regras.RegraDeAgendamento):
                self.pedir(horario=horario)

    def test_horario_de_profissional_que_nao_faz_o_servico_e_recusado(self):
        outro = criar_profissional(self.c.clinica, nome="Dr. Outro", esp=self.c.esp)
        h_outro = criar_horario(outro, dias=5, hora=9)
        with self.assertRaisesMessage(regras.RegraDeAgendamento, "não pertence a este serviço"):
            self.pedir(horario=h_outro)

    def test_clinica_nao_aprovada_nao_recebe_pedidos(self):
        self.c.clinica.aprovada = False
        self.c.clinica.save()
        with self.assertRaises(regras.RegraDeAgendamento):
            self.pedir()

    def test_conta_de_clinica_nao_marca_consulta(self):
        with self.assertRaises(regras.RegraDeAgendamento):
            self.pedir(usuario=self.c.clinica.responsavel)

    def test_limite_de_consultas_ativas(self):
        for i in range(regras.LIMITE_CONSULTAS_ATIVAS):
            self.pedir(horario=criar_horario(self.c.prof, dias=10 + i, hora=9))
        with self.assertRaisesMessage(regras.RegraDeAgendamento, "Cancele alguma"):
            self.pedir(horario=criar_horario(self.c.prof, dias=30, hora=9))

    def test_familiar_com_permissao_marca_e_paciente_e_avisado(self):
        ag = self.pedir(usuario=self.c.familiar)
        self.assertEqual(ag.paciente, self.c.paciente)
        self.assertEqual(ag.criado_por, self.c.familiar)
        aviso = Notificacao.objects.get(usuario=self.c.paciente)
        self.assertIn("Sua consulta", aviso.texto)
        self.assertIn(self.c.familiar.nome, aviso.texto)

    def test_familiar_sem_permissao_de_marcar_e_recusado(self):
        self.c.autorizacao.pode_agendar = False
        self.c.autorizacao.save()
        with self.assertRaisesMessage(regras.RegraDeAgendamento, "não tem autorização"):
            self.pedir(usuario=self.c.familiar)

    def test_familiar_sem_autorizacao_e_recusado(self):
        estranho = criar_familiar("estranho@teste.com", "Estranho")
        with self.assertRaises(regras.RegraDeAgendamento):
            self.pedir(usuario=estranho)


class MudancasDeStatusTests(TestCase):
    def setUp(self):
        self.c = Cenario()
        self.clinica = self.c.clinica.responsavel
        self.ag = regras.solicitar(
            usuario=self.c.paciente, paciente=self.c.paciente, servico=self.c.servico, horario=self.c.h1,
        )

    def test_clinica_confirma_e_paciente_e_familiar_sao_avisados(self):
        regras.confirmar(self.clinica, self.ag, "Traga um documento.")
        self.ag.refresh_from_db()
        self.assertEqual(self.ag.status, S.CONFIRMADO)
        self.assertEqual(self.ag.mensagem_clinica, "Traga um documento.")
        self.assertTrue(Notificacao.objects.filter(usuario=self.c.paciente, texto__contains="confirmada").exists())
        self.assertTrue(Notificacao.objects.filter(usuario=self.c.familiar, texto__contains="A consulta de Maria").exists())

    def test_paciente_nao_confirma_e_outra_clinica_tambem_nao(self):
        outra = criar_clinica(email="outra@teste.com", nome="Outra")
        for pessoa in (self.c.paciente, outra.responsavel):
            with self.assertRaises(regras.RegraDeAgendamento):
                regras.confirmar(pessoa, self.ag)

    def test_recusar_libera_o_horario(self):
        regras.recusar(self.clinica, self.ag, "Profissional de férias.")
        self.assertIn(self.c.h1, regras.horarios_livres(self.c.servico))

    def test_paciente_cancela_e_clinica_e_avisada(self):
        regras.cancelar(self.c.paciente, self.ag, "Imprevisto")
        self.ag.refresh_from_db()
        self.assertEqual(self.ag.status, S.CANCELADO)
        self.assertTrue(Notificacao.objects.filter(usuario=self.clinica, texto__contains="cancelou").exists())

    def test_clinica_cancela_com_motivo(self):
        regras.cancelar(self.clinica, self.ag, "Falta de energia")
        self.ag.refresh_from_db()
        self.assertEqual(self.ag.mensagem_clinica, "Falta de energia")
        self.assertTrue(Notificacao.objects.filter(usuario=self.c.paciente, texto__contains="cancelada pela clínica").exists())

    def test_familiar_que_so_ve_nao_pode_cancelar(self):
        self.c.autorizacao.pode_cancelar = False
        self.c.autorizacao.save()
        self.assertEqual(regras.acoes_permitidas(self.c.familiar, self.ag), set())
        with self.assertRaises(regras.RegraDeAgendamento):
            regras.cancelar(self.c.familiar, self.ag)

    def test_consulta_que_ja_passou_nao_pode_ser_cancelada(self):
        Agendamento.objects.filter(pk=self.ag.pk).update(status=S.CONFIRMADO)
        self.c.h1.inicio = timezone.now() - timedelta(hours=2)
        self.c.h1.fim = self.c.h1.inicio + timedelta(minutes=30)
        self.c.h1.save()
        self.ag.refresh_from_db()
        self.assertNotIn("cancelar", regras.acoes_permitidas(self.c.paciente, self.ag))
        self.assertIn("concluir", regras.acoes_permitidas(self.clinica, self.ag))
        regras.concluir(self.clinica, self.ag)
        self.ag.refresh_from_db()
        self.assertEqual(self.ag.status, S.CONCLUIDO)

    def test_nao_conclui_antes_do_horario(self):
        regras.confirmar(self.clinica, self.ag)
        with self.assertRaises(regras.RegraDeAgendamento):
            regras.concluir(self.clinica, self.ag)

    def test_remarcar_troca_o_horario_e_guarda_a_ligacao(self):
        novo = regras.remarcar(self.c.paciente, self.ag, self.c.h3)
        self.ag.refresh_from_db()
        self.assertEqual(self.ag.status, S.REMARCADO)
        self.assertEqual(novo.status, S.SOLICITADO)
        self.assertEqual(novo.horario, self.c.h3)
        self.assertEqual(novo.remarcado_de, self.ag)
        self.assertIn(self.c.h1, regras.horarios_livres(self.c.servico))

    def test_remarcar_para_horario_ocupado_desfaz_tudo(self):
        outro = criar_paciente("outro@teste.com", "Outro")
        regras.solicitar(usuario=outro, paciente=outro, servico=self.c.servico, horario=self.c.h3)
        with self.assertRaises(regras.RegraDeAgendamento):
            regras.remarcar(self.c.paciente, self.ag, self.c.h3)
        self.ag.refresh_from_db()
        self.assertEqual(self.ag.status, S.SOLICITADO)  # nada mudou

    def test_status_para_exibir_de_pedido_vencido(self):
        self.c.h1.inicio = timezone.now() - timedelta(days=1)
        self.c.h1.fim = self.c.h1.inicio + timedelta(minutes=30)
        self.c.h1.save()
        self.ag.refresh_from_db()
        self.assertEqual(self.ag.status_para_exibir(), "Sem resposta da clínica")


class PaginasDeConsultasTests(TestCase):
    def setUp(self):
        self.c = Cenario()
        self.ag = regras.solicitar(
            usuario=self.c.paciente, paciente=self.c.paciente, servico=self.c.servico, horario=self.c.h1,
        )

    def entrar(self, usuario):
        self.client.login(email=usuario.email, password=SENHA)

    def test_escolher_horario_e_publico(self):
        resposta = self.client.get(reverse("agendamentos:escolher_horario", args=[self.c.servico.pk]))
        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, reverse("agendamentos:confirmar", args=[self.c.servico.pk, self.c.h2.pk]))
        self.assertNotContains(resposta, reverse("agendamentos:confirmar", args=[self.c.servico.pk, self.c.h1.pk]))

    def test_confirmar_pedido_exige_login(self):
        url = reverse("agendamentos:confirmar", args=[self.c.servico.pk, self.c.h2.pk])
        resposta = self.client.get(url)
        self.assertRedirects(resposta, f"{reverse('usuarios:entrar')}?next={url}")

    def test_paciente_faz_pedido_pela_pagina(self):
        self.entrar(self.c.paciente)
        url = reverse("agendamentos:confirmar", args=[self.c.servico.pk, self.c.h2.pk])
        self.assertContains(self.client.get(url), "Confira antes de enviar")
        resposta = self.client.post(url, {"paciente": self.c.paciente.pk, "observacao": "Vou de cadeira de rodas"})
        novo = Agendamento.objects.get(horario=self.c.h2)
        self.assertRedirects(resposta, reverse("agendamentos:detalhe", args=[novo.pk]))
        self.assertEqual(novo.observacao, "Vou de cadeira de rodas")

    def test_paciente_nao_pode_marcar_em_nome_de_outro(self):
        outro = criar_paciente("outro@teste.com", "Outro")
        self.entrar(self.c.paciente)
        url = reverse("agendamentos:confirmar", args=[self.c.servico.pk, self.c.h2.pk])
        resposta = self.client.post(url, {"paciente": outro.pk})
        self.assertEqual(resposta.status_code, 200)  # formulário recusa a opção inválida
        self.assertFalse(Agendamento.objects.filter(horario=self.c.h2).exists())

    def test_pedido_vindo_da_assistente_volta_para_a_assistente(self):
        self.entrar(self.c.paciente)
        url = reverse("agendamentos:confirmar", args=[self.c.servico.pk, self.c.h2.pk])
        resposta = self.client.post(url, {"paciente": self.c.paciente.pk, "origem": "assistente"})
        novo = Agendamento.objects.get(horario=self.c.h2)
        self.assertRedirects(resposta, f"{reverse('assistente:conversa')}?passo=pronto&agendamento={novo.pk}")

    def test_outro_paciente_nao_ve_a_consulta(self):
        outro = criar_paciente("outro@teste.com", "Outro")
        self.entrar(outro)
        self.assertEqual(self.client.get(reverse("agendamentos:detalhe", args=[self.ag.pk])).status_code, 404)

    def test_outra_clinica_nao_ve_a_consulta(self):
        outra = criar_clinica(email="outra@teste.com", nome="Outra")
        self.entrar(outra.responsavel)
        self.assertEqual(self.client.get(reverse("agendamentos:detalhe", args=[self.ag.pk])).status_code, 404)

    def test_familiar_autorizado_ve_e_revogado_deixa_de_ver(self):
        self.entrar(self.c.familiar)
        url = reverse("agendamentos:detalhe", args=[self.ag.pk])
        self.assertEqual(self.client.get(url).status_code, 200)
        self.c.autorizacao.status = "revogada"
        self.c.autorizacao.save()
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_lista_mostra_so_as_consultas_da_pessoa(self):
        outro = criar_paciente("outro@teste.com", "Outro Paciente")
        regras.solicitar(usuario=outro, paciente=outro, servico=self.c.servico, horario=self.c.h3)
        self.entrar(self.c.paciente)
        resposta = self.client.get(reverse("agendamentos:lista"))
        self.assertEqual(list(resposta.context["pagina"]), [self.ag])

    def test_clinica_confirma_pela_pagina(self):
        self.entrar(self.c.clinica.responsavel)
        resposta = self.client.post(
            reverse("agendamentos:acao_da_clinica", args=[self.ag.pk, "confirmar"]), {"mensagem": "Até lá!"},
        )
        self.assertRedirects(resposta, reverse("agendamentos:detalhe", args=[self.ag.pk]))
        self.ag.refresh_from_db()
        self.assertEqual(self.ag.status, S.CONFIRMADO)

    def test_paciente_nao_consegue_usar_acao_da_clinica(self):
        self.entrar(self.c.paciente)
        self.client.post(reverse("agendamentos:acao_da_clinica", args=[self.ag.pk, "confirmar"]))
        self.ag.refresh_from_db()
        self.assertEqual(self.ag.status, S.SOLICITADO)

    def test_acao_da_clinica_so_aceita_post(self):
        self.entrar(self.c.clinica.responsavel)
        resposta = self.client.get(reverse("agendamentos:acao_da_clinica", args=[self.ag.pk, "confirmar"]))
        self.assertEqual(resposta.status_code, 405)

    def test_cancelar_pede_confirmacao_e_depois_cancela(self):
        self.entrar(self.c.paciente)
        url = reverse("agendamentos:cancelar", args=[self.ag.pk])
        self.assertContains(self.client.get(url), "Cancelar esta consulta?")
        self.ag.refresh_from_db()
        self.assertEqual(self.ag.status, S.SOLICITADO)  # abrir a página não cancela
        self.client.post(url, {"motivo": ""})
        self.ag.refresh_from_db()
        self.assertEqual(self.ag.status, S.CANCELADO)

    def test_remarcar_pela_pagina(self):
        self.entrar(self.c.paciente)
        url = reverse("agendamentos:remarcar", args=[self.ag.pk])
        self.assertContains(self.client.get(f"{url}?horario={self.c.h3.pk}"), "Confirmar a troca?")
        self.client.post(url, {"horario": self.c.h3.pk})
        self.assertTrue(Agendamento.objects.filter(horario=self.c.h3, status=S.SOLICITADO).exists())

    def test_pagina_de_avisos_marca_como_lidos_e_contador_aparece_no_topo(self):
        self.entrar(self.c.clinica.responsavel)
        self.assertEqual(self.client.get(reverse("core:home")).context["avisos_nao_lidos"], 1)
        self.client.get(reverse("avisos"))
        self.assertFalse(Notificacao.objects.filter(usuario=self.c.clinica.responsavel, lida=False).exists())


class AutorizacaoNoAgendamentoTests(TestCase):
    def test_familiar_ve_consultas_de_todos_que_autorizaram(self):
        c = Cenario()
        outro = criar_paciente("pai@teste.com", "Pai Teste")
        autorizar(outro, c.familiar, agendar=False, cancelar=False)
        a1 = regras.solicitar(usuario=c.paciente, paciente=c.paciente, servico=c.servico, horario=c.h1)
        a2 = regras.solicitar(usuario=outro, paciente=outro, servico=c.servico, horario=c.h2)
        self.assertEqual(set(regras.agendamentos_visiveis(c.familiar)), {a1, a2})
        self.assertEqual(list(regras.pacientes_que_posso_agendar(c.familiar)), [c.paciente])
