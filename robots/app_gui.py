#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Video Maker — App Windows (Tkinter + Pillow, sem dependências extras)

MANUAL (aba "Criar vídeo"):  1. Tema  ->  2. Gerar (sem enviar)  ->  3. Revisar (assistir, thumbnail, título,
                              descrição, tags)  ->  Aprovar e publicar (agora ou agendado)  |  Descartar  |  Gerar de novo
AUTOMÁTICO (aba "Rotina diária"): sem aprovação; sempre o TOP 1 do radar ainda não usado em cada horário
HISTÓRICO: vídeos já feitos (duplo clique abre no YouTube)

Abrir: atalho "Video Maker" na Área de Trabalho  (ou: python robots\\app_gui.py)
"""
import datetime as dt
import json
import os
import queue
import re
import shutil
import subprocess
import sys
import threading
import time
import tkinter as tk
import webbrowser
from pathlib import Path
from tkinter import messagebox, ttk

try:
    from PIL import Image, ImageTk
except Exception:          # Pillow ausente: o app funciona, só sem a prévia da thumbnail
    Image = ImageTk = None

try:
    import imageio_ffmpeg
    FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
except Exception:
    FFMPEG = "ffmpeg"

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "robots"))
import pasta_video  # noqa: E402
try:
    import shorts_regras  # noqa: E402  (histórico único / tema repetido)
except Exception:          # sem numpy etc.: o app abre mesmo assim
    shorts_regras = None
TAREFA_LIMPEZA = "VideoMaker - Limpeza de videos"
CONTENT = ROOT / "content"
CONFIG = CONTENT / "app-config.json"
TAREFA = "VideoMaker - 2 videos por dia"
FUSO = dt.timezone(dt.timedelta(hours=-3))
SEM_JANELA = 0x08000000 if os.name == "nt" else 0
PYTHON = sys.executable.replace("pythonw.exe", "python.exe")
_pw = Path(PYTHON).with_name("pythonw.exe")
PYTHONW = str(_pw) if _pw.exists() else PYTHON          # tarefas agendadas sem janela preta

BG, PAINEL, PAINEL2, TXT, SUAVE = "#0B132B", "#131F42", "#0E1733", "#F8FAFC", "#94A3B8"
OURO, CIANO, VERDE, VERMELHO, AZUL = "#FFB81C", "#22D3EE", "#22C55E", "#EF4444", "#1E3A8A"
PRIVACIDADE = {"Público": "public", "Não listado": "unlisted", "Privado": "private"}
FORMATOS = {"Vídeo longo (12+ min)": "longo", "YouTube Short (60–75 s)": "shorts", "Alternar: longo + Short": "misto"}
PREFIXOS = ["A história de", "A história do", "A história da", "O que é", "O que são as", "Quem é", "Quem foi"]

ETAPAS = [
    ("tema",    "1. Tema e artigo",          ["[text-robot] Fetching", "[text-robot] Reading", "[radar]", "Artigo Wikipédia", "buscar_resumo"]),
    ("roteiro", "2. Roteiro e ganchos",      ["[roteiro]", "Building mission-based script", "[shorts-maker] Roteiro", "Roteiro em", "Roteiro Trilogia"]),
    ("imagens", "3. Imagens autênticas",     ["[image-robot]", "[shorts-maker] Baixando fotos", "Querying Licensed", "Primary Image downloaded", "Extra Multi-Angle", "baixar_imagens", "Category Image", "fotos seguras"]),
    ("voz",     "4. Narração neural",        ["[shorts-maker] Gerando narração", "voiceover", "Generating free neural", "Narração neural", "Narração estendida", "shorts-voice"]),
    ("arte",    "5. Avatar 3D e arte",       ["Animando avatar", "avatar_falante", "avatar-neural", "Image converted", "Sentence created", "thumbnail created", "convert_image", "create_sentence"]),
    ("render",  "6. Renderização 1080p",     ["Rendering Scene", "Rendering Intro", "Rendering Outro", "Renderizando vídeo vertical", "Progresso da renderização", "renderizando", "Headless Renderer"]),
    ("audio",   "7. Trilha e mixagem",       ["Soundtrack", "Muxing", "Muxando", "Adicionando trilha", "shorts-voice-padded", "cmd_mux"]),
    ("revisao", "8. Pronto para revisão",    ["CAMPANHA COMPLETA GERADA", "TRILOGIA DE SHORTS CONCLUÍDA", "Vídeo Longo de 12+ min salvo", "VÍDEO VERTICAL SHORTS PRONTO", "Upload pulado", "Metadados gerados", "Fila de aprovação gerada"]),
    ("upload",  "9. Envio ao YouTube",       ["Iniciando upload", "Upload:", "ENVIANDO AO YOUTUBE", "Enviando ao YouTube", "Enviando Short"]),
    ("fim",     "10. Publicado com link",    ["VÍDEO PUBLICADO NO YOUTUBE", "Agendado para", "SHORT PUBLICADO", "VÍDEO PUBLICADO COM SUCESSO", "Publicado com sucesso"]),
]

PESOS_ETAPAS = {
    "tema": 8.0,
    "roteiro": 18.0,
    "imagens": 35.0,
    "voz": 48.0,
    "arte": 62.0,
    "render": 82.0,
    "audio": 94.0,
    "revisao": 100.0,
    "upload": 50.0,
    "fim": 100.0,
}


def ler_json(p: Path, padrao):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return padrao


def env_utf8(extra=None):
    e = {**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8", "PYTHONUNBUFFERED": "1",
         "VIDEO_MAKER_PYTHON": PYTHON}                     # o Node chama o MESMO Python (com as bibliotecas)
    e.update(extra or {})
    return e


def fmt_data(x):
    try:
        return dt.datetime.fromisoformat(x).astimezone(FUSO).strftime("%d/%m/%Y %H:%M")
    except Exception:
        return "imediato" if not x else str(x)


def proximo_reset_cota_youtube() -> dt.datetime:
    """Calcula o próximo momento exato em que a cota diária do YouTube API é liberada pelo Google (meia-noite do Pacífico = 05:00 BRT)."""
    agora_br = dt.datetime.now(FUSO)
    hoje_reset = agora_br.replace(hour=5, minute=0, second=0, microsecond=0)
    if agora_br < hoje_reset:
        return hoje_reset
    return hoje_reset + dt.timedelta(days=1)


class ScrollableContainer(ttk.Frame):
    """Container com Canvas rolável e barra de rolagem vertical suave para telas de qualquer tamanho."""
    def __init__(self, parent, bg="#0A0F1D", *args, **kwargs):
        super().__init__(parent, *args, **kwargs)
        self.canvas = tk.Canvas(self, bg=bg, highlightthickness=0, borderwidth=0)
        self.scrollbar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.scrollable_frame = ttk.Frame(self.canvas, style="Card.TFrame")

        self.scrollable_frame.bind(
            "<Configure>",
            lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        )

        self._window_id = self.canvas.create_window((0, 0), window=self.scrollable_frame, anchor="nw")
        self.canvas.configure(yscrollcommand=self.scrollbar.set)

        self.canvas.pack(side="left", fill="both", expand=True)
        self.scrollbar.pack(side="right", fill="y")

        self.canvas.bind("<Configure>", self._on_canvas_configure)
        self.canvas.bind_all("<MouseWheel>", self._on_global_mousewheel, add="+")

    def _on_canvas_configure(self, event):
        self.canvas.itemconfig(self._window_id, width=event.width)

    def _on_global_mousewheel(self, event):
        try:
            if not self.winfo_exists() or not self.canvas.winfo_exists():
                return
            if not self.winfo_ismapped():
                return
            # Só rola esta área se o ponteiro estiver sobre ela e não sobre uma lista/caixa de texto
            # (antes, rolar o log ou a tabela de temas rolava a aba inteira junto).
            alvo = self.winfo_containing(event.x_root, event.y_root)
            if alvo is None or alvo.winfo_class() in ("Text", "Treeview", "Listbox", "TCombobox"):
                return
            w = alvo
            while w is not None and w is not self:
                w = w.master
            if w is None:
                return
            ini, fim = self.canvas.yview()
            if ini <= 0.0 and fim >= 1.0:
                return                                    # tudo já cabe na tela
            delta = event.delta
            step = int(-1 * (delta / 120)) if delta else 0
            self.canvas.yview_scroll(step, "units")
        except Exception:
            pass


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Video Maker — @jhonatan.satiro")
        self.geometry("1240x740")
        self.minsize(1000, 600)
        try:
            self.state("zoomed")
        except Exception:
            pass
        self.configure(bg=BG)
        self.fila: queue.Queue = queue.Queue()
        self.processo = None
        self.temas: list[dict] = []
        self.etapa_atual = None
        self.thumb_img = None
        self.fila_itens = []
        self.idx_item_atual = 0
        self.fila_pendente_upload = []
        self.publicando_lote = False
        self.upload_idx_em_andamento = 0
        self.video_atual_num = 1
        self.video_total_num = 1
        self.video_nome_atual = ""
        self._inicio_tarefa = None
        self._parado_pelo_usuario = False
        self.cfg = ler_json(CONFIG, {"horarios": "09:00,12:00", "hora_geracao": "06:00", "privacidade": "Privado"})
        self._estilo()
        self._cabecalho()
        # Divisor arrastável entre as abas e o log: dá para aumentar/diminuir o log sem cortar os botões
        self.paned = tk.PanedWindow(self, orient="vertical", bg=AZUL, sashwidth=6, sashrelief="flat",
                                    borderwidth=0, opaqueresize=True)
        self.paned.pack(fill="both", expand=True, padx=14, pady=(4, 10))
        self._corpo()
        self._rodape()
        self.protocol("WM_DELETE_WINDOW", self.ao_fechar)
        self.after(120, self._bombear)
        self.after(1000, self._tique_relogio)
        self.after(300, self.atualizar_status_tarefa)
        self.after(350, lambda: self._carregar_radar(0))
        self.after(400, self.carregar_historico)
        self.after(500, self._restaurar_revisao)
        self.after(2000, self._limpeza_periodica)

    # ================================================================== estilo
    def _estilo(self):
        s = ttk.Style(self)
        s.theme_use("clam")
        s.configure(".", background=BG, foreground=TXT, fieldbackground=PAINEL2, font=("Segoe UI", 10), bordercolor=AZUL)
        s.configure("TNotebook", background=BG, borderwidth=0, tabmargins=(0, 0, 0, 0))
        s.configure("TNotebook.Tab", background=PAINEL, foreground=SUAVE, padding=(18, 9), font=("Segoe UI", 10, "bold"))
        s.map("TNotebook.Tab", background=[("selected", OURO)], foreground=[("selected", BG)])
        s.configure("TFrame", background=BG)
        s.configure("Card.TFrame", background=PAINEL)
        s.configure("TLabel", background=BG, foreground=TXT)
        s.configure("Card.TLabel", background=PAINEL, foreground=TXT)
        s.configure("CardSuave.TLabel", background=PAINEL, foreground=SUAVE, font=("Segoe UI", 9))
        s.configure("Passo.TLabel", background=PAINEL, foreground=OURO, font=("Segoe UI", 13, "bold"))
        s.configure("TButton", background=AZUL, foreground=TXT, padding=(12, 7), borderwidth=0)
        s.map("TButton", background=[("active", "#2547A8"), ("disabled", "#2A3557")], foreground=[("disabled", "#6B7280")])
        for nome, cor, hover in (("Ouro", OURO, "#F59E0B"), ("Verde", VERDE, "#16A34A"), ("Vermelho", VERMELHO, "#DC2626")):
            s.configure(f"{nome}.TButton", background=cor, foreground=BG if nome == "Ouro" else TXT, font=("Segoe UI", 10, "bold"))
            s.map(f"{nome}.TButton", background=[("active", hover), ("disabled", "#2A3557")], foreground=[("disabled", "#6B7280")])
        s.configure("VerdeDestaque.TButton", background="#059669", foreground="#FFFFFF", font=("Segoe UI", 10, "bold"))
        s.map("VerdeDestaque.TButton", background=[("active", "#10B981"), ("disabled", "#2A3557")], foreground=[("disabled", "#6B7280")])
        s.configure("Treeview", background=PAINEL2, foreground=TXT, fieldbackground=PAINEL2, rowheight=30, borderwidth=0)
        s.configure("Treeview.Heading", background=AZUL, foreground=TXT, font=("Segoe UI", 9, "bold"), borderwidth=0)
        s.map("Treeview", background=[("selected", "#2547A8")])
        s.configure("TRadiobutton", background=PAINEL, foreground=TXT)
        s.configure("TCombobox", fieldbackground=PAINEL2, background=AZUL, foreground=TXT, arrowcolor=TXT)
        s.configure("TEntry", fieldbackground=PAINEL2, foreground=TXT, insertcolor=TXT)
        s.configure("Horizontal.TProgressbar", background=OURO, troughcolor=PAINEL2, borderwidth=0, thickness=10)

    def _card(self, pai, titulo, subtitulo=""):
        f = ttk.Frame(pai, style="Card.TFrame", padding=12)
        ttk.Label(f, text=titulo, style="Passo.TLabel").pack(anchor="w")
        if subtitulo:
            ttk.Label(f, text=subtitulo, style="CardSuave.TLabel").pack(anchor="w", pady=(0, 8))
        return f

    # ================================================================== cabeçalho
    def _cabecalho(self):
        c = tk.Frame(self, bg=BG)
        c.pack(fill="x", padx=14, pady=(12, 4))
        tk.Label(c, text="🎬 VIDEO MAKER", bg=BG, fg=OURO, font=("Segoe UI", 18, "bold")).pack(side="left")
        tk.Label(c, text="  @jhonatan.satiro  •  fatos • curiosidades • tecnologia", bg=BG, fg=SUAVE,
                 font=("Segoe UI", 10)).pack(side="left", pady=(6, 0))

        # Botão fechar e liberar recursos
        ttk.Button(c, text="🛑  Sair e Liberar PC", style="Vermelho.TButton", command=self.ao_fechar).pack(side="right", padx=(8, 0))

        # Indicador de rotina
        self.chip_rotina = tk.Label(c, text="Rotina: …", bg=PAINEL, fg=SUAVE, font=("Segoe UI", 9, "bold"), padx=10, pady=4)
        self.chip_rotina.pack(side="right")

        # Botão de limpeza de espaço
        ttk.Button(c, text="🧹  Limpar Lixos e Espaço", command=self.limpar_lixos_manual).pack(side="right", padx=4)

        # Botão de abrir pasta do projeto
        ttk.Button(c, text="📁  Pasta do Projeto", command=lambda: os.startfile(ROOT) if os.name == "nt" else None).pack(side="right", padx=4)

        # Status / botão do canal YouTube
        tokens_p = ROOT / "credentials" / "youtube-tokens.json"
        yt_txt = "🟢  Canal Conectado" if tokens_p.exists() else "🔴  Conectar Canal"
        self.btn_yt_status = ttk.Button(c, text=yt_txt, command=self.testar_youtube)
        self.btn_yt_status.pack(side="right", padx=4)

    # ================================================================== corpo
    def _corpo(self):
        self.nb = ttk.Notebook(self.paned)
        self.paned.add(self.nb, stretch="always", minsize=320)
        self.aba_criar, self.aba_auto, self.aba_hist = ttk.Frame(self.nb), ttk.Frame(self.nb), ttk.Frame(self.nb)
        self.nb.add(self.aba_criar, text="  ✨  Criar vídeo  ")
        self.nb.add(self.aba_auto, text="  ⏰  Rotina diária (automática)  ")
        self.nb.add(self.aba_hist, text="  📚  Histórico e Temas  ")
        self._aba_criar()
        self._aba_auto()
        self._aba_hist()

    # ------------------------------------------------------------------ CRIAR
    def _aba_criar(self):
        f = self.aba_criar
        self.scroll_criar = ScrollableContainer(f, bg=BG)
        self.scroll_criar.pack(fill="both", expand=True)

        corpo = self.scroll_criar.scrollable_frame
        corpo.columnconfigure(0, weight=5)
        corpo.columnconfigure(1, weight=6)
        corpo.rowconfigure(0, weight=1)

        esq = ttk.Frame(corpo)
        esq.grid(row=0, column=0, sticky="nsew", padx=(0, 8), pady=8)

        # passo 1
        p1 = self._card(esq, "1  Escolha o tema", "Analise o que está em alta no Google Trends Brasil ou digite o seu.")
        p1.pack(fill="x")
        lin = ttk.Frame(p1, style="Card.TFrame")
        lin.pack(fill="x")
        self.btn_analisar = ttk.Button(lin, text="🌐  Geral em Alta", style="Ouro.TButton", command=self.analisar)
        self.btn_analisar.pack(side="left")
        ttk.Label(lin, text="  ou digite um tema:", style="Card.TLabel").pack(side="left")
        self.ent_tema = ttk.Entry(lin, width=22)
        self.ent_tema.pack(side="left", padx=6, fill="x", expand=True)
        self.ent_tema.bind("<Return>", lambda e: self.pesquisar_tema_especifico())
        self.btn_pesquisar_nicho = ttk.Button(lin, text="🎯  Pesquisar Tendências Deste Tema", style="VerdeDestaque.TButton", command=self.pesquisar_tema_especifico)
        self.btn_pesquisar_nicho.pack(side="left", padx=(2, 0))

        # Tabela de temas com barra de rolagem dedicada
        tree_frame = ttk.Frame(p1, style="Card.TFrame")
        tree_frame.pack(fill="x", pady=(6, 0))
        self.tree = ttk.Treeview(tree_frame, columns=("pos", "tema", "cat", "indicacao", "nota"), show="headings", height=5, selectmode="browse")
        for c, t, w, a in (("pos", "#", 32, "center"), ("tema", "Tema em Alta", 180, "w"), ("cat", "Tipo", 70, "center"), ("indicacao", "Indicação (Google Trends)", 190, "w"), ("nota", "Nota", 70, "center")):
            self.tree.heading(c, text=t)
            self.tree.column(c, width=w, anchor=a, stretch=(c in ("tema", "indicacao")))
        sc_tree = ttk.Scrollbar(tree_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sc_tree.set)
        self.tree.pack(side="left", fill="x", expand=True)
        sc_tree.pack(side="right", fill="y")
        self.tree.bind("<<TreeviewSelect>>", self._ao_escolher)
        self.tree.bind("<Delete>", lambda e: self.excluir_tema_radar())

        # Barra de gerenciamento de temas do radar (Excluir e Limpar)
        lin_tree_btns = ttk.Frame(p1, style="Card.TFrame")
        lin_tree_btns.pack(fill="x", pady=(4, 0))
        self.btn_excluir_tema = ttk.Button(lin_tree_btns, text="🗑️  Excluir Tema Selecionado", style="Vermelho.TButton", command=self.excluir_tema_radar)
        self.btn_excluir_tema.pack(side="left")
        ttk.Button(lin_tree_btns, text="🧹  Limpar Campos", command=self._limpar_campos_tema).pack(side="left", padx=6)
        self.lbl_total_temas = ttk.Label(lin_tree_btns, text="", style="CardSuave.TLabel")
        self.lbl_total_temas.pack(side="right")

        ttk.Label(p1, text="❓ Pergunta que abre o vídeo (editável):", style="Card.TLabel").pack(anchor="w", pady=(5, 0))
        self.ent_pergunta = ttk.Entry(p1)
        self.ent_pergunta.pack(fill="x", pady=(2, 0))
        self.lbl_indicacao = ttk.Label(p1, text="", style="Passo.TLabel", font=("Segoe UI", 9, "bold"))
        self.lbl_indicacao.pack(anchor="w", pady=(3, 0))
        self.lbl_manchete = ttk.Label(p1, text="", style="CardSuave.TLabel", wraplength=540, justify="left")
        self.lbl_manchete.pack(anchor="w", pady=(1, 0))

        # passo 2
        p2 = self._card(esq, "2  Gere o vídeo ou Short", "Escolha entre documentário completo em 16:9 ou YouTube Short vertical 9:16 com Apresentador Falante.")
        p2.pack(fill="x", pady=(8, 0))
        g = ttk.Frame(p2, style="Card.TFrame")
        g.pack(fill="x")
        ttk.Label(g, text="Prefixo do título longo:", style="Card.TLabel").grid(row=0, column=0, sticky="w")
        self.cmb_prefixo = ttk.Combobox(g, width=18, values=PREFIXOS)
        self.cmb_prefixo.set("A história de")
        self.cmb_prefixo.grid(row=0, column=1, padx=8, sticky="w")

        lin_botoes = ttk.Frame(p2, style="Card.TFrame")
        lin_botoes.pack(fill="x", pady=(8, 0))
        self.btn_gerar = ttk.Button(lin_botoes, text="🎬  Vídeo Longo (16:9 • 12+ min)", style="Ouro.TButton", command=self.gerar)
        self.btn_gerar.pack(side="left", fill="x", expand=True, padx=(0, 4))
        self.btn_gerar_shorts = ttk.Button(lin_botoes, text="📱  Trilogia de Shorts (3 Partes • 60+ s)", style="Verde.TButton", command=self.gerar_shorts)
        self.btn_gerar_shorts.pack(side="left", fill="x", expand=True, padx=(4, 0))

        lin_camp = ttk.Frame(p2, style="Card.TFrame")
        lin_camp.pack(fill="x", pady=(6, 0))
        self.btn_gerar_campanha = ttk.Button(lin_camp, text="🚀  Gerar Campanha Completa (Vídeo Longo 12+ min + Trilogia de 3 Shorts)", style="Ouro.TButton", command=self.gerar_campanha)
        self.btn_gerar_campanha.pack(fill="x")

        lin_urgente = ttk.Frame(p2, style="Card.TFrame")
        lin_urgente.pack(fill="x", pady=(6, 0))
        self.btn_auto_urgente = ttk.Button(
            lin_urgente,
            text="⚡  Publicação Automática Urgente (Tema Viral + Vídeo Longo + 3 Shorts → Publicar 1 a 1)",
            style="VerdeDestaque.TButton",
            command=self.gerar_e_publicar_urgente
        )
        self.btn_auto_urgente.pack(fill="x")

        # etapas + progresso
        p_et = self._card(esq, "Progresso da Criação")
        p_et.pack(fill="both", expand=True, pady=(8, 0))

        # 1. Barra de Progresso com Porcentagem em Destaque NO TOPO
        bar_hdr = ttk.Frame(p_et, style="Card.TFrame")
        bar_hdr.pack(fill="x", pady=(2, 2))
        self.lbl_fase_geral = tk.Label(bar_hdr, text="Progresso Geral:", bg=PAINEL, fg=TXT,
                                       font=("Segoe UI", 9, "bold"), anchor="w")
        self.lbl_fase_geral.pack(side="left")
        self.lbl_porcentagem = tk.Label(bar_hdr, text="0%", bg=PAINEL, fg=OURO,
                                        font=("Segoe UI", 13, "bold"), anchor="e")
        self.lbl_porcentagem.pack(side="right")

        self.barra = ttk.Progressbar(p_et, mode="determinate", maximum=100)
        self.barra.pack(fill="x", pady=(0, 2))
        self.lbl_detalhe = tk.Label(p_et, text="Aguardando início…", bg=PAINEL, fg=CIANO,
                                    font=("Segoe UI", 9, "bold"), anchor="w")
        self.lbl_detalhe.pack(fill="x", pady=(0, 3))

        # 2. LISTA ABAIXO DA BARRA DE PROGRESSO: O que está sendo feito
        ttk.Label(p_et, text="📋 Lista do que está sendo feito (Etapas e Vídeos):", style="CardSuave.TLabel").pack(anchor="w", pady=(2, 1))

        # Checklist da Campanha / Pacote de Vídeos
        self.frame_checklist = ttk.Frame(p_et, style="Card.TFrame")
        self.frame_checklist.pack(fill="x", pady=(1, 3))
        CAMPANHA_CHECKLIST = [
            ("chk_longo", "🎬 1. Vídeo Longo Documental 16:9 (12+ min)"),
            ("chk_s1",    "📱 2. Short Parte 1: A Origem (60+ s)"),
            ("chk_s2",    "📱 3. Short Parte 2: A Reviravolta (60+ s)"),
            ("chk_s3",    "📱 4. Short Parte 3: O Clímax e Funil (60+ s)"),
            ("chk_pub",   "🚀 5. Publicação Sequencial no YouTube (1 a 1)"),
            ("chk_conf",  "🔍 6. Revisão e Confirmação dos 4 Links"),
        ]
        self.lbl_checklist = {}
        for i, (k, desc) in enumerate(CAMPANHA_CHECKLIST):
            lbl = tk.Label(self.frame_checklist, text=f"⏳ {desc}", bg=PAINEL, fg=SUAVE,
                           font=("Segoe UI", 8), anchor="w")
            lbl.grid(row=i // 2, column=i % 2, sticky="w", padx=(0, 8), pady=1)
            self.lbl_checklist[k] = lbl

        # Grade com as 10 etapas técnicas da criação
        grade = ttk.Frame(p_et, style="Card.TFrame")
        grade.pack(fill="x", pady=(1, 0))
        self.lbl_etapas = {}
        for i, (k, nome, _) in enumerate(ETAPAS):
            l = tk.Label(grade, text=f"⏳ {nome}", bg=PAINEL, fg=SUAVE, font=("Segoe UI", 8), anchor="w")
            l.grid(row=i // 2, column=i % 2, sticky="w", padx=(0, 10), pady=1)
            self.lbl_etapas[k] = l

        # passo 3 (revisão)
        dir_ = self._card(corpo, "3  Revise e aprove", "Assista, ajuste título/descrição/tags e publique vídeo por vídeo.")
        dir_.grid(row=0, column=1, sticky="nsew", padx=(8, 0), pady=8)

        # Seletor de Fila (Lista com todos os vídeos gerados: 1 longo + 3 shorts ou 3 shorts)
        self.lbl_fila_titulo = tk.Label(dir_, text="📋 Vídeos Gerados para Revisão:", bg=PAINEL, fg=OURO,
                                        font=("Segoe UI", 10, "bold"), anchor="w")
        self.lbl_fila_titulo.pack(fill="x", pady=(0, 4))

        frame_tabela = ttk.Frame(dir_, style="Card.TFrame")
        frame_tabela.pack(fill="x", pady=(0, 4))

        cols = ("idx", "nome", "duracao", "status")
        self.tree_fila = ttk.Treeview(frame_tabela, columns=cols, show="headings", height=4, selectmode="browse")
        self.tree_fila.heading("idx", text="#")
        self.tree_fila.heading("nome", text="Vídeo / Conteúdo")
        self.tree_fila.heading("duracao", text="Duração")
        self.tree_fila.heading("status", text="Status / Link YouTube")

        self.tree_fila.column("idx", width=28, stretch=False, anchor="center")
        self.tree_fila.column("nome", width=210, stretch=True, anchor="w")
        self.tree_fila.column("duracao", width=65, stretch=False, anchor="center")
        self.tree_fila.column("status", width=200, stretch=True, anchor="w")

        sc_fila = ttk.Scrollbar(frame_tabela, orient="vertical", command=self.tree_fila.yview)
        self.tree_fila.configure(yscrollcommand=sc_fila.set)
        self.tree_fila.pack(side="left", fill="x", expand=True)
        sc_fila.pack(side="right", fill="y")
        self.tree_fila.bind("<<TreeviewSelect>>", self._ao_selecionar_item_fila)

        topo = ttk.Frame(dir_, style="Card.TFrame")
        topo.pack(fill="x", pady=(2, 0))
        self.lbl_thumb = tk.Label(topo, bg=PAINEL2, fg=SUAVE, text="(a thumbnail aparece aqui)", width=32, height=7)
        self.lbl_thumb.pack(side="left")
        bt = ttk.Frame(topo, style="Card.TFrame")
        bt.pack(side="left", fill="both", expand=True, padx=8)
        self.btn_assistir = ttk.Button(bt, text="▶  Assistir selecionado", command=self.assistir, state="disabled")
        self.btn_assistir.pack(fill="x")
        self.btn_pasta = ttk.Button(bt, text="📁  Abrir pasta do vídeo", command=self._abrir_pasta_item_atual)
        self.btn_pasta.pack(fill="x", pady=4)
        self.lbl_info = ttk.Label(bt, text="", style="CardSuave.TLabel", wraplength=210, justify="left")
        self.lbl_info.pack(fill="x", pady=2)

        ttk.Label(dir_, text="Título (máx. 100):", style="Card.TLabel").pack(anchor="w", pady=(6, 0))
        self.var_titulo = tk.StringVar()
        self.var_titulo.trace_add("write", lambda *_: self._atualizar_contador_titulo())
        lt = ttk.Frame(dir_, style="Card.TFrame")
        lt.pack(fill="x")
        self.ent_titulo = ttk.Entry(lt, textvariable=self.var_titulo)
        self.ent_titulo.pack(side="left", fill="x", expand=True)
        self.lbl_contador = tk.Label(lt, text="0/100", bg=PAINEL, fg=SUAVE, font=("Segoe UI", 9, "bold"))
        self.lbl_contador.pack(side="left", padx=6)

        ttk.Label(dir_, text="Descrição:", style="Card.TLabel").pack(anchor="w", pady=(5, 0))
        desc_frame = ttk.Frame(dir_, style="Card.TFrame")
        desc_frame.pack(fill="x", pady=(1, 0))
        self.txt_desc = tk.Text(desc_frame, height=5, bg=PAINEL2, fg=TXT, insertbackground=TXT, relief="flat",
                                font=("Segoe UI", 9), wrap="word")
        sc_desc = ttk.Scrollbar(desc_frame, orient="vertical", command=self.txt_desc.yview)
        self.txt_desc.configure(yscrollcommand=sc_desc.set)
        self.txt_desc.pack(side="left", fill="both", expand=True)
        sc_desc.pack(side="right", fill="y")

        ttk.Label(dir_, text="Tags (separadas por vírgula):", style="Card.TLabel").pack(anchor="w", pady=(5, 0))
        self.ent_tags = ttk.Entry(dir_)
        self.ent_tags.pack(fill="x")

        pub = ttk.Frame(dir_, style="Card.TFrame")
        pub.pack(fill="x", pady=(6, 0))
        ttk.Label(pub, text="Visibilidade:", style="Card.TLabel").grid(row=0, column=0, sticky="w")
        self.cmb_priv = ttk.Combobox(pub, width=12, state="readonly", values=list(PRIVACIDADE))
        self.cmb_priv.set(self.cfg.get("privacidade", "Privado"))
        self.cmb_priv.grid(row=0, column=1, padx=6, sticky="w")
        self.var_quando = tk.StringVar(value="agora")
        ttk.Radiobutton(pub, text="Publicar agora", variable=self.var_quando, value="agora").grid(row=0, column=2, padx=(16, 0))
        ttk.Radiobutton(pub, text="Agendar:", variable=self.var_quando, value="agendar").grid(row=0, column=3, padx=(12, 0))
        amanha = dt.datetime.now(FUSO) + dt.timedelta(days=1)
        self.ent_data = ttk.Entry(pub, width=11)
        self.ent_data.insert(0, amanha.strftime("%d/%m/%Y"))
        self.ent_data.grid(row=0, column=4, padx=4)
        self.ent_hora = ttk.Entry(pub, width=6)
        self.ent_hora.insert(0, "09:00")
        self.ent_hora.grid(row=0, column=5)

        rap = ttk.Frame(dir_, style="Card.TFrame")
        rap.pack(fill="x", pady=(3, 0))
        ttk.Label(rap, text="Atalhos:", style="CardSuave.TLabel").pack(side="left")
        for rot, dias, hora in (("Hoje 12:00", 0, "12:00"), ("Hoje 18:00", 0, "18:00"), ("Hoje 20:00", 0, "20:00"),
                                ("Amanhã 09:00", 1, "09:00"), ("Amanhã 12:00", 1, "12:00"), ("Amanhã 18:00", 1, "18:00")):
            ttk.Button(rap, text=rot, command=lambda d=dias, h=hora: self._atalho_horario(d, h)).pack(side="left", padx=2)
        self.lbl_resumo_pub = tk.Label(dir_, text="", bg=PAINEL, fg=CIANO, font=("Segoe UI", 9, "bold"), anchor="w", justify="left")
        self.lbl_resumo_pub.pack(fill="x", pady=(3, 0))
        for w in (self.ent_data, self.ent_hora):
            w.bind("<KeyRelease>", lambda e: self._atualizar_resumo())
        self.var_quando.trace_add("write", lambda *_: self._atualizar_resumo())
        self.cmb_priv.bind("<<ComboboxSelected>>", lambda e: self._atualizar_resumo())
        self.after(200, self._atualizar_resumo)

        acoes = ttk.Frame(dir_, style="Card.TFrame")
        acoes.pack(fill="x", pady=(6, 0))
        self.btn_aprovar = ttk.Button(acoes, text="✅  Publicar este vídeo", style="Verde.TButton",
                                      command=lambda: self.aprovar(apenas_selecionado=True), state="disabled")
        self.btn_aprovar.pack(side="left")
        self.btn_aprovar_todos = ttk.Button(acoes, text="🚀  Publicar TODOS (1 por 1)", style="Ouro.TButton",
                                            command=lambda: self.aprovar(apenas_selecionado=False), state="disabled")
        self.btn_aprovar_todos.pack(side="left", padx=6)
        self.btn_refazer = ttk.Button(acoes, text="♻  Gerar de novo", command=self.gerar, state="disabled")
        self.btn_refazer.pack(side="left")
        self.btn_descartar = ttk.Button(acoes, text="🗑  Descartar", style="Vermelho.TButton", command=self.descartar, state="disabled")
        self.btn_descartar.pack(side="left", padx=6)
        self.btn_link = ttk.Button(acoes, text="🌐 Abrir no YouTube", command=self.abrir_ultimo, state="disabled")
        self.btn_link.pack(side="right")

    def _atalho_horario(self, dias, hora):
        d = dt.datetime.now(FUSO) + dt.timedelta(days=dias)
        self.ent_data.delete(0, "end")
        self.ent_data.insert(0, d.strftime("%d/%m/%Y"))
        self.ent_hora.delete(0, "end")
        self.ent_hora.insert(0, hora)
        self.var_quando.set("agendar")
        self._atualizar_resumo()

    def _atualizar_resumo(self):
        if self.var_quando.get() == "agendar":
            try:
                q = dt.datetime.strptime(f"{self.ent_data.get().strip()} {self.ent_hora.get().strip()}", "%d/%m/%Y %H:%M")
                semana = ["seg", "ter", "qua", "qui", "sex", "sáb", "dom"][q.weekday()]
                self.lbl_resumo_pub.config(text=f"⏰ Vai para o YouTube como PRIVADO e fica PÚBLICO sozinho em {semana} "
                                                f"{q:%d/%m/%Y às %H:%M} (aparece como 'Programado' no YouTube Studio).", fg=CIANO)
            except ValueError:
                self.lbl_resumo_pub.config(text="⚠ Data/hora inválida — use dd/mm/aaaa e HH:MM", fg=VERMELHO)
        else:
            self.lbl_resumo_pub.config(text=f"🚀 Publica assim que o envio terminar, como {self.cmb_priv.get().upper()}.", fg=VERDE)

    def _atualizar_contador_titulo(self):
        tam = len(self.var_titulo.get())
        cor = VERMELHO if tam > 100 else OURO if tam > 85 else SUAVE
        self.lbl_contador.config(text=f"{tam}/100", fg=cor)

    def _limpar_campos_tema(self):
        self.ent_tema.delete(0, "end")
        self.ent_pergunta.delete(0, "end")
        self.lbl_manchete.config(text="")
        if hasattr(self, "manchete_sel"):
            self.manchete_sel = ""
        self.status("Campos de tema limpos. Digite um tema ou analise os em alta.")

    def _ao_escolher(self, _=None):
        sel = self.tree.selection()
        if not sel:
            return
        idx = int(sel[0])
        if idx >= len(self.temas):
            return
        t = self.temas[idx]
        self.ent_tema.delete(0, "end")
        self.ent_tema.insert(0, t["tema"])
        self.cmb_prefixo.set(t.get("prefixo", "A história de"))
        self.ent_pergunta.delete(0, "end")
        self.ent_pergunta.insert(0, t.get("pergunta", ""))
        self.manchete_sel = t.get("manchete", "")

        nota_val = t.get("nota", "-")
        nota_fmt = f"{nota_val:.1f} / 10" if isinstance(nota_val, (int, float)) else str(nota_val)
        ind_txt = t.get("indicacao") or (f"Google Trends ({t.get('google_buscas', 0):,}+ buscas)" if t.get("google_buscas") else "Em Alta no Google")
        self.lbl_indicacao.config(text=f"⭐ Nota: {nota_fmt}   |   🎯 Indicação: {ind_txt}")
        self.lbl_manchete.config(text=("📰 Por que está em alta no Google: " + self.manchete_sel) if self.manchete_sel else
                                 ("ℹ " + t.get("resumo", ""))[:260])

    def excluir_tema_radar(self):
        """Remove o tema selecionado do radar, impedindo que volte a ser sugerido."""
        sel = self.tree.selection()
        if not sel:
            messagebox.showinfo("Excluir Tema", "Selecione um tema na tabela do radar para excluir.")
            return
        item_vals = self.tree.item(sel[0]).get("values", [])
        nome_tema = str(item_vals[1]) if len(item_vals) > 1 else ""
        if not nome_tema:
            try:
                idx = int(sel[0])
                if 0 <= idx < len(self.temas):
                    nome_tema = self.temas[idx].get("tema", "")
            except Exception:
                pass
        if not nome_tema:
            messagebox.showinfo("Excluir Tema", "Não foi possível identificar o tema selecionado.")
            return

        if not messagebox.askyesno(
            "Excluir Tema do Radar",
            f"Deseja remover o tema '{nome_tema}' da lista de sugestões?\n\n"
            "Ele não será mais sugerido nos próximos radares e análises automáticas.",
            icon="warning"
        ):
            return

        # 1. Remove da memória com segurança
        self.temas = [t for t in self.temas if t.get("tema") != nome_tema]

        # 2. Registra em temas-ignorados.json
        ign_path = CONTENT / "temas-ignorados.json"
        ignorados = ler_json(ign_path, [])
        if nome_tema not in ignorados:
            ignorados.append(nome_tema)
            ign_path.write_text(json.dumps(ignorados, ensure_ascii=False, indent=2), encoding="utf-8")

        # 3. Atualiza radar-temas.json
        radar_path = CONTENT / "radar-temas.json"
        dados_radar = ler_json(radar_path, {})
        if "sugestoes" in dados_radar:
            dados_radar["sugestoes"] = [s for s in dados_radar["sugestoes"] if s.get("tema") != nome_tema]
            radar_path.write_text(json.dumps(dados_radar, ensure_ascii=False, indent=2), encoding="utf-8")

        # 4. Se o campo de texto estava com este tema, limpa
        if self.ent_tema.get().strip() == nome_tema:
            self._limpar_campos_tema()

        # 5. Atualiza a Treeview
        self._recarregar_tree_radar()
        self.status(f"🗑️ Tema '{nome_tema}' excluído do radar e adicionado à lista de ignorados.")

    def _recarregar_tree_radar(self):
        self.tree.delete(*self.tree.get_children())
        for i, t in enumerate(self.temas):
            nota_val = t.get("nota", "-")
            if isinstance(nota_val, (int, float)):
                nota_str = f"⭐ {nota_val:.1f}"
            else:
                nota_str = str(nota_val)
            indicacao_str = t.get("indicacao")
            if not indicacao_str:
                buscas = t.get("google_buscas", 0)
                if buscas >= 50000:
                    indicacao_str = f"🔥 Muito Alta ({buscas:,}+ buscas)"
                elif buscas >= 10000:
                    indicacao_str = f"🚀 Alta ({buscas:,}+ buscas)"
                elif buscas >= 1000:
                    indicacao_str = f"📈 Em Alta ({buscas:,}+ buscas)"
                elif buscas >= 200:
                    indicacao_str = f"⭐ Emergente ({buscas:,}+ buscas)"
                elif t.get("categoria") == "reserva":
                    indicacao_str = "💡 Evergreen (Reserva)"
                else:
                    indicacao_str = "⭐ Google Trends"
            self.tree.insert("", "end", iid=str(i), values=(i + 1, t["tema"], t.get("categoria", ""), indicacao_str, nota_str))
        total = len(self.temas)
        self.lbl_total_temas.config(text=f"{total} tema(s) sugerido(s)" if total else "")
        if self.temas:
            self.tree.selection_set("0")
            self._ao_escolher()

    def pesquisar_tema_especifico(self):
        tema = self.ent_tema.get().strip()
        if not tema:
            messagebox.showinfo("Pesquisar Tendências do Tema",
                                "Digite um tema ou nicho no campo de texto para pesquisar o que está mais em alta dentro dele.\n\n"
                                "Exemplos:\n"
                                "• Fórmula 1\n"
                                "• Inteligência Artificial\n"
                                "• Cinema\n"
                                "• Santos Dumont\n"
                                "• Egito Antigo")
            return
        if self._ocupado():
            return
        self.tree.delete(*self.tree.get_children())
        self.rodar([PYTHON, str(ROOT / "robots" / "radar_temas.py"), "--tema", tema, "--top", "6"],
                   f"Buscando assuntos mais em alta sobre '{tema}' no Google…",
                   ao_terminar=self._carregar_radar)

    def analisar(self):
        if self._ocupado():
            return
        self.tree.delete(*self.tree.get_children())
        self.rodar([PYTHON, str(ROOT / "robots" / "radar_temas.py"), "--top", "6"], "Buscando temas gerais em alta no Google Trends…",
                   ao_terminar=self._carregar_radar)

    def _carregar_radar(self, codigo):
        self.tree.delete(*self.tree.get_children())
        dados = ler_json(CONTENT / "radar-temas.json", {})
        sug = dados.get("sugestoes", [])
        # Filtra temas já publicados
        if shorts_regras:
            sug = [t for t in sug if not shorts_regras.ja_publicado(t.get("tema", ""))]
        # Filtra temas ignorados/excluídos pelo usuário
        ign = ler_json(CONTENT / "temas-ignorados.json", [])
        if ign:
            ign_set = {str(x).strip().lower() for x in ign}
            sug = [t for t in sug if t.get("tema", "").strip().lower() not in ign_set]

        self.temas = sug[:6]
        # radar sem nada aproveitável: completa com os temas de reserva ainda não usados (nunca fica vazio)
        reservas = []
        if len(self.temas) < 3:
            res_txt = (CONTENT / "temas-reserva.txt").read_text(encoding="utf-8") if (CONTENT / "temas-reserva.txt").exists() else ""
            ign_set = {str(x).strip().lower() for x in (ign or [])}
            for linha in res_txt.splitlines():
                if not linha.strip() or linha.startswith("#"):
                    continue
                tema_r, _, pref_r = [x.strip() for x in linha.partition(";")]
                if tema_r.lower() in ign_set or (shorts_regras and shorts_regras.ja_publicado(tema_r)):
                    continue
                if any(t.get("tema", "").lower() == tema_r.lower() for t in self.temas):
                    continue
                reservas.append({"tema": tema_r, "prefixo": pref_r or "A história de", "categoria": "reserva",
                                 "nota": 7.5, "indicacao": "💡 Evergreen (Reserva)", "pergunta": "", "manchete": "",
                                 "resumo": "Tema de reserva (atemporal): alta estabilidade e interesse contínuo."})
            self.temas += reservas[: 6 - len(self.temas)]
        self._recarregar_tree_radar()

        if self.temas and reservas and len(self.temas) == len(reservas[: 6]):
            self.status("⚠ Nenhum assunto em alta passou nos filtros agora (política, listas, já publicados...). "
                        "Mostrando temas de reserva — ou digite um tema.")
        elif self.temas and reservas:
            self.status(f"🔥 Temas em alta + reserva para completar a lista. Escolha e gere.")
        elif self.temas and codigo == 2:
            self.status(f"⚠ Sem internet agora: mostrando o radar anterior ({dados.get('gerado_em', '?')}).")
        elif self.temas:
            self.status(f"🔥 {len(self.temas)} temas em alta encontrados! O 1º é o mais forte. Escolha e gere.")
        else:
            self.status("Nenhum tema bom no radar no momento. Digite um tema manualmente.")

    def _confirmar_tema_novo(self, tema):
        """True = pode gerar. Avisa se o tema já foi publicado nos últimos 60 dias (Short ou longo)."""
        if not shorts_regras:
            return True
        h = shorts_regras.ja_publicado(tema)
        if not h:
            return True
        return messagebox.askyesno(
            "Tema repetido",
            f"'{tema}' já foi publicado:\n{h.get('titulo') or ''}\n{h.get('url') or ''}\n\n"
            "Repetir tema derruba o alcance. Gerar mesmo assim?", icon="warning")

    def _confirmar_fila_pendente(self) -> bool:
        # Antes de gerar um novo vídeo: se há vídeos ainda não publicados na fila, pede confirmação para substituí-la
        try:
            d = json.loads((CONTENT / "fila-revisao.json").read_text(encoding="utf-8"))
            pendentes = [it for it in (d.get("itens") or []) if it.get("status") != "publicado"]
        except Exception:
            pendentes = []
        if not pendentes:
            return True
        return messagebox.askyesno(
            "Fila de revisão",
            f"Há {len(pendentes)} vídeo(s) gerado(s) ainda NÃO publicado(s) na fila de revisão.\n\n"
            "Gerar agora substitui a lista da fila. Os arquivos desses vídeos continuam nas pastas de videos\\, "
            "mas deixam de aparecer aqui.\n\nContinuar mesmo assim?", icon="warning")

    def gerar(self):
        if self._ocupado():
            return
        tema = self.ent_tema.get().strip()
        if not tema:
            messagebox.showwarning("Tema", "Escolha um tema da lista ou digite um.")
            return
        if not self._confirmar_tema_novo(tema):
            return
        if not self._confirmar_fila_pendente():
            return
        (CONTENT / "youtube-override.json").unlink(missing_ok=True)
        (CONTENT / "ultimo-upload.json").unlink(missing_ok=True)
        self._limpar_revisao()
        cmd = ["node", "index.js", "--term", tema, "--prefix", self.cmb_prefixo.get(), "--lang", "pt", "--tts", "auto",
               "--skip-upload"]
        self.cfg["revisao_tema"] = tema
        self._salvar_cfg()
        selecionado = self.tree.selection()
        manchete = getattr(self, "manchete_sel", "") if selecionado else ""
        self.rodar(cmd, f"Gerando para revisão: {self.cmb_prefixo.get()} {tema}",
                   extra_env={"SKIP_YOUTUBE_UPLOAD": "1", "VIRAL_PERGUNTA": self.ent_pergunta.get().strip(),
                              "VIRAL_MANCHETE": manchete},
                   ao_terminar=self._fim_geracao)

    def _duracao_video(self, arq: Path) -> float:
        try:
            r = subprocess.run([FFMPEG, "-i", str(arq)], capture_output=True, text=True, encoding="utf-8",
                               errors="ignore", creationflags=SEM_JANELA, timeout=20)
            m = re.search(r"Duration:\s*(\d+):(\d+):(\d+\.\d+)", r.stderr or "")
            if m:
                return round(int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3)), 1)
        except Exception:
            pass
        return 0.0

    def _montar_fila_do_longo(self, tema: str) -> bool:
        """Fila de revisão com o vídeo longo NA PASTA DELE (videos/<tema>/video_longo), sem copiar nada."""
        pasta = pasta_video.criar(tema)
        video = pasta / "output.mp4"
        if not video.exists() or video.stat().st_size < 200_000:
            return False
        meta = ler_json(pasta / "youtube-metadata.json", {}) or ler_json(CONTENT / "youtube-metadata.json", {})
        thumb = pasta / "youtube-thumbnail.jpg"
        item = {
            "id": "longo", "tipo": "longo", "tema": tema, "pasta": str(pasta),
            "nome": f"🎬 Vídeo Longo: {meta.get('title', tema)}",
            "arquivo": str(video), "thumbnail": str(thumb) if thumb.exists() else "",
            "titulo": meta.get("title", ""), "descricao": meta.get("description", ""),
            "tags": meta.get("tags", []), "duracao": self._duracao_video(video),
            "status": "pendente", "url": "",
        }
        (CONTENT / "fila-revisao.json").write_text(json.dumps(
            {"tipo": "video_longo", "tema": tema, "pasta": str(pasta), "itens": [item]},
            ensure_ascii=False, indent=2), encoding="utf-8")
        self.cfg["revisao_pasta"] = str(pasta)
        self._salvar_cfg()
        return True

    def _fim_geracao(self, codigo):
        tema = self.cfg.get("revisao_tema", "video")
        pronto = False
        if codigo == 0:
            try:
                pronto = self._montar_fila_do_longo(tema)
            except Exception as err:
                self._escrever(f"Aviso: não consegui montar a fila de revisão ({err})\n", "erro")
        if pronto:
            self._marcar("revisao")
            self._atualizar_progresso(100.0, detalhe="✅ Vídeo pronto! Aguardando sua revisão.", fase_prefixo="100% Concluído")
            self._escrever(f"📁 Pasta do vídeo: {self.cfg.get('revisao_pasta', '')}  (materiais em materiais\\)\n", "dest")
            self._carregar_revisao()
            self.status("✅ Vídeo pronto. Assista, ajuste se quiser e clique em Publicar este vídeo.")
            self.lbl_detalhe.config(text="Aguardando sua aprovação…")
        elif self._parado_pelo_usuario:
            self.status("⛔ Geração interrompida por você.")
            self._atualizar_progresso(0.0, detalhe="Interrompido.", fase_prefixo="Parado")
        else:
            motivo = f"código {codigo}" if codigo != 0 else "o vídeo final não foi encontrado na pasta do tema"
            self.status("❌ A geração falhou. Veja o log abaixo.")
            self.lbl_detalhe.config(text=f"❌ Interrompido por erro ({motivo}). Veja detalhes no log.")
            self._atualizar_progresso(0.0, detalhe="Interrompido por erro. Veja o log.", fase_prefixo="Erro")

    def gerar_shorts(self):
        if self._ocupado():
            return
        tema = self.ent_tema.get().strip()
        if not tema:
            messagebox.showwarning("Tema", "Escolha um tema da lista ou digite um.")
            return
        if not self._confirmar_tema_novo(tema):
            return
        if not self._confirmar_fila_pendente():
            return
        (CONTENT / "youtube-override.json").unlink(missing_ok=True)
        (CONTENT / "ultimo-upload.json").unlink(missing_ok=True)
        self._limpar_revisao()
        self.resetar_etapas_subvideo(1, 3, "Short Parte 1")
        # Gera a trilogia completa de 3 Shorts (Partes 1, 2 e 3 de 60+ s sequenciais)
        cmd = [PYTHON, str(ROOT / "robots" / "shorts_maker.py"), "--term", tema, "--trilogia", "--no-publish", "--forcar"]
        self.cfg["revisao_tema"] = tema
        self._salvar_cfg()
        selecionado = self.tree.selection()
        manchete = getattr(self, "manchete_sel", "") if selecionado else ""
        self.rodar(cmd, f"Gerando Trilogia de Shorts (3 Partes • 60+ s): {tema}",
                   extra_env={"VIRAL_PERGUNTA": self.ent_pergunta.get().strip(), "VIRAL_MANCHETE": manchete},
                   ao_terminar=self._fim_geracao_shorts)

    def _fim_geracao_shorts(self, codigo):
        if codigo == 0:
            self._marcar("revisao")
            self._atualizar_progresso(100.0, detalhe="✅ Trilogia de 3 Shorts pronta! Revise cada um.", fase_prefixo="100% Concluído")
            self._carregar_revisao()
            qtd = len(self.fila_itens)
            self.status(f"✅ Trilogia de Shorts pronta ({qtd} vídeos na fila). Revise cada um e publique vídeo por vídeo.")
            self.lbl_detalhe.config(text="Aguardando sua aprovação da fila…")
            messagebox.showinfo("Trilogia de Shorts",
                                f"🎉 Trilogia de 3 Shorts gerada com sucesso!\n\n"
                                f"Foram gerados {qtd} vídeos verticais (60+ s cada).\n"
                                f"Eles estão listados na tabela de revisão para você assistir, ajustar e publicar vídeo por vídeo!")
        elif codigo == 5:
            # Trilogia parcial: os Shorts que ficaram prontos entram na fila; o motivo da falha está no log
            self._carregar_revisao()
            qtd = len(self.fila_itens)
            if qtd:
                self._marcar("revisao")
                self._atualizar_progresso(100.0, detalhe=f"⚠ Trilogia parcial: {qtd} de 3 Shorts prontos.", fase_prefixo="Parcial")
                self.status(f"⚠ Trilogia parcial: {qtd} de 3 Shorts prontos. Veja no log qual Short falhou.")
                messagebox.showwarning("Trilogia de Shorts — parcial",
                                       f"{qtd} de 3 Shorts foram gerados e estão na fila de revisão.\n\n"
                                       f"O motivo da falha do(s) outro(s) está no log abaixo.")
            else:
                self.status("❌ Nenhum Short da trilogia foi gerado. Veja o log abaixo.")
        elif codigo == 3:
            self.status("⚠ Tema repetido: escolha outro tema.")
        elif codigo == 4:
            self.status("❌ Não achei artigo na Wikipédia para esse tema. Confira a grafia.")
            self.lbl_detalhe.config(text="❌ Tema sem artigo na Wikipédia.")
            self._atualizar_progresso(0.0, detalhe="Artigo não encontrado.", fase_prefixo="Erro")
        else:
            self.status("❌ A geração do Short falhou. Veja o log abaixo.")
            self.lbl_detalhe.config(text=f"❌ Interrompido por erro (código {codigo}). Veja detalhes no log.")
            self._atualizar_progresso(0.0, detalhe="Interrompido por erro. Veja o log.", fase_prefixo="Erro")

    def gerar_campanha(self):
        if self._ocupado():
            return
        tema = self.ent_tema.get().strip()
        if not tema:
            messagebox.showwarning("Tema", "Escolha um tema da lista ou digite um.")
            return
        if not messagebox.askyesno("Campanha Completa",
                                   f"Deseja gerar a Campanha Completa para '{tema}'?\n\n"
                                   f"Serão gerados em sequência:\n"
                                   f"• 1 Vídeo Longo Documental 16:9 (12+ minutos)\n"
                                   f"• Trilogia de 3 YouTube Shorts Verticais (Parte 1, 2 e 3 de 60+ s cada)\n"
                                   f"• Funil integrado: a Parte 3 direciona ao Documentário Completo!\n\n"
                                   f"Cada vídeo fica na sua própria pasta, com os materiais dele:\n"
                                   f"videos/<tema>/video_longo  e  videos/<tema>/shorts/parte_1, 2 e 3."):
            return
        if not self._confirmar_fila_pendente():
            return
        (CONTENT / "youtube-override.json").unlink(missing_ok=True)
        (CONTENT / "ultimo-upload.json").unlink(missing_ok=True)
        (CONTENT / "fila-revisao.json").unlink(missing_ok=True)
        self._limpar_revisao()
        self.resetar_etapas_subvideo(1, 4, "Vídeo Longo (12+ min)")
        cmd = [PYTHON, str(ROOT / "robots" / "campanha_maker.py"), "--term", tema, "--prefix", self.cmb_prefixo.get()]
        self.cfg["revisao_tema"] = tema
        self._salvar_cfg()
        selecionado = self.tree.selection()
        manchete = getattr(self, "manchete_sel", "") if selecionado else ""
        self.rodar(cmd, f"Gerando Campanha Completa (Longo 12+ min + Trilogia de 3 Shorts): {tema}",
                   extra_env={"VIRAL_PERGUNTA": self.ent_pergunta.get().strip(), "VIRAL_MANCHETE": manchete},
                   ao_terminar=self._fim_geracao_campanha)

    def _fim_geracao_campanha(self, codigo):
        if codigo in (0, 5):
            self._carregar_revisao()
            qtd = len(self.fila_itens)
        else:
            qtd = 0
        if codigo == 0:
            self._marcar("revisao")
            self._atualizar_progresso(100.0, detalhe="✅ Campanha Completa pronta! 4 vídeos na fila.", fase_prefixo="100% Concluído")
            self.status(f"✅ Campanha Completa pronta ({qtd} vídeos na fila). 1 Vídeo Longo + 3 Shorts prontos para revisar e publicar!")
            self.lbl_detalhe.config(text="Aguardando sua aprovação da fila…")
            messagebox.showinfo("Campanha Completa",
                                f"🎉 Campanha Completa gerada com sucesso!\n\n"
                                f"Foram gerados {qtd} vídeos, cada um na sua pasta com os próprios materiais:\n"
                                f"• 1 Vídeo Longo Documental 16:9 (12+ min)\n"
                                f"• 3 YouTube Shorts Verticais 9:16 (Parte 1, 2 e 3 de 60+ s cada)\n\n"
                                f"Todos estão listados na tabela de revisão para assistir, ajustar e publicar um a um.")
        elif codigo == 5 and qtd:
            self._marcar("revisao")
            self._atualizar_progresso(100.0, detalhe=f"⚠ Campanha parcial: {qtd} de 4 vídeos gerados.", fase_prefixo="Parcial")
            self.status(f"⚠ Campanha parcial: {qtd} de 4 vídeos gerados. Os prontos estão na fila; veja no log qual Short falhou.")
            messagebox.showwarning("Campanha parcial",
                                   f"{qtd} de 4 vídeos foram gerados e estão na fila de revisão.\n\n"
                                   f"Algum Short falhou — o motivo está no log. Você pode publicar os prontos "
                                   f"e gerar a trilogia de novo depois.")
        elif self._parado_pelo_usuario:
            self.status("⛔ Campanha interrompida por você.")
            self._atualizar_progresso(0.0, detalhe="Interrompido.", fase_prefixo="Parado")
        else:
            self.status("❌ A geração da campanha falhou. Veja o log abaixo.")
            self.lbl_detalhe.config(text=f"❌ Interrompido por erro (código {codigo}). Veja detalhes no log.")
            self._atualizar_progresso(0.0, detalhe="Interrompido por erro. Veja o log.", fase_prefixo="Erro")

    def gerar_e_publicar_urgente(self):
        """Automação 1-Clique Completa: escolhe o tema mais viral, gera 1 Longo + 3 Shorts e publica 1 a 1 no YouTube."""
        if self._ocupado():
            return
        tema = self.ent_tema.get().strip()

        # Se não há tema digitado, seleciona automaticamente o mais viral do radar ou reserva
        if not tema:
            if self.temas:
                t = self.temas[0]
                tema = t.get("tema", "").strip()
                self.ent_tema.delete(0, "end")
                self.ent_tema.insert(0, tema)
                self.cmb_prefixo.set(t.get("prefixo", "A história de"))
                self.ent_pergunta.delete(0, "end")
                self.ent_pergunta.insert(0, t.get("pergunta", ""))
                self.manchete_sel = t.get("manchete", "")
                self.lbl_manchete.config(text=("📰 Por que está em alta: " + self.manchete_sel) if self.manchete_sel else
                                         ("ℹ " + t.get("resumo", ""))[:260])
                if hasattr(self, "tree") and self.tree.get_children():
                    self.tree.selection_set("0")
            elif shorts_regras:
                t_radar = shorts_regras.tema_do_radar()
                if t_radar:
                    tema = t_radar.get("tema", "").strip()
                    self.ent_tema.delete(0, "end")
                    self.ent_tema.insert(0, tema)
                    self.cmb_prefixo.set(t_radar.get("prefixo", "A história de"))
                    self.ent_pergunta.delete(0, "end")
                    self.ent_pergunta.insert(0, t_radar.get("pergunta", ""))

            if not tema:
                # Tenta pegar dos temas de reserva
                res_p = CONTENT / "temas-reserva.txt"
                if res_p.exists():
                    for line in res_p.read_text(encoding="utf-8").splitlines():
                        if line.strip() and not line.startswith("#"):
                            tema_r, _, pref_r = [x.strip() for x in line.partition(";")]
                            if not (shorts_regras and shorts_regras.ja_publicado(tema_r)):
                                tema = tema_r
                                self.ent_tema.delete(0, "end")
                                self.ent_tema.insert(0, tema)
                                if pref_r:
                                    self.cmb_prefixo.set(pref_r)
                                break

        if not tema:
            messagebox.showwarning("Tema", "Não foi possível identificar um tema viral automaticamente.\nDigite um tema no campo ou clique em 'Analisar temas em alta'.")
            return

        if not messagebox.askyesno(
            "⚡ Publicação Automática Urgente",
            f"Deseja iniciar a PUBLICAÇÃO AUTOMÁTICA URGENTE para o tema mais viral?\n\n"
            f"🎯 Tema Selecionado: '{tema}'\n\n"
            f"O sistema executará passo a passo de forma 100% autônoma:\n"
            f"  FASE 1: Gerar todos os 4 vídeos primeiro (1 Longo 12+ min + Trilogia de 3 Shorts)\n"
            f"  FASE 2: Publicar 1 a 1 sequencialmente (Vídeo Longo -> Short 1 -> Short 2 -> Short 3)\n"
            f"  FASE 3: Revisar e confirmar todos os 4 links publicados no YouTube (@jhonatan.satiro)\n\n"
            f"Todos os 4 vídeos terão títulos, descrições e tags exclusivas.\n"
            f"Deseja iniciar a publicação agora?",
            default="yes"
        ):
            return
        if not self._confirmar_fila_pendente():
            return

        (CONTENT / "youtube-override.json").unlink(missing_ok=True)
        (CONTENT / "ultimo-upload.json").unlink(missing_ok=True)
        (CONTENT / "fila-revisao.json").unlink(missing_ok=True)
        self._limpar_revisao()
        self.resetar_etapas_subvideo(1, 4, "Vídeo Longo (12+ min)")

        priv = PRIVACIDADE.get(self.cmb_priv.get(), "public")
        cmd = [
            PYTHON, str(ROOT / "robots" / "campanha_maker.py"),
            "--term", tema,
            "--prefix", self.cmb_prefixo.get(),
            "--publish",
            "--privacy", priv
        ]
        self.cfg["revisao_tema"] = tema
        self._salvar_cfg()
        selecionado = self.tree.selection() if hasattr(self, "tree") else ()
        manchete = getattr(self, "manchete_sel", "") if selecionado else ""
        self.rodar(cmd, f"⚡ Publicação Urgente (Geração e Envio 1 a 1 dos 4 Vídeos): {tema}",
                   extra_env={"VIRAL_PERGUNTA": self.ent_pergunta.get().strip(), "VIRAL_MANCHETE": manchete},
                   ao_terminar=self._fim_automacao_urgente)

    def _fim_automacao_urgente(self, codigo):
        if codigo in (0, 5, 6):
            self._carregar_revisao()
            self.carregar_historico()
        qtd = len(self.fila_itens)
        publicados = [it for it in self.fila_itens if it.get("url")]
        links = "\n".join(f"• {it.get('nome')}: {it.get('url')}" for it in publicados)
        if codigo == 0:
            self._marcar("fim")
            self._atualizar_progresso(100.0, detalhe="🎉 Automação Urgente Concluída! Todos os 4 vídeos publicados.", fase_prefixo="100% Concluído")
            self.status(f"🎉 Publicação Urgente Concluída! {len(publicados)} vídeos gerados e publicados com sucesso no YouTube.")
            self.lbl_detalhe.config(text="Publicação Urgente concluída com sucesso!")
            messagebox.showinfo(
                "⚡ Publicação Urgente Concluída",
                f"🎉 SUCESSO TOTAL!\n\n"
                f"Todos os 4 vídeos da campanha foram gerados e publicados no YouTube com sucesso:\n\n"
                f"{links or '(confira no histórico ou no YouTube Studio)'}\n\n"
                f"Você pode conferir os vídeos no YouTube Studio ou na aba Histórico!"
            )
        elif codigo in (5, 6) and qtd:
            pend = qtd - len(publicados)
            self._atualizar_progresso(100.0, detalhe=f"⚠ {len(publicados)} publicado(s), {pend} pendente(s).", fase_prefixo="Parcial")
            self.status(f"⚠ Publicação urgente parcial: {len(publicados)} publicado(s), {pend} na fila para reenviar.")
            messagebox.showwarning(
                "⚡ Publicação Urgente — parcial",
                f"{qtd} vídeo(s) gerado(s); {len(publicados)} publicado(s):\n\n{links or '(nenhum link confirmado)'}\n\n"
                f"Os {pend} restantes continuam salvos e estão na fila de revisão: selecione e clique em "
                f"'Publicar este vídeo' (se foi cota do YouTube, ela renova às 05:00)."
            )
        elif self._parado_pelo_usuario:
            self.status("⛔ Publicação urgente interrompida por você.")
            self._atualizar_progresso(0.0, detalhe="Interrompido.", fase_prefixo="Parado")
        else:
            self.status("❌ A publicação urgente encontrou falhas. Verifique o log abaixo.")
            self.lbl_detalhe.config(text=f"❌ Interrompido por erro (código {codigo}). Veja detalhes no log.")
            self._atualizar_progresso(0.0, detalhe="Interrompido por erro. Veja o log.", fase_prefixo="Erro")

    def _escolher_limpeza(self):
        """Janela de escolha. Devolve 'bruta', 'total' ou None (cancelar)."""
        escolha = {"v": None}
        d = tk.Toplevel(self)
        d.title("Limpar Lixos e Espaço")
        d.configure(bg=PAINEL)
        d.transient(self)
        d.resizable(False, False)
        tk.Label(d, text="🧹  Limpar Lixos e Espaço", bg=PAINEL, fg=OURO, font=("Segoe UI", 14, "bold")).pack(anchor="w", padx=18, pady=(16, 6))
        tk.Label(d, justify="left", bg=PAINEL, fg=TXT, font=("Segoe UI", 10), wraplength=560, text=(
            "LIMPEZA BRUTA (recomendada)\n"
            "• arquivos temporários e sobras de renderização (temp-visual, trilhas, caches)\n"
            "• material de trabalho antigo em content/ e pastas duplicadas do formato antigo\n"
            "• gerações que falharam ou foram interrompidas\n"
            "• mídia pesada dos vídeos JÁ publicados\n"
            "Mantém: vídeos prontos ainda não publicados e a fila de revisão.\n\n"
            "LIMPEZA TOTAL\n"
            "• tudo acima + TODOS os vídeos gerados (publicados ou não) e a fila de revisão\n\n"
            "As duas mantêm: histórico, configurações, radar, temas de reserva, credenciais e assets."
        )).pack(anchor="w", padx=18)
        linha = tk.Frame(d, bg=PAINEL)
        linha.pack(fill="x", padx=18, pady=16)

        def fechar(v):
            escolha["v"] = v
            d.destroy()
        ttk.Button(linha, text="🧹  Limpeza bruta", style="Verde.TButton", command=lambda: fechar("bruta")).pack(side="left")
        ttk.Button(linha, text="🔥  Limpeza TOTAL", style="Vermelho.TButton", command=lambda: fechar("total")).pack(side="left", padx=8)
        ttk.Button(linha, text="Cancelar", command=lambda: fechar(None)).pack(side="right")
        d.protocol("WM_DELETE_WINDOW", lambda: fechar(None))
        d.update_idletasks()
        d.geometry(f"+{self.winfo_rootx() + (self.winfo_width() - d.winfo_width()) // 2}+{self.winfo_rooty() + 120}")
        d.grab_set()
        self.wait_window(d)
        return escolha["v"]

    def limpar_lixos_manual(self):
        if self._ocupado():
            return
        modo = self._escolher_limpeza()
        if not modo:
            return
        if modo == "total":
            if not messagebox.askyesno("Limpeza TOTAL", "Isto apaga TODOS os vídeos gerados neste PC, inclusive os que ainda "
                                                        "não foram publicados, e esvazia a fila de revisão.\n\nConfirmar?", icon="warning"):
                return
            self._limpar_revisao()
            self.cfg.pop("revisao_pasta", None)
            self.cfg.pop("revisao_tema", None)
            self._salvar_cfg()

        def fim(codigo):
            self.carregar_historico()
            self._restaurar_revisao()
            m = re.search(r"CONCLUÍDA: (\d+) itens removidos, ([\d.]+) MB", self.log.get("end-40l", "end"))
            resumo = f"{m.group(1)} itens removidos, {m.group(2)} MB liberados." if m else "Veja o resumo no log."
            if codigo == 0:
                self.status(f"✅ Limpeza {'total' if modo == 'total' else 'bruta'} concluída: {resumo}")
                messagebox.showinfo("Limpeza Concluída", f"✅ Limpeza concluída.\n\n{resumo}")
            else:
                self.status("⚠ A limpeza terminou com erro. Veja o log.")
        self.rodar([PYTHON, str(ROOT / "robots" / "limpar_publicados.py"), "--total" if modo == "total" else "--bruta"],
                   "Limpeza total em andamento…" if modo == "total" else "Limpeza bruta de lixo e espaço…", ao_terminar=fim)

    def testar_youtube(self):
        tokens_p = ROOT / "credentials" / "youtube-tokens.json"
        cred_p = ROOT / "credentials" / "google-youtube.json"
        if not cred_p.exists():
            if messagebox.askyesno("Canal YouTube", "Credenciais do Google Cloud ainda não encontradas em credentials/google-youtube.json.\nDeseja rodar o assistente de conexão agora?"):
                self.rodar(["node", "conectar_youtube.js"], "Iniciando assistente de conexão do YouTube…")
            return
        if tokens_p.exists():
            messagebox.showinfo("Canal YouTube", "✅ Canal @jhonatan.satiro está 100% CONECTADO e AUTENTICADO!\n\nProjeto GCP: meta-shape-513011-v5\nCanal: UCrtwJqjr28ewq25vgwFKBCA\nTokens salvos e ativos.")
        else:
            if messagebox.askyesno("Canal YouTube", "Tokens de autenticação ainda não gerados.\nDeseja conectar sua conta Google agora?"):
                self.rodar(["node", "conectar_youtube.js"], "Conectando ao canal do YouTube…")

    def _item_atual(self) -> dict | None:
        if 0 <= self.idx_item_atual < len(self.fila_itens):
            return self.fila_itens[self.idx_item_atual]
        return None

    def _abrir_pasta_item_atual(self):
        item = self._item_atual()
        if item and item.get("arquivo"):
            pasta = Path(item["arquivo"]).parent
            if pasta.exists() and os.name == "nt":
                os.startfile(pasta)
                return
        if os.name == "nt":
            os.startfile(CONTENT)

    def _carregar_revisao(self):
        fila_path = CONTENT / "fila-revisao.json"
        dados_fila = ler_json(fila_path, {})
        itens = dados_fila.get("itens", [])

        if not itens:
            video = CONTENT / "output.mp4"
            meta = ler_json(CONTENT / "youtube-metadata.json", {})
            thumb = CONTENT / "youtube-thumbnail.jpg"
            if video.exists():
                t_low = meta.get("title", "").lower()
                is_sh = "#shorts" in t_low or self.cfg.get("revisao_formato") == "shorts" or "short" in self.cfg.get("revisao_tema", "").lower()
                tema_item = dados_fila.get("tema") or meta.get("searchTerm") or self.cfg.get("revisao_tema", "") or "Tema"
                itens = [{
                    "id": "video_1",
                    "tipo": "short" if is_sh else "longo",
                    "tema": tema_item,
                    "nome": f"📱 Short: {meta.get('title', 'Vídeo')}" if is_sh else f"🎬 Vídeo Longo: {meta.get('title', 'Vídeo')}",
                    "arquivo": str(video),
                    "thumbnail": str(thumb) if thumb.exists() else "",
                    "titulo": meta.get("title", ""),
                    "descricao": meta.get("description", ""),
                    "tags": meta.get("tags", []),
                    "duracao": meta.get("duracao", 0.0),
                    "status": "pendente",
                    "url": ""
                }]

        self.fila_itens = itens
        self.tree_fila.delete(*self.tree_fila.get_children())

        if not self.fila_itens:
            self.lbl_fila_titulo.config(text="📋 Vídeos Gerados para Revisão:")
            self._limpar_revisao()
            return

        self.lbl_fila_titulo.config(text=f"📋 Vídeos Gerados para Revisão ({len(self.fila_itens)} vídeos na fila):")

        for i, it in enumerate(self.fila_itens):
            st = (f"✅ {it['url']}" if it.get("url") else
                  "⏳ Cota atingida — reenviar" if it.get("status") == "cota_excedida" else
                  "❌ Falha no envio — reenviar" if it.get("status") == "erro" else "⏳ Pendente")
            dur_s = it.get("duracao", 0.0)
            dur_str = f"{int(dur_s)//60:02d}:{int(dur_s)%60:02d}" if dur_s > 0 else "--:--"
            self.tree_fila.insert("", "end", iid=str(i), values=(str(i + 1), it.get("nome", it.get("titulo", "")), dur_str, st))

        # Seleciona o primeiro vídeo da fila
        self.idx_item_atual = 0
        self.tree_fila.selection_set("0")
        self._selecionar_item_fila(0, salvar_anterior=False)

    def _ao_selecionar_item_fila(self, event=None):
        sel = self.tree_fila.selection()
        if sel:
            try:
                idx = int(sel[0])
                self._selecionar_item_fila(idx, salvar_anterior=True)
            except Exception:
                pass

    def _selecionar_item_fila(self, idx: int, salvar_anterior: bool = True):
        if salvar_anterior and 0 <= self.idx_item_atual < len(self.fila_itens):
            self._salvar_campos_no_item(self.idx_item_atual)

        if not (0 <= idx < len(self.fila_itens)):
            return

        self.idx_item_atual = idx
        item = self.fila_itens[idx]

        self.var_titulo.set(item.get("titulo", ""))
        self.txt_desc.delete("1.0", "end")
        self.txt_desc.insert("1.0", item.get("descricao", ""))
        self.ent_tags.delete(0, "end")
        tags_val = item.get("tags", [])
        if isinstance(tags_val, list):
            self.ent_tags.insert(0, ", ".join(tags_val))
        else:
            self.ent_tags.insert(0, str(tags_val))

        thumb_path = Path(item["thumbnail"]) if item.get("thumbnail") else (CONTENT / "youtube-thumbnail.jpg")
        self._mostrar_thumbnail(thumb_path, Path(item.get("arquivo", "")))

        arq = Path(item.get("arquivo", ""))
        mb = (arq.stat().st_size / 1_048_576) if arq.exists() else 0.0
        dur_val = item.get("duracao", 0.0)
        dur_txt = f" • Duração: {int(dur_val)//60:02d}:{int(dur_val)%60:02d}" if dur_val else ""
        tipo_txt = "Vídeo Longo 16:9" if item.get("tipo") == "longo" else "YouTube Short 9:16"
        self.lbl_info.config(text=f"[{idx+1}/{len(self.fila_itens)}] {tipo_txt}\nTamanho: {mb:.1f} MB{dur_txt}\nStatus: {item.get('status', 'pendente')}")

        if item.get("url"):
            self.lbl_resumo_pub.config(text=f"🌐 Publicado no YouTube: {item['url']}", fg=VERDE)
        else:
            self.lbl_resumo_pub.config(text=f"Aguardando publicação do item {idx+1}…", fg=CIANO)

        for b in (self.btn_assistir, self.btn_pasta, self.btn_refazer, self.btn_descartar):
            b.config(state="normal")

        if item.get("status") == "publicado" and item.get("url"):
            self.btn_aprovar.config(state="disabled", text="✅  Este vídeo já está publicado")
            self.btn_link.config(state="normal")
        else:
            self.btn_aprovar.config(state="normal", text="✅  Publicar este vídeo")
            self.btn_link.config(state="disabled")

        tem_pendente = any(it.get("status") != "publicado" for it in self.fila_itens)
        self.btn_aprovar_todos.config(state="normal" if tem_pendente else "disabled")

    def _mostrar_thumbnail(self, thumb_path: Path, video_path: Path):
        if not thumb_path.exists() and video_path.exists() and FFMPEG and os.name == "nt":
            try:
                subprocess.run([
                    FFMPEG, "-y", "-ss", "00:00:01", "-i", str(video_path),
                    "-vframes", "1", "-q:v", "2", str(thumb_path)
                ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=SEM_JANELA, timeout=10)
            except Exception:
                pass

        if thumb_path.exists() and Image:
            try:
                img = Image.open(thumb_path)
                w, h = img.size
                if h > w:  # Vertical 9:16 (Shorts)
                    img.thumbnail((120, 213))
                    self.thumb_img = ImageTk.PhotoImage(img)
                    self.lbl_thumb.config(image=self.thumb_img, text="", width=120, height=213)
                else:      # Horizontal 16:9 (Vídeo longo)
                    img.thumbnail((320, 180))
                    self.thumb_img = ImageTk.PhotoImage(img)
                    self.lbl_thumb.config(image=self.thumb_img, text="", width=320, height=180)
                return
            except Exception:
                pass
        self.lbl_thumb.config(image="", text="(thumbnail não gerada)", width=36, height=8)

    def _salvar_campos_no_item(self, idx: int):
        if 0 <= idx < len(self.fila_itens):
            tit = self.var_titulo.get().strip()
            desc = self.txt_desc.get("1.0", "end").strip()
            tags_raw = self.ent_tags.get()
            tags = [t.strip() for t in tags_raw.split(",") if t.strip()]
            self.fila_itens[idx]["titulo"] = tit
            self.fila_itens[idx]["descricao"] = desc
            self.fila_itens[idx]["tags"] = tags
            try:
                (CONTENT / "fila-revisao.json").write_text(json.dumps({
                    "tipo": "fila_atualizada",
                    "tema": self.cfg.get("revisao_tema", ""),
                    "itens": self.fila_itens
                }, ensure_ascii=False, indent=2), encoding="utf-8")
            except Exception:
                pass

    def _restaurar_revisao(self):
        """Ao abrir o app: se existe vídeo gerado ou fila salva, restaura para a revisão."""
        f_fila = CONTENT / "fila-revisao.json"
        v = CONTENT / "output.mp4"
        tema_fila = ""
        if f_fila.exists():
            try:
                dados_f = json.loads(f_fila.read_text(encoding="utf-8"))
                tema_fila = dados_f.get("tema", "")
            except Exception:
                pass
        tema_cfg = self.cfg.get("revisao_tema", "") or tema_fila
        if f_fila.exists() or v.exists():
            if tema_cfg:
                self.ent_tema.delete(0, "end")
                self.ent_tema.insert(0, tema_cfg)
            self._carregar_revisao()
            if self.fila_itens:
                self.status(f"Há {len(self.fila_itens)} vídeo(s) gerado(s) aguardando sua revisão.")

    def _limpar_revisao(self):
        self.fila_itens = []
        self.idx_item_atual = 0
        if hasattr(self, "tree_fila"):
            self.tree_fila.delete(*self.tree_fila.get_children())
        if hasattr(self, "lbl_fila_titulo"):
            self.lbl_fila_titulo.config(text="📋 Vídeos Gerados para Revisão:")     # antes ficava "(3 vídeos na fila)" com a lista vazia
        self.var_titulo.set("")
        self.txt_desc.delete("1.0", "end")
        self.ent_tags.delete(0, "end")
        self.lbl_thumb.config(image="", text="(a thumbnail aparece aqui)", width=36, height=8)
        self.lbl_info.config(text="")
        self.lbl_resumo_pub.config(text="")
        (CONTENT / "fila-revisao.json").unlink(missing_ok=True)
        (CONTENT / "output.mp4").unlink(missing_ok=True)
        (CONTENT / "output.mov").unlink(missing_ok=True)
        (CONTENT / "youtube-metadata.json").unlink(missing_ok=True)
        (CONTENT / "youtube-thumbnail.jpg").unlink(missing_ok=True)
        (CONTENT / "current-topic-dir.txt").unlink(missing_ok=True)
        for b in (self.btn_aprovar, getattr(self, "btn_aprovar_todos", self.btn_aprovar),
                  self.btn_refazer, self.btn_descartar, self.btn_assistir, self.btn_link):
            b.config(state="disabled")

    def aprovar(self, apenas_selecionado: bool = False):
        if self._ocupado():
            return
        if not self.fila_itens:
            messagebox.showwarning("Fila Vazia", "Nenhum vídeo na fila para publicar.")
            return

        self._salvar_campos_no_item(self.idx_item_atual)

        if apenas_selecionado:
            if not (0 <= self.idx_item_atual < len(self.fila_itens)):
                self.idx_item_atual = 0
            alvos = [self.idx_item_atual]
            item = self.fila_itens[self.idx_item_atual]
            if item.get("status") == "publicado":
                messagebox.showinfo("Já Publicado", f"O vídeo '{item.get('titulo')}' já foi publicado no YouTube!")
                return
            titulo = item.get("titulo", "").strip()
            if not titulo:
                messagebox.showwarning("Título", "O título não pode ficar vazio.")
                return
            msg = f"Publicar no YouTube o vídeo selecionado?\n\n• {item.get('nome')}\nTítulo: {titulo}"
        else:
            alvos = [i for i, it in enumerate(self.fila_itens) if it.get("status") != "publicado"]
            if not alvos:
                messagebox.showinfo("Publicação", "Todos os vídeos desta fila já foram publicados no YouTube!")
                return
            nomes = "\n".join(f"• {self.fila_itens[i].get('nome')}" for i in alvos)
            msg = f"Deseja publicar em sequência {len(alvos)} vídeos no YouTube (canal @jhonatan.satiro)?\n\n{nomes}\n\nEles serão enviados vídeo por vídeo e os links de cada um serão exibidos na tela."

        if not messagebox.askyesno("Aprovar e Publicar", msg):
            return

        self.cfg["privacidade"] = self.cmb_priv.get()
        self._salvar_cfg()

        self.fila_pendente_upload = list(alvos)
        self.publicando_lote = not apenas_selecionado
        self._executar_proximo_upload()

    def _executar_proximo_upload(self):
        if not self.fila_pendente_upload:
            self._marcar("fim")
            self.barra["value"] = 100
            links = "\n".join(f"• {it.get('nome')}: {it.get('url')}" for it in self.fila_itens if it.get("url"))
            self.status("🎉 Todos os vídeos foram publicados com sucesso no YouTube!")
            self.lbl_detalhe.config(text="Publicação concluída com sucesso!")
            self.carregar_historico()
            messagebox.showinfo("Publicação Concluída", f"🎉 Publicação concluída com sucesso no canal @jhonatan.satiro!\n\nVídeos e links publicados:\n{links}")
            return

        idx = self.fila_pendente_upload.pop(0)
        self.upload_idx_em_andamento = idx
        self.idx_item_atual = idx

        self.tree_fila.selection_set(str(idx))
        self.tree_fila.see(str(idx))
        self._selecionar_item_fila(idx, salvar_anterior=False)

        item = self.fila_itens[idx]
        arq_video = Path(item["arquivo"])
        if not arq_video.exists():
            item["status"] = "erro"
            self.tree_fila.item(str(idx), values=(str(idx + 1), item.get("nome"), "--:--", "❌ Arquivo não encontrado"))
            self.status(f"❌ Arquivo de vídeo não encontrado: {arq_video}")
            self._escrever(f"❌ Arquivo não encontrado, pulando: {arq_video}\n", "erro")
            if self.publicando_lote and self.fila_pendente_upload:
                self.after(200, self._executar_proximo_upload)
            else:
                messagebox.showerror("Erro de Arquivo", f"Não encontrei o arquivo do vídeo:\n{arq_video}")
            return

        dur_s = item.get("duracao", 0.0)
        dur_str = f"{int(dur_s)//60:02d}:{int(dur_s)%60:02d}" if dur_s > 0 else "--:--"
        self.tree_fila.item(str(idx), values=(str(idx + 1), item.get("nome"), dur_str, "⏳ Enviando ao YouTube…"))

        thumb_src = Path(item["thumbnail"]) if item.get("thumbnail") else (arq_video.parent / "youtube-thumbnail.jpg")
        if thumb_src.exists():
            try:
                shutil.copyfile(thumb_src, CONTENT / "youtube-thumbnail.jpg")
            except Exception:
                pass
        else:
            try:
                (CONTENT / "youtube-thumbnail.jpg").unlink(missing_ok=True)
            except Exception:
                pass

        override_meta = {
            "title": item.get("titulo", "").strip(),
            "description": item.get("descricao", "").strip(),
            "tags": item.get("tags", [])
        }
        (CONTENT / "youtube-override.json").write_text(json.dumps(override_meta, ensure_ascii=False, indent=2), encoding="utf-8")
        (CONTENT / "ultimo-upload.json").unlink(missing_ok=True)

        priv = PRIVACIDADE.get(self.cmb_priv.get(), "public")
        total_geral = len(self.fila_itens)
        self._escrever(f"\n{'='*60}\n🚀 [{idx+1}/{total_geral}] ENVIANDO AO YOUTUBE: {item.get('nome')}\nTítulo: {item.get('titulo')}\n{'='*60}\n", "dest")

        extra = {}
        if self.publicando_lote and self.fila_pendente_upload:
            extra["VIDEO_MAKER_SEM_LIMPEZA"] = "1"          # limpeza de espaço só depois do ÚLTIMO envio do lote
        (CONTENT / "ultimo-erro-upload.json").unlink(missing_ok=True)
        if self.var_quando.get() == "agendar":
            try:
                quando = dt.datetime.strptime(f"{self.ent_data.get().strip()} {self.ent_hora.get().strip()}",
                                              "%d/%m/%Y %H:%M").replace(tzinfo=FUSO)
                if quando <= dt.datetime.now(FUSO):
                    raise ValueError("data no passado")
                extra["YOUTUBE_PUBLISH_AT"] = quando.isoformat()
            except Exception:
                messagebox.showerror("Agendamento", "Data/hora inválida ou no passado. Use dd/mm/aaaa e um horário futuro (hh:mm).\n\nNada foi enviado ao YouTube. Corrija e aprove de novo.")
                return

        pasta_item = Path(item.get("pasta") or arq_video.parent)
        try:
            (pasta_item / "youtube-override.json").write_text(json.dumps(override_meta, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass
        cmd_upload = [
            "node", str(ROOT / "publicar_ultimo_video.js"),
            "--dir", str(pasta_item),
            "--file", str(arq_video),
            "--privacy", priv
        ]
        self.rodar(cmd_upload,
                   f"Enviando ao YouTube: {item.get('nome', 'Vídeo')}…",
                   extra_env=extra, ao_terminar=self._fim_upload_item, manter_etapas=True)

    def _fim_upload_item(self, codigo):
        idx = getattr(self, "upload_idx_em_andamento", self.idx_item_atual)
        info = ler_json(CONTENT / "ultimo-upload.json", None)
        if self._parado_pelo_usuario:
            self.fila_pendente_upload.clear()
            self.status("⛔ Envio interrompido por você. O vídeo continua salvo na fila.")
            return
        if not (0 <= idx < len(self.fila_itens)):
            return

        if codigo == 0 and info:
            url = info.get("url", "")
            item = self.fila_itens[idx]
            item["status"] = "publicado"
            item["url"] = url

            dur_s = item.get("duracao", 0.0)
            dur_str = f"{int(dur_s)//60:02d}:{int(dur_s)%60:02d}" if dur_s > 0 else "--:--"
            self.tree_fila.item(str(idx), values=(str(idx + 1), item.get("nome"), dur_str, f"✅ {url}"))

            self._escrever(f"\n✅ [{idx+1}/{len(self.fila_itens)}] VÍDEO PUBLICADO COM SUCESSO!\n🌐 Link: {url}\n", "ok")
            self.status(f"🎉 Publicado ({idx+1}/{len(self.fila_itens)}): {url}")
            self.lbl_resumo_pub.config(text=f"🌐 Publicado no YouTube: {url}", fg=VERDE)
            self.lbl_detalhe.config(text=url)

            self._registrar_historico(info, "app")
            self._salvar_campos_no_item(idx)

            if self.publicando_lote and self.fila_pendente_upload:
                self.after(1000, self._executar_proximo_upload)
            else:
                self.carregar_historico()
                if not self.fila_pendente_upload:
                    self._marcar("fim")
                    self.barra["value"] = 100
                    links = "\n".join(f"• {it.get('nome')}: {it.get('url')}" for it in self.fila_itens if it.get("url"))
                    messagebox.showinfo("Publicação Concluída", f"🎉 Todos os vídeos foram publicados com sucesso no YouTube!\n\n{links}")
        else:
            item = self.fila_itens[idx]
            err_info = ler_json(CONTENT / "ultimo-erro-upload.json", {})
            is_cota = err_info.get("tipo") == "cota_excedida"
            dur_s = item.get("duracao", 0.0)
            dur_str = f"{int(dur_s)//60:02d}:{int(dur_s)%60:02d}" if dur_s > 0 else "--:--"

            if is_cota:
                dt_reset = proximo_reset_cota_youtube()
                txt_reset = dt_reset.strftime("%d/%m/%Y às %H:%M")
                item["status"] = "cota_excedida"
                item["motivo_erro"] = f"Cota atingida (libera {txt_reset})"
                self.tree_fila.item(str(idx), values=(str(idx + 1), item.get("nome"), dur_str, f"⏳ Cota atingida (libera {txt_reset})"))

                self._registrar_falha_historico(item, motivo=f"Cota diária da API atingida. Próxima liberação: {txt_reset}", tipo_erro="cota_excedida")

                if self.publicando_lote and self.fila_pendente_upload:
                    for sob_idx in list(self.fila_pendente_upload):
                        sob_it = self.fila_itens[sob_idx]
                        sob_it["status"] = "cota_excedida"
                        sob_it["motivo_erro"] = f"Cota atingida (libera {txt_reset})"
                        self.tree_fila.item(str(sob_idx), values=(str(sob_idx + 1), sob_it.get("nome"), dur_str, f"⏳ Cota atingida (libera {txt_reset})"))
                        self._registrar_falha_historico(sob_it, motivo=f"Cota diária da API atingida. Próxima liberação: {txt_reset}", tipo_erro="cota_excedida")
                    self.fila_pendente_upload.clear()

                self.status(f"⚠️ Cota diária do YouTube atingida. Próxima liberação: {txt_reset}.")
                self.lbl_resumo_pub.config(text=f"⏰ Cota esgotada hoje. O Google libera novamente em: {txt_reset}", fg=OURO)
                self.btn_aprovar.config(state="normal", text="🔄  Tentar publicar este vídeo")
                self.btn_aprovar_todos.config(state="normal", text="🔄  Tentar publicar TODOS")

                messagebox.showwarning(
                    "⚠️ Cota Diária do YouTube Atingida",
                    f"A cota diária de 10.000 unidades da API gratuita do YouTube foi atingida para hoje.\n\n"
                    f"📅 Próximo dia e horário para publicar novamente:\n"
                    f"👉 {txt_reset} (horário de Brasília)\n\n"
                    f"✅ SEUS VÍDEOS ESTÃO 100% SALVOS:\n"
                    f"• O vídeo '{item.get('nome')}' e os demais estão guardados na pasta do projeto.\n"
                    f"• Eles foram registrados na aba 'Histórico e Temas' com status '⏳ Cota atingida'.\n\n"
                    f"Quando a cota for renovada, basta clicar em 'Publicar este vídeo' ou selecionar o item no Histórico e clicar no botão '🔄 Publicar Vídeo Selecionado'!"
                )
            else:
                item["status"] = "erro"
                self.tree_fila.item(str(idx), values=(str(idx + 1), item.get("nome"), dur_str, "❌ Falha no envio"))
                self.status(f"❌ Falha ao publicar '{item.get('nome')}'. O vídeo continua salvo para tentar novamente.")
                self._registrar_falha_historico(item, motivo="Falha no envio (veja detalhes no log)", tipo_erro="erro_upload")
                self.btn_aprovar.config(state="normal", text="🔄  Tentar publicar este vídeo")
                messagebox.showerror("Erro no Upload", f"Não foi possível confirmar o upload de '{item.get('nome')}'.\nVeja os detalhes no console de log.")

    def _apagar_videos_da_fila(self) -> tuple[int, int]:
        """Apaga a pasta inteira (vídeo + materiais) de cada item NÃO publicado da fila. Só mexe dentro de videos/.
        Devolve (pastas apagadas, que não deu para apagar)."""
        raiz_videos = (ROOT / "videos").resolve()
        ok = falhou = 0
        temas = set()
        for it in self.fila_itens:
            if it.get("status") == "publicado" and it.get("url"):
                continue
            alvo = Path(it.get("pasta") or Path(it.get("arquivo", "")).parent)
            try:
                alvo_r = alvo.resolve()
                if raiz_videos not in alvo_r.parents:          # nunca apaga nada fora de videos/<tema>/...
                    arq = Path(it.get("arquivo", ""))
                    if arq.exists() and raiz_videos in arq.resolve().parents:
                        arq.unlink()
                        ok += 1
                    continue
                temas.add(raiz_videos / alvo_r.relative_to(raiz_videos).parts[0])
                if pasta_video._apagar_forcado(alvo_r):
                    ok += 1
                else:
                    falhou += 1
            except Exception:
                falhou += 1
        for tema in temas:                                      # pasta do tema: some se não sobrou nenhum vídeo
            try:
                if tema.exists() and not any(tema.rglob("*.mp4")) and not any(tema.rglob("youtube-publicado.json")):
                    pasta_video._apagar_forcado(tema)
                else:
                    for vazia in sorted([p for p in tema.rglob("*") if p.is_dir()], key=lambda p: len(p.parts), reverse=True):
                        if not any(vazia.iterdir()):
                            vazia.rmdir()
            except Exception:
                pass
        return ok, falhou

    def descartar(self):
        if self._ocupado():
            return
        pendentes = [it for it in self.fila_itens if not (it.get("status") == "publicado" and it.get("url"))]
        if messagebox.askyesno("Descartar", f"Descartar a fila de revisão e APAGAR do computador {len(pendentes)} vídeo(s) "
                                            "não publicado(s), com as pastas e os materiais de cada um?\n\n"
                                            "Nada é enviado ao YouTube e os já publicados não são afetados.", icon="warning"):
            apagadas, falhas = self._apagar_videos_da_fila()
            for n in ("output.mp4", "output.mov", "youtube-override.json", "fila-revisao.json", "campanha-ativa.json",
                      "youtube-metadata.json", "youtube-thumbnail.jpg", "current-topic-dir.txt"):
                (CONTENT / n).unlink(missing_ok=True)
            for padrao in ("temp-*.mp4", "temp-*.wav", "temp_shorts_*.mp4", "soundtrack*.wav", "soundtrack*.mp3",
                           "*-voice.mp3", "*-timings.json", "intro-voice.mp3", "outro-voice.mp3", "*.tmp",
                           "*-original.png", "*-converted.png", "*-sentence.png"):
                for p in CONTENT.glob(padrao):
                    try:
                        p.unlink(missing_ok=True)
                    except Exception:
                        pass
            self.cfg.pop("revisao_pasta", None)
            self.cfg.pop("revisao_tema", None)
            self._salvar_cfg()
            self._limpar_revisao()
            self.resetar_etapas()
            if falhas:
                self.status(f"⚠ {apagadas} pasta(s) apagada(s); {falhas} em uso (feche o player de vídeo e use Limpar Lixos e Espaço).")
            else:
                self.status(f"🗑 Fila descartada: {apagadas} pasta(s) de vídeo apagada(s) por completo.")

    def assistir(self):
        item = self._item_atual()
        arq = Path(item["arquivo"]) if (item and item.get("arquivo")) else (CONTENT / "output.mp4")
        if arq.exists() and os.name == "nt":
            os.startfile(arq)
        elif (CONTENT / "output.mp4").exists() and os.name == "nt":
            os.startfile(CONTENT / "output.mp4")

    def abrir_ultimo(self):
        item = self._item_atual()
        if item and item.get("url"):
            webbrowser.open(item["url"])
            return
        info = ler_json(CONTENT / "ultimo-upload.json", None)
        if info and info.get("url"):
            webbrowser.open(info["url"])

    def _registrar_historico(self, info, origem):
        idx = getattr(self, "upload_idx_em_andamento", self.idx_item_atual)
        item = self.fila_itens[idx] if (0 <= idx < len(self.fila_itens)) else {}
        tema = item.get("tema") or self.cfg.get("revisao_tema", "") or self.ent_tema.get().strip()
        titulo = info.get("title") or self.var_titulo.get()
        tipo = "shorts" if "#shorts" in (titulo or "").lower() else "longo"
        if shorts_regras:
            shorts_regras.registrar_publicacao(tema, info, tipo=tipo, origem=origem, titulo=titulo)
            return
        hp = CONTENT / "historico-temas.json"
        hist = ler_json(hp, [])
        hist.append({"data": dt.datetime.now(FUSO).isoformat(), "tema": tema,
                     "titulo": titulo, "url": info.get("url"), "tipo": tipo, "origem": origem})
        hp.write_text(json.dumps(hist, ensure_ascii=False, indent=2), encoding="utf-8")

    def _registrar_falha_historico(self, item: dict, motivo: str = "", tipo_erro: str = "cota_excedida"):
        """Registra no histórico o vídeo que não pôde ser enviado imediatamente (ex: cota excedida) para tentativa posterior."""
        hp = CONTENT / "historico-temas.json"
        hist = ler_json(hp, [])
        tema = item.get("tema", "") or self.cfg.get("revisao_tema", "")
        tit = item.get("titulo", "")
        arq = str(item.get("arquivo", ""))
        pasta = str(item.get("pasta", ""))
        thumb = str(item.get("thumbnail", ""))
        tipo = item.get("tipo", "longo")

        existente = next((h for h in hist if h.get("arquivo") == arq or (h.get("titulo") == tit and not h.get("url"))), None)
        if existente:
            existente["status"] = tipo_erro
            existente["motivo"] = motivo
            existente["atualizadoEm"] = dt.datetime.now(FUSO).isoformat()
        else:
            hist.append({
                "data": dt.datetime.now(FUSO).isoformat(),
                "tema": tema,
                "titulo": tit,
                "tipo": tipo,
                "origem": "app",
                "status": tipo_erro,
                "motivo": motivo,
                "arquivo": arq,
                "pasta": pasta,
                "thumbnail": thumb,
                "duracao": item.get("duracao", 0.0),
                "descricao": item.get("descricao", ""),
                "tags": item.get("tags", []),
                "url": ""
            })
        hp.write_text(json.dumps(hist, ensure_ascii=False, indent=2), encoding="utf-8")
        self.carregar_historico()
    def _aba_auto(self):
        f = self.aba_auto
        c = self._card(f, "Rotina diária automática (sem aprovação)",
                       "Todo dia no horário de geração o PC acorda, analisa os temas em alta e gera um vídeo por horário, "
                       "sempre com o TOP 1 do radar ainda não usado (60 dias). Os vídeos vão ao YouTube já agendados: "
                       "quem publica no horário é o próprio YouTube.")
        c.pack(fill="x", pady=8)
        g = ttk.Frame(c, style="Card.TFrame")
        g.pack(anchor="w", pady=6)
        ttk.Label(g, text="Gerar os vídeos às:", style="Card.TLabel").grid(row=0, column=0, sticky="w")
        self.ent_hgera = ttk.Entry(g, width=7)
        self.ent_hgera.insert(0, self.cfg.get("hora_geracao", "06:00"))
        self.ent_hgera.grid(row=0, column=1, padx=8, sticky="w")
        ttk.Label(g, text="Publicar nos horários:", style="Card.TLabel").grid(row=1, column=0, sticky="w", pady=6)
        self.ent_horarios = ttk.Entry(g, width=24)
        self.ent_horarios.insert(0, self.cfg.get("horarios", "09:00,12:00"))
        self.ent_horarios.grid(row=1, column=1, padx=8, sticky="w")
        ttk.Label(g, text="(separe por vírgula; 2 por dia = 09:00,12:00)", style="CardSuave.TLabel").grid(row=1, column=2, sticky="w")
        ttk.Label(g, text="Formato:", style="Card.TLabel").grid(row=2, column=0, sticky="w")
        self.cmb_formato = ttk.Combobox(g, width=24, state="readonly", values=list(FORMATOS))
        atual = next((k for k, v in FORMATOS.items() if v == self.cfg.get("formato", "longo")), list(FORMATOS)[0])
        self.cmb_formato.set(atual)
        self.cmb_formato.grid(row=2, column=1, columnspan=2, padx=8, sticky="w")
        b = ttk.Frame(c, style="Card.TFrame")
        b.pack(anchor="w", pady=(6, 0))
        ttk.Button(b, text="✅  Ativar rotina", style="Verde.TButton", command=self.ativar_rotina).pack(side="left")
        ttk.Button(b, text="⛔  Desativar", style="Vermelho.TButton", command=self.desativar_rotina).pack(side="left", padx=8)
        ttk.Button(b, text="▶  Gerar agora os vídeos de HOJE", style="Ouro.TButton",
                   command=lambda: self.rodar_rotina_agora("hoje")).pack(side="left")
        ttk.Button(b, text="📅  Gerar agora os vídeos de AMANHÃ", style="Ouro.TButton",
                   command=lambda: self.rodar_rotina_agora("amanha")).pack(side="left", padx=8)
        ttk.Button(b, text="🧪  Simular (não publica)", command=self.simular_rotina).pack(side="left", padx=8)
        self.lbl_tarefa = tk.Label(c, text="Status: verificando…", bg=PAINEL, fg=CIANO, font=("Segoe UI", 11, "bold"), anchor="w")
        self.lbl_tarefa.pack(fill="x", pady=(14, 0))

        r = self._card(f, "Temas de reserva", "Usados quando o radar não trouxer nada bom. Um por linha: tema;prefixo")
        r.pack(fill="both", expand=True)
        self.txt_reserva = tk.Text(r, height=8, bg=PAINEL2, fg=TXT, insertbackground=TXT, relief="flat", font=("Consolas", 10))
        self.txt_reserva.pack(fill="both", expand=True)
        res = CONTENT / "temas-reserva.txt"
        self.txt_reserva.insert("1.0", res.read_text(encoding="utf-8") if res.exists() else
                                "Santos Dumont;A história de\nCafé;A história do\nTitanic;A história do\n")
        lin_res_btns = ttk.Frame(r, style="Card.TFrame")
        lin_res_btns.pack(fill="x", pady=(8, 0))
        ttk.Button(lin_res_btns, text="💾  Salvar temas de reserva", style="Verde.TButton", command=self.salvar_reserva).pack(side="left")
        ttk.Button(lin_res_btns, text="🗑️  Excluir Linha Selecionada", style="Vermelho.TButton", command=self.excluir_tema_reserva).pack(side="left", padx=8)

    def salvar_reserva(self):
        CONTENT.mkdir(exist_ok=True)
        (CONTENT / "temas-reserva.txt").write_text(self.txt_reserva.get("1.0", "end").strip() + "\n", encoding="utf-8")
        self.status("Temas de reserva salvos com sucesso.")

    def excluir_tema_reserva(self):
        """Exclui a linha do tema de reserva sob o cursor."""
        try:
            pos = self.txt_reserva.index(tk.INSERT)
            linha_num = pos.split(".")[0]
            linha_txt = self.txt_reserva.get(f"{linha_num}.0", f"{linha_num}.end").strip()
            if not linha_txt or linha_txt.startswith("#"):
                messagebox.showinfo("Excluir Tema de Reserva", "Posicione o cursor sobre a linha do tema que deseja excluir.")
                return
            if messagebox.askyesno("Excluir Tema de Reserva", f"Deseja excluir este tema de reserva?\n\n'{linha_txt}'"):
                self.txt_reserva.delete(f"{linha_num}.0", f"{int(linha_num)+1}.0")
                self.salvar_reserva()
                self.status(f"🗑️ Linha '{linha_txt}' excluída dos temas de reserva.")
        except Exception as err:
            messagebox.showerror("Erro", f"Não foi possível excluir: {err}")

    def _ps(self, script):
        return subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", script],
                              capture_output=True, text=True, encoding="utf-8", errors="replace", creationflags=SEM_JANELA)

    def ativar_rotina(self):
        hgera, horarios = self.ent_hgera.get().strip(), self.ent_horarios.get().replace(" ", "")
        try:
            dt.datetime.strptime(hgera, "%H:%M")
            [dt.datetime.strptime(h, "%H:%M") for h in horarios.split(",") if h]
        except ValueError:
            messagebox.showerror("Horários", "Use HH:MM (ex.: 06:00 e 09:00,12:00).")
            return
        fmt = FORMATOS.get(self.cmb_formato.get(), "longo")
        self.cfg.update(hora_geracao=hgera, horarios=horarios, formato=fmt)
        self._salvar_cfg()
        r = self._ps(
            f'$a = New-ScheduledTaskAction -Execute "{PYTHONW}" -Argument \'robots\\auto_diario.py --horarios {horarios} --formato {fmt}\' -WorkingDirectory "{ROOT}";'
            f'$t = New-ScheduledTaskTrigger -Daily -At {hgera};'
            '$s = New-ScheduledTaskSettingsSet -WakeToRun -StartWhenAvailable -ExecutionTimeLimit (New-TimeSpan -Hours 3) -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries;'
            f'Register-ScheduledTask -TaskName "{TAREFA}" -Action $a -Trigger $t -Settings $s -Force | Out-Null')
        if r.returncode == 0:
            messagebox.showinfo("Rotina", f"Rotina ativada!\nTodo dia às {hgera}: gera e agenda para {horarios} (TOP 1 do radar).")
        else:
            messagebox.showerror("Rotina", f"Não consegui criar a tarefa:\n{r.stderr[:600]}")
        self.atualizar_status_tarefa()

    def desativar_rotina(self):
        self._ps(f'Unregister-ScheduledTask -TaskName "{TAREFA}" -Confirm:$false')
        self.atualizar_status_tarefa()

    def atualizar_status_tarefa(self):
        def consultar():
            try:
                r = self._ps(f'$t = Get-ScheduledTask -TaskName "{TAREFA}" -ErrorAction SilentlyContinue; if ($t) {{ $i = $t | Get-ScheduledTaskInfo; '
                             '"ATIVA|" + $i.NextRunTime.ToString("dd/MM/yyyy HH:mm") + "|" + $i.LastRunTime.ToString("dd/MM/yyyy HH:mm") + "|" + $i.LastTaskResult } else { "OFF" }')
                out = (r.stdout or "").strip()
            except Exception:
                out = "OFF"
            self.fila.put(("ui", lambda: self._mostrar_status_tarefa(out)))
        threading.Thread(target=consultar, daemon=True).start()

    def _mostrar_status_tarefa(self, out: str):
        if out.startswith("ATIVA"):
            _, prox, ult, res = (out.split("|") + ["", "", ""])[:4]
            ult_txt = "nunca rodou" if ult.startswith("30/11/1999") else f"última {ult} ({'ok' if res == '0' else 'código ' + res})"
            self.lbl_tarefa.config(text=f"Status: ✅ ATIVA — próxima execução {prox} — {ult_txt}", fg=VERDE)
            self.chip_rotina.config(text=f"⏰ Rotina ATIVA • próxima {prox}", fg=VERDE)
        else:
            self.lbl_tarefa.config(text="Status: ⛔ desativada", fg=SUAVE)
            self.chip_rotina.config(text="⏰ Rotina desativada", fg=SUAVE)

    def rodar_rotina_agora(self, dia="hoje"):
        if self._ocupado():
            return
        horarios = self.ent_horarios.get().replace(" ", "")
        d = dt.datetime.now(FUSO) + dt.timedelta(days=1 if dia == "amanha" else 0)
        aviso = "\nHorários de hoje que já passaram ficam para daqui a ~20 min." if dia == "hoje" else ""
        if messagebox.askyesno("Gerar e programar", f"Gerar AUTOMATICAMENTE (TOP 1 do radar, sem revisão) e programar no "
                                                    f"YouTube para {d:%d/%m/%Y} às {horarios.replace(',', ', ')}?{aviso}"):
            self.nb.select(self.aba_criar)
            self.rodar([PYTHON, str(ROOT / "robots" / "auto_diario.py"), "--horarios", horarios, "--dia", dia,
                        "--formato", FORMATOS.get(self.cmb_formato.get(), "longo")],
                       f"Gerando e programando vídeos de {d:%d/%m}…",
                       ao_terminar=lambda c: (self.carregar_historico(),
                                              self.status("Rotina concluída." if c == 0 else "Rotina com falhas — veja o log.")))

    def simular_rotina(self):
        self.rodar([PYTHON, str(ROOT / "robots" / "auto_diario.py"), "--horarios",
                    self.ent_horarios.get().replace(" ", ""), "--simular",
                    "--formato", FORMATOS.get(self.cmb_formato.get(), "longo")], "Simulando a rotina…")

    # ------------------------------------------------------------------ HISTÓRICO
    def _aba_hist(self):
        f = self.aba_hist
        c = self._card(f, "Vídeos e Shorts já publicados", "Duplo clique em qualquer linha abre o vídeo diretamente no YouTube.")
        c.pack(fill="both", expand=True, pady=8)

        # Barra superior de busca e ações rápidas
        barra_topo = ttk.Frame(c, style="Card.TFrame")
        barra_topo.pack(fill="x", pady=(0, 6))

        ttk.Label(barra_topo, text="🔎  Filtrar:", style="Card.TLabel").pack(side="left")
        self.var_filtro_hist = tk.StringVar()
        self.var_filtro_hist.trace_add("write", lambda *_: self.filtrar_historico())
        self.ent_filtro_hist = ttk.Entry(barra_topo, textvariable=self.var_filtro_hist, width=18)
        self.ent_filtro_hist.pack(side="left", padx=4)

        ttk.Label(barra_topo, text="🔃  Ordenar:", style="Card.TLabel").pack(side="left", padx=(10, 2))
        self.cmb_ordem_hist = ttk.Combobox(barra_topo, width=22, state="readonly", values=[
            "Mais Recentes Primeiro",
            "Mais Antigos Primeiro",
            "Título (A → Z)",
            "Título (Z → A)",
            "Apenas Vídeos Longos (16:9)",
            "Apenas Shorts (9:16)",
            "Apenas Cota / Pendentes"
        ])
        self.cmb_ordem_hist.set("Mais Recentes Primeiro")
        self.cmb_ordem_hist.pack(side="left", padx=4)
        self.cmb_ordem_hist.bind("<<ComboboxSelected>>", lambda e: self.aplicar_ordem_combo_historico())

        self.lbl_cont_hist = ttk.Label(barra_topo, text="", style="CardSuave.TLabel")
        self.lbl_cont_hist.pack(side="left", padx=8)

        self.btn_republicar_hist = ttk.Button(barra_topo, text="🔄  Publicar Vídeo Selecionado", style="Verde.TButton", command=self.publicar_video_historico)
        self.btn_republicar_hist.pack(side="right", padx=4)

        self.btn_excluir_hist = ttk.Button(barra_topo, text="🗑️  Excluir Tema", style="Vermelho.TButton", command=self.excluir_tema_historico)
        self.btn_excluir_hist.pack(side="right", padx=4)

        ttk.Button(barra_topo, text="📋  Copiar Link", command=self.copiar_link_historico).pack(side="right", padx=4)
        ttk.Button(barra_topo, text="▶  Abrir no YouTube", command=self.abrir_link_historico).pack(side="right", padx=4)
        ttk.Button(barra_topo, text="↻  Atualizar", command=self.carregar_historico).pack(side="right", padx=4)

        self._coluna_sort_atual = "data"
        self._coluna_sort_desc = True

        self.tree_h = ttk.Treeview(c, columns=("data", "tipo", "tema", "origem", "publica", "link"), show="headings")
        self._nomes_colunas_hist = {
            "data": "Feito em",
            "tipo": "Formato",
            "tema": "Tema / Título",
            "origem": "Origem",
            "publica": "Publicação",
            "link": "Link"
        }
        for col, w in (("data", 130), ("tipo", 100), ("tema", 320), ("origem", 90), ("publica", 160), ("link", 240)):
            t = self._nomes_colunas_hist[col]
            self.tree_h.heading(col, text=t + (" ▼" if col == "data" else ""), command=lambda c_name=col: self._ao_clicar_coluna_hist(c_name))
            self.tree_h.column(col, width=w, anchor="w")
        self.tree_h.pack(fill="both", expand=True, pady=6)
        self.tree_h.bind("<Double-1>", lambda e: self.abrir_link_historico())
        self.tree_h.bind("<Delete>", lambda e: self.excluir_tema_historico())

    def _ao_clicar_coluna_hist(self, col: str):
        """Alterna a ordenação ao clicar no cabeçalho de qualquer coluna do histórico."""
        if getattr(self, "_coluna_sort_atual", "") == col:
            self._coluna_sort_desc = not getattr(self, "_coluna_sort_desc", True)
        else:
            self._coluna_sort_atual = col
            self._coluna_sort_desc = True if col in ("data", "publica") else False

        # Atualiza os títulos das colunas com seta indicadora
        for c_k, c_label in getattr(self, "_nomes_colunas_hist", {}).items():
            seta = (" ▼" if self._coluna_sort_desc else " ▲") if c_k == col else ""
            self.tree_h.heading(c_k, text=c_label + seta)

        # Ordena a lista em memória
        idx_map = {"data": 0, "tipo": 1, "tema": 2, "origem": 3, "publica": 4, "link": 5}
        val_idx = idx_map.get(col, 0)
        
        def chave_sort(item):
            raw = item.get("raw", {})
            if col == "data":
                return str(raw.get("publicadoEm") or raw.get("data") or "")
            return str(item.get("vals", [""])[val_idx]).lower()

        if hasattr(self, "_todos_historico"):
            self._todos_historico.sort(key=chave_sort, reverse=self._coluna_sort_desc)

        self.filtrar_historico()

    def aplicar_ordem_combo_historico(self):
        """Aplica a ordenação selecionada na Combobox."""
        modo = getattr(self, "cmb_ordem_hist", None) and self.cmb_ordem_hist.get()
        if not modo or not hasattr(self, "_todos_historico"):
            return

        if modo == "Mais Recentes Primeiro":
            self._todos_historico.sort(key=lambda x: str(x.get("raw", {}).get("publicadoEm") or x.get("raw", {}).get("data") or ""), reverse=True)
        elif modo == "Mais Antigos Primeiro":
            self._todos_historico.sort(key=lambda x: str(x.get("raw", {}).get("publicadoEm") or x.get("raw", {}).get("data") or ""), reverse=False)
        elif modo == "Título (A → Z)":
            self._todos_historico.sort(key=lambda x: str(x.get("vals", ["", "", ""])[2]).lower(), reverse=False)
        elif modo == "Título (Z → A)":
            self._todos_historico.sort(key=lambda x: str(x.get("vals", ["", "", ""])[2]).lower(), reverse=True)

        self.filtrar_historico()

    def filtrar_historico(self):
        """Filtra e exibe o histórico em tempo real conforme termo de busca e filtro de formato."""
        termo = (self.var_filtro_hist.get() or "").strip().lower()
        modo_combo = getattr(self, "cmb_ordem_hist", None) and self.cmb_ordem_hist.get()
        self.tree_h.delete(*self.tree_h.get_children())
        hist = getattr(self, "_todos_historico", [])
        visiveis = 0

        for h in hist:
            vals = h["vals"]
            raw = h.get("raw", {})
            tipo_txt = str(vals[1])
            status_txt = str(vals[4])
            raw_status = str(raw.get("status", "")).lower()

            # Filtros do combo
            if modo_combo == "Apenas Vídeos Longos (16:9)" and "longo" not in tipo_txt.lower():
                continue
            if modo_combo == "Apenas Shorts (9:16)" and "short" not in tipo_txt.lower():
                continue
            if modo_combo == "Apenas Cota / Pendentes" and not ("cota" in raw_status or "pendente" in raw_status or "erro" in raw_status or "cota" in status_txt.lower()):
                continue

            linha_str = " ".join(str(v).lower() for v in vals)
            if not termo or termo in linha_str:
                self.tree_h.insert("", "end", values=vals)
                visiveis += 1

        total = len(hist)
        self.lbl_cont_hist.config(text=f"{visiveis} de {total} vídeo(s)" if (termo or modo_combo and "Apenas" in modo_combo) else f"{total} vídeo(s) registrado(s)")

    def carregar_historico(self):
        self._todos_historico = []
        raw_hist = ler_json(CONTENT / "historico-temas.json", [])
        for h in reversed(raw_hist):
            vid = h.get("videoId", "")
            origem = {"app": "manual", "radar": "automático", "reserva": "automático (reserva)"}.get(h.get("origem"), h.get("origem", "manual"))
            pub = h.get("publishAt") or h.get("publicadoEm")
            tipo = "📱 Shorts" if h.get("tipo") == "shorts" or "#shorts" in str(h.get("titulo", "")).lower() else "🎬 Longo"
            st_raw = str(h.get("status", "")).lower()
            try:
                futuro = pub and dt.datetime.fromisoformat(pub) > dt.datetime.now(FUSO)
            except Exception:
                futuro = False

            if "cota" in st_raw:
                quando_txt = "⏳ Cota atingida (libera 05:00)"
                link = h.get("url") or "📁 Salvo no PC (pronto p/ enviar)"
            elif "erro" in st_raw or "pendente" in st_raw:
                quando_txt = "⚠️ Pendente de envio"
                link = h.get("url") or "📁 Salvo no PC (pronto p/ enviar)"
            elif pub:
                quando_txt = f"⏰ programado {fmt_data(pub)}" if futuro else f"✅ público {fmt_data(pub)}"
                link = h.get("url") or (f"https://youtu.be/{vid}" if vid else "")
            else:
                quando_txt = "✅ público"
                link = h.get("url") or (f"https://youtu.be/{vid}" if vid else "")
            vals = (fmt_data(h.get("data") or h.get("publicadoEm")), tipo, h.get("tema") or h.get("titulo"), origem, quando_txt, link)
            self._todos_historico.append({"raw": h, "vals": vals})
        self.filtrar_historico()

    def excluir_tema_historico(self):
        """Remove o tema selecionado do histórico local, liberando-o para novas produções."""
        sel = self.tree_h.selection()
        if not sel:
            messagebox.showinfo("Excluir Histórico", "Selecione um vídeo/tema na tabela do histórico para excluir.")
            return
        item_vals = self.tree_h.item(sel[0]).get("values", [])
        if not item_vals:
            return
        data_txt = str(item_vals[0])
        tipo_txt = str(item_vals[1])
        tema_txt = str(item_vals[2])
        link_txt = str(item_vals[5]) if len(item_vals) > 5 else ""

        resp = messagebox.askyesnocancel(
            "Excluir do Histórico",
            f"• Formato: {tipo_txt}\n• Tema/Título: {tema_txt}\n• Data: {data_txt}\n\n"
            "SIM = exclusão COMPLETA do tema: todos os registros dele (longo e Shorts) e a pasta de vídeos no computador.\n"
            "NÃO = remove só este registro da lista.\n"
            "CANCELAR = não faz nada.\n\n"
            "(O vídeo publicado no canal do YouTube NÃO é apagado em nenhum caso.)",
            icon="warning"
        )
        if resp is None:
            return
        completa = bool(resp)

        # Localiza o registro exato correspondente em _todos_historico
        h_rec = None
        for h_obj in getattr(self, "_todos_historico", []):
            if tuple(str(v) for v in h_obj.get("vals", ())) == tuple(str(v) for v in item_vals):
                h_rec = h_obj.get("raw")
                break

        hp = CONTENT / "historico-temas.json"
        hist = ler_json(hp, [])

        def chave_tema(t):
            return re.sub(r"[^a-z0-9]+", "-", pasta_video.slug(str(t or ""))).strip("-")

        tema_alvo = (h_rec or {}).get("tema") or tema_txt
        k_alvo = chave_tema(tema_alvo)
        novo_hist = []
        removidos = 0
        for h in hist:
            if completa:
                if k_alvo and chave_tema(h.get("tema")) == k_alvo:
                    removidos += 1
                    continue
            elif not removidos:
                url_match = link_txt and not link_txt.startswith("📁") and (
                    h.get("url") == link_txt or (h.get("videoId") and h.get("videoId") in link_txt)
                )
                if (h_rec and h == h_rec) or url_match or (not h_rec and (h.get("tema") == tema_txt or h.get("titulo") == tema_txt)):
                    removidos += 1
                    continue
            novo_hist.append(h)
        hp.write_text(json.dumps(novo_hist, ensure_ascii=False, indent=2), encoding="utf-8")

        extra = ""
        if completa and k_alvo:
            apagadas = 0
            for cand in (ROOT / "videos" / k_alvo, ROOT / "videos" / f"{k_alvo}_campanha"):
                if cand.is_dir() and pasta_video._apagar_forcado(cand):
                    apagadas += 1
            for solto in (ROOT / "videos").glob(f"short_{k_alvo}*.mp4"):
                try:
                    solto.unlink()
                    apagadas += 1
                except Exception:
                    pass
            fila = ler_json(CONTENT / "fila-revisao.json", {})
            if chave_tema(fila.get("tema")) == k_alvo:        # a fila de revisão era deste tema: sai junto
                self._limpar_revisao()
            extra = f" e {apagadas} pasta(s)/arquivo(s) do PC"
        self.carregar_historico()
        if hasattr(self, "tree") and self.temas is not None:
            self._carregar_radar(0)                           # o tema liberado pode voltar a aparecer no radar
        self.status(f"🗑️ '{tema_alvo}': {removidos} registro(s) removido(s) do histórico{extra}.")

    def copiar_link_historico(self):
        sel = self.tree_h.selection()
        if not sel:
            messagebox.showinfo("Copiar Link", "Selecione um vídeo no histórico para copiar o link.")
            return
        item_vals = self.tree_h.item(sel[0]).get("values", [])
        if len(item_vals) > 5 and item_vals[5]:
            link = str(item_vals[5])
            self.clipboard_clear()
            self.clipboard_append(link)
            self.status(f"📋 Link copiado para a área de transferência: {link}")
        else:
            messagebox.showinfo("Copiar Link", "Este item não possui link associado.")

    def abrir_link_historico(self):
        sel = self.tree_h.selection()
        if not sel:
            messagebox.showinfo("Abrir Vídeo", "Selecione um vídeo no histórico para abrir.")
            return
        item_vals = self.tree_h.item(sel[0]).get("values", [])
        if len(item_vals) > 5 and item_vals[5] and str(item_vals[5]).startswith("http"):
            webbrowser.open(str(item_vals[5]))
        else:
            messagebox.showinfo("Sem Link", "Este item ainda não possui link no YouTube.\nClique no botão '🔄 Publicar Vídeo Selecionado' para enviá-lo agora.")

    def publicar_video_historico(self):
        """Permite publicar manualmente qualquer vídeo do histórico cujo arquivo ainda exista no computador."""
        if self._ocupado():
            return
        sel = self.tree_h.selection()
        if not sel:
            messagebox.showinfo("Publicar do Histórico", "Selecione um vídeo na tabela do histórico para publicar.")
            return

        item_vals = self.tree_h.item(sel[0]).get("values", [])
        if not item_vals:
            return

        h_rec = None
        for h_obj in getattr(self, "_todos_historico", []):
            if h_obj.get("vals") == tuple(item_vals):
                h_rec = h_obj.get("raw")
                break
        if not h_rec:
            tema_txt = str(item_vals[2])
            for h_obj in getattr(self, "_todos_historico", []):
                if h_obj.get("raw", {}).get("tema") == tema_txt or h_obj.get("raw", {}).get("titulo") == tema_txt:
                    h_rec = h_obj.get("raw")
                    break

        if not h_rec:
            messagebox.showerror("Erro", "Não foi possível localizar os dados deste vídeo no histórico.")
            return

        if h_rec.get("url") and h_rec.get("status") in ("public", "agendado"):
            if not messagebox.askyesno(
                "Vídeo Já Publicado",
                f"Este vídeo já foi publicado no YouTube:\n{h_rec.get('url')}\n\n"
                f"Deseja carregá-lo para enviar novamente ao YouTube como um novo vídeo?"
            ):
                return

        candidatos_arquivo = []
        if h_rec.get("arquivo"):
            candidatos_arquivo.append(Path(h_rec["arquivo"]))
        if h_rec.get("pasta"):
            p = Path(h_rec["pasta"])
            candidatos_arquivo.extend([
                p / "output.mp4",
                p / "shorts.mp4",
                p / "0_documentario_longo_12min.mp4",
                p / "short_parte1.mp4",
                p / "short_parte2.mp4",
                p / "short_parte3.mp4"
            ])
        tema_slug = re.sub(r"[^a-z0-9]+", "-", (h_rec.get("tema") or "").lower()).strip("-")
        if tema_slug:
            candidatos_arquivo.extend([
                ROOT / "videos" / tema_slug / "0_documentario_longo" / "output.mp4",
                ROOT / "videos" / tema_slug / "output.mp4",
                ROOT / "videos" / f"{tema_slug}_campanha" / "0_documentario_longo_12min.mp4",
                ROOT / "videos" / tema_slug / "video_longo" / "output.mp4",
                ROOT / "videos" / tema_slug / "shorts" / "parte_1" / "shorts.mp4",
                ROOT / "videos" / tema_slug / "shorts" / "parte_2" / "shorts.mp4",
                ROOT / "videos" / tema_slug / "shorts" / "parte_3" / "shorts.mp4",
            ])
        candidatos_arquivo.append(CONTENT / "output.mp4")

        arq_video = next((c for c in candidatos_arquivo if c.exists() and c.stat().st_size > 5000), None)
        if not arq_video:
            messagebox.showerror(
                "Arquivo Não Encontrado",
                f"❌ Não encontrei o arquivo de vídeo deste registro no seu computador.\n\n"
                f"Tema: {h_rec.get('tema')}\n"
                f"Título: {h_rec.get('titulo')}\n\n"
                f"O arquivo original pode ter sido removido ou movido."
            )
            return

        thumb_p = Path(h_rec.get("thumbnail") or "")
        if not thumb_p.exists():
            cand_th = arq_video.parent / "youtube-thumbnail.jpg"
            thumb_p = cand_th if cand_th.exists() else (CONTENT / "youtube-thumbnail.jpg")

        tipo = h_rec.get("tipo", "longo")
        item_revisao = {
            "id": h_rec.get("videoId") or f"hist_{dt.datetime.now().strftime('%H%M%S')}",
            "tipo": tipo,
            "tema": h_rec.get("tema", ""),
            "pasta": str(arq_video.parent),
            "nome": h_rec.get("titulo") or f"Vídeo: {h_rec.get('tema')}",
            "arquivo": str(arq_video),
            "thumbnail": str(thumb_p) if thumb_p.exists() else "",
            "titulo": h_rec.get("titulo", ""),
            "descricao": h_rec.get("descricao", ""),
            "tags": h_rec.get("tags", []),
            "duracao": h_rec.get("duracao", 0.0),
            "status": "pendente",
            "url": ""
        }

        self.fila_itens = [item_revisao]
        (CONTENT / "fila-revisao.json").write_text(json.dumps({
            "tipo": "republicacao_historico",
            "tema": h_rec.get("tema", ""),
            "itens": self.fila_itens
        }, ensure_ascii=False, indent=2), encoding="utf-8")

        self.cfg["revisao_tema"] = h_rec.get("tema", "")
        self._salvar_cfg()
        self._carregar_revisao()
        self.nb.select(self.aba_criar)

        messagebox.showinfo(
            "Vídeo Pronto para Publicar",
            f"✅ Vídeo carregado com sucesso!\n\n"
            f"• Título: {item_revisao['titulo']}\n"
            f"• Arquivo: {arq_video.name} ({arq_video.stat().st_size / 1_048_576:.1f} MB)\n\n"
            f"Ele está aberto na seção '3. Revise e aprove'.\n"
            f"Clique no botão verde '✅ Publicar este vídeo' para enviar ao YouTube agora!"
        )

    # ================================================================== limpeza automática
    def _limpeza_periodica(self):
        def trabalho():
            try:
                n = pasta_video.limpar(mostrar=False)
                if n:
                    self.fila.put(("log", f"🗑 Limpeza automática: {n} pasta(s) de vídeo vencida(s) apagada(s).\n"))
            except Exception:
                pass
        threading.Thread(target=trabalho, daemon=True).start()
        self.after(5 * 60 * 1000, self._limpeza_periodica)          # a cada 5 min com o app aberto

    def _garantir_tarefa_limpeza(self):
        """Garante que não existam tarefas de segundo plano indesejadas no Windows."""
        if os.name != "nt":
            return
        self._ps(f'Unregister-ScheduledTask -TaskName "{TAREFA_LIMPEZA}" -Confirm:$false -ErrorAction SilentlyContinue')

    # ================================================================== rodapé (log)
    def _rodape(self):
        r = tk.Frame(self.paned, bg=BG)
        self.paned.add(r, stretch="never", minsize=96, height=230)
        topo = tk.Frame(r, bg=BG)
        topo.pack(fill="x", pady=(6, 0))
        self.btn_parar = ttk.Button(topo, text="⏹  Parar", style="Vermelho.TButton", command=self.parar, state="disabled")
        self.btn_parar.pack(side="right")
        ttk.Button(topo, text="📋  Copiar Log", command=self.copiar_log).pack(side="right", padx=4)
        ttk.Button(topo, text="Limpar Log", command=lambda: self.log.delete("1.0", "end")).pack(side="right", padx=4)
        # Progresso e tempo decorrido SEMPRE visíveis (o cartão de progresso da aba fica fora da tela em monitores menores)
        self.lbl_tempo = tk.Label(topo, text="", bg=BG, fg=SUAVE, font=("Consolas", 10, "bold"))
        self.lbl_tempo.pack(side="right", padx=(4, 8))
        self.lbl_pct_rodape = tk.Label(topo, text="", bg=BG, fg=OURO, font=("Segoe UI", 10, "bold"), width=5)
        self.lbl_pct_rodape.pack(side="right")
        self.barra_rodape = ttk.Progressbar(topo, mode="determinate", maximum=100, length=180)
        self.barra_rodape.pack(side="right", padx=(8, 4))
        self.lbl_status = tk.Label(topo, text="Pronto.", bg=BG, fg=CIANO, font=("Segoe UI", 10, "bold"), anchor="w")
        self.lbl_status.pack(side="left", fill="x", expand=True)
        caixa = tk.Frame(r, bg=BG)
        caixa.pack(fill="both", expand=True, pady=(6, 0))
        self.log = tk.Text(caixa, height=6, bg="#070C1C", fg="#CBD5E1", insertbackground=TXT, font=("Consolas", 9),
                           relief="flat", wrap="word")
        sb = ttk.Scrollbar(caixa, command=self.log.yview)
        self.log.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.log.pack(side="left", fill="both", expand=True)
        for tag, cor in (("ok", VERDE), ("erro", VERMELHO), ("dest", OURO), ("missao", CIANO)):
            self.log.tag_configure(tag, foreground=cor)

    def copiar_log(self):
        txt = self.log.get("1.0", "end").strip()
        if txt:
            self.clipboard_clear()
            self.clipboard_append(txt)
            self.status("📋 Todo o log foi copiado para a área de transferência.")

    # ================================================================== execução
    def _ocupado(self) -> bool:
        """True (e avisa) se já existe uma tarefa rodando. Chamado no INÍCIO de cada ação, antes de limpar
        qualquer coisa: antes, clicar em outro botão durante uma geração apagava a fila de revisão e os
        arquivos que a tarefa em andamento ainda ia usar, e só depois mostrava 'Já tem uma tarefa rodando'."""
        if self.processo and self.processo.poll() is None:
            messagebox.showinfo("Aguarde", "Já tem uma tarefa rodando.\n\nEspere terminar ou clique em ⏹ Parar.")
            return True
        return False

    def rodar(self, cmd, msg: str = "Executando…", extra_env=None, ao_terminar=None, manter_etapas=False) -> bool:
        if self.processo and self.processo.poll() is None:
            messagebox.showinfo("Aguarde", "Já tem uma tarefa rodando.")
            return False
        self.processo = None
        self._parado_pelo_usuario = False
        self._inicio_tarefa = time.time()
        self.status(msg)
        self._escrever(f"\n▶ {msg}\n", "dest")
        if not manter_etapas:
            self.resetar_etapas()
        self._botoes(False)

        def trabalho():
            codigo = -1
            try:
                self.processo = subprocess.Popen(cmd, cwd=ROOT, env=env_utf8(extra_env), stdout=subprocess.PIPE,
                                                 stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace",
                                                 bufsize=1, creationflags=SEM_JANELA)
                for linha in self.processo.stdout:
                    self.fila.put(("log", linha))
                codigo = self.processo.wait()
            except FileNotFoundError as err:
                self.fila.put(("log", f"ERRO: programa não encontrado ({err}). Node e Python estão instalados?\n"))
            except Exception as err:
                self.fila.put(("log", f"ERRO ao executar a tarefa: {err}\n"))
            finally:
                self.fila.put(("fim", (codigo, ao_terminar)))

        threading.Thread(target=trabalho, daemon=True).start()
        return True

    def _botoes_de_acao(self):
        nomes = ("btn_analisar", "btn_pesquisar_nicho", "btn_gerar", "btn_gerar_shorts", "btn_gerar_campanha",
                 "btn_auto_urgente", "btn_excluir_tema", "btn_republicar_hist", "btn_excluir_hist")
        return [getattr(self, n) for n in nomes if hasattr(self, n)]

    def _botoes(self, ativo):
        """Durante uma tarefa TODOS os botões que iniciam outra tarefa ficam desativados (antes só 4 ficavam)."""
        estado = "normal" if ativo else "disabled"
        for b in self._botoes_de_acao():
            try:
                b.config(state=estado)
            except Exception:
                pass
        revisao = [getattr(self, n) for n in ("btn_aprovar", "btn_aprovar_todos", "btn_refazer", "btn_descartar")
                   if hasattr(self, n)]
        if not ativo:
            for b in revisao:
                b.config(state="disabled")
        elif self.fila_itens:
            item = self._item_atual() or {}
            publicado = item.get("status") == "publicado" and item.get("url")
            self.btn_aprovar.config(state="disabled" if publicado else "normal")
            self.btn_aprovar_todos.config(state="normal" if any(it.get("status") != "publicado" for it in self.fila_itens) else "disabled")
            self.btn_refazer.config(state="normal")
            self.btn_descartar.config(state="normal")
        self.btn_parar.config(state="disabled" if ativo else "normal")

    def _tique_relogio(self):
        """Tempo decorrido da tarefa atual, ao lado da barra do rodapé."""
        try:
            if self._inicio_tarefa and self.processo is not None:
                seg = int(time.time() - self._inicio_tarefa)
                self.lbl_tempo.config(text=f"⏱ {seg // 3600:d}:{seg % 3600 // 60:02d}:{seg % 60:02d}", fg=OURO)
        except Exception:
            pass
        self.after(1000, self._tique_relogio)

    def parar(self):
        if self.processo and self.processo.poll() is None:
            self._parado_pelo_usuario = True
            self.fila_pendente_upload = []
            if os.name == "nt":                            # mata também os filhos (node -> python -> ffmpeg)
                subprocess.run(["taskkill", "/PID", str(self.processo.pid), "/T", "/F"], capture_output=True,
                               creationflags=SEM_JANELA)
            else:
                self.processo.kill()
            try:
                self._escrever("\n⛔ Interrompido pelo usuário.\n", "erro")
            except Exception:
                pass

    def ao_fechar(self):
        """Encerra a aplicação e garante que absolutamente nada continue rodando em segundo plano."""
        try:
            self.parar()
        except Exception:
            pass
        if os.name == "nt":
            try:
                # Mata instâncias remanescentes de renderizadores ou players
                subprocess.run(["taskkill", "/F", "/IM", "ffmpeg-win-x86_64-v9.0.2.exe"],
                               capture_output=True, creationflags=SEM_JANELA)
                subprocess.run(["taskkill", "/F", "/IM", "ffmpeg.exe"],
                               capture_output=True, creationflags=SEM_JANELA)
                subprocess.run(["taskkill", "/F", "/IM", "ffplay.exe"],
                               capture_output=True, creationflags=SEM_JANELA)
                # Garante que nenhuma tarefa invasiva fique no Agendador de Tarefas do Windows
                self._ps(f'Unregister-ScheduledTask -TaskName "{TAREFA_LIMPEZA}" -Confirm:$false -ErrorAction SilentlyContinue')
            except Exception:
                pass
        try:
            self.destroy()
        except Exception:
            pass
        os._exit(0)

    def _bombear(self):
        try:
            for _ in range(250):                          # no máx. 250 linhas por ciclo: a janela nunca congela
                tipo, dado = self.fila.get_nowait()
                if tipo == "log":
                    try:
                        self._analisar_linha(dado)
                    except Exception:
                        pass                              # uma linha estranha no log nunca derruba a interface
                    if "Upload:" in dado and not re.search(r"Upload: \d*[05]% ", dado):
                        continue
                    if re.search(r"Rendering Scene \d+/\d+ \(\d+%\)", dado):
                        continue                          # o progresso já aparece na barra; não enche o log
                    tag = ("erro" if re.search(r"ERRO|Error|Traceback|falhou|❌", dado) else
                           "ok" if ("🎉" in dado or "✅" in dado) else "missao" if "[roteiro]" in dado else None)
                    self._escrever(dado, tag)
                elif tipo == "ui":
                    try:
                        dado()
                    except Exception:
                        pass
                else:
                    codigo, cb = dado
                    self.processo = None
                    if self._inicio_tarefa:
                        seg = int(time.time() - self._inicio_tarefa)
                        self.lbl_tempo.config(text=f"⏱ {seg // 3600:d}:{seg % 3600 // 60:02d}:{seg % 60:02d}", fg=SUAVE)
                        self._escrever(f"⏱ Tempo total da tarefa: {seg // 60} min {seg % 60} s\n", "dest")
                    self._botoes(True)
                    try:
                        if cb:
                            cb(codigo)
                        else:
                            self.status("Concluído." if codigo == 0 else
                                        "⛔ Interrompido." if self._parado_pelo_usuario else f"Terminou com erro (código {codigo}).")
                    except Exception as err:
                        self._escrever(f"ERRO ao finalizar a tarefa na interface: {err}\n", "erro")
                        self.status("⚠ A tarefa terminou, mas a tela não conseguiu atualizar. Veja o log.")
        except queue.Empty:
            pass
        self.after(60, self._bombear)

    def _atualizar_checklist(self, chave: str, status: str = "andamento"):
        if not hasattr(self, "lbl_checklist") or chave not in self.lbl_checklist:
            return
        desc = self.lbl_checklist[chave].cget("text")
        texto_limpo = re.sub(r"^[⏳🔄✅]\s*", "", desc)
        if status == "ok":
            self.lbl_checklist[chave].config(text=f"✅ {texto_limpo}", fg=VERDE)
        elif status == "andamento":
            self.lbl_checklist[chave].config(text=f"🔄 {texto_limpo}", fg=OURO)
        else:
            self.lbl_checklist[chave].config(text=f"⏳ {texto_limpo}", fg=SUAVE)

    def resetar_etapas(self):
        self.etapa_atual = None
        self.video_atual_num = 1
        self.video_total_num = 1
        self.video_nome_atual = ""
        self._atualizar_progresso(0.0, detalhe="Aguardando início…", fase_prefixo="Progresso Geral:")
        for k, nome, _ in ETAPAS:
            self.lbl_etapas[k].config(text=f"⏳ {nome}", fg=SUAVE)
        if hasattr(self, "lbl_checklist"):
            for k in self.lbl_checklist:
                self._atualizar_checklist(k, "aguardando")

    def resetar_etapas_subvideo(self, num_video: int, total_videos: int, nome_video: str):
        self.video_atual_num = num_video
        self.video_total_num = total_videos
        self.video_nome_atual = nome_video
        self.etapa_atual = None
        for k, nome, _ in ETAPAS:
            if k not in ("upload", "fim"):
                self.lbl_etapas[k].config(text=f"⏳ {nome}", fg=SUAVE)
        if hasattr(self, "lbl_checklist"):
            chaves = ["chk_longo", "chk_s1", "chk_s2", "chk_s3"]
            for idx, chk in enumerate(chaves):
                if idx + 1 < num_video:
                    self._atualizar_checklist(chk, "ok")
                elif idx + 1 == num_video:
                    self._atualizar_checklist(chk, "andamento")
                else:
                    self._atualizar_checklist(chk, "aguardando")
        pct_base = ((num_video - 1) / total_videos) * 75.0 if total_videos >= 4 else ((num_video - 1) / total_videos) * 100.0
        self._atualizar_progresso(pct_base, detalhe=f"Iniciando {nome_video}…", fase_prefixo=f"Vídeo {num_video}/{total_videos}: {nome_video}")

    def _atualizar_progresso(self, pct: float, detalhe: str = "", fase_prefixo: str = ""):
        pct = max(0.0, min(100.0, float(pct)))
        self.barra["value"] = pct
        if hasattr(self, "barra_rodape"):
            self.barra_rodape["value"] = pct
            self.lbl_pct_rodape.config(text=f"{int(round(pct))}%" if pct > 0 else "")
        if hasattr(self, "lbl_porcentagem"):
            self.lbl_porcentagem.config(text=f"{int(round(pct))}%")
        if fase_prefixo and hasattr(self, "lbl_fase_geral"):
            self.lbl_fase_geral.config(text=fase_prefixo)
        if detalhe and hasattr(self, "lbl_detalhe"):
            self.lbl_detalhe.config(text=detalhe)

    def _marcar(self, chave_, sub_pct: float = None):
        ordem = [k for k, _, _ in ETAPAS]
        if chave_ not in ordem:
            return
        idx = ordem.index(chave_)
        for i, (k, nome, _) in enumerate(ETAPAS):
            if i < idx:
                self.lbl_etapas[k].config(text=f"✅ {nome}", fg=VERDE)
            elif i == idx:
                final = k in ("fim", "revisao")
                self.lbl_etapas[k].config(text=("✅ " if final else "🔄 ") + nome, fg=VERDE if final else OURO)
            else:
                self.lbl_etapas[k].config(text=f"⏳ {nome}", fg=SUAVE)
        self.etapa_atual = chave_

        peso_base = PESOS_ETAPAS.get(chave_, 10.0)
        if sub_pct is not None:
            proximo_peso = 100.0
            if idx + 1 < len(ordem):
                proximo_peso = PESOS_ETAPAS.get(ordem[idx + 1], peso_base + 15.0)
            sub_ratio = max(0.0, min(1.0, sub_pct / 100.0))
            subvideo_pct = peso_base + sub_ratio * (proximo_peso - peso_base)
        else:
            subvideo_pct = peso_base

        v_num = getattr(self, "video_atual_num", 1)
        v_tot = getattr(self, "video_total_num", 1)
        if v_tot > 1:
            global_pct = ((v_num - 1) * 100.0 + subvideo_pct) / v_tot
        else:
            global_pct = subvideo_pct

        v_nome = getattr(self, "video_nome_atual", "")
        fase_txt = f"Vídeo {v_num}/{v_tot}: {v_nome}" if (v_tot > 1 and v_nome) else "Progresso Geral:"
        self._atualizar_progresso(global_pct, fase_prefixo=fase_txt)

    def _analisar_linha(self, linha):
        # 1. Detecta mudança de vídeo em campanha ou trilogia
        m_camp = re.search(r"\[campanha\] \[(\d+)/(\d+)\] GERANDO (.+)", linha)
        if m_camp:
            v_num, v_tot, v_desc = int(m_camp.group(1)), int(m_camp.group(2)), m_camp.group(3).strip()
            self.resetar_etapas_subvideo(v_num, v_tot, v_desc)
            return

        m_tril = re.search(r"Roteiro Trilogia Parte (\d+)|SHORT.*\(Parte (\d+) de (\d+)\)", linha)
        if m_tril:
            p_num = int(m_tril.group(1) or m_tril.group(2))
            v_tot = int(m_tril.group(3)) if m_tril.group(3) else 3
            self.resetar_etapas_subvideo(p_num, v_tot, f"Short Parte {p_num}")

        # 2. Busca e download de imagens (prioridade máxima para nunca confundir com render!)
        m = re.search(r"Querying .*with: [\"']?([^\"'\n]+)[\"']?", linha)
        if m:
            self._marcar("imagens")
            self.lbl_detalhe.config(text=f"Buscando imagens autênticas: {m.group(1).strip()}")
            return

        m = re.search(r"\[image-robot\] \[(\d+)\]\[(\d+)\] (.+)", linha)
        if m:
            self._marcar("imagens")
            self.lbl_detalhe.config(text=f"Baixando imagem cena {int(m.group(1))+1}...")
            return

        m = re.search(r"Baixando fotos seguras \((\d+) cenas\)", linha)
        if m:
            self._marcar("imagens")
            self.lbl_detalhe.config(text=f"Baixando fotos autênticas para {m.group(1)} cenas...")
            return

        if "[image-robot]" in linha or "baixar_imagens" in linha or "search_and_download" in linha:
            self._marcar("imagens")
            self.lbl_detalhe.config(text="Pesquisando e validando imagens autênticas…")
            return

        # 3. Avatar 3D e Arte Visual (vem antes de render)
        if "Animando avatar falante" in linha or "avatar_falando" in linha or "avatar-neural" in linha or "avatar_falante" in linha:
            self._marcar("arte")
            self.lbl_detalhe.config(text="Animando apresentador 3D com sincronia labial…")
            return

        if "Image converted" in linha or "Sentence created" in linha or "thumbnail created" in linha:
            self._marcar("arte")
            self.lbl_detalhe.config(text="Preparando cartões visuais e thumbnail…")
            return

        # 4. Renderização (somente quando começa a renderizar frames ou cenas de fato)
        m = re.search(r"Progresso da renderiza[çc][ãa]o vertical: (\d+)%|\[shorts\] renderizando (\d+)%", linha, re.IGNORECASE)
        if m:
            pct_render = float(m.group(1) or m.group(2))
            self._marcar("render", sub_pct=pct_render)
            self.lbl_detalhe.config(text=f"Renderizando frames do vídeo: {int(pct_render)}%")
            return

        m = re.search(r"Rendering Scene (\d+)/(\d+)", linha, re.IGNORECASE)
        if m:
            s_cur, s_tot = int(m.group(1)), int(m.group(2))
            pct_cena = (s_cur / s_tot) * 100.0
            self._marcar("render", sub_pct=pct_cena)
            self.lbl_detalhe.config(text=f"Renderizando cena {s_cur} de {s_tot}")
            return

        if "Renderizando vídeo vertical" in linha or "Renderizando frames" in linha or "Starting Free Headless Renderer" in linha:
            self._marcar("render")
            self.lbl_detalhe.config(text="Iniciando renderização de vídeo 1080p…")
            return

        # 5. Narração Neural
        # Só linhas de geração da voz. A linha de muxagem ("Muxing final video, voiceovers, ...") tem a
        # palavra "voiceovers" e antes puxava a barra de volta para a etapa de narração durante a renderização.
        if (("Gerando narração neural" in linha or "Generating free neural" in linha
                or re.search(r"Neural (outro )?voiceover generated", linha))
                and "Muxing" not in linha):
            self._marcar("voz")
            self.lbl_detalhe.config(text="Sintetizando narração neural acelerada…")
            return

        # 6. Roteiro e Ganchos
        m = re.search(r"\[roteiro\] \[(MISSÃO \d+[^\]]*)\]|Roteiro.*em (\d+) blocos", linha)
        if m:
            self._marcar("roteiro")
            info_rot = m.group(1) if m.group(1) else f"Roteiro estruturado em {m.group(2)} blocos"
            self.lbl_detalhe.config(text=f"Roteiro: {info_rot}")
            return

        # 7. Pesquisa & Tema
        if "[text-robot] Fetching" in linha or "buscar_resumo" in linha:
            self._marcar("tema")
            self.lbl_detalhe.config(text="Buscando artigo e fatos na Wikipédia…")
            return

        # 8. Áudio e Trilha
        if ("Soundtrack" in linha or "Muxing" in linha or "Muxando" in linha or "Adicionando trilha" in linha
                or "Trilha de narração" in linha):
            self._marcar("audio")
            self.lbl_detalhe.config(text="Mixando áudio, trilha sonora e efeitos…")
            return

        # 9. Conclusão de geração de vídeos
        if "TODOS OS 4 VÍDEOS FORAM GERADOS COM SUCESSO" in linha:
            self._atualizar_checklist("chk_longo", "ok")
            self._atualizar_checklist("chk_s1", "ok")
            self._atualizar_checklist("chk_s2", "ok")
            self._atualizar_checklist("chk_s3", "ok")
            self._atualizar_progresso(75.0, detalhe="✅ Todos os 4 vídeos gerados com sucesso! Iniciando publicação sequencial...", fase_prefixo="Geração Concluída (4/4)")
            return

        if any(term in linha for term in ("CAMPANHA COMPLETA GERADA", "TRILOGIA DE SHORTS CONCLUÍDA",
                                          "Vídeo Longo de 12+ min salvo", "VÍDEO VERTICAL SHORTS PRONTO", "Metadados gerados")):
            self._marcar("revisao")
            self.lbl_detalhe.config(text="✅ Vídeo pronto! Aguardando aprovação…")
            return

        # 10. Upload e Publicação no YouTube
        if "REVISANDO SE TODOS OS VÍDEOS FORAM PUBLICADOS" in linha:
            self._atualizar_checklist("chk_pub", "ok")
            self._atualizar_checklist("chk_conf", "andamento")
            self._atualizar_progresso(98.0, detalhe="Revisando se todos os 4 vídeos foram publicados no YouTube…", fase_prefixo="Revisão Final")
            return

        if "CONFIRMAÇÃO: TODOS OS 4 VÍDEOS FORAM PUBLICADOS" in linha:
            self._atualizar_checklist("chk_pub", "ok")
            self._atualizar_checklist("chk_conf", "ok")
            self._marcar("fim")
            self._atualizar_progresso(100.0, detalhe="🎉 Todos os 4 vídeos confirmados e publicados com sucesso!", fase_prefixo="100% Concluído")
            return

        m_pub_start = re.search(r"\[campanha\] 🚀 Publicando (.+) no YouTube", linha)
        if m_pub_start:
            nome_alvo = m_pub_start.group(1).strip()
            self._atualizar_checklist("chk_pub", "andamento")
            pct_alvo = 78.0 if "longo" in nome_alvo.lower() else 84.0 if "parte 1" in nome_alvo.lower() else 90.0 if "parte 2" in nome_alvo.lower() else 94.0
            self._atualizar_progresso(pct_alvo, detalhe=f"Enviando ao YouTube: {nome_alvo}…", fase_prefixo=f"Publicando {nome_alvo}")
            for k in ("tema", "roteiro", "imagens", "voz", "arte", "render", "audio", "revisao"):
                nome_etapa = next(n for c, n, _ in ETAPAS if c == k)
                self.lbl_etapas[k].config(text=f"✅ {nome_etapa}", fg=VERDE)
            self.lbl_etapas["upload"].config(text="🔄 9. Envio ao YouTube", fg=OURO)
            return

        m_pub_url = re.search(r"\[campanha\] 🌐 URL do (.+) publicado no YouTube: (https?://\S+)", linha)
        if m_pub_url:
            nome_pub, url_pub = m_pub_url.group(1).strip(), m_pub_url.group(2).strip()
            self._carregar_revisao()
            self.lbl_etapas["upload"].config(text="✅ 9. Envio ao YouTube", fg=VERDE)
            self.lbl_etapas["fim"].config(text="✅ 10. Publicado com link", fg=VERDE)
            self.status(f"🚀 {nome_pub} publicado: {url_pub}")
            self.lbl_detalhe.config(text=f"Publicado no YouTube: {url_pub}")
            return

        m = re.search(r"Upload: (\d+)%", linha)
        if m:
            pct_up = float(m.group(1))
            self._marcar("upload", sub_pct=pct_up)
            self.lbl_detalhe.config(text=f"Enviando ao YouTube: {int(pct_up)}%")
            return

        if "VÍDEO PUBLICADO NO YOUTUBE" in linha or "SHORT PUBLICADO" in linha:
            self._marcar("fim")
            self.lbl_detalhe.config(text="🎉 Vídeo publicado com sucesso!")
            return

    def _escrever(self, texto, tag=None):
        self.log.insert("end", texto, tag)
        try:
            linhas = int(self.log.index("end-1c").split(".")[0])
            if linhas > 6000:
                self.log.delete("1.0", f"{linhas - 5000}.0")
        except Exception:
            pass
        self.log.see("end")

    def status(self, texto):
        self.lbl_status.config(text=texto)

    def _salvar_cfg(self):
        CONTENT.mkdir(exist_ok=True)
        CONFIG.write_text(json.dumps(self.cfg, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    App().mainloop()
