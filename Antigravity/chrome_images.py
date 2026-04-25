import os
import time
import queue
import threading
import requests
from urllib.parse import urlparse
from seleniumbase import Driver
from parsel import Selector
import subprocess

from Antigravity.domains import get_high_res_info

# ==========================================
# Настройки
# ==========================================
DOWNLOAD_DIR = "./downloads"
CHROME_PROFILE_DIR = "./chrome_profile"  # Если нужно, можно указать путь, или оставить пустым
BEEP_INTERVAL = 10
DOWNLOAD_TIMEOUT = 10
CHECK_INTERVAL = 0.5
PROCESSED_FILE = "./db/processed.txt"
# ==========================================

# Очередь для загрузки файлов
download_queue = queue.Queue()
# Множество для хранения уже обработанных URL
processed_urls = set()
# Общий счетчик скачанных файлов (чтобы пикать каждые BEEP_INTERVAL)
downloaded_count = 0
downloaded_count_lock = threading.Lock()

def load_processed_urls():
    """Загружает уже скачанные/обработанные URL из файла."""
    if os.path.exists(PROCESSED_FILE):
        with open(PROCESSED_FILE, "r", encoding="utf-8") as f:
            for line in f:
                processed_urls.add(line.strip())
        print(f"[*] Загружено {len(processed_urls)} обработанных URL из {PROCESSED_FILE}")

def save_processed_url(url: str):
    """Сохраняет URL в файл обработанных."""
    os.makedirs(os.path.dirname(PROCESSED_FILE), exist_ok=True)
    with open(PROCESSED_FILE, "a", encoding="utf-8") as f:
        f.write(url + "\n")

def play_beep():
    """Воспроизводит звуковой сигнал (beep). Используем afplay для macOS или print('\\a')."""
    try:
        # Для macOS afplay — стандартная утилита
        subprocess.Popen(["afplay", "/System/Library/Sounds/Ping.aiff"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception:
        # Резервный вариант, если afplay нет
        print('\a', end='', flush=True)

def download_worker():
    """Фоновый поток, который берет элементы из очереди и скачивает их."""
    global downloaded_count
    
    os.makedirs(DOWNLOAD_DIR, exist_ok=True)
    print("[*] Запущен поток загрузки...")
    
    while True:
        try:
            # Блокируемся до появления задачи
            item = download_queue.get()
            if item is None:
                # Сигнал для выхода
                break
                
            original_url, url_to_download, headers = item
            
            # Получаем имя файла из URL
            parsed_url = urlparse(url_to_download)
            filename = os.path.basename(parsed_url.path)
            if not filename:
                filename = "image_" + str(int(time.time())) + ".jpg"
                
            filepath = os.path.join(DOWNLOAD_DIR, filename)
            
            # Если файл с таким именем уже существует, добавим timestamp, чтобы не перезаписать
            if os.path.exists(filepath):
                filename = f"{int(time.time())}_{filename}"
                filepath = os.path.join(DOWNLOAD_DIR, filename)

            print(f"[>] Скачиваю: {url_to_download} -> {filename}")
            
            # Отправляем запрос
            req_headers = headers or {}
            # Добавим стандартный User-Agent, чтобы некоторые сайты не блокировали
            if "User-Agent" not in req_headers:
                req_headers["User-Agent"] = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/114.0.0.0 Safari/537.36"
                
            response = requests.get(url_to_download, headers=req_headers, timeout=DOWNLOAD_TIMEOUT)
            response.raise_for_status()
            
            with open(filepath, "wb") as f:
                f.write(response.content)
            
            # Сохраняем оригинальный URL в файл, чтобы больше его не проверять
            save_processed_url(original_url)
            # Также добавляем в set в памяти на всякий случай
            processed_urls.add(original_url)
            
            # Увеличиваем счетчик и проверяем нужно ли проиграть звук
            with downloaded_count_lock:
                downloaded_count += 1
                if downloaded_count % BEEP_INTERVAL == 0:
                    play_beep()
                    
            print(f"[+] Успешно скачан ({downloaded_count}): {filename}")
            
        except Exception as e:
            print(f"[!] Ошибка при скачивании {url_to_download}: {e}")
        finally:
            download_queue.task_done()


def main():
    print("[*] Инициализация скрипта...")
    load_processed_urls()
    
    # Запуск потока-загрузчика
    worker_thread = threading.Thread(target=download_worker, daemon=True)
    worker_thread.start()

    # Инициализация браузера через SeleniumBase
    # Используем профиль, если папка существует (или создастся)
    driver_kwargs = {"uc": True} # undetected chrome
    if CHROME_PROFILE_DIR:
        driver_kwargs["user_data_dir"] = CHROME_PROFILE_DIR
        
    print("[*] Запуск браузера...")
    driver = Driver(**driver_kwargs)
    
    # Мы не открываем конкретную страницу, предполагаем, что пользователь будет навигировать сам
    # Можно, например, открыть пустую вкладку или Google, чтобы было с чего начать:
    driver.get("https://www.google.com")
    print("[*] Браузер запущен. Перейдите на нужный сайт. Нажмите Ctrl+C в консоли для выхода.")

    try:
        while True:
            try:
                # Пытаемся получить исходный код страницы
                page_source = driver.page_source
                current_url = driver.current_url
                parsed_current_url = urlparse(current_url)
                domain = parsed_current_url.netloc
                
                # Парсим HTML с помощью parsel
                selector = Selector(text=page_source)
                
                # Извлекаем все изображения и видео
                # Для картинок - src
                # Для видео - src из <video> или <source>
                media_urls = []
                
                for img in selector.xpath("//img/@src").getall():
                    media_urls.append(img)
                    
                for video in selector.xpath("//video/@src | //video/source/@src").getall():
                    media_urls.append(video)
                
                for url in media_urls:
                    if not url or url.startswith("data:"):
                        continue
                        
                    # Если URL относительный, можно попытаться сделать его абсолютным
                    # Но проще использовать встроенный метод driver, хотя мы уже имеем URL
                    if url.startswith("//"):
                        url = f"{parsed_current_url.scheme}:{url}"
                    elif url.startswith("/"):
                        url = f"{parsed_current_url.scheme}://{domain}{url}"
                    elif not url.startswith("http"):
                        # Пропускаем странные ссылки (например blob:)
                        if not url.startswith("blob:"):
                            url = f"{parsed_current_url.scheme}://{domain}/{url}"

                    if url in processed_urls:
                        continue
                        
                    # Добавляем в локальное множество, чтобы сразу не дублировать
                    # перед скачиванием
                    processed_urls.add(url)
                    
                    # Получаем URL для скачивания (возможно, версию в высоком разрешении)
                    high_res_url, headers = get_high_res_info(domain, url)
                    
                    # Отправляем в очередь: (original_url, final_url, headers)
                    print(f"[~] Добавлено в очередь: {url}")
                    download_queue.put((url, high_res_url, headers))
                
            except Exception as e:
                # Игнорируем ошибки при получении исходного кода, возможно страница перезагружается
                pass
                
            time.sleep(CHECK_INTERVAL)
            
    except KeyboardInterrupt:
        print("\n[*] Завершение работы...")
    finally:
        print("[*] Остановка фонового потока загрузки...")
        download_queue.put(None)
        worker_thread.join(timeout=2.0)
        print("[*] Закрытие браузера...")
        driver.quit()
        print("[*] Скрипт остановлен.")

if __name__ == "__main__":
    main()
