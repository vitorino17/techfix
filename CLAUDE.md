# TechFix

Sistema de assistência técnica em Flask. Projeto de portfólio de um estudante:
ao sugerir mudanças, explique o porquê em português, em passos pequenos.

## Comandos

- Rodar: `flask --app app run --debug`
- Dados de exemplo + administrador: `flask --app app seed`
- Criar administrador: `flask --app app criar-admin`
- Testes: `python -m pytest`

## Convenções

- SQL escrito à mão, sempre parametrizado com `?` (`app/db.py` converte para MySQL).
- O SQL precisa funcionar em SQLite e MySQL; há um schema para cada um.
- Dinheiro em centavos (inteiros).
- Todo formulário POST leva `csrf_token`.
- Nenhuma senha ou chave no código: tudo vem de variáveis de ambiente.
- Sem JavaScript dentro do HTML (`onclick`, `<script>` inline): a CSP bloqueia. Use `app/static/app.js`.
- Rotas novas usam `@login_obrigatorio` ou `@admin_obrigatorio`.

## Ideias de melhoria para estudar

1. Paginação nas listagens.
2. Editar equipamento, defeito e mão de obra de uma ordem.
3. Histórico de mudanças de status (e de quem fez cada alteração).
4. Recuperação de senha por e-mail e autenticação em dois fatores.
5. Migrações de banco (Alembic) em vez de `CREATE TABLE IF NOT EXISTS`.
