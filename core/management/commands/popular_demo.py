"""
Comando que preenche o banco com DADOS FICTÍCIOS para demonstração.

Uso:
    python manage.py popular_demo            (cria ou completa os dados)
    python manage.py popular_demo --recriar  (apaga os dados de demonstração e cria de novo)

O que ele cria:
- 8 especialidades (tipos de atendimento);
- 4 clínicas fictícias, já aprovadas, com profissionais, serviços e horários
  para os próximos 14 dias;
- contas de demonstração: paciente, familiar e uma conta para cada clínica;
- algumas consultas em situações diferentes (aguardando, confirmada,
  realizada e cancelada), para a apresentação ficar realista.

Todas as contas de demonstração usam e-mails terminados em
@arecepcionista.test (o domínio .test é reservado e não existe de verdade).
A senha de todas está em SENHA_DEMO, logo abaixo, e no README.

Pode rodar quantas vezes quiser: o comando não duplica nada.
"""
from datetime import datetime, time, timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from agendamentos import regras
from agendamentos.models import Agendamento, HistoricoAgendamento, Notificacao
from clinicas.agenda import gerar_horarios
from clinicas.models import Clinica, Especialidade, Horario, Profissional, Servico
from usuarios.models import Autorizacao, Usuario

DOMINIO = "arecepcionista.test"
SENHA_DEMO = "Demonstracao#2026"

ESPECIALIDADES = [
    ("Clínica geral", "Primeira consulta para cuidar da saúde em geral.", "clinico, clinica geral, medico, medica, check up, checkup, rotina, geral"),
    ("Geriatria", "Cuida da saúde das pessoas idosas.", "geriatra, geriatria, idoso, idosa, terceira idade, envelhecimento"),
    ("Cardiologia", "Cuida do coração e da pressão.", "cardio, coracao, pressao, cardiologista"),
    ("Psicologia", "Conversa para cuidar das emoções e da mente.", "psicolog, terapia, terapeuta, emocional, ansiedade, tristeza, conversar"),
    ("Odontologia", "Cuida dos dentes e da boca.", "dentista, dente, dentes, odonto, boca, gengiva, dentadura, protese"),
    ("Fisioterapia", "Ajuda a recuperar movimentos e aliviar dores no corpo.", "fisio, fisioterapeuta, coluna, joelho, movimento, reabilitacao"),
    ("Oftalmologia", "Cuida dos olhos e da visão.", "oftalmo, olho, olhos, vista, visao, oculos, enxergar"),
    ("Nutrição", "Orienta sobre alimentação saudável.", "nutri, nutricionista, alimentacao, dieta, comida, peso"),
]

CLINICAS = [
    {
        "email": f"viverbem@{DOMINIO}", "responsavel": "Roberto Almeida",
        "nome": "Clínica Viver Bem", "telefone": "(11) 3333-1001",
        "endereco": "Rua das Acácias, 120", "bairro": "Vila Mariana", "cidade": "São Paulo", "uf": "SP",
        "acessibilidade": "Rampa na entrada, elevador e banheiro adaptado.",
        "descricao": "Atendimento com calma e atenção para toda a família, com foco na saúde da pessoa idosa.",
        "profissionais": [
            ("Dra. Helena Duarte", "CRM-SP 000001 (fictício)", "Geriatria"),
            ("Dr. Paulo Mendes", "CRM-SP 000002 (fictício)", "Clínica geral"),
            ("Dra. Beatriz Lopes", "CRM-SP 000003 (fictício)", "Cardiologia"),
        ],
        "servicos": [
            ("Consulta de geriatria", "Geriatria", 40, "presencial", "250.00", ["Dra. Helena Duarte"], "Traga a lista dos remédios que usa e um documento com foto."),
            ("Consulta de clínica geral", "Clínica geral", 30, "presencial", "180.00", ["Dr. Paulo Mendes"], "Chegue 15 minutos antes."),
            ("Consulta de cardiologia", "Cardiologia", 40, "presencial", None, ["Dra. Beatriz Lopes"], ""),
        ],
    },
    {
        "email": f"menteserena@{DOMINIO}", "responsavel": "Juliana Castro",
        "nome": "Espaço Mente Serena", "telefone": "(11) 3333-2002",
        "endereco": "Avenida Paulista, 900, sala 41", "bairro": "Bela Vista", "cidade": "São Paulo", "uf": "SP",
        "acessibilidade": "Prédio com elevador.",
        "descricao": "Psicologia para adultos e idosos, no consultório ou por vídeo.",
        "profissionais": [
            ("Marta Ribeiro", "CRP 06/000001 (fictício)", "Psicologia"),
            ("Eduardo Nunes", "CRP 06/000002 (fictício)", "Psicologia"),
        ],
        "servicos": [
            ("Sessão de psicologia", "Psicologia", 50, "presencial", "160.00", ["Marta Ribeiro", "Eduardo Nunes"], ""),
            ("Sessão de psicologia online", "Psicologia", 50, "online", "140.00", ["Marta Ribeiro"], "A clínica combina com você como será a chamada de vídeo."),
        ],
    },
    {
        "email": f"sorriso@{DOMINIO}", "responsavel": "Carla Menezes",
        "nome": "Sorriso Bom Odontologia", "telefone": "(19) 3333-3003",
        "endereco": "Rua Barão de Jaguara, 450", "bairro": "Centro", "cidade": "Campinas", "uf": "SP",
        "acessibilidade": "Atendimento no térreo.",
        "descricao": "Cuidado com os dentes, próteses e limpeza, com paciência e explicação de cada passo.",
        "profissionais": [
            ("Dr. Felipe Sato", "CRO-SP 00001 (fictício)", "Odontologia"),
        ],
        "servicos": [
            ("Avaliação odontológica", "Odontologia", 30, "presencial", "100.00", ["Dr. Felipe Sato"], ""),
            ("Limpeza dos dentes", "Odontologia", 60, "presencial", "200.00", ["Dr. Felipe Sato"], ""),
        ],
    },
    {
        "email": f"movimento@{DOMINIO}", "responsavel": "André Pacheco",
        "nome": "Movimento Fisioterapia e Nutrição", "telefone": "(11) 3333-4004",
        "endereco": "Rua Voluntários da Pátria, 2100", "bairro": "Santana", "cidade": "São Paulo", "uf": "SP",
        "acessibilidade": "Rampa, corrimão e vagas para pessoas idosas.",
        "descricao": "Fisioterapia para dores e recuperação de movimentos, e orientação de alimentação.",
        "profissionais": [
            ("Renata Gomes", "CREFITO-3 000001-F (fictício)", "Fisioterapia"),
            ("Lucas Barbosa", "CRN-3 00001 (fictício)", "Nutrição"),
        ],
        "servicos": [
            ("Avaliação de fisioterapia", "Fisioterapia", 60, "presencial", "150.00", ["Renata Gomes"], "Use roupas confortáveis."),
            ("Consulta de nutrição", "Nutrição", 40, "presencial", "170.00", ["Lucas Barbosa"], ""),
            ("Consulta de nutrição online", "Nutrição", 40, "online", "150.00", ["Lucas Barbosa"], ""),
        ],
    },
]

# Agenda padrão: dias úteis, manhã e tarde.
TURNOS = [(time(8, 0), time(12, 0)), (time(14, 0), time(17, 0))]


class Command(BaseCommand):
    help = "Cria dados FICTÍCIOS de demonstração (clínicas, horários, contas e consultas)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--recriar", action="store_true",
            help="Apaga os dados de demonstração antes de criar de novo.",
        )

    def handle(self, *args, **opcoes):
        with transaction.atomic():
            if opcoes["recriar"]:
                self.apagar_demo()
            especialidades = self.criar_especialidades()
            clinicas = [self.criar_clinica(dados, especialidades) for dados in CLINICAS]
            pacientes = self.criar_pessoas()
            self.criar_consultas(clinicas, pacientes)

        self.stdout.write(self.style.SUCCESS("Dados de demonstração prontos!"))
        self.stdout.write("Contas (todas com a senha " + SENHA_DEMO + "):")
        self.stdout.write(f"  Paciente:  maria@{DOMINIO}  (Maria Aparecida)")
        self.stdout.write(f"  Paciente:  jose@{DOMINIO}   (José Carlos)")
        self.stdout.write(f"  Familiar:  ana@{DOMINIO}    (Ana, filha da Maria, já autorizada)")
        for dados in CLINICAS:
            self.stdout.write(f"  Clínica:   {dados['email']}  ({dados['nome']})")

    # ------------------------------------------------------------------

    def apagar_demo(self):
        contas = Usuario.objects.filter(email__endswith=f"@{DOMINIO}")
        clinicas = Clinica.objects.filter(demonstracao=True)
        agendamentos = Agendamento.objects.filter(servico__clinica__in=clinicas) | Agendamento.objects.filter(paciente__in=contas)
        Notificacao.objects.filter(agendamento__in=agendamentos).delete()
        HistoricoAgendamento.objects.filter(agendamento__in=agendamentos).delete()
        Agendamento.objects.filter(pk__in=agendamentos.values("pk")).delete()
        Horario.objects.filter(profissional__clinica__in=clinicas).delete()
        Servico.objects.filter(clinica__in=clinicas).delete()
        Profissional.objects.filter(clinica__in=clinicas).delete()
        clinicas.delete()
        contas.delete()
        self.stdout.write("Dados de demonstração antigos apagados.")

    def criar_especialidades(self):
        resultado = {}
        for nome, descricao, palavras in ESPECIALIDADES:
            esp, _ = Especialidade.objects.get_or_create(
                nome=nome, defaults={"descricao": descricao, "palavras_chave": palavras},
            )
            resultado[nome] = esp
        return resultado

    def _conta(self, email, nome, tipo, telefone=""):
        usuario = Usuario.objects.filter(email=email).first()
        if usuario is None:
            usuario = Usuario.objects.create_user(
                email=email, password=SENHA_DEMO, nome=nome, tipo=tipo,
                telefone=telefone, termos_aceitos_em=timezone.now(),
            )
        return usuario

    def criar_clinica(self, dados, especialidades):
        responsavel = self._conta(dados["email"], dados["responsavel"], Usuario.Tipo.CLINICA)
        clinica, _ = Clinica.objects.get_or_create(
            responsavel=responsavel,
            defaults={
                "nome": dados["nome"], "telefone": dados["telefone"], "endereco": dados["endereco"],
                "bairro": dados["bairro"], "cidade": dados["cidade"], "uf": dados["uf"],
                "acessibilidade": dados["acessibilidade"], "descricao": dados["descricao"],
                "email_contato": dados["email"], "aprovada": True, "demonstracao": True,
            },
        )
        profissionais = {}
        for nome, registro, especialidade in dados["profissionais"]:
            prof, _ = Profissional.objects.get_or_create(
                clinica=clinica, nome=nome,
                defaults={"registro": registro, "especialidade": especialidades[especialidade]},
            )
            profissionais[nome] = prof
        for nome, especialidade, duracao, modalidade, preco, quem, orientacoes in dados["servicos"]:
            servico, criado = Servico.objects.get_or_create(
                clinica=clinica, nome=nome,
                defaults={
                    "especialidade": especialidades[especialidade], "duracao_minutos": duracao,
                    "modalidade": modalidade, "preco": Decimal(preco) if preco else None,
                    "orientacoes": orientacoes,
                },
            )
            if criado:
                servico.profissionais.set([profissionais[n] for n in quem])

        # Abre a agenda dos próximos 14 dias. A duração de cada horário é a do
        # serviço mais longo daquele profissional.
        amanha = timezone.localdate() + timedelta(days=1)
        for prof in profissionais.values():
            duracao = max(s.duracao_minutos for s in prof.servicos.all())
            for inicio, fim in TURNOS:
                gerar_horarios(
                    prof, data_inicio=amanha, data_fim=amanha + timedelta(days=13),
                    dias_semana=[0, 1, 2, 3, 4], hora_inicio=inicio, hora_fim=fim,
                    duracao_minutos=duracao, pausa_minutos=0 if duracao % 30 == 0 else 10,
                )
        return clinica

    def criar_pessoas(self):
        maria = self._conta(f"maria@{DOMINIO}", "Maria Aparecida da Silva", Usuario.Tipo.PACIENTE, "(11) 91234-0001")
        jose = self._conta(f"jose@{DOMINIO}", "José Carlos Ferreira", Usuario.Tipo.PACIENTE, "(11) 91234-0002")
        ana = self._conta(f"ana@{DOMINIO}", "Ana Paula da Silva", Usuario.Tipo.FAMILIAR, "(11) 91234-0003")
        if not Autorizacao.objects.filter(paciente=maria, familiar=ana).exists():
            Autorizacao.objects.create(
                paciente=maria, familiar=ana, parentesco=Autorizacao.Parentesco.FILHO,
                status=Autorizacao.Status.ATIVA, pode_agendar=True, pode_cancelar=True,
                respondida_em=timezone.now(),
            )
        return {"maria": maria, "jose": jose, "ana": ana}

    def _horario(self, servico, dias, hora):
        """Primeiro horário livre a partir de "daqui a X dias, às Y horas"."""
        alvo = timezone.localdate() + timedelta(days=dias)
        for h in regras.horarios_livres(servico):
            local = timezone.localtime(h.inicio)
            if local.date() >= alvo and local.hour >= hora:
                return h
        raise CommandError(f"Não há horário livre para {servico} — rode com --recriar.")

    def criar_consultas(self, clinicas, pessoas):
        maria, jose, ana = pessoas["maria"], pessoas["jose"], pessoas["ana"]
        if Agendamento.objects.filter(paciente__in=[maria, jose]).exists():
            return  # já criadas numa execução anterior

        viver_bem, mente_serena, sorriso, _ = clinicas
        geriatria = viver_bem.servicos.get(nome="Consulta de geriatria")
        psicologia = mente_serena.servicos.get(nome="Sessão de psicologia")
        avaliacao = sorriso.servicos.get(nome="Avaliação odontológica")
        clinica_geral = viver_bem.servicos.get(nome="Consulta de clínica geral")

        # 1. Maria: geriatria confirmada pela clínica.
        h1 = self._horario(geriatria, dias=2, hora=9)
        ag1 = regras.solicitar(usuario=maria, paciente=maria, servico=geriatria, horario=h1,
                               observacao="Vou com a minha filha.")
        regras.confirmar(viver_bem.responsavel, ag1, "Esperamos a senhora! Traga a lista dos remédios.")

        # 2. Maria: psicologia pedida pela filha Ana, aguardando a clínica.
        h2 = self._horario(psicologia, dias=4, hora=14)
        regras.solicitar(usuario=ana, paciente=maria, servico=psicologia, horario=h2)

        # 3. José: avaliação odontológica aguardando a clínica.
        h3 = self._horario(avaliacao, dias=3, hora=10)
        regras.solicitar(usuario=jose, paciente=jose, servico=avaliacao, horario=h3)

        # 4. José: consulta pedida e depois cancelada por ele.
        h4 = self._horario(clinica_geral, dias=5, hora=15)
        ag4 = regras.solicitar(usuario=jose, paciente=jose, servico=clinica_geral, horario=h4)
        regras.cancelar(jose, ag4, "Não vou conseguir ir neste dia.")

        # 5. Maria: uma consulta realizada na semana passada (histórico).
        #    Como as regras não deixam marcar no passado, criamos este registro direto.
        prof = clinica_geral.profissionais.first()
        inicio = timezone.make_aware(datetime.combine(timezone.localdate() - timedelta(days=7), time(9, 0)))
        h5, _ = Horario.objects.get_or_create(profissional=prof, inicio=inicio, defaults={"fim": inicio + timedelta(minutes=30)})
        ag5 = Agendamento.objects.create(paciente=maria, horario=h5, servico=clinica_geral, criado_por=maria,
                                         status=Agendamento.Status.CONCLUIDO)
        HistoricoAgendamento.objects.create(agendamento=ag5, status_anterior="", status_novo="solicitado", autor=maria,
                                            observacao="Pedido feito pela plataforma.")
        HistoricoAgendamento.objects.create(agendamento=ag5, status_anterior="solicitado", status_novo="confirmado",
                                            autor=viver_bem.responsavel)
        HistoricoAgendamento.objects.create(agendamento=ag5, status_anterior="confirmado", status_novo="concluido",
                                            autor=viver_bem.responsavel, observacao="Atendimento realizado.")
