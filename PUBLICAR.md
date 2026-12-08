# Como publicar o TechFix na web

Você vai usar três serviços: **GitHub** (código), **TiDB Cloud Starter** (banco
compatível com MySQL) e **Render** (site). Os planos podem mudar; confira as
condições na hora do cadastro.

## 1. Código no GitHub

Crie um repositório vazio chamado `techfix` e, dentro da pasta do projeto:

```bash
git init
git add .
git commit -m "TechFix"
git branch -M main
git remote add origin https://github.com/SEU_USUARIO/techfix.git
git push -u origin main
```

## 2. Banco de dados (TiDB Cloud)

1. Crie uma conta em https://tidbcloud.com
2. Crie uma instância **Starter** (gratuita), de preferência na região AWS N. Virginia.
3. No **SQL Editor**, rode: `CREATE DATABASE techfix;`
4. Clique em **Connect**, gere uma senha e anote host, porta, usuário e senha.
5. Monte o endereço:

```
mysql://USUARIO:SENHA@HOST:4000/techfix
```

O usuário tem um prefixo (algo como `abc123.root`); copie inteiro. Se a senha
tiver `@`, `#`, `/`, `:` ou `?`, gere outra.

As tabelas são criadas sozinhas quando o site liga.

## 3. Site (Render)

1. Crie uma conta em https://render.com entrando com o GitHub.
2. Clique em **New > Blueprint** e escolha o repositório `techfix`.
3. O Render vai pedir três valores:
   - `DATABASE_URL`: o endereço do passo 2.
   - `ADMIN_EMAIL`: o seu e-mail de acesso.
   - `ADMIN_PASSWORD`: uma senha forte (mínimo de 10 caracteres, com letras e
     números). Use uma senha que você **não usa em nenhum outro lugar**.
4. Confirme e espere terminar. O Render mostra o link do site.

Se o Render não aceitar o `_` no nome (acontece com alguns teclados de celular),
use os nomes sem ele: `SECRETKEY`, `ADMINEMAIL`, `ADMINPASSWORD`, `SEEDDEMO`
e `DATABASEURL`. O TechFix aceita as duas formas.

Entre com o e-mail e a senha que você definiu. Depois de entrar, você pode
trocar a senha em **Minha senha**; a variável `ADMIN_PASSWORD` só é usada
para criar o administrador na primeira vez.

## Cuidados

- **Nunca coloque senhas no código** nem no GitHub: `DATABASE_URL`,
  `ADMIN_PASSWORD` e `SECRET_KEY` ficam só nas variáveis de ambiente do Render.
- Se uma senha vazar, troque-a na hora (no TiDB, no Render ou em **Minha senha**).
- `SEED_DEMO=1` coloca clientes e produtos fictícios. Para usar com dados reais,
  apague essa variável no Render antes de cadastrar clientes de verdade.
- No plano gratuito do Render, o site "dorme" após 15 minutos sem acesso e o
  primeiro acesso seguinte leva cerca de 1 minuto.

## Testar com MySQL (opcional)

Crie outro banco (`CREATE DATABASE techfix_test;`) e rode os testes nele.
Eles **apagam as tabelas**, por isso só aceitam nomes terminados em `_test`.

```bash
# Mac/Linux
TEST_DATABASE_URL="mysql://USUARIO:SENHA@HOST:4000/techfix_test" python -m pytest

# Windows (PowerShell)
$env:TEST_DATABASE_URL="mysql://USUARIO:SENHA@HOST:4000/techfix_test"; python -m pytest
```
