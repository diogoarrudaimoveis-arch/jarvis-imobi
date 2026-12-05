"""Servidor da tela do Jarvis (Jarvis Imobi). Roda no Docker (ou local, como reserva).

GET  /          → hud/index.html
GET  /<arquivo> → arquivos estáticos de hud/ (logo.png etc.)
GET  /estado    → estado atual (JSON) + "voz_online"
POST /estado    → o processo de voz no Windows envia o estado (JSON parcial)
POST /comando   → a tela envia um comando digitado/clicado {"texto": "..."} (só JSON, só localhost)
POST /comando/pegar → o processo de voz retira os comandos pendentes (lista JSON)
GET  /health    → ok (healthcheck)

Só biblioteca padrão do Python. No Docker a porta fica presa em 127.0.0.1 pelo compose.
"""

from __future__ import annotations

import json
import mimetypes
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

STATIC = Path(os.environ.get("HUD_STATIC", Path(__file__).resolve().parent / "hud")).resolve()
MAX_BODY = 256 * 1024

_lock = threading.Lock()
_state: dict = {"status": "aguardando", "nivel": 0.0, "saida": 0.0, "voce": "",
                "resposta": "", "turnos": 0, "caixas": []}
_last = 0.0
_fila: list[str] = []  # comandos digitados/clicados na tela, esperando o processo de voz
_aprov: dict[str, dict] = {}  # pedidos de aprovação do Jarvis (id → {ferramenta, detalhe, decisao})
_nav: list[dict] = []  # ações do navegador do Jarvis vindas da tela (clique, url, rolar…)


def _snapshot() -> dict:
    with _lock:
        d = dict(_state)
        d["voz_online"] = (time.time() - _last) < 8
        agora = time.time()
        for k in [k for k, v in _aprov.items() if agora - v["criado"] > 900]:
            del _aprov[k]  # limpa pedidos velhos
        d["aprovacoes"] = [{"id": k, **{c: v[c] for c in ("ferramenta", "detalhe", "criado")}}
                           for k, v in _aprov.items() if v["decisao"] is None]
    return d


class Handler(BaseHTTPRequestHandler):
    server_version = "JarvisHUD/1"

    def log_message(self, *a):
        pass

    def _send(self, code: int, body: bytes, ctype: str) -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):  # noqa: N802
        path = self.path.split("?", 1)[0]
        if path == "/health":
            return self._send(200, b"ok", "text/plain")
        if path == "/estado":
            return self._send(200, json.dumps(_snapshot()).encode(), "application/json")
        if path.startswith("/aprovacao/"):
            with _lock:
                v = _aprov.get(path.rsplit("/", 1)[-1])
            return self._send(200, json.dumps({"decisao": v["decisao"] if v else "nao",
                                               "sempre": bool(v and v.get("sempre"))}).encode(), "application/json")
        rel = "index.html" if path in ("", "/") else path.lstrip("/")
        f = (STATIC / rel).resolve()
        if STATIC not in f.parents and f != STATIC or not f.is_file():
            return self._send(404, b"nao encontrado", "text/plain")
        ctype = mimetypes.guess_type(f.name)[0] or "application/octet-stream"
        if ctype.startswith("text/"):
            ctype += "; charset=utf-8"
        self._send(200, f.read_bytes(), ctype)

    def _origem_ok(self) -> bool:
        # Comandos só da própria tela: exige JSON (outro site não consegue sem preflight CORS,
        # que este servidor não libera) e, se o navegador mandar Origin, que seja localhost:porta.
        if (self.headers.get("Content-Type") or "").split(";")[0].strip() != "application/json":
            return False
        origem = self.headers.get("Origin")
        porta = self.server.server_address[1]
        return origem is None or origem in (f"http://localhost:{porta}", f"http://127.0.0.1:{porta}")

    def do_POST(self):  # noqa: N802
        global _last
        caminho = self.path.split("?", 1)[0]
        if caminho == "/comando":
            return self._comando_post()
        if caminho in ("/aprovacao", "/aprovacao/decidir", "/nav", "/nav/pegar"):
            if not self._origem_ok():
                return self._send(403, b"origem nao permitida", "text/plain")
            n = int(self.headers.get("Content-Length") or 0)
            if n < 0 or n > 16384:
                return self._send(413, b"", "text/plain")
            try:
                data = json.loads(self.rfile.read(n) or b"{}")
                if not isinstance(data, dict):
                    raise ValueError
            except ValueError:
                return self._send(400, b"json invalido", "text/plain")
            with _lock:
                if caminho == "/aprovacao":  # o servidor MCP do Jarvis pede aprovação
                    _aprov[str(data.get("id"))[:64]] = {
                        "ferramenta": str(data.get("ferramenta", ""))[:80],
                        "detalhe": str(data.get("detalhe", ""))[:1500],
                        "criado": time.time(), "decisao": None}
                    return self._send(204, b"", "text/plain")
                if caminho == "/aprovacao/decidir":  # o usuário clica em Permitir / Negar
                    v = _aprov.get(str(data.get("id")))
                    if v and v["decisao"] is None:
                        v["decisao"] = "sim" if data.get("ok") else "nao"
                        v["sempre"] = bool(data.get("sempre"))
                    return self._send(204, b"", "text/plain")
                if caminho == "/nav":  # clique/endereço no navegador do Jarvis
                    _nav.append({k: data[k] for k in list(data)[:6]})
                    del _nav[:-30]
                    return self._send(204, b"", "text/plain")
                itens = list(_nav)  # /nav/pegar
                _nav.clear()
            return self._send(200, json.dumps(itens).encode(), "application/json")
        if caminho == "/comando/pegar":
            if not self._origem_ok():
                return self._send(403, b"", "text/plain")
            with _lock:
                itens = list(_fila)
                _fila.clear()
            return self._send(200, json.dumps(itens).encode(), "application/json")
        if caminho != "/estado":
            return self._send(404, b"", "text/plain")
        n = int(self.headers.get("Content-Length") or 0)
        if n <= 0 or n > MAX_BODY:
            return self._send(413, b"", "text/plain")
        try:
            data = json.loads(self.rfile.read(n))
            if not isinstance(data, dict):
                raise ValueError
        except ValueError:
            return self._send(400, b"json invalido", "text/plain")
        with _lock:
            _state.update(data)
            _last = time.time()
        self._send(204, b"", "text/plain")

    def _comando_post(self):
        if not self._origem_ok():
            return self._send(403, b"origem nao permitida", "text/plain")
        n = int(self.headers.get("Content-Length") or 0)
        if n <= 0 or n > 4096:
            return self._send(413, b"", "text/plain")
        try:
            texto = str(json.loads(self.rfile.read(n)).get("texto", "")).strip()[:500]
        except (ValueError, AttributeError):
            return self._send(400, b"json invalido", "text/plain")
        if not texto:
            return self._send(400, b"vazio", "text/plain")
        with _lock:
            _fila.append(texto)
            del _fila[:-20]  # guarda no máximo 20 pendentes
        self._send(204, b"", "text/plain")


def serve(host: str = "0.0.0.0", port: int = 8765) -> ThreadingHTTPServer:
    srv = ThreadingHTTPServer((host, port), Handler)
    return srv


if __name__ == "__main__":
    port = int(os.environ.get("HUD_PORT", "8765"))
    host = os.environ.get("HUD_HOST", "0.0.0.0")
    print(f"Jarvis HUD em {host}:{port} · arquivos {STATIC}", flush=True)
    serve(host, port).serve_forever()
