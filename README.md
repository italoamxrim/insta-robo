# Robô do Instagram · Impulso Digital

Publica sozinho os posts da `fila.json` na @impulso.digitalweb, pela API oficial do Instagram.
Roda no GitHub Actions a cada 15 minutos. Não precisa de servidor.

## Como funciona

1. A imagem do post fica neste repositório e é publicada pelo GitHub Pages (a API exige um link público).
2. A `fila.json` diz **o que** postar, **quando** (horário de Brasília) e com **qual legenda**.
3. O GitHub Actions roda o `robo.py` a cada 15 minutos. Quando chega a hora, ele publica e anota em `publicados.json`.

## Configuração (uma vez só)

### 1. Conta profissional
No app do Instagram: **Configurações → Tipo de conta e ferramentas → Mudar para conta profissional** (Empresa).

### 2. App na Meta
1. Entre em **developers.facebook.com** e crie um app do tipo **Empresa**.
2. Adicione o produto **Instagram** → **API com login do Instagram**.
3. Em **Gerar tokens de acesso**, adicione a conta @impulso.digitalweb e gere o token.
   As permissões necessárias são `instagram_business_basic` e `instagram_business_content_publish`.
4. Esse token é de **longa duração (60 dias)**. Guarde só nos Secrets do GitHub, nunca no código nem no chat.

### 3. Secrets do GitHub
Neste repositório: **Settings → Secrets and variables → Actions → New repository secret**

| Nome | Valor |
| --- | --- |
| `IG_TOKEN` | o token gerado na Meta |
| `IG_USER_ID` | o ID da conta (veja o passo 4) |

### 4. Descobrir o IG_USER_ID e testar
No seu PC (com Python instalado), no terminal:

```
export IG_TOKEN="cole_o_token_aqui"
python3 robo.py --verificar
```

Ele mostra `@impulso.digitalweb` e o `IG_USER_ID`. Coloque esse número no Secret.

### 5. Ligar
Aba **Actions** → **Robô do Instagram** → **Enable** → **Run workflow** para o primeiro teste.

## Adicionar um post na fila

1. Suba a imagem (JPG, 1080 × 1350) na raiz do repositório.
2. Edite a `fila.json` e adicione:

```json
{
  "id": "2026-12-15-nome-do-post",
  "quando": "2026-12-15T19:30",
  "tipo": "imagem",
  "midia": "https://italoamxrim.github.io/insta-robo/NOME-DA-IMAGEM.jpg",
  "legenda": "Texto do post..."
}
```

Tipos aceitos: `imagem`, `reels` (link de um .mp4) e `story`.

## Manutenção

- **Token:** vence em 60 dias. Uma vez por mês, rode `python3 robo.py --renovar-token` e atualize o Secret `IG_TOKEN`.
- **Atraso:** o GitHub pode atrasar alguns minutos os agendamentos. O post sai na primeira rodada depois do horário.
- **Limite:** a API aceita até 50 posts a cada 24 horas por conta.
- **Erros** ficam no `robo.log`. Se um post falhar, o robô tenta de novo na rodada seguinte.
- **Stories com enquete:** a API não coloca adesivos (enquete, link). Esses continuam manuais.
