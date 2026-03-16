import os
import time
import shutil
import logging
from datetime import date, timedelta
from threading import Thread

from flask import Flask, render_template, jsonify, request
from flask_socketio import SocketIO

from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC


# =========================
# CONFIGURAÇÃO DA APLICAÇÃO
# =========================

app = Flask(__name__, template_folder="templates")
socketio = SocketIO(app)

download_progress = {
    "status": "idle",
    "message": "",
    "total": 0,
    "completed": 0
}

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

DOWNLOAD_TEMP = os.path.join(BASE_DIR, "temp_download")
DESTINO_FINAL = os.path.join(BASE_DIR, "dados_intrumentos")
LOG_PATH = os.path.join(BASE_DIR, "logs", "instruments_logs.log")

os.makedirs(DOWNLOAD_TEMP, exist_ok=True)
os.makedirs(DESTINO_FINAL, exist_ok=True)
os.makedirs(os.path.dirname(LOG_PATH), exist_ok=True)

logging.basicConfig(
    filename=LOG_PATH,
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s: %(message)s"
)


# =========================
# DRIVER SELENIUM
# =========================

def create_driver(download_dir):
    chrome_options = Options()
    chrome_options.add_argument("--headless=new")
    chrome_options.add_argument("--disable-gpu")
    chrome_options.add_argument("--window-size=1920,1080")

    prefs = {
        "download.default_directory": download_dir,
        "download.prompt_for_download": False,
        "download.directory_upgrade": True,
        "safebrowsing.enabled": True
    }

    chrome_options.add_experimental_option("prefs", prefs)
    return webdriver.Chrome(options=chrome_options)


# =========================
# CONTROLE DE DOWNLOAD
# =========================

def aguardar_download(download_dir, timeout=120, estabilidade_segundos=3):
    inicio = time.time()
    ultimo_tamanho = -1
    tempo_estavel = 0

    while time.time() - inicio < timeout:
        arquivos = [
            f for f in os.listdir(download_dir)
            if not f.endswith(".crdownload")
        ]

        if arquivos:
            arquivo = os.path.join(download_dir, arquivos[0])

            if not os.path.exists(arquivo):
                time.sleep(1)
                continue

            tamanho_atual = os.path.getsize(arquivo)

            if tamanho_atual == ultimo_tamanho:
                tempo_estavel += 1
            else:
                tempo_estavel = 0

            if tempo_estavel >= estabilidade_segundos:
                if arquivo.lower().endswith(".tmp"):
                    time.sleep(1)
                    continue
                return arquivo

            ultimo_tamanho = tamanho_atual

        time.sleep(1)

    raise TimeoutError("Download não estabilizou dentro do tempo limite")


def baixar_por_data(driver, data_str):
    # Limpa resíduos anteriores
    for f in os.listdir(DOWNLOAD_TEMP):
        try:
            os.remove(os.path.join(DOWNLOAD_TEMP, f))
        except Exception:
            pass

    url = f"https://arquivos.b3.com.br/tabelas/InstrumentsConsolidated/{data_str}"
    driver.get(url)

    wait = WebDriverWait(driver, 20)
    botao = wait.until(
        EC.element_to_be_clickable(
            (By.XPATH, "//a[contains(text(),'Baixar arquivo completo')]")
        )
    )

    botao.click()
    return aguardar_download(DOWNLOAD_TEMP)


# =========================
# EXECUÇÃO PRINCIPAL
# =========================

def executar_download(data_inicio: date):
    global download_progress

    driver = create_driver(DOWNLOAD_TEMP)
    data_fim = date.today()

    total_dias = (data_fim - data_inicio).days + 1

    download_progress.update({
        "status": "in_progress",
        "message": "Iniciando downloads",
        "total": total_dias,
        "completed": 0
    })
    socketio.emit("progress_update", download_progress)

    try:
        data_atual = data_inicio

        while data_atual <= data_fim:
            data_str = data_atual.strftime("%Y-%m-%d")
            logging.info(f"Processando data {data_str}")

            try:
                arquivo = baixar_por_data(driver, data_str)

                destino = os.path.join(
                    DESTINO_FINAL,
                    os.path.basename(arquivo)
                )

                time.sleep(1)
                shutil.move(arquivo, destino)
                logging.info(f"Download concluído: {destino}")

            except Exception as e:
                logging.warning(f"Sem arquivo em {data_str}: {e}")

            download_progress["completed"] += 1
            download_progress["message"] = f"Processado: {data_str}"
            socketio.emit("progress_update", download_progress)

            data_atual += timedelta(days=1)

        download_progress.update({
            "status": "idle",
            "message": "Processo concluído com sucesso"
        })
        socketio.emit("progress_update", download_progress)

    finally:
        driver.quit()


# =========================
# ROTAS FLASK
# =========================

@app.route("/", methods=["GET", "POST"])
def index():
    """
    Espera receber:
    year, month, day (POST ou GET)
    """
    if request.method == "POST":
        ano = int(request.form["year"])
        mes = int(request.form["month"])
        dia = int(request.form["day"])
    else:
        # Valores padrão (caso acesse direto)
        ano = int(request.args.get("year", 2026))
        mes = int(request.args.get("month", 1))
        dia = int(request.args.get("day", 11))

    data_inicio = date(ano, mes, dia)

    Thread(
        target=executar_download,
        args=(data_inicio,),
        daemon=True
    ).start()

    return render_template("index.html")


@app.route("/status")
def status():
    return jsonify(download_progress)


# =========================
# MAIN
# =========================

if __name__ == "__main__":
    print("Acesse http://127.0.0.1:5000")
    socketio.run(app, host="127.0.0.1", port=5000, debug=False)
