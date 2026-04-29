import os
import shutil
import zipfile
import json
import time
from datetime import datetime
from apscheduler.schedulers.background import BackgroundScheduler
from django.conf import settings

# Garante que o scheduler inicie apenas uma vez
_scheduler_started = False

# ─────────────────────────────────────────────────────────
#  HELPERS DE STATUS E HISTÓRICO
# ─────────────────────────────────────────────────────────

def _backup_dir():
    """Retorna (e cria se necessário) o diretório de backups."""
    path = os.path.join(settings.BASE_DIR, "backups")
    os.makedirs(path, exist_ok=True)
    return path


def set_backup_status(status: str, message: str):
    """Grava o status atual do backup em status.json."""
    try:
        path = os.path.join(_backup_dir(), "status.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"status": status, "message": message, "time": time.time()}, f)
    except Exception:
        pass


def add_backup_history(zip_path: str):
    """Adiciona uma entrada ao histórico de backups (backup_history.json). Mantém os últimos 20."""
    try:
        history_path = os.path.join(_backup_dir(), "backup_history.json")
        history = []
        if os.path.exists(history_path):
            with open(history_path, "r", encoding="utf-8") as f:
                history = json.load(f)

        entry = {
            "timestamp": time.time(),
            "datetime": datetime.now().strftime("%d/%m/%Y %H:%M:%S"),
            "arquivo": os.path.basename(zip_path),
            "tamanho_kb": round(os.path.getsize(zip_path) / 1024, 1) if os.path.exists(zip_path) else 0,
        }
        history.insert(0, entry)
        history = history[:20]

        with open(history_path, "w", encoding="utf-8") as f:
            json.dump(history, f, ensure_ascii=False, indent=2)
    except Exception as ex:
        print(f"[ForjaTI] Erro ao gravar histórico de backup: {ex}")


def get_backup_history() -> list:
    """Retorna o histórico de backups ou lista vazia."""
    try:
        history_path = os.path.join(_backup_dir(), "backup_history.json")
        if os.path.exists(history_path):
            with open(history_path, "r", encoding="utf-8") as f:
                return json.load(f)
    except Exception:
        pass
    return []


def get_last_backup_time():
    """Retorna o timestamp do último backup concluído, ou None."""
    history = get_backup_history()
    if history:
        return history[0].get("timestamp")
    try:
        status_path = os.path.join(_backup_dir(), "status.json")
        if os.path.exists(status_path):
            with open(status_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if data.get("status") == "finished":
                return data.get("time")
    except Exception:
        pass
    return None


# ─────────────────────────────────────────────────────────
#  GERAÇÃO DO ZIP
# ─────────────────────────────────────────────────────────

def gerar_zip_backup() -> str:
    """Captura db.sqlite3 + pasta media e comprime em zip. Retorna o caminho do arquivo."""
    set_backup_status("running", "Forjando o Pergaminho do Tempo... aguarde.")

    db_path = os.path.join(settings.BASE_DIR, "db.sqlite3")
    media_path = os.path.join(settings.BASE_DIR, "media")
    backup_dir = _backup_dir()

    timestamp = datetime.now().strftime("%d-%m-%Y_%H-%M-%S")
    zip_filename = f"Forja_Tarefas_Backup_{timestamp}.zip"
    zip_path = os.path.join(backup_dir, zip_filename)

    try:
        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zipf:
            if os.path.exists(db_path):
                zipf.write(db_path, "db.sqlite3")

            if os.path.exists(media_path):
                for root, dirs, files in os.walk(media_path):
                    for file in files:
                        file_path = os.path.join(root, file)
                        arcname = os.path.relpath(file_path, settings.BASE_DIR)
                        zipf.write(file_path, arcname)

        add_backup_history(zip_path)
        set_backup_status(
            "finished",
            f"Backup concluído! {zip_filename} ({round(os.path.getsize(zip_path)/1024, 1)} KB)"
        )
        print(f"[ForjaTI] Backup concluído → {zip_path}")
        return zip_path

    except Exception as e:
        set_backup_status("error", f"Falha ao forjar o backup: {e}")
        print(f"[ForjaTI] ERRO no backup: {e}")
        raise


# ─────────────────────────────────────────────────────────
#  VERIFICAÇÃO DA ROTINA AGENDADA (a cada minuto)
# ─────────────────────────────────────────────────────────

def verificar_rotina_backup():
    """
    Roda a cada minuto.
    Se ficou mais de 24h sem backup → backup automático de emergência.
    """
    try:
        ultimo = get_last_backup_time()
        if ultimo is not None:
            horas_sem_backup = (time.time() - ultimo) / 3600
            if horas_sem_backup > 24:
                print(
                    f"[ForjaTI] ALERTA: {horas_sem_backup:.1f}h sem backup! "
                    "Disparando backup automático de emergência..."
                )
                gerar_zip_backup()
    except Exception as e:
        print(f"[ForjaTI] Falha na verificação de backup: {e}")


def verificar_gap_na_inicializacao():
    """
    Roda uma única vez na inicialização do servidor para checar se o último
    backup tem mais de 24h. Se sim, dispara um backup imediato.
    """
    try:
        ultimo = get_last_backup_time()
        if ultimo is None:
            print("[ForjaTI] Nenhum backup prévio encontrado. Disparando backup inicial...")
            gerar_zip_backup()
            return

        horas = (time.time() - ultimo) / 3600
        if horas > 24:
            print(f"[ForjaTI] Último backup há {horas:.1f}h. Disparando backup automático...")
            gerar_zip_backup()
    except Exception as e:
        print(f"[ForjaTI] Erro na verificação de gap inicial: {e}")


# ─────────────────────────────────────────────────────────
#  AGENDADOR
# ─────────────────────────────────────────────────────────

def iniciar_agendador_backup():
    global _scheduler_started

    if os.environ.get("RUN_MAIN", None) != "true" and settings.DEBUG:
        return

    if not _scheduler_started:
        import threading
        t = threading.Timer(5, verificar_gap_na_inicializacao)
        t.daemon = True
        t.start()

        scheduler = BackgroundScheduler()
        scheduler.add_job(verificar_rotina_backup, "cron", minute="*")
        scheduler.start()
        _scheduler_started = True
        print("[ForjaTI] Motor Temporal do Backup engajado.")
