# PetFinder
Projeto de Engenharia de Software (UTFPR): coleira inteligente híbrida (NFC + QR Code) para identificação e localização de pets, sem aplicativo e sem mensalidade. Qualquer pessoa que encontrar o pet escaneia a coleira, vê o contato do tutor e envia sua localização.

## Equipe
- Giovana Campos
- Eliseu Camargo
- Thais Santos
- João Alberto

## Sumário

1. [Stack e arquitetura](#1-stack-e-arquitetura)
2. [Como rodar (Docker)](#2-como-rodar-docker)
3. [Como rodar sem Docker](#3-como-rodar-sem-docker-opcional)
4. [Banco de dados](#4-banco-de-dados)
5. [Funcionalidades e histórias de usuário](#5-funcionalidades-e-histórias-de-usuário)
6. [Padrão de projeto: Observer](#6-padrão-de-projeto-observer)
7. [Testes](#7-testes)
8. [Rotas principais](#8-rotas-principais)
9. [Configuração de e-mail](#9-configuração-de-e-mail)
10. [Fluxo de trabalho no GitHub](#10-fluxo-de-trabalho-no-github)
11. [Recomendações para o front](#11-recomendações-para-o-front)
12. [Decisões de projeto e limitações](#12-decisões-de-projeto-e-limitações)

---

## 1. Stack e arquitetura

| Camada | Tecnologia |
|---|---|
| Linguagem / framework | Python 3.14 / Django 6.1 (templates renderizados no servidor) |
| Banco de dados | MySQL (driver PyMySQL) |
| Front | HTML, CSS e JavaScript por app (`templates/` e `static/`) |
| Infraestrutura | Docker e Docker Compose |
| Testes | Django TestCase (unitários) e Playwright (E2E, opcional) |

Organização em apps Django: `tutor`, `pet`, `endereco`, `emergencia`, `clinica`, `agendamento`, `notificacao` e `core` (tela principal e classes compartilhadas).

Regras de negócio ficam em `services.py` de cada app, e as views só tratam requisição e resposta.


## 2. Como rodar (Docker)

# Iniciar o servidor
Antes de qualquer coisa é necessário que o docker esteja instalado em sua maquina: 

www.docker.com/products/docker-desktop/

Após baixar é necessario que ele esteja executando, caso contrário não é possivel chamar o docker no terminal.

Abra o terminal **dentro da pasta do seu clone local** (se não estiver nela, use `cd [diretório onde o projeto está salvo]`). Não é possível iniciar o Docker a partir de um repositório remoto, só da cópia local.

```bash
docker compose up --build
```

Esse comando cria a imagem do projeto e sobe o servidor e o banco de dados. Ao terminar, o terminal mostra possíveis erros.

Com o servidor iniciado, abra no navegador:

```
localhost:8081
```

Você será direcionado para a tela de login caso não esteja autenticado. Existe um usuário padrão de teste:

- **E-mail:** `tutor@teste.com`
- **Senha:** `teste1234`

Para parar o servidor, use `Ctrl+C` no terminal. Para derrubar os containers, use `docker compose down`.

```bash
docker compose up --build
```

Acesse `http://localhost:8081`. Usuário de teste: `tutor@teste.com` / `teste1234`.

## 3. Como rodar sem Docker (opcional)

```bash
python -m venv venv
venv\Scripts\Activate.ps1          # Windows (PowerShell)
pip install -r requirements.txt
docker compose up db -d            # sobe só o MySQL
python manage.py runserver
```

- Variáveis de ambiente / `.env` (opcionais, pois há padrões locais em `setup/settings.py`):
  - Banco: `DB_HOST` (padrão `127.0.0.1`), `DB_PORT` (padrão `3307`), `DB_NAME` (`coleira_pet`), `DB_USER` (`root`), `DB_PASSWORD` (`root`).
  - E-mail SMTP (opcional): `EMAIL_HOST`, `EMAIL_PORT` (`587`), `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `EMAIL_USE_TLS` (`true`), `EMAIL_USE_SSL` (`false`), `DEFAULT_FROM_EMAIL`.
- Se o PowerShell bloquear a ativação do venv: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.

## 4. Banco de dados

- O esquema está em `Banco_de_dados.sql`, executado **uma única vez**, quando o banco é criado.
- Os models usam `managed = False`, então o Django **não** cria nem altera tabelas: qualquer mudança de coluna deve ser feita no `.sql`.
- Para recriar o banco depois de alterar o `.sql` (apaga os dados):

```bash
docker compose down -v
docker compose up --build
```

- Ver dados cadastrados:

```bash
docker compose exec db mysql -uroot -proot coleira_pet --default-character-set=utf8mb4 -e "select * from pet;"
```

- Cada pessoa tem o seu banco local; os dados não são compartilhados entre máquinas.

<img width="2843" height="2136" alt="diagrama_banco" src="https://github.com/user-attachments/assets/f503dd99-cde7-4ff2-b1a0-99506af84ae6" />


## 5. Funcionalidades e histórias de usuário

Cadastros (CRUD + listagem): **tutor, pet, endereço, contato de emergência, clínica veterinária**.
Operações testáveis: **monitoramento de saída de raio (alerta)** e **agendamento de consulta**.

| Issue | História | Responsável | PR(s) | Status |
|---|---|---|---|---|
| #1 | HU001 Tela de login | | | |
| #2 | HU002 Cadastro de tutor | | | |
| #3 | HU003 Cadastro de pet | | | |
| #4 | HU004 Cadastro de endereço | | | |
| #5 | HU005 Cadastro de contatos de emergência | | | |
| #6 | HU006 Cadastro de clínica veterinária | | | |
| #7 | HU007 Notificação de saída de raio | | | |
| #8 | HU008 Histórico de localização diária | | | |
| #9 | HU009 Verificação de clínica aberta | | | |
| #10 | HU010 Agendamento | | | |
| #11 | HU011 Notificação ao contato de emergência | | | |
| #12 | HU012 Localização em tempo real na tela inicial | | | |
| #13 | HU013 Banco de dados | | | |
| #24 | HU014 Tela de ambiente do usuário (navegação principal) | | | |
| #__ | HU015 Envio de localização por quem encontra o pet (QR/NFC) | | | |


### Fluxo principal do produto

1. Alguém escaneia o QR/NFC da coleira e abre `/pet/<id_coleira>/encontrado/` (página pública, sem login).
2. A página mostra o pet e o contato do tutor, e envia a localização para `POST /pet/<id_coleira>/localizacao/`.
3. O backend grava o `HistoricoLocalizacao` e chama `processar_monitoramento_pet` para cada tutor do pet.
4. Se o pet passou do raio de 10 m do endereço cadastrado, os observers geram a notificação, enviam e-mail ao tutor e, com o modo "fora da cidade" ativo, avisam os contatos de emergência.

## 6. Padrão de projeto: Observer

Usamos o padrão **Observer** no monitoramento de localização do pet (HU007).

**Problema enfrentado:** quando o pet sai do raio, várias ações precisam acontecer (registrar a notificação, enviar e-mail ao tutor, avisar contatos de emergência). Antes, `processar_monitoramento_pet` chamava cada uma diretamente, deixando a regra de detecção acoplada a todas as reações. Adicionar uma nova reação (por exemplo, SMS) exigiria alterar a função principal.

**Por que Observer:** um mesmo evento (o pet saiu do raio) interessa a várias partes do sistema, que é justamente o caso em que o padrão se aplica. O detector (Subject) apenas publica eventos (`SAIDA_RAIO`, `RETORNO_RAIO`, `PERDA_SINAL_GPS`) e não sabe quem vai reagir. Cada reação é um observer independente, que pode ser anexado ou removido sem mexer na detecção. Com isso:

- Uma nova reação é só uma nova classe que herda de `Observer` e é anexada em `criar_monitor_padrao`.
- Cada observer cuida de uma única coisa (banco, e-mail ou contatos de emergência).
- `processar_monitoramento_pet` recebe o `monitor` como parâmetro, então os testes podem usar observers falsos e conferir os eventos disparados sem enviar e-mail de verdade.

**Onde está:** `core/observers.py` (interfaces `Observer` e `Subject`), `notificacao/observers.py` (observers concretos) e `notificacao/services.py` (`criar_monitor_padrao` e `processar_monitoramento_pet`).

**Onde fica evidente:** em `notificacao/services.py`, `criar_monitor_padrao` cria o `Subject` e anexa os três observers, e `processar_monitoramento_pet` só chama `monitor.notificar(...)` com o evento detectado, sem saber o que cada observer faz. O monitoramento é acionado por `_verificar_alertas` (`pet/services.py`) sempre que uma nova localização é gravada:

```
POST /pet/<id_coleira>/localizacao/ → _verificar_alertas → processar_monitoramento_pet → monitor.notificar(evento) → observer.atualizar(evento)
```

| Papel | Classe |
|---|---|
| Subject | `Subject` (`anexar`, `desanexar`, `notificar`) |
| Observer (interface) | `Observer` (`atualizar`) |
| Observer concreto | `NotificacaoBancoObserver`: grava na tabela `notificacao` |
| Observer concreto | `EmailAlertaObserver`: e-mail ao tutor |
| Observer concreto | `ContatoEmergenciaObserver`: avisa contatos de emergência |

```mermaid
classDiagram
    class Subject {
        +anexar(observer)
        +desanexar(observer)
        +notificar(evento, dados)
    }
    class Observer {
        <<interface>>
        +atualizar(evento, dados)
    }
    Subject o-- Observer
    Observer <|-- NotificacaoBancoObserver
    Observer <|-- EmailAlertaObserver
    Observer <|-- ContatoEmergenciaObserver
```

**Testes:** `core/tests_observers.py` (mecânica do padrão) e `notificacao/tests.py` (alertas disparados pelos observers).

## 7. Testes

### Testes de unidade (principais)

Para listar os métodos de teste disponíveis nos apps:

```bash
grep -rn "def test_" agendamento clinica emergencia endereco notificacao pet tutor core
```

Para rodar apenas os testes que contenham uma palavra-chave no nome, use a flag -k informando o nome do app (sem / no final):

```bash
python manage.py test endereco -k cep
```
> **OBS:** Também funciona sem informar o nome do app após `test`, mas por convenção utiliza-se o nome do módulo para evitar erros em ambientes como a `venv` (por exemplo, o Django tentar rodar `core/tests_e2e.py` sem o Playwright instalado).

Se quiser rodar todos os testes de uma vez:

```bash
python manage.py test agendamento clinica emergencia endereco notificacao pet tutor core.tests_observers
```

Não precisam do MySQL: em modo de teste o projeto usa SQLite em memória (`setup/settings.py`) e `setup/test_runner.py` liga as tabelas dos models `managed = False` só durante os testes.

| Arquivo | O que cobre |
|---|---|
| `notificacao/tests.py` | Operação 1: saída de raio dispara os observers (HU007) |
| `agendamento/tests.py` | Operação 2: criar e cancelar agendamento, com regras (clínica aberta, horário livre, pet do tutor, data futura) (HU010) |
| `pet/tests_localizacao.py` | Registro de localização, API pública e cadeia posição → alerta |
| `pet/tests.py` | Serviços de pet, histórico, views e APIs |
| `core/tests_observers.py` | Padrão Observer |

### Testes E2E (extra, opcional)

Usam Playwright e abrem um navegador de verdade. Instalação, uma vez por máquina:

```bash
pip install playwright
python -m playwright install chromium
```

Execução:

```bash
python manage.py test core.tests_e2e
```

Por padrão o teste em `core/tests_e2e.py` valida o fluxo cadastro de tutor → login → tela principal (`/`). Para rodar sem janela, ajuste `launch(headless=True)` em `core/tests_e2e.py`.

## 8. Rotas principais

| Rota | Descrição |
|---|---|
| `/` | Tela principal (exige login) |
| `/tutor/login/`, `/tutor/cadastro/`, `/tutor/sair/` | Autenticação e cadastro |
| `/pet/` , `/pet/cadastrar/`, `/pet/editar/<id>/`, `/pet/excluir/<id>/` | CRUD de pets |
| `/pet/<id_coleira>/historico/` | Histórico de localização |
| `/pet/<id_coleira>/encontrado/` | Página pública da coleira (destino do QR) |
| `POST /pet/<id_coleira>/localizacao/` | API pública: recebe `latitude` e `longitude` (JSON ou formulário) |
| `/pet/api/localizacao/<id_coleira>/` | Localização em tempo real |
| `/endereco/cadastrar/` | Endereço do tutor |
| `/emergencia/listar/<id_tutor>/` | Contatos de emergência |
| `/clinica/listar/<id_tutor>/` | Clínicas (com status aberta/fechada) |
| `/agendamento/`, `/agendamento/novo/`, `/agendamento/cancelar/<id>/` | Agendamentos |
| `/notificacao/` | Central de notificações (listagem, filtro de não lidas, marcar como lida e API `/notificacao/api/`) |

Exemplo de envio de localização sem a tela:

```bash
curl -X POST http://localhost:8081/pet/COL000001/localizacao/ \
  -H "Content-Type: application/json" \
  -d '{"latitude": -24.0468, "longitude": -52.3782}'
```

## 9. Configuração de e-mail

Os alertas usam `send_mail` com a configuração `MAILERS` do Django 6.1 em `setup/settings.py`:

- Desenvolvimento (sem `EMAIL_HOST` no `.env`): `django.core.mail.backends.console.EmailBackend` (os e-mails aparecem no log do terminal/container).
- Produção/demonstração (com `EMAIL_HOST` definido no `.env`): `django.core.mail.backends.smtp.EmailBackend`, usando `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `EMAIL_USE_TLS`, `EMAIL_USE_SSL` e `DEFAULT_FROM_EMAIL`.

## 10. Fluxo de trabalho no GitHub

- Todo requisito é uma **issue** no formato de história de usuário, com critérios de aceitação.
- Cada branch segue o padrão `HU0XX-descricao` e vira um **Pull Request** revisado por outra pessoa antes do merge na `dev`.
- O PR referencia a issue na descrição: `refs #N` enquanto a história está incompleta e `closes #N` no PR que entrega a última peça. Para várias issues, repita a palavra: `closes #6, closes #9`.
- Uma história só é considerada pronta quando tem tela, validações, backend, teste e banco funcionando juntos.
- Fechamento automático só acontece quando o PR entra na branch padrão (`main`).

## 11. Recomendações para o front

# Recomendações para o front

Este projeto usa Django. Você não precisa saber Python para mexer nas telas, mas precisa seguir algumas regras nos arquivos HTML.

## Onde ficam os arquivos

Cada tela pertence a um app (`pet`, `tutor`, `emergencia`, `endereco`...). Dentro de cada app:

```
pet/
  templates/pet/cadastro_pet.html   <- HTML
  static/css/pet.css                <- CSS
  static/js/pet.js                  <- JavaScript
  static/img/                       <- imagens
```

Dentro de `templates/` existe outra pasta com o nome do app. Isso é obrigatório: o Django procura `pet/cadastro_pet.html`.

## CSS, JS e imagens

No topo do HTML, uma vez só:

```html
{% load static %}
```

Nunca use caminho solto como `href="style.css"`, porque não funciona. Use:

```html
<link rel="stylesheet" href="{% static 'css/pet.css' %}">
<script src="{% static 'js/pet.js' %}"></script>
<img src="{% static 'img/PetFinder-Logo.png' %}" alt="PetFinder">
```

O texto entre aspas é o caminho a partir da pasta `static/`. Para conferir se um arquivo está sendo servido, abra no navegador `localhost:8081/static/css/pet.css`: se mostrar o conteúdo do arquivo, o caminho está certo.

Arquivos de apps diferentes com o mesmo caminho dentro de `static/` entram em conflito. Por isso, prefira nomes únicos ou uma subpasta com o nome do app.

## Links e formulários

- **Links entre telas:** `{% url 'tutor:login' %}`, no formato `app:nome_da_rota`. Os nomes das rotas estão no `urls.py` de cada app.
- **Formulários:** todo `<form method="POST">` precisa de `{% csrf_token %}` logo depois da tag de abertura. Sem ele, o envio dá erro 403.
- **Campos:** o atributo `name` de cada `<input>` precisa ser igual ao nome do campo no `forms.py` do backend. Se o nome estiver diferente, o campo chega vazio e o formulário não salva.

## Erros comuns

| Mensagem | O que significa |
|---|---|
| `TemplateDoesNotExist: pet/x.html` | O nome no `render(...)` da view não bate com o nome do arquivo, ou o arquivo não está em `templates/<app>/`. |
| `NoReverseMatch: Reverse for 'x'` | O nome usado em `{% url %}` não existe. Confira o `urls.py` e o prefixo `app:`. |
| Página aparece sem estilo | Falta `{% static %}` no link do CSS, ou o arquivo não está em `static/`. |
| Mudei o arquivo e nada mudou | O navegador usou cache (`Ctrl+F5`), ou a pasta `volumes` não está no `docker-compose.yml`. |
| `403 CSRF verification failed` | Falta `{% csrf_token %}` no formulário. |

Quando algo dá errado, o Django mostra uma página amarela com o erro. Ela indica o arquivo e a linha do problema. Ao pedir ajuda ao backend, mande o texto da linha `Exception Value`.

## 12. Decisões de projeto e limitações

**Decisões**

- `POST /pet/<id>/localizacao/` usa `@csrf_exempt`: é uma rota pública e anônima (quem escaneia a coleira não tem sessão), então não há sessão a proteger, e o CSRF impediria o dispositivo de enviar a posição.
- A localização é gravada antes dos alertas. Se o e-mail falhar, o erro vai para o log e a localização não se perde.
- A disponibilidade de horário de agendamento reaproveita `verificar_status_clinica` (horário por dia, 24 h e feriados do PR).
- Geolocalização no navegador só funciona em `localhost` ou HTTPS.

**Limitações conhecidas**

- As clínicas ainda não armazenam latitude/longitude próprias no banco; no mapa ilustrativo de clínicas os pinos usam posições predefinidas.
- A detecção de perda de sinal GPS (> 2 h sem atualização) e a limpeza de histórico com mais de 30 dias (`python manage.py limpar_historico`) não têm agendador automático (cron/Celery) configurado em produção.
- O envio de e-mail em desenvolvimento usa o backend de console por padrão até que credenciais SMTP sejam configuradas no `.env`.

## Licença e créditos

<!-- Opcional. -->
