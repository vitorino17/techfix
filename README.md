# 🔧 TechFix

[![Testes](https://github.com/vitorino17/techfix/actions/workflows/testes.yml/badge.svg)](https://github.com/vitorino17/techfix/actions/workflows/testes.yml)
![Python](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-3-000000?logo=flask&logoColor=white)
![MySQL](https://img.shields.io/badge/MySQL-SQLite-4479A1?logo=mysql&logoColor=white)

**Sistema web de gestão para assistências técnicas**: clientes, estoque de peças,
ordens de serviço e faturamento em um só lugar, com controle de acesso por perfil.

Projeto pessoal desenvolvido por **Guilherme Vitorino de Alcântara**, estudante de
Ciência de Dados e Machine Learning.

![Painel do TechFix](docs/img/painel.png)

---

## O problema

Assistências técnicas pequenas costumam controlar consertos em cadernos ou planilhas.
Isso gera peças que somem do estoque, ordens esquecidas e nenhuma visão do faturamento.

## A solução

O TechFix organiza o fluxo de um conserto do começo ao fim:

1. **Cliente** é cadastrado (nome, telefone, e-mail).
2. **Ordem de serviço** é aberta com o equipamento, o defeito e o valor da mão de obra.
3. **Peças** usadas saem do estoque automaticamente e entram no total da ordem.
4. O **status** acompanha o conserto: Aberta → Em andamento → Pronta → Entregue.
5. Se a ordem for **cancelada**, as peças voltam para o estoque.
6. O **painel** mostra ordens por status, faturamento por mês e peças acabando.

## Funcionalidades

- Clientes e produtos com busca, edição e exclusão protegida (não exclui o que já foi usado)
- Ordens de serviço com peças, mão de obra, total calculado e filtro por status
- Controle de estoque com baixa automática e alerta de estoque mínimo
- Painel com indicadores e gráficos feitos só com HTML e CSS
- Impressão da ordem de serviço (ou salvar em PDF), com campo para assinaturas
- Perfis de acesso: **administrador** e **técnico**
- Funciona no computador e no celular

| Ordem de serviço | Impressão | Celular |
| --- | --- | --- |
| ![Ordem de serviço](docs/img/ordem.png) | ![Impressão da OS](docs/img/impressao.png) | ![TechFix no celular](docs/img/celular.png) |

## Tecnologias

| Camada | Tecnologia |
| --- | --- |
| Back-end | Python 3.13 e Flask 3 (Blueprints, Jinja2) |
| Banco de dados | SQLite (desenvolvimento) e MySQL / TiDB Cloud (produção) |
| Front-end | HTML, CSS e JavaScript puro, sem frameworks |
| Testes | pytest, rodando em SQLite e MySQL no GitHub Actions |
| Publicação | Render (gunicorn) |

## Arquitetura

```mermaid
flowchart LR
    U[Navegador<br>computador ou celular] -->|HTTPS| G[gunicorn]
    G --> F[Flask]
    F --> A[auth.py<br>login, perfis, usuários]
    F --> P[painel.py]
    F --> C[clientes.py]
    F --> PR[produtos.py]
    F --> O[ordens.py]
    A & P & C & PR & O --> DB[(db.py)]
    DB -->|sem DATABASE_URL| S[(SQLite)]
    DB -->|com DATABASE_URL| M[(MySQL / TiDB)]
```

### Modelo de dados

```mermaid
erDiagram
    clientes ||--o{ ordens : "tem"
    ordens ||--o{ itens_ordem : "usa"
    produtos ||--o{ itens_ordem : "aparece em"
    clientes {
        int id
        string nome
        string telefone
        string email
    }
    produtos {
        int id
        string nome
        int preco
        int estoque
        int estoque_minimo
    }
    ordens {
        int id
        int cliente_id
        string equipamento
        string defeito
        string status
        int mao_de_obra
    }
    itens_ordem {
        int id
        int ordem_id
        int produto_id
        int quantidade
        int preco_unitario
    }
    usuarios {
        int id
        string nome
        string email
        string senha_hash
        string papel
    }
```

### Decisões técnicas

- **Dinheiro em centavos (inteiros).** Números decimais (`float`) acumulam erros de
  arredondamento; `R$ 19,90` é guardado como `1990`.
- **Preço da peça copiado para a ordem.** Se o preço do produto mudar depois, as ordens
  antigas continuam com o valor cobrado na época.
- **Baixa de estoque em uma única instrução SQL**
  (`UPDATE ... SET estoque = estoque - ? WHERE estoque >= ?`). Assim duas pessoas não
  conseguem usar a mesma última peça ao mesmo tempo.
- **SQL escrito à mão e sempre parametrizado**, para praticar SQL e evitar SQL injection.
  O mesmo código funciona em SQLite e MySQL (`db.py` adapta os parâmetros).
- **Sem frameworks no front-end.** Os gráficos do painel são barras em CSS, o que deixa
  as páginas leves e simples de manter.

## Segurança

| Proteção | Como funciona |
| --- | --- |
| Nenhuma senha no código | O administrador é criado com senha aleatória (`seed`), escolhida no terminal (`criar-admin`) ou por variável de ambiente no servidor. |
| Cadastro fechado | Não existe cadastro público; só o administrador cria contas. |
| Perfis de acesso | Técnicos usam o sistema; só administradores gerenciam usuários e excluem registros. |
| Senhas | Mínimo de 10 caracteres com letras e números; guardadas com hash (nunca em texto). |
| Limite de tentativas | 5 erros por e-mail (ou 20 por IP) bloqueiam o login por 15 minutos. |
| Não revela e-mails | Mesma mensagem e mesmo tempo de resposta para e-mail inexistente e senha errada. |
| Sessão | Expira em 8 horas; cookie `HttpOnly`, `SameSite=Lax` e só HTTPS no servidor. Trocar a senha ou excluir o usuário encerra as sessões abertas. |
| CSRF | Todo formulário POST leva um token; sair da conta também é POST. |
| SQL injection | Todas as consultas são parametrizadas. |
| XSS | O Jinja escapa o HTML e a política CSP bloqueia scripts externos e scripts dentro do HTML. |
| Cabeçalhos | `Content-Security-Policy`, `X-Frame-Options`, `X-Content-Type-Options`, `Referrer-Policy`, `Permissions-Policy` e HSTS no servidor. |
| Cache | Páginas com login não ficam guardadas no navegador. |
| Chave secreta | No servidor, o app não liga sem `SECRET_KEY`. |
| Tamanho | Requisições acima de 1 MB são recusadas. |

## Testes

São 18 testes automatizados que rodam a cada envio ao GitHub, em **SQLite e MySQL**.
Eles cobrem login, perfis, limite de tentativas, troca de senha, cabeçalhos de segurança,
cadastros, baixa e devolução de estoque e conversão de valores em dinheiro.

```bash
python -m pytest
```

## Como rodar

```bash
git clone https://github.com/vitorino17/techfix.git
cd techfix
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
flask --app app seed           # dados de demonstração + administrador
flask --app app run --debug
```

O `seed` mostra **uma única vez** o e-mail e uma senha aleatória do administrador.
Abra http://127.0.0.1:5000, entre e troque a senha em **Minha senha**.
Para escolher o e-mail e a senha: `flask --app app criar-admin`.

## Publicar na web

Passo a passo com Render e TiDB Cloud (planos gratuitos) em [PUBLICAR.md](PUBLICAR.md).

## Estrutura

```
app/
  __init__.py       configuração, CSRF e cabeçalhos de segurança
  auth.py           login, perfis, usuários e troca de senha
  painel.py         indicadores e gráficos
  clientes.py       cadastro de clientes
  produtos.py       produtos e estoque
  ordens.py         ordens de serviço
  db.py             conexão (SQLite/MySQL), migração e dados de demonstração
  schema.sql        tabelas (SQLite)
  schema_mysql.sql  tabelas (MySQL)
  templates/        telas (Jinja2)
  static/           CSS e JavaScript
tests/              testes automatizados
wsgi.py             ponto de entrada do servidor
```

## Próximos passos

- Paginação nas listagens
- Editar equipamento, defeito e mão de obra de uma ordem
- Histórico de mudanças de status e de quem fez cada alteração
- Recuperação de senha por e-mail e autenticação em dois fatores
- Migrações de banco com Alembic

## O que aprendi

- Estruturar uma aplicação Flask em módulos (Blueprints) e separar regras de negócio das telas
- Modelar um banco relacional e escrever SQL que funciona em SQLite e MySQL
- Aplicar práticas de segurança web: hash de senhas, CSRF, CSP, limite de tentativas e perfis de acesso
- Escrever testes automatizados e rodá-los a cada mudança com GitHub Actions
- Publicar uma aplicação com banco de dados na nuvem usando variáveis de ambiente

## Autor

**Guilherme Vitorino de Alcântara**
Estudante de Ciência de Dados e Machine Learning (CEUB) · Brasília, DF

[LinkedIn](https://www.linkedin.com/in/guilherme-alc%C3%A2ntara170824/) ·
[Portfólio](https://vitorino17.github.io/portfolio-hub/) ·
[E-mail](mailto:gv.alcantara17@gmail.com)
