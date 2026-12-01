# Relatório da sessão de desenvolvimento — 27/11/2026

Sessão em que o Claude assumiu a implementação técnica, partindo do ZIP da Etapa 1, e construiu as Etapas 2, 3 e 4 de uma vez.
Regra deste relatório: **só está como "testado" o que foi de fato executado.**

---

## 1. O que foi implementado

**Clínicas (Etapa 2)**
- Modelos `Especialidade`, `Clinica`, `Profissional`, `Servico` e `Horario`, com migrações.
- Cadastro de clínica (conta do responsável + clínica), com **aprovação pelo administrador** antes de aparecer para pacientes.
- Área de gestão da clínica: dados, profissionais, serviços, **abrir horários em lote**, agenda semanal (bloquear, liberar, apagar).
- Páginas públicas: lista de clínicas com filtros e página de cada clínica com o próximo horário livre de cada serviço.

**Agendamentos (Etapa 3)**
- Modelos `Agendamento`, `HistoricoAgendamento` e `Notificacao`.
- Todas as regras em `agendamentos/regras.py`: pedir, confirmar, recusar, cancelar, registrar como realizada e **remarcar**.
- Proteção contra conflito em três níveis: um agendamento ativo por horário (também no banco), horários sem sobreposição por profissional e paciente sem duas consultas no mesmo horário.
- Telas: escolher horário, conferir e enviar, lista (próximas/anteriores/pedidos), detalhe com histórico, cancelar com confirmação, trocar horário, avisos com contador no topo.

**Assistente e perfis (Etapa 4)**
- Assistente guiada em 5 passos com dados reais, 4 jeitos de falar, dúvidas frequentes, emergência (192/188/193), texto livre por palavras-chave (sem guardar o texto) e botão "Ouvir a mensagem".
- **Familiar autorizado:** o familiar pede acesso, o paciente autoriza escolhendo as permissões (ver / marcar / cancelar), pode mudar ou retirar a qualquer momento.
- Painel diferente para paciente, familiar, clínica e administrador.
- **LGPD:** "Meus dados" (corrigir, trocar senha, baixar tudo em JSON, apagar a conta).
- Segurança extra: bloqueio após 5 senhas erradas, cabeçalho CSP, Permissions-Policy, páginas de erro 403/404/500/CSRF amigáveis, configuração de HTTPS para produção.
- Acessibilidade: resumo de erros que recebe o foco, campos ligados à ajuda e ao erro, `aria-current`, textos extras para leitores de tela, página "Acessibilidade".
- Comando `python manage.py popular_demo` com dados fictícios (4 clínicas, cerca de 660 horários, contas e 5 consultas em situações diferentes).

**Tamanho do trabalho:** cerca de 4.900 linhas de Python (sem migrações), 48 templates, 1.200 linhas de CSS e 3 arquivos de JavaScript.

## 2. O que foi corrigido da Etapa 1

| Problema | Correção |
| --- | --- |
| O ZIP não trazia as migrações: `python manage.py test` quebrava com "Dependency on app with no migrations: usuarios" se rodado antes do `makemigrations` | Migrações incluídas no projeto; o README não pede mais `makemigrations` |
| O erro de `.env` mandava ver o "passo 6" (o certo era o 7) | Corrigido |
| Botões da página inicial levavam a um painel provisório | Levam às funcionalidades reais |
| Script do tema escrito dentro do HTML (impedia a CSP) | Movido para `static/js/tema.js` |
| Painel provisório com datas de etapas | Substituído pelos painéis reais por tipo de conta |
| Política de privacidade prometia direitos sem tela correspondente | A página "Meus dados" implementa ver, corrigir, baixar e apagar |

## 3. Testes automáticos executados

Ambiente usado: Windows 10, **Python 3.13.17 portátil** (baixado com a autorização de vocês para uma pasta temporária, sem instalar nada no Windows), **Django 5.2.19**, python-dotenv 1.2.4.

| Execução | Resultado |
| --- | --- |
| Os 11 testes originais da Etapa 1 (depois de criar a migração) | **11 OK** |
| `python manage.py test` (suíte nova) | **154 testes, todos OK, em cerca de 4 s** |
| `python manage.py check` | Nenhum problema |
| `python manage.py makemigrations --check` | Nenhuma migração faltando |
| `python manage.py check --deploy` com `DEBUG=False` e `USAR_HTTPS=True` | Só 2 avisos opcionais de HSTS (dependem do domínio final) |
| **Instalação do zero** numa cópia limpa, seguindo o README (criar `.env`, `migrate`, `popular_demo`, `test`) | Tudo funcionou; 154 testes OK |
| `popular_demo` rodado duas vezes seguidas | Não duplicou nada |

Distribuição dos testes: usuarios 35 · clinicas 28 · agendamentos 44 · assistente 29 · core 18.

## 4. O que foi testado manualmente (navegador interno, servidor local)

- **Varredura automatizada:** 92 acessos com 5 perfis (anônimo, paciente, familiar, outro paciente, clínica). 89 abriram normalmente; os 3 restantes eram bloqueios esperados (página inexistente → 404, paciente abrindo consulta de outra pessoa → 404, clínica abrindo página de familiares → 403).
- **Fluxo completo de marcação** como a paciente de demonstração: login → assistente → Psicologia → clínica → serviço online → horário → conferir → enviar → "Prontinho".
  - Durante esse teste o sistema **recusou** um horário que batia com outra consulta da paciente (regra funcionando). Isso levou à melhoria de **esconder** esses horários da lista.
- **Clínica:** o pedido apareceu no painel; o botão "Confirmar" funcionou e a consulta passou para "Próximas confirmadas". A agenda semanal abriu com as situações corretas.
- **Familiar:** painel com as consultas da paciente e as permissões; detalhe da consulta com histórico e mensagem da clínica.
- **Cadastro:** formulário vazio enviado → o foco foi para o resumo de erros, com os campos marcados como inválidos e ligados à mensagem.
- **Celular (375 px):** 11 páginas conferidas sem rolagem horizontal (uma página da clínica passava da largura e foi corrigida).
- **Console do navegador:** nenhum erro, ou seja, a CSP não bloqueou nada.
- **Modo escuro:** visto apenas na página inicial.

## 5. O que NÃO foi possível testar

- **No computador de vocês.** Tudo rodou num Python portátil. Instalação, versões e caminhos de vocês só serão confirmados quando seguirem o README.
- **Git:** o Git não está instalado neste computador, então **nada foi commitado**. A pasta `.git` veio do ZIP original e continua com o histórico da Etapa 1; as mudanças desta sessão aparecem como "não registradas" até vocês rodarem o passo 14 do README.
- **Leitores de tela reais** (NVDA, VoiceOver). Foram conferidos só os atributos de acessibilidade no código e no navegador.
- **Áudio do botão "Ouvir a mensagem":** o botão aparece (o navegador tem a função de voz), mas não deu para ouvir o resultado.
- **Outros navegadores** (Firefox, Safari, Edge) e **celulares de verdade**. Só o navegador interno, inclusive em tamanho de celular simulado.
- **Painel /admin no navegador:** a aprovação de clínicas pelo /admin não foi clicada na tela (o cadastro de clínica e a regra de "só aprovadas aparecem" têm testes automáticos).
- **Algumas telas só foram verificadas por teste automático, sem abrir no navegador:** apagar conta, trocar senha, baixar dados, cadastro de clínica, responder pedido de familiar, cancelar e remarcar.
- **Dois cliques simultâneos de verdade** no mesmo horário: a proteção do banco foi testada criando o segundo agendamento direto, não com duas pessoas ao mesmo tempo.
- **Publicação na internet com HTTPS:** só a verificação `check --deploy`.

## 6. O que ainda está pendente

- **Etapa de ensino** (combinada): explicar cada pasta, tecnologia e fluxo, e preparar a fala de cada integrante.
- Reescrever o texto do TCC com o foco atual (o TCC em `legado/` fala de IA que aprende, app móvel, delivery e pagamentos; ver `CONTEXTO_DO_PROJETO.md`, seção 12).
- Melhorias opcionais: "esqueci minha senha" (precisaria de e-mail), lembretes fora do site, o paciente convidar o familiar, registrar falta do paciente, testes com pessoas idosas reais e com leitor de tela.
- Limitações conhecidas estão listadas no `CONTEXTO_DO_PROJETO.md`, seção 11.

## 7. Como executar a versão atualizada

1. Extraiam o ZIP numa **pasta nova** (ex.: `C:\Projetos\a-recepcionista-v2`). Se instalaram a Etapa 1, não precisam aproveitar o banco antigo.
2. Sigam o `README.md` a partir do **passo 4**. Os comandos principais, já com o ambiente ativado, são:

```
pip install -r requirements.txt
copy .env.example .env
python manage.py migrate
python manage.py popular_demo
python manage.py createsuperuser
python manage.py test
python manage.py runserver
```

(No passo 7 do README, coloquem a chave secreta no `.env` antes do `migrate`.)

3. Abram http://127.0.0.1:8000 e usem as **contas de demonstração** do README (seção do passo 9) e o **roteiro de teste** do passo 13.
4. Depois que estiver funcionando, registrem no Git (passo 14).

Se algo der errado, mandem o print do terminal com a mensagem completa.
