import os
import logging
import requests
import psutil
from bs4 import BeautifulSoup
from flask import Flask, jsonify, render_template
from flask_socketio import SocketIO
from selenium import webdriver
from threading import Thread

app = Flask(__name__, template_folder='templates')
socketio = SocketIO(app)

# Variável global para armazenar o progresso
global download_progress
download_progress = {"status": "idle", "message": ""}

# Função para verificar se o processo está em execução
def check_process_running(process_name):
    for proc in psutil.process_iter(['pid', 'name']):
        if proc.info['name'] and process_name.lower() in proc.info['name'].lower():
            return True
    return False

# Cria pasta de logs automaticamente
os.makedirs("logs", exist_ok=True)

# Configuração do logger
logging.basicConfig(
    filename="logs/download_logs.log",
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s: %(message)s'
)

@socketio.on('connect')
def handle_connect():
    print('Cliente conectado')
    socketio.emit('progress_update', download_progress)

def download_and_extract_b3_files(url, max_retries=3):
    global download_progress

    # Atualiza o progresso para "em andamento"
    download_progress = {
        "status": "in_progress",
        "message": "Iniciando o processo de download.",
        "total": 0,
        "completed": 0
    }

    socketio.emit('progress_update', download_progress)

    driver = None

    try:
        # Usa Selenium para abrir a página e permitir que o JavaScript execute
        driver = webdriver.Chrome()
        driver.get(url)

        # Aguarda alguns segundos para permitir que a página carregue completamente
        driver.implicitly_wait(10)

        # Pega o HTML atualizado da página após o JavaScript ser executado
        page_source = driver.page_source

        # Usa BeautifulSoup para analisar o HTML
        soup = BeautifulSoup(page_source, 'html.parser')

        # Encontra todos os links dentro das tags <a> que contêm a palavra "tickercsv"
        links = [a['href'] for a in soup.find_all('a', href=True) if 'tickercsv' in a['href']]

        if not links:
            logging.warning('Nenhum link encontrado na página.')
            download_progress = {"status": "error", "message": "Nenhum link encontrado na página."}
            socketio.emit('progress_update', download_progress)
            return

        # Cria diretório para salvar os arquivos
        save_directory = "dados_cotacoes"
        os.makedirs(save_directory, exist_ok=True)

        total_links = len(links)
        download_progress["total"] = total_links

        # Imprime os links para verificar se estão corretos
        logging.info("Links encontrados:")
        download_progress["links"] = links
        socketio.emit('progress_update', download_progress)

        for link in links:
            logging.info(link)

        # Itera sobre os links e faz o download dos arquivos
        for index, link in enumerate(links):
            data_str = link.split("/")[-1]
            filepath_zip = os.path.join(save_directory, f"{data_str}.zip")

            # Se já existe, pula sem fazer requisição
            if os.path.isfile(filepath_zip):
                download_progress["completed"] = index + 1
                download_progress["status"] = "skipped"
                download_progress["message"] = f"Arquivo {index + 1}/{total_links} pulado. Já existe."
                socketio.emit('progress_update', download_progress)
                continue

            # Atualiza o progresso via SocketIO
            download_progress["completed"] = index + 1
            download_progress["status"] = "in_progress"
            download_progress["message"] = f"Download em andamento: {index + 1}/{total_links}"
            socketio.emit('progress_update', download_progress)

            # Tenta baixar com timeout e novas tentativas reais
            sucesso = False

            for attempt in range(1, max_retries + 1):
                try:
                    response_csv = requests.get(link, timeout=30)

                    if response_csv.status_code == 200:
                        # Atualiza o progresso em tempo real
                        progress_percent = int(((index + 1) / total_links) * 100)
                        download_progress["percent"] = progress_percent

                        # Salva o conteúdo do arquivo zip
                        with open(filepath_zip, 'wb') as f:
                            f.write(response_csv.content)

                        logging.info(
                            f'Download do arquivo {data_str}.zip concluído com sucesso na tentativa {attempt}.'
                        )

                        download_progress["status"] = "completed"
                        download_progress["message"] = (
                            f"Download do arquivo {index + 1}/{total_links} concluído com sucesso na tentativa {attempt}"
                        )
                        socketio.emit('progress_update', download_progress)

                        sucesso = True
                        break

                    else:
                        logging.warning(
                            f'Falha ao baixar o arquivo {data_str}.zip. '
                            f'Código de status: {response_csv.status_code}. '
                            f'Tentativa {attempt} de {max_retries}.'
                        )

                except requests.RequestException as e:
                    logging.warning(
                        f'Erro ao baixar o arquivo {data_str}.zip. '
                        f'Tentativa {attempt} de {max_retries}. Erro: {e}'
                    )

            if not sucesso:
                download_progress["status"] = "error"
                download_progress["message"] = (
                    f'Falha final ao baixar {data_str}.zip após {max_retries} tentativas.'
                )
                socketio.emit('progress_update', download_progress)

        # Atualiza o progresso para "idle" após a conclusão do processo
        download_progress = {
            "status": "idle",
            "message": "Processo de download concluído.",
            "total": total_links,
            "completed": total_links
        }
        socketio.emit('progress_update', download_progress)

    except Exception as e:
        logging.exception(f"Erro inesperado no processo: {e}")
        download_progress = {"status": "error", "message": str(e)}
        socketio.emit('progress_update', download_progress)

    finally:
        if driver is not None:
            driver.quit()

# Rota para acionar o download e verificar o status
@app.route('/')
def trigger_process():
    try:
        url = 'https://arquivos.b3.com.br/negocios/?lang=pt'
        Thread(target=download_and_extract_b3_files, args=(url,)).start()
        return render_template('index.html')
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)})

if __name__ == '__main__':
    acesso = "http://127.0.0.1:5000"
    print(f"Acesse {acesso} para executar")
    socketio.run(app, host='127.0.0.1', port=5000, debug=False)