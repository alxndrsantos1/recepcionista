# Etapa 1 — A base do projeto (27/11/2026)

> **Atualização (27/11/2026, mais tarde):** o código desta etapa foi finalmente executado e os 11 testes passaram, **depois** de corrigir um problema: o ZIP não trazia a migração do usuário, e `python manage.py test` falhava se rodado antes do `makemigrations`. A migração agora vem pronta. O painel provisório e os botões que levavam a ele foram substituídos pelas funcionalidades reais das etapas seguintes. O estado atual do projeto está em [`CONTEXTO_DO_PROJETO.md`](CONTEXTO_DO_PROJETO.md); este arquivo fica como registro histórico da Etapa 1.

## Objetivo

Criar a fundação do novo A Recepcionista: estrutura de pastas, configuração segura, identidade visual, página inicial e contas de usuário de verdade (cadastro, login e saída).

## O que foi desenvolvido

- Projeto antigo guardado sem alterações em `legado/` e marcado no Git como `v0-legado`.
- Projeto Django com cinco apps: `core`, `usuarios`, `clinicas`, `agendamentos`, `assistente`. Os três últimos estão vazios e serão preenchidos nas próximas etapas.
- Modelo de usuário próprio: login por e-mail, nome completo, tipo de conta (paciente, clínica, familiar, administrador) e data de aceite da política de privacidade.
- Cadastro de paciente, login e logout, com mensagens em português.
- Página inicial em formato de conversa, painel provisório e página de política de privacidade.
- Identidade visual: verde e amarelo do logotipo, fonte Poppins guardada no projeto (funciona sem internet), modo escuro, quatro tamanhos de letra e layout para celular.
- 11 testes automáticos.

## Arquivos criados

| Arquivo | Função |
| --- | --- |
| `config/settings.py` | Configurações: apps, banco, idioma, segurança, onde ficam páginas e estilos |
| `config/urls.py` | Mapa de endereços do site |
| `usuarios/models.py` | Tabela de usuários |
| `usuarios/forms.py` | Formulários de login e cadastro, com validação no servidor |
| `usuarios/views.py` | O que acontece ao entrar, sair e criar conta |
| `usuarios/admin.py` | Como os usuários aparecem no painel `/admin` |
| `core/views.py` | Página inicial, painel e privacidade |
| `templates/base.html` | Molde comum a todas as páginas |
| `templates/partials/campo.html` | Desenho acessível de um campo de formulário |
| `static/css/estilo.css` | Todas as cores, tamanhos e componentes visuais |
| `static/js/acessibilidade.js` | Letra maior/menor, modo escuro e "mostrar senha" |
| `*/tests.py` | Testes automáticos |

## Explicação técnica: o caminho de um clique

Quando alguém abre `http://127.0.0.1:8000/conta/criar/`:

1. O navegador envia um **pedido** (requisição HTTP) ao servidor do Django.
2. O Django procura o endereço em `config/urls.py`, que encaminha `conta/` para `usuarios/urls.py`, que aponta `criar/` para a função `cadastro` em `usuarios/views.py`.
3. A **view** `cadastro` cria o formulário. Se a pessoa só abriu a página, mostra o formulário vazio. Se enviou os dados, **valida no servidor** (e-mail repetido? senha fraca? aceitou a política?).
4. Se estiver tudo certo, o formulário salva o usuário no **banco** (SQLite). A senha é transformada em **hash** antes de ser salva.
5. A view escolhe um **template** (`templates/usuarios/cadastro.html`), que vira HTML e volta para o navegador como **resposta**.

Esse ciclo, pedido → URL → view → modelo/banco → template → resposta, é o mesmo em todas as páginas do sistema.

## Segurança nesta etapa

| Proteção | Como foi feita |
| --- | --- |
| Senha com hash | O Django salva só a versão embaralhada (algoritmo PBKDF2). Nem o administrador vê a senha |
| Senhas fracas recusadas | 4 validadores: tamanho mínimo, senha comum, só números, parecida com o nome |
| CSRF | Todo formulário tem `{% csrf_token %}`; envios falsificados de outros sites são recusados |
| XSS | O Django "escapa" tudo que vem do usuário em `{{ }}`: um nome como `<script>` aparece como texto e não roda |
| Segredos fora do código | A `SECRET_KEY` fica no `.env`, ignorado pelo Git |
| Sair só por botão | O logout aceita apenas POST, então um link malicioso não desconecta ninguém |
| LGPD | Só nome, e-mail e telefone opcional; registro da data do consentimento |

## Como executar e testar

Siga o `README.md`, passos 1 a 12.

## Resultado esperado

- `python manage.py test` mostra `Ran 11 tests` e `OK`.
- A página inicial abre, o cadastro cria uma conta e leva ao painel com o primeiro nome da pessoa.

## Problemas conhecidos

- **O código ainda não foi executado.** O ambiente da assistente não pôde instalar o Django; o código foi revisado com cuidado e as telas foram conferidas visualmente, mas a primeira execução real é a de vocês. Se algo falhar, mandem o print do erro.
- O painel é provisório e só lista o que vem nas próximas etapas.
- Os botões "Quero marcar uma consulta" e "Quero ver minhas consultas" levam ao painel provisório. Eles passam a funcionar de verdade na Etapa 3.
- Só pacientes criam conta pela tela. Contas de clínica chegam na Etapa 2; de familiar, na Etapa 4.
- Não há "esqueci minha senha" (exigiria um serviço de e-mail). O administrador pode trocar a senha pelo `/admin`.

## Conceitos desta etapa

| Conceito | Explicação curta |
| --- | --- |
| Framework | Um conjunto de ferramentas prontas que organiza o projeto. O Django já traz login, banco e segurança |
| App Django | Uma parte do sistema com um assunto só (usuários, clínicas...) |
| Modelo (model) | Uma tabela do banco descrita em Python |
| Migração | O "plano de obra" que transforma os modelos em tabelas de verdade |
| View | A função que recebe o pedido e decide a resposta |
| Template | O HTML com espaços para dados (`{{ user.nome }}`) |
| Ambiente virtual | A "caixinha" com as bibliotecas só deste projeto |
| Hash | Transformação de mão única: dá para conferir uma senha, mas não para descobri-la |

## Exercícios

1. Abra `usuarios/models.py` e encontre a linha que define que o login é pelo e-mail. Qual é o nome dessa configuração?
2. No `/admin`, abra seu usuário e copie o começo do campo senha. Explique para um colega, com suas palavras, por que isso protege as pessoas.
3. Em `templates/core/home.html`, troque o texto "Sem pressa." por outra frase acolhedora, salve e recarregue a página. Depois desfaça.
4. Em `static/css/estilo.css`, encontre a variável `--sol-400`. Onde ela aparece na página? (Dica: procure "var(--sol-400)" com **Ctrl + F**.)
5. Crie uma conta com o nome `<b>Teste</b>`. O nome aparece em negrito no painel? Por quê? (Compare com o exercício do XSS da auditoria.)

## Tarefas por papel nesta etapa

- **Papel 1 (integração):** seguir o README até o passo 13 e mandar o resultado do `python manage.py test`.
- **Papel 2 (interface):** fazer a lista do passo 12 no computador e no celular e anotar o que achou difícil de usar.
- **Papel 3 (banco):** instalar o DB Browser for SQLite, abrir o `db.sqlite3` e achar a tabela `usuarios_usuario`. Quais colunas ela tem?
- **Papel 4 (assistente):** escrever, para cada uma das quatro personalidades, como a assistente diria "Olá! O que você quer fazer hoje?".
- **Papel 5 (documentação):** reescrever o resumo e a introdução do TCC com o foco novo (inclusão digital de idosos na saúde).
