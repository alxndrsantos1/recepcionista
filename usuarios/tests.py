"""
Testes automáticos das contas. Rode com:  python manage.py test

Cada função que começa com "test_" verifica uma regra. Se alguma regra for
quebrada no futuro, o teste avisa antes que o problema chegue à banca.
"""
import json

from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from agendamentos import regras
from agendamentos.models import Agendamento, Notificacao
from core.fabrica_testes import SENHA, Cenario, criar_clinica, criar_familiar, criar_paciente
from core.validadores import validar_nome_pessoa, validar_telefone

from .models import Autorizacao, Usuario


class UsuarioModeloTests(TestCase):
    def test_email_e_salvo_em_minusculas(self):
        usuario = Usuario.objects.create_user(email="Maria@Exemplo.COM", password="SenhaForte#2026", nome="Maria Souza")
        self.assertEqual(usuario.email, "maria@exemplo.com")

    def test_senha_nao_e_guardada_como_texto(self):
        usuario = Usuario.objects.create_user(email="joao@exemplo.com", password="SenhaForte#2026", nome="João")
        self.assertNotEqual(usuario.password, "SenhaForte#2026")
        self.assertTrue(usuario.check_password("SenhaForte#2026"))

    def test_conta_nova_e_de_paciente(self):
        usuario = Usuario.objects.create_user(email="ana@exemplo.com", password="SenhaForte#2026", nome="Ana Lima")
        self.assertTrue(usuario.eh_paciente)
        self.assertEqual(usuario.get_short_name(), "Ana")

    def test_login_ignora_maiusculas_no_email(self):
        Usuario.objects.create_user(email="rosa@exemplo.com", password="SenhaForte#2026", nome="Rosa")
        self.assertTrue(self.client.login(email="ROSA@exemplo.com", password="SenhaForte#2026"))


class ValidadoresTests(TestCase):
    def test_telefones_validos(self):
        for numero in ("(11) 91234-5678", "11912345678", "11 3333-4444", "+55 11 91234-5678", ""):
            validar_telefone(numero)  # não pode levantar erro

    def test_telefones_invalidos(self):
        for numero in ("123", "91234-5678", "(01) 91234-5678", "1234567890123"):
            with self.assertRaises(ValidationError, msg=numero):
                validar_telefone(numero)

    def test_nome_com_simbolos_e_recusado(self):
        validar_nome_pessoa("Maria D'Ávila-Souza")
        for nome in ("<script>", "a", "Ana {teste}"):
            with self.assertRaises(ValidationError, msg=nome):
                validar_nome_pessoa(nome)


class CadastroTests(TestCase):
    def dados_validos(self, **mudancas):
        dados = {
            "nome": "Carlos Pereira",
            "email": "carlos@exemplo.com",
            "telefone": "",
            "password1": "Girassol-azul-77",
            "password2": "Girassol-azul-77",
            "aceite_termos": "on",
        }
        dados.update(mudancas)
        return dados

    def test_cadastro_cria_paciente_e_registra_consentimento(self):
        resposta = self.client.post(reverse("usuarios:cadastro"), self.dados_validos())
        self.assertRedirects(resposta, reverse("core:painel"))
        usuario = Usuario.objects.get(email="carlos@exemplo.com")
        self.assertEqual(usuario.tipo, Usuario.Tipo.PACIENTE)
        self.assertIsNotNone(usuario.termos_aceitos_em)

    def test_cadastro_exige_aceite_da_politica(self):
        dados = self.dados_validos()
        del dados["aceite_termos"]
        resposta = self.client.post(reverse("usuarios:cadastro"), dados)
        self.assertEqual(resposta.status_code, 200)
        self.assertFalse(Usuario.objects.filter(email="carlos@exemplo.com").exists())

    def test_cadastro_recusa_email_repetido(self):
        Usuario.objects.create_user(email="carlos@exemplo.com", password="SenhaForte#2026", nome="Outro")
        resposta = self.client.post(reverse("usuarios:cadastro"), self.dados_validos(email="CARLOS@exemplo.com"))
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(Usuario.objects.filter(email="carlos@exemplo.com").count(), 1)

    def test_cadastro_de_familiar_vai_para_a_pagina_de_familiares(self):
        resposta = self.client.post(reverse("usuarios:cadastro"), self.dados_validos(tipo="familiar"))
        self.assertRedirects(resposta, reverse("usuarios:familiares"))
        self.assertEqual(Usuario.objects.get(email="carlos@exemplo.com").tipo, Usuario.Tipo.FAMILIAR)

    def test_ninguem_vira_clinica_ou_admin_pelo_cadastro(self):
        for tipo in ("clinica", "admin"):
            self.client.post(reverse("usuarios:cadastro"), self.dados_validos(tipo=tipo, email=f"{tipo}@x.com"))
            self.assertFalse(Usuario.objects.filter(email=f"{tipo}@x.com").exists())

    def test_cadastro_volta_para_o_endereco_seguro_de_origem(self):
        resposta = self.client.post(reverse("usuarios:cadastro") + "?next=/assistente/?passo=marcar", self.dados_validos())
        self.assertRedirects(resposta, "/assistente/?passo=marcar")

    def test_cadastro_ignora_endereco_de_outro_site(self):
        resposta = self.client.post(
            reverse("usuarios:cadastro"), {**self.dados_validos(), "next": "https://site-malicioso.com/"},
        )
        self.assertRedirects(resposta, reverse("core:painel"))

    def test_telefone_invalido_e_recusado(self):
        resposta = self.client.post(reverse("usuarios:cadastro"), self.dados_validos(telefone="123"))
        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, "Digite o telefone com DDD")


class LoginComLimiteTests(TestCase):
    def setUp(self):
        cache.clear()
        criar_paciente("rosa@teste.com", "Rosa")

    def tentar(self, senha, email="rosa@teste.com"):
        return self.client.post(reverse("usuarios:entrar"), {"username": email, "password": senha})

    def test_bloqueia_depois_de_cinco_erros_mesmo_com_a_senha_certa(self):
        for _ in range(5):
            self.tentar("errada")
        resposta = self.tentar(SENHA)
        self.assertContains(resposta, "pausado")
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_outro_email_continua_funcionando(self):
        criar_paciente("jose@teste.com", "José")
        for _ in range(5):
            self.tentar("errada")
        resposta = self.tentar(SENHA, email="jose@teste.com")
        self.assertRedirects(resposta, reverse("core:painel"))

    def test_acertar_antes_do_limite_zera_o_contador(self):
        for _ in range(4):
            self.tentar("errada")
        self.assertRedirects(self.tentar(SENHA), reverse("core:painel"))


class MeusDadosTests(TestCase):
    def setUp(self):
        self.c = Cenario()
        self.client.login(email=self.c.paciente.email, password=SENHA)

    def test_corrigir_dados(self):
        self.client.post(reverse("usuarios:meus_dados"), {
            "nome": "Maria  Nova   Silva", "email": "maria.nova@teste.com", "telefone": "(11) 98888-7777",
            "personalidade": "objetiva",
        })
        self.c.paciente.refresh_from_db()
        self.assertEqual(self.c.paciente.nome, "Maria Nova Silva")
        self.assertEqual(self.c.paciente.personalidade, "objetiva")

    def test_nao_pode_usar_email_de_outra_conta(self):
        resposta = self.client.post(reverse("usuarios:meus_dados"), {
            "nome": "Maria", "email": self.c.familiar.email.upper(), "telefone": "", "personalidade": "acolhedora",
        })
        self.assertContains(resposta, "já é usado por outra conta")

    def test_baixar_dados_em_json(self):
        regras.solicitar(usuario=self.c.paciente, paciente=self.c.paciente, servico=self.c.servico, horario=self.c.h1)
        resposta = self.client.get(reverse("usuarios:baixar_dados"))
        self.assertIn("attachment", resposta["Content-Disposition"])
        dados = json.loads(resposta.content)
        self.assertEqual(dados["conta"]["email"], self.c.paciente.email)
        self.assertEqual(len(dados["consultas"]), 1)
        self.assertEqual(dados["familiares_autorizados"][0]["familiar"], self.c.familiar.nome)

    def test_trocar_senha_mantem_a_pessoa_logada(self):
        resposta = self.client.post(reverse("usuarios:trocar_senha"), {
            "old_password": SENHA, "new_password1": "Outra-senha-forte-99", "new_password2": "Outra-senha-forte-99",
        })
        self.assertRedirects(resposta, reverse("usuarios:meus_dados"))
        self.assertEqual(self.client.get(reverse("core:painel")).status_code, 200)

    def test_apagar_conta_exige_senha(self):
        self.client.post(reverse("usuarios:excluir_conta"), {"senha": "errada", "entendo": "on"})
        self.assertTrue(Usuario.objects.filter(pk=self.c.paciente.pk).exists())

    def test_apagar_conta_remove_dados_avisa_clinica_e_libera_horario(self):
        regras.solicitar(usuario=self.c.paciente, paciente=self.c.paciente, servico=self.c.servico, horario=self.c.h1)
        resposta = self.client.post(reverse("usuarios:excluir_conta"), {"senha": SENHA, "entendo": "on"})
        self.assertRedirects(resposta, reverse("core:home"))
        self.assertFalse(Usuario.objects.filter(pk=self.c.paciente.pk).exists())
        self.assertFalse(Agendamento.objects.exists())
        self.assertFalse(Autorizacao.objects.exists())
        self.assertTrue(Notificacao.objects.filter(usuario=self.c.clinica.responsavel, texto__contains="apagou a conta").exists())
        self.assertIn(self.c.h1, regras.horarios_livres(self.c.servico))

    def test_clinica_nao_apaga_a_conta_pela_tela(self):
        self.client.login(email=self.c.clinica.responsavel.email, password=SENHA)
        resposta = self.client.post(reverse("usuarios:excluir_conta"), {"senha": SENHA, "entendo": "on"})
        self.assertRedirects(resposta, reverse("usuarios:meus_dados"))
        self.assertTrue(Usuario.objects.filter(pk=self.c.clinica.responsavel_id).exists())


class FamiliaresTests(TestCase):
    def setUp(self):
        self.paciente = criar_paciente("vovo@teste.com", "Dona Rosa")
        self.familiar = criar_familiar("neta@teste.com", "Neta Teste")

    def entrar(self, usuario):
        self.client.logout()
        self.client.login(email=usuario.email, password=SENHA)

    def pedir(self, email="vovo@teste.com"):
        self.entrar(self.familiar)
        return self.client.post(reverse("usuarios:pedir_acesso"), {"email_paciente": email, "parentesco": "neto"})

    def test_familiar_pede_e_paciente_recebe_aviso(self):
        self.pedir()
        aut = Autorizacao.objects.get()
        self.assertEqual(aut.status, Autorizacao.Status.PENDENTE)
        self.assertTrue(Notificacao.objects.filter(usuario=self.paciente, texto__contains="pediu para acompanhar").exists())

    def test_pedido_para_email_sem_conta_de_paciente_nao_cria_nada(self):
        criar_familiar("outro@teste.com", "Outro Familiar")
        self.pedir("ninguem@teste.com")
        self.pedir("outro@teste.com")  # é familiar, não paciente
        self.assertFalse(Autorizacao.objects.exists())

    def test_pedido_repetido_nao_duplica(self):
        self.pedir()
        self.pedir()
        self.assertEqual(Autorizacao.objects.count(), 1)

    def test_paciente_autoriza_escolhendo_permissoes(self):
        self.pedir()
        aut = Autorizacao.objects.get()
        self.entrar(self.paciente)
        self.client.post(reverse("usuarios:responder_pedido", args=[aut.pk]),
                         {"decisao": "autorizar", f"p{aut.pk}-pode_agendar": "on"})
        aut.refresh_from_db()
        self.assertEqual(aut.status, Autorizacao.Status.ATIVA)
        self.assertTrue(aut.pode_agendar)
        self.assertFalse(aut.pode_cancelar)
        self.assertIsNotNone(aut.respondida_em)

    def test_paciente_recusa(self):
        self.pedir()
        aut = Autorizacao.objects.get()
        self.entrar(self.paciente)
        self.client.post(reverse("usuarios:responder_pedido", args=[aut.pk]), {"decisao": "recusar"})
        aut.refresh_from_db()
        self.assertEqual(aut.status, Autorizacao.Status.RECUSADA)

    def test_outra_pessoa_nao_responde_pedido_alheio(self):
        self.pedir()
        aut = Autorizacao.objects.get()
        intruso = criar_paciente("intruso@teste.com", "Intruso")
        self.entrar(intruso)
        resposta = self.client.post(reverse("usuarios:responder_pedido", args=[aut.pk]), {"decisao": "autorizar"})
        self.assertEqual(resposta.status_code, 404)

    def test_paciente_muda_permissoes_e_depois_retira(self):
        aut = Autorizacao.objects.create(paciente=self.paciente, familiar=self.familiar, parentesco="neto",
                                         status="ativa", pode_agendar=True, pode_cancelar=True)
        self.entrar(self.paciente)
        self.client.post(reverse("usuarios:alterar_permissoes", args=[aut.pk]), {f"a{aut.pk}-pode_agendar": "on"})
        aut.refresh_from_db()
        self.assertFalse(aut.pode_cancelar)
        self.client.post(reverse("usuarios:encerrar_autorizacao", args=[aut.pk]))
        aut.refresh_from_db()
        self.assertEqual(aut.status, Autorizacao.Status.REVOGADA)
        self.assertIsNotNone(aut.encerrada_em)

    def test_familiar_pode_deixar_de_acompanhar(self):
        aut = Autorizacao.objects.create(paciente=self.paciente, familiar=self.familiar, parentesco="neto", status="ativa")
        self.entrar(self.familiar)
        self.client.post(reverse("usuarios:encerrar_autorizacao", args=[aut.pk]))
        aut.refresh_from_db()
        self.assertEqual(aut.status, Autorizacao.Status.REVOGADA)

    def test_paginas_de_familiares_e_bloqueio_para_clinica(self):
        self.entrar(self.paciente)
        self.assertContains(self.client.get(reverse("usuarios:familiares")), "Familiares que me ajudam")
        self.entrar(self.familiar)
        self.assertContains(self.client.get(reverse("usuarios:familiares")), "Pessoas que eu acompanho")
        clinica = criar_clinica()
        self.entrar(clinica.responsavel)
        self.assertEqual(self.client.get(reverse("usuarios:familiares")).status_code, 403)

    def test_paciente_nao_pede_acesso(self):
        self.entrar(self.paciente)
        resposta = self.client.post(reverse("usuarios:pedir_acesso"), {"email_paciente": "x@x.com", "parentesco": "neto"})
        self.assertEqual(resposta.status_code, 403)
