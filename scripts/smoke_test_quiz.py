#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
smoke_test_quiz.py — Smoke test runtime per le puntate del Quizzone (livello 2).

Apre la puntata in Chromium headless e verifica ciò che la validazione statica
NON può garantire:
  1. Click su "inizia" → il quiz parte davvero (il DOM cambia)
  2. La BGM va in play senza errori (o almeno il tentativo parte dal click)
  3. Si attraversa il quiz simulando risposte fino alla fine
  4. Click su invio → parte una richiesta verso l'endpoint atteso,
     INTERCETTATA (non inviata davvero), con payload JSON valido e
     tutti i campi obbligatori (incluso `contest` NON null)
  5. Zero errori in console durante l'intero flusso
  6. Indovina chi: un indizio all'apertura, uno per click, mai a tempo, testo e immagini degli
     altri assenti dal DOM, pulsante disattivato alla fine e dopo la risposta

USO:
    python smoke_test_quiz.py path/alla/puntata.html [--config quizzone_validator_config.json]

EXIT CODE: 0 = PASS, 1 = FAIL, 2 = errore di esecuzione.

DIPENDENZE:
    pip install playwright
    playwright install chromium

NOTA PER KIRO: questo test è il GATE FINALE. Una puntata non è "pronta"
finché questo script non esce con 0. Non modificare il test per farlo
passare: se fallisce, il bug è nella puntata.
"""

import argparse
import json
import sys
import time
import threading
import functools
from http.server import HTTPServer, SimpleHTTPRequestHandler
from pathlib import Path

# Console Windows (cp1252) non codifica caratteri come '→': forza UTF-8
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

try:
    from playwright.sync_api import sync_playwright, TimeoutError as PWTimeout
except ImportError:
    print("ERRORE: manca playwright. Installa con:\n"
          "  pip install playwright\n  playwright install chromium")
    sys.exit(2)


def _find_repo_root(html_path):
    """Risale fino a trovare la root del repo (contiene assets/ o .git/)."""
    p = html_path.parent
    for _ in range(10):
        if (p / ".git").exists() or (p / "assets").exists():
            return p
        p = p.parent
    return html_path.parent.parent  # fallback: due livelli su


def _start_local_server(root_dir, port=0):
    """Avvia un server HTTP locale sulla root del repo. Ritorna (server, porta)."""
    handler = functools.partial(SimpleHTTPRequestHandler, directory=str(root_dir))
    server = HTTPServer(("127.0.0.1", port), handler)
    actual_port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, actual_port


def primo_selettore(page, selettori, timeout=2000):
    """Ritorna il primo selettore della lista che matcha un elemento visibile."""
    if isinstance(selettori, str):
        selettori = [selettori]
    for sel in selettori:
        try:
            el = page.locator(sel).first
            if el.count() > 0:
                return sel
        except Exception:
            continue
    return None


def main():
    ap = argparse.ArgumentParser(description="Smoke test runtime puntate Quizzone")
    ap.add_argument("html", help="Path del file HTML della puntata")
    ap.add_argument("--config", default=None)
    ap.add_argument("--visibile", action="store_true",
                    help="Esegui con browser visibile (debug)")
    args = ap.parse_args()

    html_path = Path(args.html).resolve()
    if not html_path.exists():
        print(f"ERRORE: file non trovato: {html_path}")
        sys.exit(2)

    cfg_path = Path(args.config) if args.config else \
        Path(__file__).parent / "quizzone_validator_config.json"
    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))

    sel_cfg = cfg["selettori"]
    api_cfg = cfg["api"]
    smoke = cfg["smoke_test"]
    timeout = smoke.get("timeout_ms", 15000)
    headless = smoke.get("headless", True) and not args.visibile

    errori = []
    console_errors = []
    richieste_api = []

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=headless)
        # --autoplay-policy per non far fallire il .play() in headless
        context = browser.new_context()
        page = context.new_page()
        # Traccia le istanze new Audio() (il player vive dentro una closure)
        page.add_init_script("""(() => { const A = window.Audio; window.__audios = [];
            window.Audio = function(src) { const a = new A(src); window.__audios.push(a); return a; }; })();""")

        page.on("console", lambda m: console_errors.append(m.text)
                if m.type == "error" else None)
        page.on("pageerror", lambda e: console_errors.append(str(e)))

        # Intercetta OGNI richiesta verso gli endpoint API: la registra e la blocca
        pattern = smoke.get("pattern_endpoint_da_intercettare", "/api/")
        pattern_d1 = smoke.get("pattern_endpoint_d1", "skars-1.pages.dev/api/results")
        richieste_d1 = []
        url_richiesti = set()

        def intercetta(route, request):
            url_richiesti.add(request.url)
            if pattern in request.url:
                richieste_api.append({
                    "url": request.url,
                    "method": request.method,
                    "body": request.post_data,
                })
                route.fulfill(status=200, content_type="application/json",
                              body='{"success": true, "statsUpdated": true}')
            elif pattern_d1 in request.url:
                richieste_d1.append({
                    "url": request.url,
                    "method": request.method,
                    "body": request.post_data,
                })
                route.fulfill(status=200, content_type="application/json",
                              body='{"success": true, "inserted": true}')
            else:
                route.continue_()

        page.route("**/*", intercetta)

        # Traccia risposte per risorse statiche (sfondi WebP, BGM)
        failed_resources = []
        loaded_backgrounds = []

        def on_response(response):
            url = response.url
            if "/assets/backgrounds/" in url:
                if response.status == 200:
                    loaded_backgrounds.append(url)
                else:
                    failed_resources.append(f"{url} -> HTTP {response.status}")
            elif "/assets/" in url and response.status != 200:
                failed_resources.append(f"{url} -> HTTP {response.status}")

        page.on("response", on_response)

        print(f"\nSmoke test: {html_path.name}\n")

        # Usa un server HTTP locale per risolvere URL assoluti (/assets/...)
        repo_root = _find_repo_root(html_path)
        server, port = _start_local_server(repo_root)
        rel_path = html_path.relative_to(repo_root).as_posix()
        url = f"http://127.0.0.1:{port}/{rel_path}"
        page.goto(url, timeout=timeout)

        # Leggi il contenuto HTML per i check successivi
        content_for_check = html_path.read_text(encoding="utf-8", errors="replace")

        # ---- 0. Nome giocatore (se richiesto) --------------------------------
        nome_test = smoke.get("nome_giocatore_test", "TestBot")
        name_input = page.locator("#playerNameInput")
        if name_input.count() > 0 and name_input.is_visible():
            name_input.fill(nome_test)
            page.wait_for_timeout(300)
            print(f"  OK    NOME: inserito '{nome_test}' nel campo nome giocatore")

        # ---- 1. Tasto inizia -------------------------------------------------
        sel_start = primo_selettore(page, sel_cfg["tasto_inizia"])
        if not sel_start:
            errori.append("TASTO_INIZIA: bottone non trovato con i selettori del config")
        else:
            snapshot_prima = page.content()
            try:
                page.click(sel_start, timeout=5000)
                page.wait_for_timeout(800)
                if page.content() == snapshot_prima:
                    errori.append("TASTO_INIZIA: click eseguito ma il DOM non è cambiato "
                                  "→ il quiz non parte")
                else:
                    print("  OK    TASTO_INIZIA: click → il quiz parte (DOM cambiato)")
            except PWTimeout:
                errori.append("TASTO_INIZIA: bottone presente ma non cliccabile")

        # ---- 2. BGM ----------------------------------------------------------
        stato_audio = page.evaluate("""() => {
            const a = document.querySelector('audio');
            if (a) return {trovato: true, paused: a.paused, src: a.currentSrc || a.src};
            return {trovato: false};
        }""")
        if stato_audio.get("trovato"):
            if stato_audio.get("paused"):
                # in headless l'autoplay-policy può bloccare: warning, non errore
                print("  WARN  BGM: <audio> presente ma in pausa dopo lo start "
                      "(può essere la policy headless; verificare a mano una volta)")
            else:
                print("  OK    BGM: in riproduzione dopo il click su inizia")
        else:
            print("  WARN  BGM: nessun <audio> nel DOM (se la BGM usa new Audio() "
                  "il check è solo via console errors)")

        # ---- 2b. Audio via URL: ogni URL deve rispondere davvero --------------
        audio_urls = page.evaluate("""() => { try {
            return questions.map(q => typeof q.audio === 'string' && /^https?:/.test(q.audio) ? q.audio : null);
        } catch (e) { return []; } }""")
        for i, audio_url in enumerate(audio_urls, start=1):
            if not audio_url:
                continue
            try:
                resp = context.request.head(audio_url, timeout=timeout)
                tipo = resp.headers.get("content-type", "")
                if resp.status != 200 or not tipo.startswith("audio/"):
                    errori.append(f"AUDIO_URL: D{i} -> HTTP {resp.status} ({tipo}): {audio_url}")
            except Exception as e:
                errori.append(f"AUDIO_URL: D{i} non raggiungibile ({e}): {audio_url}")
        n_audio_url = sum(1 for u in audio_urls if u)
        if n_audio_url:
            print(f"  INFO  AUDIO_URL: {n_audio_url} anteprime controllate")

        def stato_player():
            return page.evaluate("""() => { const a = window.__audios[window.__audios.length - 1];
                return a ? {src: a.src, paused: a.paused, t: a.currentTime} : null; }""")

        def attendi_play(atteso, ms=8000):
            """Attende che l'audio atteso sia in riproduzione e avanzi."""
            try:
                page.wait_for_function("""(u) => { const a = window.__audios[window.__audios.length - 1];
                    return a && a.src === u && !a.paused && a.currentTime > 0; }""", arg=atteso, timeout=ms)
                return True
            except PWTimeout:
                return False

        def verifica_player(num, atteso):
            """Autoplay dal click, pulsante pausa/play. FAIL se il player non funziona."""
            if not attendi_play(atteso):
                errori.append(f"AUDIO_PLAYER: D{num} non parte dal click che apre la domanda")
                return
            page.click("#audioPlayBtn", timeout=2000)
            page.wait_for_timeout(200)
            if not (stato_player() or {}).get("paused"):
                errori.append(f"AUDIO_PLAYER: D{num} il pulsante non mette in pausa")
            page.click("#audioPlayBtn", timeout=2000)
            if not attendi_play(atteso):
                errori.append(f"AUDIO_PLAYER: D{num} il pulsante non fa ripartire l'audio")

        # ---- 2c. Indovina chi: indizi a pulsante ------------------------------
        indizi_quiz = page.evaluate("""() => { try { return questions.map(q => q.indizi || null); }
            catch (e) { return []; } }""")
        n_indizi = sum(1 for x in indizi_quiz if x)
        indizi_visti = 0
        indizi_errori = []

        def controlla_indizi(num, indizi, attesi, risposto=False):
            """Esattamente `attesi` indizi leggibili; gli altri assenti da tutto il DOM."""
            s = page.evaluate("""(indizi) => {
                const li = [...document.querySelectorAll('#indiziLista li')];
                const dom = document.documentElement, html = dom.outerHTML, testo = dom.textContent;
                return {slot: li.length, coperti: li.filter(l => l.classList.contains('coperto')).length,
                    visibili: li.map(l => !!l.innerText.trim() && l.getClientRects().length > 0),
                    testi: li.map(l => l.textContent),
                    nelDom: indizi.map(x => testo.includes(x.t) || html.includes(x.t)
                        || (!!x.img && (html.includes(x.img) || !!dom.querySelector('img[src="' + CSS.escape(x.img) + '"]')))),
                    disattivo: document.querySelector('#indizioBtn').disabled,
                    contatore: document.querySelector('#indiziContatore').textContent}; }""", indizi)
            tot = len(indizi)
            dove = f"INDIZI: D{num} con {attesi} indizi{' dopo la risposta' if risposto else ''}"
            if s["slot"] != tot or s["coperti"] != tot - attesi:
                indizi_errori.append(f"{dove}: {s['slot']} slot, {s['coperti']} oscurati")
            for k, x in enumerate(indizi):
                atteso = k < attesi
                if k < s["slot"] and (s["visibili"][k] != atteso or s["testi"][k] != (x["t"] if atteso else "")):
                    indizi_errori.append(f"{dove}: slot {k + 1} con visibilità o testo errato")
                if s["nelDom"][k] != atteso:
                    indizi_errori.append(f"{dove}: indizio {k + 1} "
                                         f"{'assente dal' if atteso else 'già presente nel'} DOM")
                img = x.get("img", "")
                if img and not atteso and any(u.endswith(img) for u in url_richiesti):
                    indizi_errori.append(f"{dove}: immagine {k + 1} caricata in anticipo")
            if s["contatore"] != f"Indizio {attesi} di {tot}":
                indizi_errori.append(f"{dove}: contatore '{s['contatore']}'")
            if s["disattivo"] != (risposto or attesi == tot):
                indizi_errori.append(f"{dove}: pulsante {'disattivo' if s['disattivo'] else 'attivo'}")

        def verifica_indizi(num, indizi, ordine):
            """Prima domanda (e poi una sì e una no): 5 indizi a click. Le altre: tastiera,
            nessuna uscita a tempo, poi si risponde con 3 indizi su 5. Ritorna gli indizi usati."""
            tempo = page.evaluate("n => [parseInt(document.querySelector('#timerText').textContent), "
                                  "questions[n - 1].time || QUIZ_META.timerIndizi]", num)
            if not tempo[1] - 5 <= tempo[0] <= tempo[1]:
                indizi_errori.append(f"INDIZI: D{num} timer a {tempo[0]}s, atteso {tempo[1]}s")
            controlla_indizi(num, indizi, 1)  # apertura = anche azzeramento dalla precedente
            if ordine % 2 == 0:
                for attesi in range(2, len(indizi) + 1):
                    page.click("#indizioBtn", timeout=2000)
                    controlla_indizi(num, indizi, attesi)
                page.keyboard.press("ArrowRight")
                controlla_indizi(num, indizi, len(indizi))
            else:
                for attesi, tasto in ((2, "ArrowRight"), (3, "Space")):
                    page.keyboard.press(tasto)
                    controlla_indizi(num, indizi, attesi)
                # Nessuna uscita a tempo: orologio della pagina avanti di 30s, gli indizi restano 3
                page.evaluate("() => { const o = Date.now; window.__ora = o; Date.now = () => o() + 30000; }")
                page.wait_for_timeout(500)
                scorso = page.evaluate("parseInt(document.querySelector('#timerText').textContent)")
                if scorso > tempo[1] - 30:
                    indizi_errori.append(f"INDIZI: D{num} il timer non scorre ({scorso}s)")
                controlla_indizi(num, indizi, 3)
                page.evaluate("() => { Date.now = window.__ora; }")
            return len(indizi) if ordine % 2 == 0 else 3

        # ---- 3. Attraversa il quiz simulando risposte ------------------------
        # Il flusso reale: overlay intro (click) → opzioni visibili → click opzione
        # → confirmBtn → (contestazione su D23) → nextBtn → overlay intro → ripeti
        flusso_btns = smoke.get("flusso_risposta", ["#confirmBtn", "#nextBtn"])
        contest_domanda = 23  # contesta alla domanda 23 (metà quiz)
        contest_testo = "TEST_CONTESTAZIONE_SMOKE"
        contest_eseguita = False

        def controlla_intro(num):
            """L'overlay che precede la domanda non deve anticipare nessun indizio."""
            indizi = indizi_quiz[num - 1] if num <= len(indizi_quiz) else None
            if indizi and page.evaluate("""(t) => t.some(x => document.documentElement.textContent.includes(x))""",
                                        [x["t"] for x in indizi]):
                indizi_errori.append(f"INDIZI: D{num} indizi nel DOM prima dell'apertura")

        # Click primo overlay intro se presente (mostra la prima domanda)
        controlla_intro(1)
        intro = page.locator(".intro-overlay:not(.hidden)")
        if intro.count() > 0 and intro.first.is_visible():
            try:
                intro.first.click(timeout=2000)
                page.wait_for_timeout(500)
            except Exception:
                pass

        sel_opzione = primo_selettore(page, sel_cfg["opzione_risposta"])
        risposte_date = 0
        audio_ok = 0
        if sel_opzione:
            max_iter = cfg.get("num_domande_attese", 45) + 10
            for _ in range(max_iter):
                # Se c'è un overlay intro, clicca per procedere
                intro = page.locator(".intro-overlay:not(.hidden)")
                if intro.count() > 0 and intro.first.is_visible():
                    controlla_intro(risposte_date + 1)
                    try:
                        intro.first.click(timeout=2000)
                        page.wait_for_timeout(400)
                    except Exception:
                        pass

                opzioni = page.locator(sel_opzione)
                visibili = [i for i in range(opzioni.count())
                            if opzioni.nth(i).is_visible()]
                if not visibili:
                    break
                try:
                    audio_atteso = audio_urls[risposte_date] if risposte_date < len(audio_urls) else None
                    if audio_atteso:
                        verifica_player(risposte_date + 1, audio_atteso)
                    indizi = indizi_quiz[risposte_date] if risposte_date < len(indizi_quiz) else None
                    if indizi:
                        usati = verifica_indizi(risposte_date + 1, indizi, indizi_visti)
                        indizi_visti += 1

                    # Indovina chi: si risponde giusto, per verificare i punti in base agli indizi
                    scelta = page.evaluate("n => questions[n].ans", risposte_date) if indizi else visibili[0]
                    opzioni.nth(scelta).click(timeout=3000)
                    risposte_date += 1
                    page.wait_for_timeout(300)

                    # Click confirmBtn
                    confirm_loc = page.locator("#confirmBtn")
                    if confirm_loc.count() > 0 and confirm_loc.first.is_visible():
                        confirm_loc.first.click(timeout=2000)
                        page.wait_for_timeout(300)

                    if indizi:
                        controlla_indizi(risposte_date, indizi, len(indizi), risposto=True)
                        punti = page.evaluate("u => [document.querySelector('#feedback .points-change').textContent, "
                                              "'+' + QUIZ_META.puntiIndizi[u - 1]]", usati)
                        if punti[0] != punti[1]:
                            indizi_errori.append(f"INDIZI: D{risposte_date} con {usati} indizi dà {punti[0]}, "
                                                 f"atteso {punti[1]}")

                    if audio_atteso:
                        if (stato_player() or {}).get("paused"):
                            audio_ok += 1
                        else:
                            errori.append(f"AUDIO_PLAYER: D{risposte_date} l'audio non si ferma "
                                          "alla rivelazione della risposta")

                    # --- Percorso contestazione alla domanda target ---
                    if risposte_date == contest_domanda and not contest_eseguita:
                        contest_btn = page.locator("#contestBtn")
                        if contest_btn.count() > 0 and contest_btn.first.is_visible():
                            contest_btn.first.click(timeout=2000)
                            page.wait_for_timeout(300)
                            textarea = page.locator("#contestText")
                            if textarea.count() > 0 and textarea.first.is_visible():
                                textarea.first.fill(contest_testo)
                                page.wait_for_timeout(200)
                                save_btn = page.locator("#saveContestBtn")
                                if save_btn.count() > 0 and save_btn.first.is_visible():
                                    save_btn.first.click(timeout=2000)
                                    page.wait_for_timeout(200)
                                    contest_eseguita = True
                                    print(f"  OK    CONTEST: contestazione inserita alla D{contest_domanda}")

                    # Click nextBtn
                    next_loc = page.locator("#nextBtn")
                    if next_loc.count() > 0 and next_loc.first.is_visible():
                        next_loc.first.click(timeout=2000)
                        page.wait_for_timeout(300)
                except Exception:
                    break
            print(f"  INFO  ATTRAVERSAMENTO: {risposte_date} risposte simulate")
            if n_audio_url and audio_ok == n_audio_url:
                print(f"  OK    AUDIO_PLAYER: {audio_ok}/{n_audio_url} domande audio: autoplay, "
                      "pausa/play e stop alla rivelazione")
            errori.extend(indizi_errori)
            if indizi_visti != n_indizi:
                errori.append(f"INDIZI: controllati {indizi_visti} Indovina chi su {n_indizi}")
            elif n_indizi and not indizi_errori:
                print(f"  OK    INDIZI: {n_indizi} Indovina chi: apertura, click, tastiera, nessuna uscita a tempo, punti, "
                      "anti-sbirciata, blocco del pulsante e azzeramento")
            if n_indizi == 1:
                print("  WARN  INDIZI: un solo Indovina chi, tastiera, assenza di uscite a tempo e risposta anticipata non provate")
            if risposte_date == 0:
                errori.append("ATTRAVERSAMENTO: nessuna opzione cliccabile dopo lo start")
            if not contest_eseguita:
                errori.append("CONTEST: non è stato possibile eseguire la contestazione "
                              f"alla D{contest_domanda} (bottone non visibile o flusso bloccato)")
        else:
            errori.append("ATTRAVERSAMENTO: selettore opzioni non trovato — adattare il config")

        # ---- 4. Tasto invio + payload ----------------------------------------
        sel_invio = primo_selettore(page, sel_cfg["tasto_invio_risultati"])
        if sel_invio and page.locator(sel_invio).first.is_visible():
            try:
                page.click(sel_invio, timeout=5000)
                page.wait_for_timeout(1500)
            except PWTimeout:
                errori.append("TASTO_INVIO: presente ma non cliccabile")
        elif sel_invio:
            print("  WARN  TASTO_INVIO: bottone esiste ma non visibile a fine "
                  "attraversamento (il flusso potrebbe non essere arrivato in fondo)")
        else:
            errori.append("TASTO_INVIO: bottone non trovato con i selettori del config")

        if richieste_api:
            req = richieste_api[-1]
            print(f"  OK    API_WORKER: richiesta intercettata → {req['method']} {req['url']}")
            base = api_cfg["base_url_atteso"]
            if "TUODOMINIO" not in base and not req["url"].startswith(base):
                errori.append(f"API_WORKER: la richiesta punta a {req['url']}, atteso {base}")
            if req["body"]:
                try:
                    payload = json.loads(req["body"])
                    testo_payload = json.dumps(payload)
                    mancanti = [c for c in api_cfg["campi_payload_obbligatori"]
                                if c not in testo_payload]
                    if mancanti:
                        errori.append(f"API_PAYLOAD_WORKER: campi mancanti: {mancanti}")
                    else:
                        print("  OK    API_PAYLOAD_WORKER: tutti i campi obbligatori presenti")
                    # Verifica contestazione nel payload worker
                    if contest_eseguita and req["body"]:
                        inner = payload.get("payload", payload)
                        results_arr = inner.get("results", [])
                        if len(results_arr) >= contest_domanda:
                            contest_val = results_arr[contest_domanda - 1].get("contest")
                            if contest_val and contest_testo in str(contest_val):
                                print(f"  OK    CONTEST_WORKER: results[{contest_domanda - 1}].contest "
                                      f"= '{contest_val}' — valorizzato correttamente")
                            elif contest_val:
                                errori.append(f"CONTEST_WORKER: results[{contest_domanda - 1}].contest "
                                              f"= '{contest_val}' — presente ma testo diverso da atteso")
                            else:
                                errori.append(f"CONTEST_WORKER: results[{contest_domanda - 1}].contest "
                                              f"è null/vuoto — il flusso contestazione NON scrive "
                                              f"nel payload (bug client)")
                        else:
                            errori.append(f"CONTEST_WORKER: results ha solo {len(results_arr)} "
                                          f"elementi, attesi almeno {contest_domanda}")
                except json.JSONDecodeError:
                    errori.append("API_PAYLOAD_WORKER: il body della richiesta non è JSON valido")
            else:
                errori.append("API_PAYLOAD_WORKER: richiesta senza body")
        else:
            errori.append("API_WORKER: NESSUNA richiesta verso il worker intercettata dopo "
                          "il click su invio → i risultati non partono")

        # ---- 4b. Verifica richiesta D1 (dual-write) --------------------------
        if richieste_d1:
            req_d1 = richieste_d1[-1]
            print(f"  OK    API_D1: richiesta intercettata → {req_d1['method']} {req_d1['url']}")
            if req_d1["body"]:
                try:
                    payload_d1 = json.loads(req_d1["body"])
                    d1_campi = api_cfg.get("campi_payload_d1_obbligatori",
                                           ["uploadId", "quizId", "playerName", "timestamp",
                                            "score", "correct", "total", "results"])
                    mancanti_d1 = [c for c in d1_campi if c not in payload_d1]
                    if mancanti_d1:
                        errori.append(f"API_PAYLOAD_D1: campi mancanti: {mancanti_d1}")
                    else:
                        print("  OK    API_PAYLOAD_D1: tutti i campi obbligatori presenti "
                              f"(incluso uploadId='{payload_d1.get('uploadId','?')[:60]}')")
                    # uploadId non vuoto
                    uid = payload_d1.get("uploadId", "")
                    if not uid or not uid.strip():
                        errori.append("API_PAYLOAD_D1: uploadId è vuoto")
                    # Verifica contestazione nel payload D1
                    if contest_eseguita:
                        results_d1 = payload_d1.get("results", [])
                        if len(results_d1) >= contest_domanda:
                            contest_d1 = results_d1[contest_domanda - 1].get("contest")
                            if contest_d1 and contest_testo in str(contest_d1):
                                print(f"  OK    CONTEST_D1: results[{contest_domanda - 1}].contest "
                                      f"valorizzato correttamente")
                            else:
                                errori.append(f"CONTEST_D1: results[{contest_domanda - 1}].contest "
                                              f"= '{contest_d1}' — atteso '{contest_testo}'")
                except json.JSONDecodeError:
                    errori.append("API_PAYLOAD_D1: il body non è JSON valido")
            else:
                errori.append("API_PAYLOAD_D1: richiesta senza body")
        else:
            errori.append("API_D1: NESSUNA richiesta verso D1 intercettata dopo il click "
                          "su invio → dual-write non funziona")

        # ---- 5. Risorse statiche (sfondi WebP) --------------------------------
        if failed_resources:
            for fr in failed_resources:
                errori.append(f"ASSETS: risorsa non caricata: {fr}")
        elif loaded_backgrounds:
            print(f"  OK    ASSETS: {len(loaded_backgrounds)} sfondi WebP caricati con HTTP 200")
        else:
            # Se il quiz usa catBackgrounds con URL (non base64), almeno 1 dovrebbe caricare
            if "/assets/backgrounds/" in content_for_check:
                errori.append("ASSETS: il quiz referenzia sfondi WebP ma nessuno ha risposto HTTP 200")
            else:
                print("  INFO  ASSETS: nessun sfondo WebP referenziato (quiz con base64 inline o senza sfondi)")

        # ---- 6. Console errors ------------------------------------------------
        if console_errors:
            errori.append(f"CONSOLE: {len(console_errors)} errori in console; primo: "
                          f"{console_errors[0][:200]}")
        else:
            print("  OK    CONSOLE: zero errori JS durante l'intero flusso")

        browser.close()
        server.shutdown()

    print("=" * 70)
    if errori:
        for e in errori:
            print(f"  FAIL  {e}")
        print("ESITO: FAIL")
        sys.exit(1)
    print("ESITO: PASS — la puntata supera lo smoke test")
    sys.exit(0)


if __name__ == "__main__":
    main()
