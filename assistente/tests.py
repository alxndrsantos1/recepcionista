"""Testes da assistente virtual: entender frases, falar nos quatro jeitos e guiar o pedido."""
from django.test import TestCase
from django.urls import reverse

from agendamentos import regras
from agendamentos.models import Agendamento, Notificacao
from core.fabrica_testes import SENHA, Cenario, especialidade

from . import conversa as c


class EntenderTests(TestCase):
    def setUp(self):
        self.psico = especialidade("Psicologia", "psicolog, terapia")
        self.dente = especialidade("Odontologia", "dentista, dente, odonto")
        self.esps = [self.psico, self.dente]

    def entender(self, texto):
        return c.entender(texto, self.esps)

    def test_normalizar_tira_acentos_e_pontuacao(self):
        self.assertEqual(c.normalizar("  Não CONSIGO, respirar!! "), "nao consigo respirar")

    def test_emergencia_vem_antes_de_tudo(self):
        self.assertEqual(self.entender("estou com DOR NO PEITO")[0], "emergencia")
        self.assertEqual(self.entender("quero marcar consulta, falta de ar")[0], "emergencia")

    def test_sofrimento_emocional_orienta_cvv(self):
        self.assertEqual(self.entender("eu quero morrer")[0], "sofrimento")

    def test_reconhece_especialidade_por_palavra_chave(self):
        self.assertEqual(self.entender("preciso de um dentista"), ("especialidade", self.dente))
        self.assertEqual(self.entender("quero fazer terapia"), ("especialidade", self.psico))

    def test_intencoes_principais(self):
        self.assertEqual(self.entender("quero cancelar")[0], "cancelar")
        self.assertEqual(self.entender("desmarcar a consulta de amanhã")[0], "cancelar")
        self.assertEqual(self.entender("quero ver minhas consultas")[0], "minhas")
        self.assertEqual(self.entender("quero marcar uma consulta")[0], "marcar")
        self.assertEqual(self.entender("quanto custa?")[0], "duvidas")
        self.assertEqual(self.entender("oi")[0], "ola")
        self.assertEqual(self.entender("abacaxi azul")[0], "nao_entendi")
        self.assertEqual(self.entender("")[0], "nao_entendi")

    def test_sintomas_nao_viram_diagnostico(self):
        self.assertEqual(self.entender("estou com febre e tosse")[0], "sintomas")
        self.assertEqual(self.entender("que remédio eu tomo?")[0], "sintomas")

    def test_falar_troca_dados_e_tem_os_quatro_jeitos(self):
        for jeito in c.PERSONALIDADES:
            frase = c.falar("escolher_servico", jeito, clinica="Clínica X", especialidade="Psicologia")
            self.assertTrue(frase)
            self.assertNotIn("{", frase)
        self.assertEqual(c.falar("o_que_fazer", "inexistente"), c.falar("o_que_fazer", c.PADRAO))

    def test_todas_as_falas_tem_os_quatro_jeitos(self):
        for chave, versoes in c.FALAS.items():
            self.assertEqual(set(versoes), set(c.PERSONALIDADES), chave)


class ConversaTests(TestCase):
    def setUp(self):
        self.c = Cenario()
        self.url = reverse("assistente:conversa")

    def passo(self, **params):
        return self.client.get(self.url, params)

    def test_inicio_mostra_as_opcoes(self):
        resposta = self.passo()
        self.assertContains(resposta, "Quero marcar uma consulta")
        self.assertContains(resposta, "É uma emergência")

    def test_marcar_lista_so_especialidades_com_servico_em_clinica_aprovada(self):
        especialidade("Cardiologia")  # sem nenhum serviço
        resposta = self.passo(passo="marcar")
        self.assertContains(resposta, "Psicologia")
        self.assertNotContains(resposta, "Cardiologia")

    def test_caminho_do_pedido_usa_dados_reais(self):
        r = self.passo(passo="clinicas", especialidade=self.c.esp.pk)
        self.assertContains(r, "Clínica Teste")
        r = self.passo(passo="servicos", especialidade=self.c.esp.pk, clinica=self.c.clinica.pk)
        self.assertContains(r, "Consulta de teste")
        r = self.passo(passo="horario", servico=self.c.servico.pk)
        self.assertContains(r, f"passo=confirmar&amp;servico={self.c.servico.pk}&amp;horario={self.c.h1.pk}")

    def test_confirmar_sem_login_oferece_entrar_e_voltar(self):
        r = self.passo(passo="confirmar", servico=self.c.servico.pk, horario=self.c.h1.pk)
        self.assertContains(r, "Entrar na minha conta")
        self.assertContains(r, "next=")

    def test_confirmar_logado_mostra_formulario_que_envia_o_pedido(self):
        self.client.login(email=self.c.paciente.email, password=SENHA)
        r = self.passo(passo="confirmar", servico=self.c.servico.pk, horario=self.c.h1.pk)
        self.assertContains(r, reverse("agendamentos:confirmar", args=[self.c.servico.pk, self.c.h1.pk]))
        self.assertContains(r, "Enviar o pedido")

    def test_familiar_escolhe_para_quem_e_a_consulta(self):
        self.client.login(email=self.c.familiar.email, password=SENHA)
        r = self.passo(passo="confirmar", servico=self.c.servico.pk, horario=self.c.h1.pk)
        self.assertContains(r, "Para quem é a consulta?")
        self.assertContains(r, self.c.paciente.nome)

    def test_clinica_nao_marca_pela_assistente(self):
        self.client.login(email=self.c.clinica.responsavel.email, password=SENHA)
        r = self.passo(passo="marcar")
        self.assertContains(r, "não marcam consultas")

    def test_horario_ocupado_nao_chega_na_confirmacao(self):
        outro_ag = regras.solicitar(usuario=self.c.paciente, paciente=self.c.paciente, servico=self.c.servico, horario=self.c.h1)
        self.assertTrue(outro_ag.pk)
        r = self.passo(passo="confirmar", servico=self.c.servico.pk, horario=self.c.h1.pk)
        self.assertContains(r, "alguém acabou de reservar")

    def test_minhas_consultas_exige_login_e_depois_lista(self):
        self.assertContains(self.passo(passo="minhas"), "entre na sua conta")
        regras.solicitar(usuario=self.c.paciente, paciente=self.c.paciente, servico=self.c.servico, horario=self.c.h1)
        self.client.login(email=self.c.paciente.email, password=SENHA)
        self.assertContains(self.passo(passo="minhas"), "Consulta de teste")

    def test_pronto_so_mostra_consulta_que_a_pessoa_pode_ver(self):
        ag = regras.solicitar(usuario=self.c.paciente, paciente=self.c.paciente, servico=self.c.servico, horario=self.c.h1)
        r = self.passo(passo="pronto", agendamento=ag.pk)
        self.assertNotContains(r, "Consulta de teste")  # anônimo
        self.client.login(email=self.c.paciente.email, password=SENHA)
        self.assertContains(self.passo(passo="pronto", agendamento=ag.pk), "Consulta de teste")

    def test_duvidas_e_emergencia(self):
        self.assertContains(self.passo(passo="duvida", id="valor"), "não cobra nada")
        self.assertContains(self.passo(passo="emergencia"), "tel:192")

    def test_passo_desconhecido_volta_ao_inicio(self):
        self.assertContains(self.passo(passo="nao-existe"), "Quero marcar uma consulta")

    def test_ids_invalidos_nao_quebram(self):
        self.assertEqual(self.passo(passo="clinicas", especialidade="abc").status_code, 200)
        self.assertEqual(self.passo(passo="confirmar", servico="9999", horario="x").status_code, 200)


class EscreverTests(TestCase):
    def setUp(self):
        self.c = Cenario()
        self.url = reverse("assistente:escrever")

    def test_frase_com_especialidade_leva_para_as_clinicas(self):
        resposta = self.client.post(self.url, {"texto": "Quero marcar com psicólogo"})
        self.assertRedirects(resposta, f"{reverse('assistente:conversa')}?passo=clinicas&especialidade={self.c.esp.pk}")

    def test_emergencia_mostra_telefones(self):
        resposta = self.client.post(self.url, {"texto": "meu pai desmaiou"})
        self.assertContains(resposta, "tel:192")
        self.assertNotContains(resposta, "tel:188")

    def test_sofrimento_mostra_cvv(self):
        self.assertContains(self.client.post(self.url, {"texto": "não aguento mais viver"}), "tel:188")

    def test_nao_entendi_mostra_as_opcoes(self):
        resposta = self.client.post(self.url, {"texto": "xyzxyz"})
        self.assertContains(resposta, "não entendi")
        self.assertContains(resposta, "Quero marcar uma consulta")

    def test_o_texto_nao_e_guardado(self):
        antes = (Agendamento.objects.count(), Notificacao.objects.count())
        self.client.post(self.url, {"texto": "Meu nome é Fulano e tenho diabetes"})
        self.assertEqual((Agendamento.objects.count(), Notificacao.objects.count()), antes)

    def test_escrever_so_aceita_post(self):
        self.assertEqual(self.client.get(self.url).status_code, 405)

    def test_mudar_jeito_guarda_na_conta(self):
        self.client.login(email=self.c.paciente.email, password=SENHA)
        self.client.post(reverse("assistente:mudar_jeito"), {"jeito": "formal", "voltar": "/assistente/?passo=marcar"})
        self.c.paciente.refresh_from_db()
        self.assertEqual(self.c.paciente.personalidade, "formal")
        resposta = self.client.get(reverse("assistente:conversa"), {"passo": "marcar"})
        self.assertContains(resposta, "Por gentileza")

    def test_mudar_jeito_nao_redireciona_para_fora(self):
        resposta = self.client.post(reverse("assistente:mudar_jeito"), {"jeito": "objetiva", "voltar": "https://site-malicioso.com"})
        self.assertRedirects(resposta, reverse("assistente:conversa"))
