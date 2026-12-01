# Assistente virtual guiada

Este app não tem tabelas próprias. Ele contém a **lógica da conversa guiada**:

| Arquivo | O que faz |
| --- | --- |
| `conversa.py` | As falas nos quatro jeitos (Acolhedora, Objetiva, Descontraída, Formal), as dúvidas frequentes e a função `entender()`, que lê o texto digitado e descobre a intenção por palavras-chave |
| `views.py` | Os passos da conversa: início, marcar (atendimento → clínica → serviço → horário → conferir), pronto, minhas consultas, cancelar, dúvidas, emergência e sintomas |
| `tests.py` | 29 testes automáticos |

Princípios (vale repetir na apresentação):

- **Não é inteligência artificial generativa** e não usa nenhuma API paga. São regras escritas pela equipe. Por isso funciona sem internet e nunca "inventa" uma resposta.
- Busca clínicas, serviços e horários **reais** no banco de dados a cada passo.
- **Nunca** diagnostica, receita remédio ou substitui um profissional de saúde.
- Em emergência, orienta ligar para o **SAMU (192)**; em sofrimento emocional, para o **CVV (188)**. Esses sinais são verificados antes de qualquer outra coisa.
- **Não guarda conversas:** cada passo é um endereço (`/assistente/?passo=...`) e o texto digitado é lido e descartado.

Para mudar uma fala, edite o dicionário `FALAS` em `conversa.py`. Para ensinar uma palavra nova (ex.: "ortopedista"), cadastre-a nas **palavras-chave** da especialidade, pelo `/admin`.
