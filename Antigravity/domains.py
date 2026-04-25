def get_high_res_info(domain: str, img_url: str):
    """
    Модифицирует URL изображения для получения версии большего размера.
    Возвращает кортеж (new_url, headers). Если заголовки не нужны, возвращает (new_url, None).
    """
    headers = None
    
    # Пример для imx.to (из IDEA-ru.md)
    if "imx.to" in domain:
        img_url = img_url.replace("/small/", "/big/")
        img_url = img_url.replace("/t/", "/i/")
        
    # Сюда можно добавить другие домены
    # if "example.com" in domain:
    #     img_url = img_url.replace("thumb", "full")
    #     headers = {"Referer": "https://example.com"}

    return img_url, headers
