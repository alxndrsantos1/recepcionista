# Contexto do projeto — A Recepcionista

> **Para que serve este arquivo:** é a memória técnica central do projeto. Qualquer pessoa (ou uma nova sessão do Claude) deve conseguir abrir este documento, entender em que pé o projeto está e continuar o trabalho **sem depender de conversas antigas**.
>
> **Regra:** só escrevemos aqui como "feito" o que foi implementado **e** verificado. O que falta fica na seção 11.
>
> **Última atualização:** 27/11/2026 (sessão de desenvolvimento das Etapas 2, 3 e 4).

---

## 1. Objetivo e proposta

O **A Recepcionista** é uma plataforma web que ajuda **pessoas idosas e pessoas com pouca familiaridade com tecnologia** a encontrar clínicas e marcar consultas, com uma **assistente virtual guiada** que explica cada passo.

É o Trabalho de Conclusão de Curso (TCC) de **cinco estudantes iniciantes** do curso Técnico em Desenvolvimento de Sistemas (2026).

O sistema é **funcional de verdade**: as contas, as clínicas, os horários e os agendamentos ficam guardados num banco de dados e seguem regras reais. As únicas coisas "de mentira" são os **dados de demonstração** (clínicas e pessoas fictícias), e elas são sempre identificadas como tal na tela.

## 2. Público-alvo e problemas que resolvemos

| Público | Problema | Como o sistema ajuda |
| --- | --- | --- |
| Pacientes idosos | Ligar para clínicas, esperar, anotar horários; sites confusos | Conversa guiada com botões grandes; horários aparecem como botões; letra ajustável; modo escuro; leitura em voz alta |
| Familiares | Querem ajudar sem "tomar conta" da vida do idoso | O paciente autoriza e escolhe o que o familiar pode fazer (ver, marcar, cancelar); pode retirar quando quiser |
| Clínicas pequenas | Agenda em papel, pedidos espalhados | Painel com pedidos do dia, agenda semanal, abertura de horários em lote |

## 3. Decisões de arquitetura e tecnologias

**Decisões fixas da equipe (não mudar sem conversar):**

- Cinco estudantes iniciantes; **orçamento zero** (só a assinatura do Claude).
- **Django 5.2 (LTS) + SQLite + HTML + CSS + JavaScript puro.** Nada de React, Node, APIs pagas ou serviços externos.
- O sistema precisa funcionar **sem internet** depois de instalado (a fonte Poppins está dentro do projeto).
- Nada de funcionalidade fictícia apresentada como real.
- O projeto antigo fica **intacto** em `legado/`.
- Prioridade agora: **implementar**. Estudo aprofundado vem depois (etapa de ensino).

**Por que cada tecnologia:**

| Tecnologia | Por quê |
| --- | --- |
| Python 3.13 | Linguagem fácil de ler, ensinada em cursos técnicos |
| Django 5.2 LTS | Já traz login, senhas com hash, proteção CSRF, painel /admin e banco de dados. "LTS" = recebe correções de segurança por anos |
| SQLite | O banco é um arquivo só (`db.sqlite3`); não precisa instalar servidor |
| HTML + CSS + JS puro | Sem ferramentas extras para aprender; o JavaScript é só melhoria (o site funciona sem ele) |
| python-dotenv | Lê o arquivo `.env` com a chave secreta |

**Dependências instaladas (`requirements.txt`):** apenas `Django` e `python-dotenv`.

**Padrão de organização do código** (importante para a apresentação):

```
navegador → config/urls.py → app/urls.py → app/views.py → (regras.py) → models.py/banco → template → navegador
```

- **As regras de negócio dos agendamentos ficam todas em `agendamentos/regras.py`.** As páginas (views) e a assistente só chamam essas funções. Assim a regra é escrita uma vez e vale para todas as telas.
- **Sem JavaScript dentro do HTML.** Todo script está em `static/js/`. Isso permite a regra de segurança CSP (ver seção 8).

## 4. Estrutura de pastas e responsabilidades

```
a-recepcionista/
├── legado/            projeto antigo (site estático + TCC .docx), INTACTO
├── config/            settings.py (configurações), urls.py (mapa de endereços)
├── core/              páginas gerais, painel por tipo de conta, segurança e utilidades
│   ├── views.py              início, painel (paciente/familiar/clínica/admin), privacidade, acessibilidade
│   ├── middleware.py         cabeçalhos de segurança (CSP, Permissions-Policy)
│   ├── context_processors.py número de avisos não lidos no topo
│   ├── validadores.py        telefone brasileiro e nome de pessoa
│   ├── templatetags/ui.py    filtros "acessivel" (campos ligados a ajuda/erro) e "reais" (R$)
│   ├── fabrica_testes.py     dados prontos para os testes
│   └── management/commands/popular_demo.py   cria os dados de demonstração
├── usuarios/          contas, login, cadastro, "Meus dados" (LGPD) e familiares autorizados
│   ├── models.py             Usuario e Autorizacao
│   ├── seguranca.py          bloqueio após 5 senhas erradas
│   └── decoradores.py        @somente("clinica") etc.
├── clinicas/          especialidades, clínicas, profissionais, serviços e horários
│   ├── models.py             Especialidade, Clinica, Profissional, Servico, Horario
│   ├── agenda.py             "abrir horários" em lote
│   └── views.py              lista pública, página da clínica, cadastro e gestão
├── agendamentos/      pedidos de consulta, histórico e avisos
│   ├── models.py             Agendamento, HistoricoAgendamento, Notificacao
│   ├── regras.py             TODAS as regras: solicitar, confirmar, recusar, cancelar, concluir, remarcar
│   └── views.py              escolher horário, confirmar, lista, detalhe, cancelar, remarcar, avisos
├── assistente/        assistente virtual guiada (sem tabelas próprias)
│   ├── conversa.py           falas nos 4 jeitos, dúvidas frequentes, entender o texto digitado
│   └── views.py              os passos da conversa
├── templates/         páginas HTML (base.html é o molde de todas)
├── static/            css/estilo.css, js/ (tema, acessibilidade, assistente), fontes e imagens
└── docs/              este arquivo, etapa-01.md e o relatório da sessão
```

## 5. Funcionalidades implementadas (e verificadas)

Todas abaixo têm testes automáticos e foram abertas no navegador durante o desenvolvimento.

### Contas (app `usuarios`)
- Cadastro escolhendo **"para marcar as minhas consultas" (paciente)** ou **"para ajudar um familiar" (familiar)**. Clínicas têm cadastro próprio.
- Login por e-mail (ignora maiúsculas), logout só por botão (POST).
- **Bloqueio de 15 minutos após 5 senhas erradas** para o mesmo e-mail no mesmo computador (vale também para o /admin).
- Depois de entrar/criar conta, a pessoa volta para onde estava (ex.: no meio da marcação), só para endereços do próprio site.
- **Meus dados (LGPD):** corrigir nome/e-mail/telefone, escolher o jeito da assistente, trocar senha, **baixar todos os dados (JSON)** e **apagar a conta** (com senha + confirmação; consultas futuras são canceladas e as clínicas avisadas).

### Familiares autorizados
1. O familiar pede acesso digitando o e-mail do paciente (e o parentesco).
2. O paciente vê o pedido no painel e **autoriza escolhendo as permissões** (marcar? cancelar?) ou recusa.
3. O paciente pode mudar as permissões ou **retirar a autorização**; o familiar pode deixar de acompanhar.
4. Tudo fica com data (pedido, resposta, encerramento) e gera aviso para a outra pessoa.

### Clínicas (app `clinicas`)
- **Cadastro de clínica** (conta do responsável + dados da clínica). A clínica **só aparece para os pacientes depois que o administrador aprova** no /admin (ação "Aprovar").
- **Gestão:** dados da clínica, profissionais (nome, registro, especialidade), serviços (especialidade, duração, presencial/online, valor opcional, orientações, quem atende).
- **Abrir horários em lote:** profissional, período (até 60 dias), dias da semana, horário de início/fim, duração e intervalo. Não cria no passado nem por cima de horários existentes; máximo de 500 por vez.
- **Agenda semanal:** cada horário com situação (livre, aguardando, confirmada, bloqueado, já passou), filtro por profissional, bloquear/liberar/apagar.
- **Páginas públicas:** lista de clínicas com filtros (tipo de atendimento, cidade, presencial/online, nome) e página da clínica com serviços, próximo horário livre, contato, acessibilidade do local e profissionais.

### Agendamentos (app `agendamentos`)
- **Pedir consulta:** escolher o horário (botões agrupados por dia) → conferir resumo → enviar (com recado opcional). Começa como **"Aguardando a clínica"**.
- **Clínica:** confirma ou recusa (com mensagem opcional), cancela com motivo, registra como realizada depois do horário. Botão rápido "Confirmar" no painel.
- **Paciente/familiar autorizado:** cancela (página de confirmação antes) e **troca o horário** (remarcar).
- **Histórico:** cada mudança registra quem fez, quando e a observação.
- **Avisos dentro do site:** contador no topo ("Avisos 2"), página de avisos. Não enviamos e-mail/SMS.
- Listas: próximas / anteriores (e "pedidos aguardando" para a clínica).

### Assistente virtual (app `assistente`)
- Conversa guiada em 5 passos com barra de progresso: **atendimento → clínica → serviço → horário → conferir**. Todos os dados vêm do banco.
- Também: ver minhas consultas, cancelar/trocar, dúvidas frequentes (9 respostas verdadeiras sobre o sistema), emergência.
- **Quatro jeitos de falar:** Acolhedora, Objetiva, Descontraída e Formal (salvo na conta).
- **Texto livre:** a pessoa pode escrever ("quero marcar dentista"). Regras de palavras-chave levam ao passo certo. **Emergência e sofrimento emocional são verificados primeiro** (SAMU 192, CVV 188, Bombeiros 193). Sintomas → a assistente diz que não diagnostica e oferece marcar consulta.
- **"Ouvir a mensagem":** lê a fala em voz alta com a voz do próprio navegador (some se o navegador não tiver voz).
- Se a pessoa não estiver logada, no último passo ela entra/cria conta e **volta para o mesmo ponto**.

### Painéis (um por tipo de conta, em `/painel/`)
- **Paciente:** atalhos, próximas consultas, avisos novos, pedidos de familiares, quem me ajuda.
- **Familiar:** cada pessoa acompanhada com permissões, próximas consultas e botão "Marcar para…".
- **Clínica:** números do dia, primeiros passos (se faltar algo), pedidos com botão Confirmar, agenda de hoje, próximas confirmadas.
- **Administrador:** clínicas aguardando aprovação e totais, com link para o /admin.

### Interface e acessibilidade
Ver seção 8.

### Dados de demonstração
`python manage.py popular_demo` cria 8 especialidades, 4 clínicas fictícias aprovadas (com profissionais, serviços e ~660 horários para 14 dias úteis) e contas de paciente, familiar e clínicas, além de 5 consultas em situações diferentes. Não duplica se rodar de novo; `--recriar` apaga e cria de novo. **Senha das contas de demonstração e lista de e-mails: README, seção "Contas de demonstração".**

## 6. Banco de dados: modelos e relacionamentos

```
Usuario (tipo: paciente | familiar | clinica | admin)
  │1──1 Clinica (responsavel)
  │1──N Agendamento (paciente)        │1──N Notificacao
  │1──N Autorizacao (como paciente)   │1──N Autorizacao (como familiar)

Especialidade 1──N Profissional        Especialidade 1──N Servico
Clinica 1──N Profissional              Clinica 1──N Servico
Servico N──N Profissional (quem faz o serviço)
Profissional 1──N Horario
Horario 1──N Agendamento (no máximo UM ativo)
Servico 1──N Agendamento
Agendamento 1──N HistoricoAgendamento
Agendamento 0..1──1 Agendamento (remarcado_de → remarcado_para)
```

| Tabela | Campos principais |
| --- | --- |
| `Usuario` | email (login, único, minúsculo), nome, telefone, tipo, termos_aceitos_em, personalidade |
| `Autorizacao` | paciente, familiar, parentesco, status (pendente/ativa/recusada/revogada), pode_agendar, pode_cancelar, datas |
| `Especialidade` | nome, descricao, palavras_chave (para a assistente) |
| `Clinica` | responsavel, nome, telefone, endereço, cidade/UF, acessibilidade, **aprovada**, **demonstracao** |
| `Profissional` | clinica, nome, registro, especialidade, ativo |
| `Servico` | clinica, especialidade, nome, duracao_minutos, modalidade, preco (opcional), orientacoes, profissionais, ativo |
| `Horario` | profissional, inicio, fim, bloqueado |
| `Agendamento` | paciente, horario, servico, criado_por, status, observacao, mensagem_clinica, remarcado_de |
| `HistoricoAgendamento` | agendamento, status_anterior, status_novo, autor, observacao, criado_em |
| `Notificacao` | usuario, texto, agendamento, link, lida |

**Migrações:** agora vêm prontas no projeto (`*/migrations/0001_initial.py` etc.). Não é preciso rodar `makemigrations` para instalar; só `migrate`.

## 7. Regras de negócio importantes

1. **Um horário só pode ter UM agendamento ativo** (aguardando ou confirmado). Garantido em `regras.py` **e** no banco (restrição `um_agendamento_ativo_por_horario`), mesmo com dois cliques no mesmo segundo.
2. **Um profissional não tem horários sobrepostos** (verificado ao abrir horários e no `Horario.clean`). O banco também impede dois horários com o mesmo início para o mesmo profissional e fim antes do início.
3. **Um paciente não pode ter duas consultas ativas no mesmo horário**, mesmo em clínicas diferentes. As telas já escondem horários que bateriam com consultas do paciente.
4. Horário só pode ser pedido se começar daqui a **pelo menos 30 minutos**, não estiver bloqueado, for de um profissional ativo que faz o serviço, e durar pelo menos o tempo do serviço.
5. Máximo de **10 consultas futuras ativas** por paciente (evita abuso).
6. Só clínicas **aprovadas** aparecem e recebem pedidos.
7. **Quem pode fazer o quê** (`regras.acoes_permitidas`):

| Ação | Quem | Quando |
| --- | --- | --- |
| Pedir | Paciente (para si) ou familiar com "pode marcar" | Horário livre e futuro |
| Confirmar / Recusar | Só a clínica dona | Pedido aguardando, antes do horário |
| Cancelar | Paciente, familiar com "pode cancelar", ou a clínica | Ativa e antes do horário |
| Trocar horário (remarcar) | Paciente, ou familiar com as duas permissões | Ativa e antes do horário |
| Registrar como realizada | Só a clínica dona | Confirmada e depois do horário |

8. **Remarcar** = o agendamento antigo vira "remarcado" e nasce um pedido novo ligado a ele; se o novo horário falhar, nada muda (transação).
9. Pedido nunca respondido cujo dia passou aparece como **"Sem resposta da clínica"**.
10. Contas de clínica e de administrador **não marcam consultas** e **não se apagam pela tela** (afetaria pacientes).
11. Desativar em vez de apagar profissionais/serviços; horários com histórico não podem ser apagados (só bloqueados).

## 8. Segurança, LGPD e acessibilidade

**Segurança**

| Proteção | Onde |
| --- | --- |
| Senhas com hash PBKDF2 + 4 validadores | Django (`settings.py`) |
| Bloqueio após 5 senhas erradas (15 min) | `usuarios/seguranca.py` |
| CSRF em todo formulário; sair só por POST | templates + Django |
| XSS: tudo que vem do usuário é escapado; sem `|safe` em dados de usuário | templates |
| **CSP**: só scripts/estilos do próprio site; nenhum JS dentro do HTML | `core/middleware.py` |
| X-Frame-Options DENY, nosniff, Referrer-Policy, Permissions-Policy | `settings.py`, middleware |
| Permissões por tipo de conta (`@somente`) e por objeto (`papel_no_agendamento`) | `usuarios/decoradores.py`, `agendamentos/regras.py` |
| Consulta de outra pessoa → **404** (não revela que existe) | `agendamentos/views.py` |
| Toda consulta da gestão filtra pela clínica de quem está logado | `clinicas/views.py` |
| Redirecionamentos só para o próprio site | `usuarios/views.py`, `assistente/views.py` |
| Segredos no `.env` (fora do Git) | `.env.example` |
| Modo produção: `USAR_HTTPS=True` liga cookies seguros, HSTS e redirecionamento HTTPS | `settings.py` |

`python manage.py check --deploy` com `DEBUG=False` e `USAR_HTTPS=True` deixa apenas 2 avisos opcionais (HSTS para subdomínios e "preload"), que dependem do domínio final.

**LGPD**
- Dados mínimos: nome, e-mail, telefone opcional. **Não pedimos CPF nem dados de saúde**; os campos de recado avisam para não escrever sintomas.
- Consentimento registrado com data (`termos_aceitos_em`); consentimento do familiar com datas de pedido/resposta/encerramento.
- Direitos do art. 18 implementados em "Meus dados": ver, corrigir, **baixar (portabilidade)** e **apagar**.
- A assistente **não guarda** o texto digitado (POST, sem gravar; não aparece no endereço).
- Clínica vê apenas os pacientes das próprias consultas.

**Acessibilidade**
- Letra em 4 tamanhos, modo escuro, ambos lembrados no navegador; aplicados antes de a página aparecer.
- Botões e alvos de toque com pelo menos 44 px de altura (os principais têm cerca de 58 px); horários como botões (sem digitar datas).
- `lang="pt-BR"`, link "Pular para o conteúdo", foco visível, `aria-current` no menu e nos passos.
- Campos com rótulo; ajuda e erro ligados ao campo (`aria-describedby`, `aria-invalid`); resumo de erros no topo que recebe o foco.
- Situações sempre escritas (não só cor); ícones decorativos escondidos do leitor de tela; textos extras invisíveis para botões repetidos ("Confirmar o pedido de Maria").
- Confirmação antes de ações irreversíveis (cancelar, apagar conta).
- Página "Acessibilidade" explica os recursos. Movimento reduzido respeitado.
- Layout testado em 375 px de largura sem rolagem horizontal.

## 9. Problemas encontrados e soluções

| Problema | Solução |
| --- | --- |
| **ZIP da Etapa 1 sem migrações:** `python manage.py test` falhava com "Dependency on app with no migrations: usuarios" se rodado antes do `makemigrations` | Migrações geradas e incluídas no projeto (`usuarios/migrations/0001_initial.py` igual ao que o README mandava gerar, mais `0002`) |
| Mensagem de erro do `.env` apontava para o "passo 6" do README (o certo é o 7) | Corrigido em `settings.py` |
| Botões da página inicial levavam ao painel provisório | Agora levam à assistente, às consultas e ao cadastro de clínica |
| Script do tema estava dentro do HTML (impedia a CSP) | Movido para `static/js/tema.js` |
| Animação "digitando" atrasava o texto em todas as falas | Ficou só na página inicial |
| Durante o teste no navegador, o sistema recusou marcar duas consultas da Maria no mesmo horário (regra 3 funcionando), mas a tela mostrava o horário | As listas agora escondem horários que conflitam com consultas do paciente |
| Meses com maiúscula ("de Novembro") | Filtros `lower|capfirst` |
| Página da clínica passava da largura no celular (e-mail longo) | Grade do painel lateral com `minmax(0, 1fr)` e quebra de palavras longas |
| Testes levavam 5 minutos (PBKDF2 é lento de propósito) | Hash rápido **só** em `manage.py test` (4 segundos); o site continua com PBKDF2 |

## 10. Testes realizados e resultados

**Automáticos:** `python manage.py test` → **154 testes, todos OK** (≈4 s).

| App | Testes | O que cobrem |
| --- | --- | --- |
| `usuarios` | 35 | modelo, validadores, cadastro (paciente/familiar, next seguro), bloqueio de login, meus dados, baixar/apagar conta, fluxo completo de familiares |
| `clinicas` | 28 | abrir horários (quantidade, intervalo, sem duplicar, sem sobrepor, dias da semana, passado), formulário, modelo Horario, páginas públicas e filtros, aprovação, gestão e isolamento entre clínicas |
| `agendamentos` | 44 | horários livres, todas as regras de pedido, restrição no banco, conflito do paciente, limite, permissões de familiar, confirmar/recusar/cancelar/concluir/remarcar, páginas e acesso indevido (404) |
| `assistente` | 29 | entender frases (emergência primeiro), 4 jeitos, passos da conversa com dados reais, login no meio, texto não guardado, redirecionamento seguro |
| `core` | 18 | páginas gerais, painel por tipo, cabeçalhos de segurança, sem script inline, XSS, filtros, `popular_demo` |

**Verificações manuais feitas nesta sessão (navegador interno, servidor local):**
- Varredura automática abrindo 92 páginas com 5 perfis (anônimo, paciente, familiar, outro paciente, clínica): todas responderam como esperado (os únicos 404/403 eram acessos que devem ser negados).
- Fluxo completo: login da paciente → assistente → Psicologia → clínica → serviço → horário → conferir → enviar → "Prontinho". Depois, login da clínica → pedido no painel → Confirmar → consulta em "Próximas confirmadas".
- Painel da familiar e detalhe da consulta com histórico.
- Agenda semanal da clínica (computador e celular 375 px).
- Nenhum erro no console do navegador (a CSP não bloqueou nada).

**Não verificado ainda:** ver relatório da sessão (`docs/RELATORIO_2026-11-27.md`), seção "O que não foi possível testar".

## 11. Pendências e próximas etapas

**Pendente / melhorias possíveis (nenhuma é obrigatória para o sistema funcionar):**
- "Esqueci minha senha" (precisa de envio de e-mail; hoje o administrador redefine pelo /admin).
- Lembretes fora do site (e-mail/SMS/WhatsApp) — exigiriam serviço externo; hoje os avisos aparecem só dentro da plataforma.
- O paciente convidar o familiar (hoje é o familiar quem pede e o paciente autoriza).
- Registrar "paciente faltou" (hoje só "realizada").
- Testes com leitores de tela reais (NVDA) e com pessoas idosas de verdade.
- Publicar na internet (exigiria servidor; avaliar opção gratuita e `USAR_HTTPS=True`).
- **Etapa de ensino** (combinada com a equipe): explicar cada pasta, tecnologia, fluxo e preparar a fala de cada integrante.

**Limitações conhecidas (documentadas de propósito):**
- O pedido de acesso de familiar mostra mensagens diferentes quando o e-mail não é de um paciente; isso permite descobrir se um e-mail tem conta de paciente (troca consciente por clareza para o usuário).
- O bloqueio de login fica na memória do servidor: reiniciar o `runserver` zera os contadores.
- A assistente entende só palavras-chave; frases muito diferentes caem em "não entendi" (e mostra os botões).

## 12. Decisões importantes tomadas durante o desenvolvimento

| Decisão | Motivo |
| --- | --- |
| Assistente **baseada em regras**, não em IA generativa | Orçamento zero, funciona sem internet, comportamento previsível e seguro em saúde (nunca "inventa") |
| Conversa da assistente **sem estado no banco** (passo no endereço) | Não guardar conversas (LGPD); botão Voltar do navegador funciona |
| Situação "reservado" do horário é **calculada**, não guardada | Evita dado desatualizado |
| Toda regra de agendamento em **um arquivo** (`regras.py`) | Fácil de testar, explicar e manter |
| **Familiar pede, paciente autoriza** (com permissões separadas) | O idoso só toca em "Autorizar"; quem digita e-mail é o familiar |
| Clínica precisa de **aprovação do administrador** | Evita clínicas falsas aparecendo para idosos |
| Agendamento começa como **pedido** e a clínica confirma | Reflete como clínicas funcionam e evita prometer o que a clínica não confirmou |
| Avisos **só dentro do site** | Sem serviço pago de e-mail/SMS |
| Apagar conta **apaga as consultas** do paciente (cascata) | Direito de eliminação (LGPD); as clínicas recebem aviso das consultas futuras |
| Migrações versionadas no projeto | Instalação mais simples e igual para os cinco |

### Conflitos com documentos antigos (e o que vale agora)

- **TCC antigo (`legado/tcc/`)** fala em IA com processamento de linguagem natural que "aprende", aplicativo móvel, delivery, comércio, pagamentos e atendimento 24h para vários setores. **Vale a decisão atual:** site responsivo (não app), foco em **saúde e pessoas idosas**, assistente **guiada por regras** (não aprende sozinha), sem pagamentos e sem integrações externas. O texto do TCC precisa ser reescrito com esse foco (tarefa do Papel 5 na Etapa 1).
- **Site antigo (`legado/codigo/`)** tinha páginas para barbearias, academias, delivery etc. **Não foram trazidas** para o sistema novo.
- **`docs/etapa-01.md`** dizia que o painel era provisório e que os botões levariam ao painel: isso mudou (ver seção 5). O "Passo 8 — makemigrations" do README antigo não é mais necessário.
- O planejamento antigo previa "situação reservado" guardada no horário e status "remarcado" sem ligação: hoje "reservado" é calculado e a remarcação liga o pedido novo ao antigo.
- A Etapa 1 cita um "exercício do XSS da auditoria", mas **nenhum arquivo de auditoria veio no ZIP**. O teste `test_nome_com_html_aparece_como_texto` cobre esse caso.
