# 🔧 TechFix

Sistema web de gestão para assistência técnica, feito com Python e Flask. Usa SQLite no computador e MySQL na nuvem.

## Funcionalidades

- Login com perfis de acesso: **administrador** e **técnico**
- Clientes: cadastro, busca, edição e exclusão
- Produtos e peças, com alerta de estoque baixo
- Ordens de serviço com status, mão de obra e peças utilizadas
- Baixa automática no estoque e devolução ao cancelar a ordem
- Painel com gráficos de ordens por status e faturamento por mês
- Impressão da ordem de serviço (ou salvar em PDF)
- Segurança: veja a seção [Segurança](#segurança)

## Como rodar

```bash
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
flask --app app seed           # dados de demonstração + administrador
flask --app app run --debug
```

O `seed` mostra **uma única vez** o e-mail e uma senha aleatória do administrador.
Anote, entre em http://127.0.0.1:5000 e troque a senha em **Minha senha**.
Para escolher você mesmo o e-mail e a senha: `flask --app app criar-admin`.

Novos usuários são criados pelo administrador, na tela **Usuários**.

## Testes

```bash
python -m pytest
```

## Estrutura

```
app/
  auth.py       login e registro
  painel.py     tela inicial
  clientes.py   cadastro de clientes
  produtos.py   produtos e estoque
  ordens.py     ordens de serviço
  db.py         conexão e dados de demonstração
  schema.sql    tabelas (SQLite)
  schema_mysql.sql  tabelas (MySQL)
  templates/    telas (Jinja)
  static/       CSS
tests/          testes automatizados
```

## Publicar na web

Veja o passo a passo em [PUBLICAR.md](PUBLICAR.md).

## Segurança

| Proteção | Como funciona |
| --- | --- |
| Nenhuma senha no código | O administrador recebe senha aleatória (`seed`), escolhida no terminal (`criar-admin`) ou definida por variável de ambiente no servidor. |
| Cadastro fechado | Não existe página pública de cadastro; só o administrador cria contas. |
| Perfis de acesso | Técnicos usam o sistema; só administradores gerenciam usuários e excluem clientes e produtos. |
| Senhas fortes | Mínimo de 10 caracteres, com letras e números. Guardadas com hash (nunca em texto). |
| Limite de tentativas | 5 erros por e-mail (ou 20 por IP) bloqueiam o login por 15 minutos. |
| Não revela e-mails | A mensagem e o tempo de resposta são iguais para e-mail inexistente e senha errada. |
| Sessão | Expira em 8 horas, cookie `HttpOnly`, `SameSite=Lax` e só HTTPS no servidor. Trocar a senha ou excluir o usuário encerra as sessões abertas. |
| CSRF | Todo formulário POST leva um token; sair da conta também é POST. |
| SQL injection | Todas as consultas são parametrizadas. |
| XSS | O Jinja escapa o HTML e a política CSP bloqueia scripts de fora e scripts dentro do HTML. |
| Cabeçalhos | `Content-Security-Policy`, `X-Frame-Options`, `X-Content-Type-Options`, `Referrer-Policy`, `Permissions-Policy` e HSTS no servidor. |
| Cache | Páginas com login não ficam guardadas no navegador (o "voltar" depois de sair não mostra dados). |
| Chave secreta | No servidor, o app não liga sem `SECRET_KEY`. No computador, é gerada e guardada em `instance/` (fora do Git). |
| Tamanho | Requisições acima de 1 MB são recusadas. |

**Ainda não tem** (boas ideias para estudar): recuperação de senha por e-mail,
autenticação em dois fatores e registro (log) de quem alterou o quê.
