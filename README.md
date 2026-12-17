# Sol — música 🎵

Parte de música do bot **Sol** do servidor **Alves Cloud 3D**.
É o **mesmo bot Sol de sempre** (não é um bot novo): ela entra na call de
voz de quem pediu, toca a música e **sai sozinha quando a fila acaba**.

## Comandos

| Comando | O que faz |
| --- | --- |
| `!tocar <nome ou link>` | Entra na tua call e toca (ou entra na fila) |
| `!pular` | Pula a música atual |
| `!parar` | Para tudo e sai da call |
| `!fila` | Mostra o que tá tocando e a fila |
| `!ajuda` | Lista os comandos |

Exemplo: entra numa call de voz e escreve num canal de texto:
`!tocar 300 no 7`

## Como fica a Sol depois disso

- A Sol passa a aparecer **ONLINE 24 horas** no servidor (antes ela
  aparecia offline), porque essa parte de música fica ligada o tempo todo
  na hospedagem.
- Os **comandos de música respondem na hora**.
- Os **modelos 3D continuam igual**: no ritmo de ~2 minutos, do jeito que
  já funciona hoje. Nada muda neles.

## Onde roda

Na **FadeHost** (fadehost.com), plano grátis: 1 bot 24/7, 256 MB de RAM,
sem cartão e sem precisar renovar. Só precisa de e-mail verificado.
O FFmpeg já vem instalado lá, não precisa instalar nada a mais.

> Limite do plano grátis: 1 GB de tráfego por dia. Dá pra muitas horas de
> música por dia, mas se tocar o dia inteiro sem parar pode bater no limite.

## ⚠️ O token da Sol — lê isso antes de mexer

- O token é a "senha" da Sol. Ele vai **só** no painel da FadeHost, como
  variável de ambiente `DISCORD_TOKEN`. **Nunca** no código, nunca no
  GitHub, nunca mandado no chat pra ninguém.
- **Cuidado com o botão "Reset Token"** no portal do Discord: se apertar,
  o token antigo **para de funcionar na hora** e a Sol dos modelos 3D
  **quebra** até o token novo ser atualizado aqui com o Chefe.
  Então: só aperta Reset Token se for colar o token novo nos dois lugares
  (FadeHost + avisar o Chefe pra atualizar aqui). Se o portal mostrar o
  token atual sem precisar resetar, melhor ainda: copia e cola direto.

## Passo a passo (só o dono faz, uma vez)

### 1. Pegar o token da Sol no Discord

1. Abre **discord.com/developers/applications** e entra com tua conta.
2. Clica na aplicação **Sol** que já existe (a mesma dos modelos 3D).
   **Não cria aplicação nova.**
3. No menu da esquerda, aba **Bot**.
4. Desce até **Privileged Gateway Intents** e confere se
   **MESSAGE CONTENT INTENT** tá **ligado**. Se não tiver, liga e salva
   (Save Changes). Sem isso, a Sol não lê os comandos `!tocar`.
5. Ainda na aba **Bot**, em **Token**: se der pra copiar o token atual,
   copia. Se só tiver o botão **Reset Token**, lê o aviso ⚠️ acima antes:
   resetar quebra a Sol 3D até atualizar aqui — faz isso só se for colar
   o novo na FadeHost na hora **e** avisar o Chefe pra atualizar aqui também.
6. Não precisa convidar de novo: a Sol já tá no servidor. Só confere se ela
   tem permissão de **Connect** (conectar) e **Speak** (falar) nos canais
   de voz — se não tiver, ajusta no cargo dela no servidor.

### 2. Criar a conta na FadeHost

1. Abre **fadehost.com** → criar conta com teu e-mail.
2. Confirma o e-mail (chega um link na caixa de entrada).
   Sem cartão, sem SMS.

### 3. Subir o código e ligar

Na FadeHost dá pra fazer de dois jeitos:

**Jeito A — upload do código (mais simples, sem GitHub):**
1. No painel, escolhe hospedar um bot novo → opção de **upload do código**.
2. Envia os arquivos desta pasta (`bot.py`, `requirements.txt`, `Procfile`).
3. Nas **variáveis de ambiente** (Environment), adiciona:
   - Nome: `DISCORD_TOKEN`
   - Valor: o token da Sol copiado no passo 1
4. Comando de início (start command), se pedir: `python bot.py`
5. Clica **Deploy** e olha o console: tem que aparecer
   `Sol (musica) online como ...`

**Jeito B — pelo GitHub:**
1. Cria um repositório novo no teu GitHub (pode ser privado), ex.: `sol-musica`.
2. Sobe os arquivos desta pasta pra ele (botão **Add file → Upload files**
   no site do GitHub funciona pelo celular). **Sem o token** — ele nunca
   vai pro GitHub.
3. Na FadeHost, conecta o GitHub, escolhe o repositório `sol-musica`,
   coloca a variável `DISCORD_TOKEN` igual ao jeito A e clica **Deploy**.
   Cada atualização no GitHub faz deploy novo sozinho.

### 4. Testar

1. A Sol aparece **online** no servidor.
2. Entra numa call de voz.
3. Num canal de texto, escreve: `!tocar 300 no 7`
4. A Sol entra na call e toca. 🎶
5. `!pular` pula, `!parar` para e sai, e quando a fila acaba ela sai sozinha.

## Se der erro

- **Erro de intents no console** → o MESSAGE CONTENT INTENT não foi ligado
  (passo 1.4). Liga lá e reinicia o bot pelo painel da FadeHost.
- **Token inválido** → o token colado não é o atual. Se alguém resetou o
  token no portal, tem que atualizar **nos dois lugares**: na FadeHost e
  aqui com o Chefe (senão a Sol 3D fica quebrada).
- **Sol online mas não entra na call** → confere se ela tem permissão de
  **Connect** e **Speak** no canal de voz.
- **Música não acha** → tenta o nome com o artista, ex.: `!tocar 300 no 7 MC GP`.
- **Modelo 3D demorando ~2 min** → isso é o normal de sempre, não é erro
  da música.

## Arquivos

- `bot.py` — o bot inteiro (discord.py + yt-dlp, stream sem baixar arquivo)
- `requirements.txt` — dependências que a FadeHost instala sozinha
- `Procfile` — comando de início: `python bot.py`
