#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Flask web interface para o gira_rpo
----------------------------------
Executa o mesmo fluxo do script de linha de comando usando uma página web
simples, permitindo ao usuário ver o repositório atual e disparar a troca
com um clique.

Requisitos:
    pip install flask

Uso:
    python gira_rpo_web.py
    # depois abra http://localhost:5200 no navegador

NOTA: ajuste as variáveis de configuração na seção CONFIG antes de rodar.
"""
from __future__ import annotations

from pathlib import Path
import shutil
import re
from typing import Iterable, List
from io import StringIO

from flask import Flask, render_template_string, request, redirect, url_for, flash
import re

app = Flask(__name__)
app.secret_key = "troque-isto-por-uma-chave-segura"  # necessária para flash()

# --------------------------------------------------
# CONFIG – mesmos caminhos do script anterior
# --------------------------------------------------

ORIG_PADR = Path(r"D:\GV_PROTHEUS12\Protheus12\Protheus\apo\compila_quente\tttm120.rpo")
ORIG_CUST = Path(r"D:\GV_PROTHEUS12\Protheus12\Protheus\apo\compila_quente\simec.rpo")

DEST_ROOT = Path(r"D:\GV_PROTHEUS12\Protheus12\Protheus\apo\producao")

MAX_RPOS = None  # None para ilimitado

INI_FILES: List[Path] = [
    Path(r"D:\GV_PROTHEUS12\Protheus12\Protheus\bin\appserver - BRM\appserver.ini"),

    Path(r"D:\GV_PROTHEUS12\Protheus12\Protheus\bin\appserver - Broker - Slave 01\appserver.ini"),
    Path(r"D:\GV_PROTHEUS12\Protheus12\Protheus\bin\appserver - Broker - Slave 02\appserver.ini"),
    Path(r"D:\GV_PROTHEUS12\Protheus12\Protheus\bin\appserver - Broker - Slave 03\appserver.ini"),
    Path(r"D:\GV_PROTHEUS12\Protheus12\Protheus\bin\appserver - Broker - Slave 04\appserver.ini"),
    Path(r"D:\GV_PROTHEUS12\Protheus12\Protheus\bin\appserver - Broker - Slave 05\appserver.ini"),
    Path(r"D:\GV_PROTHEUS12\Protheus12\Protheus\bin\appserver - Broker - Slave 06\appserver.ini"),
    Path(r"D:\GV_PROTHEUS12\Protheus12\Protheus\bin\appserver - Broker - Slave 07\appserver.ini"),
    Path(r"D:\GV_PROTHEUS12\Protheus12\Protheus\bin\appserver - Broker - Slave 08\appserver.ini"),
    Path(r"D:\GV_PROTHEUS12\Protheus12\Protheus\bin\appserver - Broker - Slave 09\appserver.ini"),
    Path(r"D:\GV_PROTHEUS12\Protheus12\Protheus\bin\appserver - Broker - Slave 10\appserver.ini"),
    Path(r"D:\GV_PROTHEUS12\Protheus12\Protheus\bin\appserver - Broker - Slave 11\appserver.ini"),
    Path(r"D:\GV_PROTHEUS12\Protheus12\Protheus\bin\appserver - Broker - Slave 12\appserver.ini"),
    Path(r"D:\GV_PROTHEUS12\Protheus12\Protheus\bin\appserver - Broker - Slave 13\appserver.ini"),

    Path(r"D:\GV_PROTHEUS12\Protheus12\Protheus\bin\appserver - mobile ng\appserver.ini"),

    Path(r"D:\GV_PROTHEUS12\Protheus12\Protheus\bin\appserver - RH\appserver.ini"),
    Path(r"D:\GV_PROTHEUS12\Protheus12\Protheus\bin\appserver - taf futuro\appserver.ini"),
    Path(r"D:\GV_PROTHEUS12\Protheus12\Protheus\bin\appserver - TI\appserver.ini"),
    Path(r"D:\GV_PROTHEUS12\Protheus12\Protheus\bin\appserver - Faturamento\appserver.ini"),
    Path(r"D:\GV_PROTHEUS12\Protheus12\Protheus\bin\appserver - Compras\appserver.ini"),
    Path(r"D:\GV_PROTHEUS12\Protheus12\Protheus\bin\appserver - Balancas\appserver.ini"),
    Path(r"D:\GV_PROTHEUS12\Protheus12\Protheus\bin\appserver_WebAgent\appserver.ini"),
    # … adicione os demais
]

# --------------------------------------------------
# FUNÇÕES DE NEGÓCIO (copiadas/adaptadas do script CLI)
# --------------------------------------------------

def extract_current_repo(ini_path: Path) -> str:
    pattern = re.compile(r"^SourcePath\s*=\s*(.+)$", re.I | re.M)
    text = ini_path.read_text(encoding="latin-1", errors="ignore")
    m = pattern.search(text)
    if not m:
        raise RuntimeError(f"SourcePath não encontrado em {ini_path}")
    repo_path = Path(m.group(1).strip().strip('"'))
    return repo_path.name

def next_repo(current: str, max_rpos: int | None = None) -> str:
    cur = int(current)
    nxt = cur + 1
    if max_rpos:
        nxt = ((cur) % max_rpos) + 1
    return f"{nxt:06d}"

def create_repo_folder(root: Path, repo: str) -> Path:
    new_dir = root / repo
    new_dir.mkdir(parents=True, exist_ok=True)
    return new_dir

def copy_rpos(dest_dir: Path) -> None:
    for src in (ORIG_PADR, ORIG_CUST):
        shutil.copy2(src, dest_dir / src.name)


def replace_inis(ini_paths, old_repo: str, new_repo: str) -> list[str]:
    """
    Substitui apo\producao\<old_repo> (qualquer combinação de maiúsc./minúsc.)
    por apo\producao\<new_repo> nos *.ini*.
    """
    old_pattern = re.compile(rf"apo\\producao\\{old_repo}", re.I)  # ignora o caso
    new_fragment = rf"apo\\producao\\{new_repo}"

    msgs = []
    for ini in ini_paths:
        text = ini.read_text(encoding="latin-1", errors="ignore")
        if not old_pattern.search(text):
            msgs.append(f"[INFO] {ini} já estava atualizado ou não contém o fragmento.")
            continue

        new_text, n_subs = old_pattern.subn(new_fragment, text)
        ini.write_text(new_text, encoding="latin-1")
        msgs.append(f"[OK]   Atualizado {ini} ({n_subs} ocorrência(s))")
    return msgs


def validate_inis(ini_paths: Iterable[Path], expected_repo: str) -> List[Path]:
    wrong_files = []
    pattern = re.compile(rf"apo\\producao\\(\d{{6}})", re.I)
    for ini in ini_paths:
        text = ini.read_text(encoding="latin-1", errors="ignore")
        for m in pattern.finditer(text):
            repo = m.group(1)
            if repo != expected_repo:
                wrong_files.append(ini)
                break
    return wrong_files

def perform_update(old_repo: str, new_repo: str) -> str:
    """Executa todas as etapas e devolve um log em texto."""
    buf = StringIO()
    dest_dir = create_repo_folder(DEST_ROOT, new_repo)
    buf.write(f"Criada/confirmada pasta {dest_dir}\n")
    copy_rpos(dest_dir)
    buf.write("Copiados tttm120.rpo e simec.rpo\n")
    msgs = replace_inis(INI_FILES, old_repo, new_repo)
    buf.write("\n".join(msgs) + "\n")
    wrong = validate_inis(INI_FILES, new_repo)
    if wrong:
        buf.write("\nATENÇÃO! Os arquivos abaixo NÃO apontam para o novo repos:\n")
        for w in wrong:
            buf.write(f"  • {w}\n")
    else:
        buf.write(f"\n✔️  Todos os {len(INI_FILES)} arquivos estão corretos.\n")
    return buf.getvalue()

# --------------------------------------------------
# TEMPLATE HTML – usamos render_template_string por simplicidade
# --------------------------------------------------

TEMPLATE = """<!doctype html>
<html lang=\"pt-br\">
<head>
  <meta charset=\"utf-8\">
  <meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">
  <title>Atualizador de RPO</title>
  <link rel=\"https://fonts.googleapis.com/css2?family=Inter:wght@400;600&display=swap\" rel=\"stylesheet\">
  <style>
    body{font-family:'Inter',sans-serif;max-width:680px;margin:40px auto;padding:0 20px;background:#f9fafb;color:#111}
    h1{font-size:1.7rem;margin-bottom:0.5rem}
    button{padding:10px 20px;border:none;border-radius:6px;background:#2563eb;color:#fff;font-weight:600;cursor:pointer}
    button:hover{background:#1d4ed8}
    pre{background:#eee;padding:15px;border-radius:6px;white-space:pre-wrap}
    .msg{margin:10px 0;padding:10px;border-radius:4px;background:#d1fae5;color:#065f46}
  </style>
</head>
<body>
  <h1>Atualizador de Repositório RPO</h1>
  <p><strong>Repositório atual:</strong> {{ current }}</p>
  <p><strong>Próximo sugerido:</strong> {{ new }}</p>
  <form action=\"{{ url_for('do_update') }}\" method=\"post\">
    <input type=\"hidden\" name=\"current\" value=\"{{ current }}\">
    <input type=\"hidden\" name=\"new\" value=\"{{ new }}\">
    <button type=\"submit\">Executar troca</button>
  </form>
  {% with messages = get_flashed_messages() %}
    {% if messages %}
      {% for m in messages %}<div class=\"msg\">{{ m|safe }}</div>{% endfor %}
    {% endif %}
  {% endwith %}
  {% if output %}
    <h2>Resultado:</h2>
    <pre>{{ output }}</pre>
  {% endif %}
  <hr>
  <small>© 2025 – Tony Chiesquini tools</small>
</body>
</html>"""

# --------------------------------------------------
# ROTAS FLASK
# --------------------------------------------------

@app.route("/")
def index():
    try:
        current = extract_current_repo(INI_FILES[0])
    except Exception as exc:
        return f"<h1>Erro</h1><pre>{exc}</pre>", 500
    new = next_repo(current, MAX_RPOS)
    return render_template_string(TEMPLATE, current=current, new=new, output=request.args.get("output"))

@app.route("/update", methods=["POST"])
def do_update():
    old_repo = request.form["current"]
    new_repo = request.form["new"]
    try:
        log = perform_update(old_repo, new_repo)
        flash("Processo concluído com sucesso!")
        return redirect(url_for("index", output=log))
    except Exception as exc:
        flash(f"Erro: {exc}")
        return redirect(url_for("index"))

# --------------------------------------------------
# MAIN
# --------------------------------------------------

if __name__ == "__main__":
    # debug=True apenas em desenvolvimento
    app.run(host='10.18.23.11', port=5200)
