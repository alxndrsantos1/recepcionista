# A Recepcionista

Plataforma web que ajuda pessoas idosas e quem tem pouca familiaridade com tecnologia a encontrar clínicas e marcar consultas, com uma assistente virtual guiada.

Trabalho de Conclusão de Curso — Técnico em Desenvolvimento de Sistemas, 2026.

**Tecnologias:** Python 3.13, Django 5.2 (LTS), SQLite, HTML, CSS e JavaScript puro. Nenhum serviço pago.

## O que o sistema já faz

- **Pacientes** criam conta, conversam com a **assistente virtual guiada** (4 jeitos de falar, botão "Ouvir"), escolhem atendimento → clínica → serviço → horário e enviam o pedido. Acompanham, cancelam e trocam o horário.
- **Familiares** pedem acesso; o paciente **autoriza** e escolhe se o familiar só vê ou também marca/cancela.
- **Clínicas** se cadastram (o administrador aprova), cadastram profissionais e serviços, **abrem horários em lote**, confirmam ou recusam pedidos e veem a agenda.
- **Regras reais:** um horário não pode ter dois agendamentos ativos; o paciente não pode ter duas consultas no mesmo horário; histórico de cada mudança; avisos dentro do site.
- **LGPD:** "Meus dados" para corrigir, baixar e apagar a conta.
- **Acessibilidade:** letra maior, modo escuro, botões grandes, leitor de tela, uso só com teclado.

A memória técnica completa (decisões, regras, banco de dados, pendências) está em [`docs/CONTEXTO_DO_PROJETO.md`](docs/CONTEXTO_DO_PROJETO.md). O relatório desta etapa está em [`docs/RELATORIO_2026-11-27.md`](docs/RELATORIO_2026-11-27.md).

> **Já instalaram a Etapa 1 antes?** Extraiam este ZIP numa **pasta nova** (por exemplo `C:\Projetos\a-recepcionista-v2`) e sigam o manual a partir do passo 4. O banco antigo (`db.sqlite3`) não precisa ser aproveitado: o passo 8 cria um novo e o passo 9 coloca dados de demonstração.

---

## Antes de começar: como ler este manual

Cada passo diz **onde** fazer, **para que serve**, **o que digitar**, **o que deve aparecer** e **o que fazer se der erro**.

- Texto dentro de uma caixa cinza, assim: `python --version`, é um **comando**. Digite exatamente igual no terminal e aperte **Enter**.
- O **terminal** é uma janela onde você conversa com o computador por texto. Vamos usar o terminal que fica dentro do VS Code.
- Se algo der errado: **tire um print da tela inteira** (com a mensagem de erro) e mande para a assistente. Não apague nada tentando consertar.

A primeira instalação leva entre 30 e 60 minutos. Depois, para usar no dia a dia, bastam 3 comandos (veja "Uso no dia a dia", no final).

---

## Passo 1 — Instalar o Python

**Para que serve:** o Django é escrito em Python. Sem ele, nada funciona.

1. Acesse https://www.python.org/downloads/ e baixe o **Python 3.13** (botão amarelo "Download Python 3.13.x").
2. Abra o instalador. **Antes de clicar em "Install Now", marque a caixinha "Add python.exe to PATH"** na parte de baixo da janela. Isso é muito importante.
3. Clique em "Install Now" e espere terminar.

**Como saber se funcionou:** abra o menu Iniciar, digite `cmd` e abra o "Prompt de Comando". Digite:

```
python --version
```

Deve aparecer algo como `Python 3.13.5`.

**Se aparecer** "'python' não é reconhecido como um comando": a caixinha do PATH não foi marcada. Rode o instalador de novo, escolha "Modify" e marque "Add Python to environment variables". Ou tente `py --version`; se funcionar, use `py` no lugar de `python` em todos os comandos deste manual.

---

## Passo 2 — Instalar o VS Code

**Para que serve:** é o editor onde vamos abrir, ler e editar o projeto.

1. Baixe em https://code.visualstudio.com/ e instale (pode aceitar as opções padrão).
2. Abra o VS Code. Na barra da esquerda, clique no ícone de quadradinhos (**Extensions**), procure **Python** (da Microsoft) e clique em **Install**.

---

## Passo 3 — Instalar o Git

**Para que serve:** o Git guarda o histórico de todas as versões do projeto. Se algo quebrar, dá para voltar atrás.

1. Baixe em https://git-scm.com/downloads e instale (pode aceitar todas as opções padrão).
2. **Feche e abra de novo** o VS Code depois de instalar.

**Como saber se funcionou:** no Prompt de Comando, digite `git --version`. Deve aparecer algo como `git version 2.47.0.windows.1`.

---

## Passo 4 — Abrir o projeto no VS Code

1. Extraia o arquivo `.zip` do projeto (clique com o botão direito → "Extrair tudo") numa pasta simples, por exemplo `C:\Projetos\a-recepcionista`.
   Evite pastas sincronizadas com OneDrive ou Google Drive: elas às vezes travam arquivos durante o uso.
2. No VS Code: menu **File → Open Folder...** e escolha a pasta `a-recepcionista` (a que tem o arquivo `manage.py` dentro).
3. Se aparecer a pergunta "Do you trust the authors of the files in this folder?", clique em **Yes, I trust the authors**.
4. Abra o terminal: menu **Terminal → New Terminal** (ou as teclas **Ctrl + '**). Ele aparece na parte de baixo.

**Como saber se está no lugar certo:** digite `dir` (no Mac/Linux: `ls`). Na lista deve aparecer `manage.py`.

---

## Passo 5 — Criar e ativar o ambiente virtual

**Para que serve:** o ambiente virtual é uma "caixinha" só deste projeto, onde ficam as bibliotecas (como o Django). Assim, o projeto não interfere em outros programas do computador.

**O que modifica:** cria uma pasta chamada `.venv` dentro do projeto. Ela nunca vai para o GitHub.

No terminal do VS Code, digite:

```
python -m venv .venv
```

Espere alguns segundos (não aparece mensagem quando dá certo). Agora **ative** o ambiente:

| Seu terminal | Comando para ativar |
| --- | --- |
| PowerShell (padrão do Windows) | `.venv\Scripts\Activate.ps1` |
| Prompt de Comando (cmd) | `.venv\Scripts\activate.bat` |
| Mac ou Linux | `source .venv/bin/activate` |

**Como saber se funcionou:** o começo da linha do terminal passa a mostrar `(.venv)`.

**Se aparecer** "a execução de scripts foi desabilitada neste sistema" (PowerShell): digite o comando abaixo, responda `S` e tente ativar de novo.

```
Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned
```

**Se o VS Code perguntar** "We noticed a new environment has been created. Do you want to select it for the workspace folder?", clique em **Yes**.

> Importante: **toda vez** que abrir um terminal novo, ative o ambiente de novo. Sem o `(.venv)` na linha, os próximos comandos não funcionam.

---

## Passo 6 — Instalar as bibliotecas (Django)

**Para que serve:** baixa o Django e o python-dotenv, listados no arquivo `requirements.txt`. Precisa de internet.

Com o `(.venv)` aparecendo, digite:

```
pip install -r requirements.txt
```

**O que deve aparecer:** várias linhas de download e, no final, `Successfully installed Django-5.2.x python-dotenv-1.x ...`.

**Como conferir:** `python -m django --version` deve mostrar `5.2.x`.

---

## Passo 7 — Criar o arquivo de segredos (.env)

**Para que serve:** o Django precisa de uma **chave secreta** para proteger logins e formulários. Ela fica num arquivo `.env` que existe só no seu computador e nunca vai para o GitHub.

1. Copie o modelo:
   - Windows: `copy .env.example .env`
   - Mac/Linux: `cp .env.example .env`
2. Gere uma chave nova:

   ```
   python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
   ```

   Vai aparecer uma sequência embaralhada de uns 50 caracteres. Selecione e copie (no terminal do VS Code, selecione com o mouse e aperte **Ctrl + C**).
3. No VS Code, abra o arquivo `.env` (na lista de arquivos à esquerda) e cole a chave logo depois de `SECRET_KEY=`, sem espaços e sem aspas. Salve com **Ctrl + S**.

**Se esquecer este passo**, o Django mostra o erro "A variável SECRET_KEY não foi encontrada". É só fazer o passo 7.

---

## Passo 8 — Criar as tabelas do banco de dados

**Para que serve:** o Django lê os "planos de obra" (as **migrações**, que já vêm prontas nas pastas `migrations/`) e cria as tabelas no banco SQLite.

```
python manage.py migrate
```

**O que deve aparecer:** uma lista de linhas `Applying ... OK` (entre elas `usuarios.0001_initial`, `clinicas.0001_initial` e `agendamentos.0001_initial`). Surge um arquivo novo, `db.sqlite3`: é o banco de dados.

> Não é mais preciso rodar `makemigrations` para instalar: as migrações já estão no projeto. Só use `makemigrations` quando **vocês mesmos** mudarem um arquivo `models.py`.

---

## Passo 9 — Colocar os dados de demonstração

**Para que serve:** cria clínicas, profissionais, serviços, horários e contas **fictícias**, para vocês testarem e apresentarem sem cadastrar tudo à mão.

```
python manage.py popular_demo
```

**O que deve aparecer:** `Dados de demonstração prontos!` e a lista das contas. Pode rodar de novo quando quiser: ele não duplica nada e abre horários novos para os próximos 14 dias úteis.

Para apagar os dados de demonstração e começar do zero: `python manage.py popular_demo --recriar`.

### Contas de demonstração

Todas usam a senha **`Demonstracao#2026`** (definida em `core/management/commands/popular_demo.py`).

| Conta | E-mail | Para testar |
| --- | --- | --- |
| Paciente | `maria@arecepcionista.test` | Marcar, acompanhar, cancelar, autorizar familiares |
| Paciente | `jose@arecepcionista.test` | Outro paciente (não vê as consultas da Maria) |
| Familiar | `ana@arecepcionista.test` | Filha da Maria, já autorizada a marcar e cancelar |
| Clínica | `viverbem@arecepcionista.test` | Clínica Viver Bem (geriatria, clínica geral, cardiologia) |
| Clínica | `menteserena@arecepcionista.test` | Espaço Mente Serena (psicologia presencial e online) |
| Clínica | `sorriso@arecepcionista.test` | Sorriso Bom Odontologia |
| Clínica | `movimento@arecepcionista.test` | Movimento Fisioterapia e Nutrição |

O domínio `.test` é reservado e não existe na internet: ninguém recebe e-mail nesses endereços. **Nunca use essa senha em contas de verdade.**

---

## Passo 10 — Criar a conta de administrador

**Para que serve:** o administrador entra no painel `/admin`, onde dá para ver e cadastrar dados.

```
python manage.py createsuperuser
```

O terminal vai pedir **E-mail**, **Nome completo**, **Password** e **Password (again)**.
Enquanto você digita a senha, **nada aparece na tela**. Isso é normal e é proposital.

Se a senha for fraca, ele pergunta "Bypass password validation and create user anyway? [y/N]". Responda `N` e escolha uma senha mais forte.

É com essa conta que vocês **aprovam clínicas novas**: em http://127.0.0.1:8000/admin → Clínicas → marque a clínica → ação "Aprovar as clínicas selecionadas".

---

## Passo 11 — Rodar os testes automáticos

**Para que serve:** confere sozinho se as regras estão funcionando: senha com hash, horário sem agendamento duplo, permissões de cada tipo de conta, assistente reconhecendo emergência, e muito mais.

```
python manage.py test
```

**O que deve aparecer:** no final, `Ran 154 tests in ...` e a palavra `OK` (leva poucos segundos).
Se aparecer `FAILED` ou `ERROR`, tire um print e envie.

Para rodar só os testes de um app: `python manage.py test agendamentos`.

---

## Passo 12 — Ligar o site

```
python manage.py runserver
```

**O que deve aparecer:** `Starting development server at http://127.0.0.1:8000/`.

Abra o navegador e acesse **http://127.0.0.1:8000**. Esse endereço só funciona no seu computador.

- Enquanto estiver usando o site, **deixe o terminal aberto**: ele é o servidor.
- Para desligar: clique no terminal e aperte **Ctrl + C**.

---

## Passo 13 — Roteiro de teste (faça com calma, marcando cada item)

**Paciente** (entre como `maria@arecepcionista.test`)
- [ ] O painel mostra as próximas consultas e o nome "Maria".
- [ ] "Marcar consulta" → a assistente pergunta o tipo de atendimento. Escolha Psicologia → Espaço Mente Serena → um serviço → um horário → confira → "Enviar o pedido". Aparece "Prontinho!".
- [ ] Na tela de horários, os horários que batem com consultas que a Maria já tem **não aparecem**.
- [ ] "Minhas consultas" → abra uma consulta → "Trocar o horário" e depois "Cancelar" (o sistema pede confirmação antes).
- [ ] Na assistente, mude o "Jeito de falar" para Formal: as frases mudam.
- [ ] Clique em "Ouvir a mensagem" (precisa de som ligado).
- [ ] Na caixa "Prefere escrever?", digite `quero marcar dentista`: vai direto para Odontologia. Digite `estou com dor no peito`: aparece o SAMU 192.
- [ ] Em "Meus dados", baixe seus dados (arquivo JSON) e troque o jeito da assistente.

**Clínica** (entre como `menteserena@arecepcionista.test`)
- [ ] O pedido que a Maria fez aparece em "Pedidos aguardando resposta". Clique em "Confirmar".
- [ ] Entre de novo como Maria: no topo aparece "Avisos" com um número, e a consulta está "Confirmada".
- [ ] Em "Horários", veja a semana, bloqueie um horário livre e libere de novo.
- [ ] Em "Abrir horários", crie horários para um profissional num sábado.
- [ ] Cadastre um serviço novo e veja-o na página pública da clínica.

**Familiar** (entre como `ana@arecepcionista.test`)
- [ ] O painel mostra as consultas da Maria e o botão "Marcar consulta para Maria".
- [ ] Marque uma consulta: na confirmação aparece "Para quem é a consulta? Maria…".
- [ ] Como Maria, em "Familiares", tire a permissão "Pode cancelar". Volte como Ana: o botão "Cancelar" sumiu.

**Novas contas e segurança**
- [ ] Crie uma conta de familiar nova e peça acesso com `jose@arecepcionista.test`. Entre como José e autorize.
- [ ] Cadastre uma clínica nova em "Cadastrar minha clínica": ela **não** aparece na lista de clínicas até o administrador aprovar no /admin.
- [ ] Erre a senha 5 vezes seguidas e tente mais uma vez (mesmo com a senha certa): aparece o aviso de que o login daquele e-mail ficou pausado por 15 minutos.
- [ ] Logado como José, abra o endereço de uma consulta da Maria (ex.: http://127.0.0.1:8000/consultas/1/): aparece "Não encontramos esta página".
- [ ] No /admin, em "Usuários", o campo senha mostra `pbkdf2_sha256...`: a senha não fica guardada como texto.

**Acessibilidade e celular**
- [ ] "Letra maior", "Letra menor" e "Modo escuro" funcionam e continuam depois de recarregar.
- [ ] Navegue só com a tecla **Tab**: o item escolhido fica com contorno bem visível.
- [ ] No celular (ou **F12** → ícone de celular), as páginas se ajustam sem rolar para o lado.

---

## Passo 14 — Registrar o trabalho no Git

O projeto já vem com o histórico iniciado: o projeto antigo guardado (etiqueta `v0-legado`) e a Etapa 1. Para ver: `git log --oneline`.

Na **primeira vez** em cada computador, diga ao Git quem você é (troque pelos seus dados):

```
git config --global user.name "Seu Nome"
git config --global user.email "seu-email@exemplo.com"
```

Agora registre esta versão (no computador onde a assistente trabalhou não havia Git instalado, então esta "foto" ainda não foi tirada):

```
git add .
git commit -m "Etapas 2 a 4: clínicas, agendamentos, assistente, familiares e LGPD"
```

O `git add .` escolhe os arquivos alterados; o `git commit` tira uma "foto" do projeto com uma descrição. O `.env` e o `db.sqlite3` são ignorados automaticamente.

---

## Passo 15 — Enviar para o GitHub (para os cinco trabalharem juntos)

1. Crie uma conta gratuita em https://github.com (uma pessoa da equipe basta para criar o repositório).
2. Clique em **New repository**. Nome: `a-recepcionista`. Marque **Private**. **Não** marque "Add a README". Clique em **Create repository**.
3. No terminal, troque `SEU-USUARIO` pelo seu usuário do GitHub:

   ```
   git remote add origin https://github.com/SEU-USUARIO/a-recepcionista.git
   git push -u origin main --tags
   ```

   Na primeira vez, abre uma janela pedindo para entrar no GitHub pelo navegador. Autorize.
4. No GitHub, em **Settings → Collaborators**, convide os outros quatro integrantes.

---

## Passo 16 — Publicar na internet (Render)

O arquivo `render.yaml` já descreve tudo: o site (gratuito) e um banco PostgreSQL (gratuito).

1. Faça o passo 15 e envie a versão mais nova (`git push`).
2. Crie uma conta em https://render.com entrando com o GitHub.
3. Clique em **New → Blueprint**, escolha o repositório `a-recepcionista` e clique em **Apply**.
4. Espere o build terminar (alguns minutos). O endereço aparece no topo, algo como `https://a-recepcionista.onrender.com`.
5. Os dados de demonstração (passo 9) são criados sozinhos a cada deploy, e os horários dos próximos 14 dias se renovam junto. As contas de demonstração ficam abertas a quem visitar o site, por isso os dados são todos fictícios.
6. Para criar um administrador, rode no seu computador apontando para o banco do Render (`DATABASE_URL` copiada no painel do banco, em **Connect → External Database URL**):

   ```
   $env:DATABASE_URL = "cole-aqui-o-endereço"
   python manage.py createsuperuser
   ```

Bom saber sobre o plano gratuito:
- O site "dorme" depois de 15 minutos sem visitas; o primeiro acesso depois disso demora uns 50 segundos.
- O banco PostgreSQL gratuito **expira 30 dias** depois de criado. Para a apresentação, crie (ou recrie) perto da data.
- Cada `git push` na branch `main` publica a versão nova sozinho.

---

## Uso no dia a dia

Depois da primeira instalação, para trabalhar no projeto:

1. Abra a pasta no VS Code e abra o terminal (**Ctrl + '**).
2. Ative o ambiente: `.venv\Scripts\Activate.ps1` (aparece `(.venv)`).
3. Ligue o site: `python manage.py runserver`.

Os horários de demonstração valem para os próximos 14 dias. Antes de uma apresentação, rode `python manage.py popular_demo` de novo para abrir horários novos.

Quando chegarem arquivos novos com migrações novas, rode `python manage.py migrate`.

---

## Erros comuns

| Mensagem | Causa provável | O que fazer |
| --- | --- | --- |
| `'python' não é reconhecido` | Python sem PATH | Passo 1 (reinstalar marcando o PATH) ou usar `py` |
| `No module named 'django'` ou "Não foi possível importar o Django" | Ambiente não ativado ou Django não instalado | Ativar o ambiente (passo 5) e rodar o passo 6 |
| `A variável SECRET_KEY não foi encontrada` | Falta o `.env` ou a chave | Passo 7 |
| `no such table: ...` | Tabelas não criadas ou desatualizadas | Passo 8 (`python manage.py migrate`) |
| A assistente diz "Ainda não há clínicas com atendimentos cadastrados" | Banco sem dados | Passo 9 (`python manage.py popular_demo`) |
| "Sem horários livres no momento" em todas as clínicas | Os horários de demonstração passaram | Rode `python manage.py popular_demo` de novo |
| "Por segurança, o login deste e-mail ficou pausado" | 5 senhas erradas seguidas | Espere 15 minutos ou desligue e ligue o `runserver` |
| `That port is already in use` | O site já está ligado em outro terminal | Feche o outro terminal ou use `python manage.py runserver 8001` |
| A página abre sem cores nem formatação | Arquivo CSS não encontrado | Confira se `DEBUG=True` no `.env` |
| A página não mudou depois de alterar o CSS | O navegador guardou a versão antiga | Recarregue com **Ctrl + F5** |

---

## Estrutura do projeto

```
a-recepcionista/
├── legado/         projeto antigo, intacto (não editar)
├── config/         configurações (settings.py) e mapa de endereços (urls.py)
├── core/           início, painéis, privacidade, acessibilidade, segurança, dados de demonstração
├── usuarios/       contas, login, cadastro, meus dados (LGPD) e familiares autorizados
├── clinicas/       clínicas, especialidades, profissionais, serviços e horários
├── agendamentos/   pedidos de consulta, regras (regras.py), histórico e avisos
├── assistente/     assistente virtual guiada (conversa.py tem as falas e as regras)
├── templates/      páginas HTML (base.html é o molde de todas)
├── static/         CSS, JavaScript, fonte Poppins e imagens
└── docs/           CONTEXTO_DO_PROJETO.md (memória técnica), relatórios e etapas
```

Explicação completa de cada pasta, das regras e do banco de dados: [`docs/CONTEXTO_DO_PROJETO.md`](docs/CONTEXTO_DO_PROJETO.md).
