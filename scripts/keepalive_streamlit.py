"""Keep-alive do Streamlit Community Cloud via navegador real (Playwright Chromium headless).

Abre a aplicação, estabelece sessão WebSocket real e, caso o app esteja hibernado,
clica automaticamente no botão de reativação ('Yes, get this app back up!').

Uso:
    STREAMLIT_APP_URL="https://cafeteria-erp.streamlit.app/" python scripts/keepalive_streamlit.py
"""

from __future__ import annotations

import os
import re
import time

from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
from playwright.sync_api import sync_playwright

APP_URL = os.getenv("STREAMLIT_APP_URL", "https://cafeteria-erp.streamlit.app/").strip()


def _find_wake_button(page):
    """Procura o botão de acordar do Streamlit tanto na página principal quanto em iframes."""
    pattern = re.compile(r"get this app back up|wake.*app", re.IGNORECASE)

    locator = page.get_by_role("button", name=pattern)
    if locator.count() > 0:
        return locator.first

    for frame in page.frames:
        frame_loc = frame.get_by_role("button", name=pattern)
        if frame_loc.count() > 0:
            return frame_loc.first

    return None


def wake_and_keepalive_streamlit(url: str = APP_URL) -> None:
    print(f"[INFO] Abrindo aplicação Streamlit: {url}")
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": 1280, "height": 800})
        page = context.new_page()

        response = page.goto(url, wait_until="domcontentloaded", timeout=60_000)
        status = response.status if response else 0
        print(f"[INFO] HTTP status inicial: {status}")
        if status >= 500:
            browser.close()
            raise RuntimeError(f"Streamlit respondeu com erro HTTP {status}.")

        # Aguarda carregamento inicial da interface / WebSocket
        try:
            page.wait_for_load_state("networkidle", timeout=25_000)
        except PlaywrightTimeoutError:
            pass
        time.sleep(5)

        wake_btn = _find_wake_button(page)
        if wake_btn is not None:
            print("[INFO] App estava hibernado. Clicando em 'Yes, get this app back up!'...")
            wake_btn.click()
            # Aguarda o container subir novamente (pode levar 20-60s)
            for attempt in range(18):
                time.sleep(5)
                if _find_wake_button(page) is None:
                    print(f"[OK] App reativado após ~{(attempt + 1) * 5}s!")
                    break
            else:
                browser.close()
                raise RuntimeError("O botão de reativação permaneceu visível após 90 segundos.")
            time.sleep(5)
        else:
            print("[OK] App já está ativo e respondendo normalmente.")

        # Mantém a sessão WebSocket viva por alguns segundos para registrar atividade real
        time.sleep(8)
        title = page.title()
        print(f"[OK] Keep-alive Streamlit concluído! Título da página: '{title}'")
        browser.close()


if __name__ == "__main__":
    wake_and_keepalive_streamlit()
