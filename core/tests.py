from io import StringIO

from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from agendamentos.models import Agendamento
from clinicas.models import Clinica, Horario
from core.fabrica_testes import SENHA, Cenario, criar_usuario
from core.templatetags.ui import reais
from usuarios.models import Usuario


class PaginasGeraisTests(TestCase):
    def test_pagina_inicial_abre(self):
        resposta = self.client.get(reverse("core:home"))
        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, "A Recepcionista")

    def test_botoes_da_pagina_inicial_levam_para_paginas_reais(self):
        resposta = self.client.get(reverse("core:home"))
        self.assertContains(resposta, f'{reverse("assistente:conversa")}?passo=marcar')
        self.assertContains(resposta, reverse("agendamentos:lista"))
        self.assertContains(resposta, reverse("clinicas:cadastrar"))

    def test_privacidade_e_acessibilidade_abrem(self):
        self.assertEqual(self.client.get(reverse("core:privacidade")).status_code, 200)
        self.assertEqual(self.client.get(reverse("core:acessibilidade")).status_code, 200)

    def test_painel_exige_login(self):
        resposta = self.client.get(reverse("core:painel"))
        self.assertRedirects(resposta, f"{reverse('usuarios:entrar')}?next={reverse('core:painel')}")

    def test_painel_mostra_o_primeiro_nome(self):
        Usuario.objects.create_user(email="lucia@exemplo.com", password="SenhaForte#2026", nome="Lúcia Ramos")
        self.client.login(email="lucia@exemplo.com", password="SenhaForte#2026")
        resposta = self.client.get(reverse("core:painel"))
        self.assertContains(resposta, "Lúcia")

    def test_pagina_inexistente_usa_a_pagina_404_amigavel(self):
        resposta = self.client.get("/nao-existe/")
        self.assertEqual(resposta.status_code, 404)
        self.assertTemplateUsed(resposta, "404.html")


class PainelPorTipoTests(TestCase):
    def setUp(self):
        self.c = Cenario()

    def painel(self, usuario):
        self.client.login(email=usuario.email, password=SENHA)
        return self.client.get(reverse("core:painel"))

    def test_cada_tipo_de_conta_ve_o_seu_painel(self):
        admin = criar_usuario("admin@teste.com", Usuario.Tipo.ADMIN, "Admin Teste", is_staff=True, is_superuser=True)
        casos = [
            (self.c.paciente, "core/painel_paciente.html"),
            (self.c.familiar, "core/painel_familiar.html"),
            (self.c.clinica.responsavel, "core/painel_clinica.html"),
            (admin, "core/painel_admin.html"),
        ]
        for usuario, modelo in casos:
            self.client.logout()
            self.assertTemplateUsed(self.painel(usuario), modelo)

    def test_paciente_ve_pedido_de_familiar_no_painel(self):
        self.c.autorizacao.status = "pendente"
        self.c.autorizacao.save()
        self.assertContains(self.painel(self.c.paciente), "pediu para acompanhar suas consultas")

    def test_clinica_nova_ve_primeiros_passos(self):
        nova = Clinica.objects.create(
            responsavel=criar_usuario("nova@teste.com", Usuario.Tipo.CLINICA, "Nova Dona"),
            nome="Clínica Nova", telefone="(11) 3333-0001", endereco="Rua C", bairro="B", cidade="C",
        )
        resposta = self.painel(nova.responsavel)
        self.assertContains(resposta, "Primeiros passos")
        self.assertContains(resposta, "aguardando aprovação")


class SegurancaTests(TestCase):
    def test_cabecalhos_de_seguranca(self):
        resposta = self.client.get(reverse("core:home"))
        self.assertIn("script-src 'self'", resposta["Content-Security-Policy"])
        self.assertIn("frame-ancestors 'none'", resposta["Content-Security-Policy"])
        self.assertIn("camera=()", resposta["Permissions-Policy"])
        self.assertEqual(resposta["X-Frame-Options"], "DENY")
        self.assertEqual(resposta["X-Content-Type-Options"], "nosniff")

    def test_admin_fica_fora_da_csp(self):
        resposta = self.client.get("/admin/login/")
        self.assertNotIn("Content-Security-Policy", resposta)

    def test_paginas_nao_tem_script_dentro_do_html(self):
        """A CSP só funciona se não houver <script> escrito dentro das páginas."""
        resposta = self.client.get(reverse("assistente:conversa"))
        html = resposta.content.decode()
        self.assertNotIn("<script>", html)
        self.assertNotIn("onclick=", html)

    def test_nome_com_html_aparece_como_texto(self):
        Usuario.objects.create_user(email="xss@teste.com", password=SENHA, nome="Ana Lima")
        Usuario.objects.filter(email="xss@teste.com").update(nome="<b>Ana</b>")
        self.client.login(email="xss@teste.com", password=SENHA)
        resposta = self.client.get(reverse("core:painel"))
        self.assertContains(resposta, "&lt;b&gt;Ana&lt;/b&gt;")
        self.assertNotContains(resposta, "<b>Ana</b>")

    def test_sair_so_por_post(self):
        Usuario.objects.create_user(email="s@teste.com", password=SENHA, nome="Saulo")
        self.client.login(email="s@teste.com", password=SENHA)
        self.assertEqual(self.client.get(reverse("usuarios:sair")).status_code, 405)


class FiltrosTests(TestCase):
    def test_reais(self):
        self.assertEqual(reais(150), "R$ 150,00")
        self.assertEqual(reais(1234.5), "R$ 1.234,50")
        self.assertEqual(reais(None), "Valor informado pela clínica")

    def test_campo_com_erro_fica_ligado_a_mensagem(self):
        resposta = self.client.post(reverse("usuarios:cadastro"), {"nome": "", "email": "x"})
        html = resposta.content.decode()
        self.assertIn('aria-invalid="true"', html)
        self.assertIn('id="id_email_erro"', html)
        self.assertIn("id_email_erro", html.split('name="email"')[1].split(">")[0])


class PopularDemoTests(TestCase):
    def test_comando_cria_dados_e_nao_duplica(self):
        call_command("popular_demo", stdout=StringIO())
        totais = (Usuario.objects.count(), Clinica.objects.count(), Horario.objects.count(), Agendamento.objects.count())
        self.assertGreater(totais[2], 100)
        self.assertEqual(totais[3], 5)
        call_command("popular_demo", stdout=StringIO())
        self.assertEqual(
            (Usuario.objects.count(), Clinica.objects.count(), Horario.objects.count(), Agendamento.objects.count()),
            totais,
        )

    def test_recriar_apaga_e_cria_de_novo(self):
        call_command("popular_demo", stdout=StringIO())
        call_command("popular_demo", "--recriar", stdout=StringIO())
        self.assertEqual(Agendamento.objects.count(), 5)
        self.assertEqual(Clinica.objects.filter(demonstracao=True, aprovada=True).count(), 4)
