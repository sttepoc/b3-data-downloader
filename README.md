# B3 Data Downloader

Projeto em Python para coleta automática de dados da **B3 (Bolsa de Valores do Brasil)**.

O sistema utiliza **Flask + Selenium + Requests** para:

- Acessar a página de arquivos da B3
- Identificar automaticamente os arquivos disponíveis
- Baixar os arquivos `.zip` de dados de negociação
- Mostrar o progresso em tempo real via interface web

## Tecnologias utilizadas

- Python
- Flask
- Flask-SocketIO
- Selenium
- BeautifulSoup
- Requests

## Estrutura do projeto

```
api_copy/
│
├── api.py
├── intrumentos.py
├── requirements.txt
│
├── templates/
│   └── index.html
│
├── logs/
├── dados_cotacoes/
├── dados_intrumentos/
└── temp_download/
```

## Como executar

### 1. Criar ambiente virtual

```bash
python -m venv venv
```

### 2. Ativar o ambiente

Windows:

```bash
venv\Scripts\activate
```

### 3. Instalar dependências

```bash
pip install -r requirements.txt
```

### 4. Rodar o servidor

```bash
python api.py
```

### 5. Abrir no navegador

```
http://127.0.0.1:5000
```

A interface mostrará o progresso dos downloads.

## Observações

- O script ignora arquivos que já existem na pasta de destino.
- Os downloads são registrados em arquivos de log dentro da pasta `logs/`.
- É necessário ter **Google Chrome + ChromeDriver** instalados para o Selenium.

## Possíveis melhorias

- Extração automática dos `.zip`
- Execução automática diária
- Armazenamento em banco de dados
- Dashboard de análise de dados

---

Projeto útil para coleta e automação de **dados financeiros da B3**.