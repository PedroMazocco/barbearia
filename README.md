# Barbearia Xanxa City

## Descrição do sistema

Sistema web feito em Django para uma barbearia. Ele permite cadastrar clientes, barbeiros e serviços, fazer agendamentos e publicar uma galeria de fotos dos serviços realizados.

O sistema tem dois perfis de usuário:

- **Cliente:** faz agendamentos, consulta e cancela os próprios agendamentos.
- **Barbeiro:** gerencia os serviços, vê a própria agenda, conclui/cancela atendimentos e publica fotos na galeria.

Visitantes (sem login) podem ver os serviços ativos e a galeria.

## Tecnologias utilizadas

- Python 3
- Django 4.2
- MySQL
- Bootstrap 5 (via django-bootstrap-v5)
- HTML e CSS

## Dependências do projeto

Estão no arquivo `requirements.txt`:

- Django
- mysqlclient (conexão com o MySQL)
- django-bootstrap-v5 (formulários e componentes do Bootstrap)
- django-stdimage (upload de imagens com miniatura)
- Pillow (processamento de imagens)

## Instalação e execução

1. Criar e ativar um ambiente virtual:

```bash
python -m venv venv
source venv/bin/activate        # no Windows: venv\Scripts\activate
```

2. Instalar as dependências:

```bash
pip install -r requirements.txt
```

3. Configurar o banco de dados (próxima seção).

4. Rodar as migrações e iniciar o servidor:

```bash
python manage.py migrate
python manage.py runserver
```

5. Acessar no navegador: http://127.0.0.1:8000

## Configuração do banco de dados

O projeto usa MySQL. Primeiro crie o banco:

```sql
CREATE DATABASE barbearia CHARACTER SET utf8mb4;
```

Por padrão o Django conecta com usuário `root`, senha `root`, em `localhost:3306`. Se o seu MySQL for diferente, defina as variáveis de ambiente antes de rodar o projeto:

```bash
export DB_NAME=barbearia
export DB_USER=seu_usuario
export DB_PASSWORD=sua_senha
export DB_HOST=localhost
export DB_PORT=3306
```

Depois rode `python manage.py migrate` para criar as tabelas.

Para testar sem MySQL, também dá para usar SQLite com `DB_ENGINE=sqlite`.

Opcionalmente, crie um administrador para acessar o painel `/admin`:

```bash
python manage.py createsuperuser
```

## Criando usuários e testando os perfis

**Barbeiro**

1. Clique em **Criar conta** e escolha o tipo **Barbeiro**.
2. Complete o cadastro com nome, telefone e especialidade.
3. Em **Gerenciar serviços**, cadastre alguns serviços (tipo, duração e preço).
4. Em **Minhas fotos**, publique uma foto. Ela aparece na **Galeria**, e ao clicar abre um modal.

**Cliente**

1. Saia da conta e crie uma nova do tipo **Cliente**.
2. Complete o cadastro com CPF, nome, telefone, e-mail, faixa etária e sexo.
3. Em **Agendar**, escolha o serviço, o barbeiro, a data e o horário.
4. Em **Meus agendamentos**, veja a lista e clique em **Detalhes** para ver o agendamento e cancelar.

**Testando as permissões**

- Logado como cliente, tente acessar `/servicos/gerenciar/` → aparece "Acesso negado".
- Tente agendar no mesmo horário de outro agendamento do barbeiro → o sistema avisa o conflito.
- Logado como barbeiro, a **Agenda** mostra só os agendamentos dele.

## Testes

Os cenários de teste pedidos no trabalho estão em `agendamento/tests.py`. Para rodar:

```bash
python manage.py test agendamento
```

Cenários testados: username repetido, login com senha errada, cliente acessando cadastro de serviços, barbeiro acessando agendamento de outro barbeiro, horário duplicado ou sobreposto pela duração do serviço, cliente com dois agendamentos no mesmo horário, agendamento em data passada, cliente vendo só os próprios agendamentos, cliente cancelando agendamento de outro, foto vinculada ao barbeiro, modal da galeria e serviço inativo. Todos passaram.

## Integrantes

- Pedro Henrique Mazocco
- Vicente Luzzi Seganfredo
