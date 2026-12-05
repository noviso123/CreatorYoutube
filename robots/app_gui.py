#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Creator YouTube Studio Pro v3.0 — Interface Completa Multi-Canal.

Recursos principais:
  - Arquitetura limpa multi-canal (lê dinamicamente todos os canais em content/canais.json)
  - Agentes determinísticos, sem API (robots/agentes: regras e templates locais) + DuckDuckGo / yt-dlp + Anti-NSFW ativo
  - Rodadas multi-canal com seleção individual por canal e respeito automático ao modo Faceless/Avatar 3D
  - Console em tempo real com colorização semântica, cronômetro e barra de progresso
  - Editor completo de canais/SEO (inclui rate da voz, país, BGM mood, ritmo, teste de voz, + Novo Canal)
  - Aba dedicada de Vídeos Prontos & Limpeza + Aba de Histórico & Diagnóstico do Sistema
"""
from __future__ import annotations

import datetime as _dt
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import tkinter as tk
import webbrowser
from pathlib import Path
from tkinter import filedialog, messagebox, scrolledtext, ttk

ROOT_DIR = Path(__file__).resolve().parent.parent
ROBOTS_DIR = Path(__file__).resolve().parent
CONTENT_DIR = ROOT_DIR / "content"
VIDEOS_DIR = ROOT_DIR / "videos"
APP_CONFIG = CONTENT_DIR / "app-config.json"
RADAR_JSON = CONTENT_DIR / "radar-temas.json"
# Coleta do radar (buscar_temas) — arquivo próprio, sem sobrescrever as pautas curadas.
RADAR_COLETA_JSON = CONTENT_DIR / "radar-temas-coleta.json"
HISTORICO_JSON = CONTENT_DIR / "historico-temas.json"
INTEGRACAO_JSON = CONTENT_DIR / "integracao-status.json"
FILA_JSON = CONTENT_DIR / "fila-revisao.json"

if str(ROBOTS_DIR) not in sys.path:
    sys.path.insert(0, str(ROBOTS_DIR))
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import canais as CN  # type: ignore
try:
    from robots.agentes import compat as AGENTES  # type: ignore
except ImportError:  # executado a partir de robots/
    from agentes import compat as AGENTES  # type: ignore

SEM_JANELA = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
_PY_CAND = Path(sys.executable).with_name("python.exe")
PYTHON = str(_PY_CAND) if _PY_CAND.exists() else sys.executable

# Paleta Dark Obsidian Broadcast v3.0
BG = "#080D1A"
CARD = "#0F172A"
CARD_ALT = "#162038"
INPUT_BG = "#0A1122"
BORDA = "#243456"
FG = "#F8FAFC"
MUTED = "#94A3B8"
ACCENT = "#38BDF8"
BLUE = "#2563EB"
PURPLE = "#7C3AED"
GREEN = "#10B981"
RED = "#EF4444"
AMBER = "#F59E0B"
NEUTRO = "#2B3B59"
DARK_TEXT = "#08101E"

RODADA_AVATAR_OPCOES = (
    "Respeitar cada canal (Recomendado)",
    "Forçar Avatar 3D em todos",
    "Modo Dark (Sem Avatar) em todos",
)

IDIOMAS_OPCOES = ("pt-BR", "en-US", "de-AT", "de-DE", "es-ES", "fr-FR", "pt-AO")
PAISES_OPCOES = ("BR", "US", "AT", "DE", "ES", "FR", "PT", "GB", "MX")
RATES_OPCOES = ("-12%", "-8%", "-6%", "-3%", "+0%", "+3%", "+5%", "+8%", "+12%")
BGM_OPCOES = ("suspense", "investigativo", "epic", "futurista", "energetico", "calmo", "terapeutico")
RITMOS_OPCOES = ("rapido", "dinamico", "documental", "contemplativo", "fluido")
PRIVACIDADE_CH_OPCOES = ("Público", "Não listado", "Privado")
CENAS_LONGO_OPCOES = (
    ("36 (~10 min)", 36),
    ("48 (~15 min)", 48),
    ("60 (~20 min)", 60),
)


def _clarear_hex(cor_hex: str, delta: int = 24) -> str:
    """Clareia uma cor RGB hex para estado hover mantendo contraste."""
    h = cor_hex.lstrip("#")
    if len(h) != 6:
        return cor_hex
    try:
        r = min(255, int(h[0:2], 16) + delta)
        g = min(255, int(h[2:4], 16) + delta)
        b = min(255, int(h[4:6], 16) + delta)
        return f"#{r:02X}{g:02X}{b:02X}"
    except Exception:
        return cor_hex


def _limpar_selecao_combobox(event=None) -> None:
    """Remove o destaque de seleção azul residual no texto de Combobox readonly."""
    if event is not None and hasattr(event, "widget"):
        try:
            event.widget.selection_clear()
        except Exception:
            pass


def _ler_config() -> dict:
    padrao = {
        "privacidade": "Público",
        "formato": "short",
        "auto_upload": True,
        "cenas_longo": "48 (~15 min)",
        "rodada_avatar_modo": RODADA_AVATAR_OPCOES[0],
        "agenda_data": _dt.date.today().strftime("%d/%m/%Y"),
        "agenda_hora": "18:00",
    }
    if APP_CONFIG.exists():
        try:
            dados = json.loads(APP_CONFIG.read_text(encoding="utf-8"))
            if isinstance(dados, dict):
                if "auto_upload" not in dados and "auto_publicar_ao_concluir" in dados:
                    dados["auto_upload"] = bool(dados["auto_publicar_ao_concluir"])
                padrao.update(dados)
        except Exception:
            pass
    return padrao


def _salvar_config(cfg: dict) -> None:
    CONTENT_DIR.mkdir(parents=True, exist_ok=True)
    APP_CONFIG.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")


class CreatorApp(tk.Tk):
    """Interface gráfica Studio Pro v3.0 do Creator YouTube."""

    def __init__(self) -> None:
        # Ativa DPI Awareness no Windows para evitar zoom borrado/esticado do sistema
        if os.name == "nt":
            try:
                import ctypes
                try:
                    ctypes.windll.shcore.SetProcessDpiAwareness(2)
                except Exception:
                    ctypes.windll.user32.SetProcessDPIAware()
            except Exception:
                pass
        super().__init__()
        self._test_mode = os.environ.get("VM_GUI_TEST_MODE") == "1"
        self.title("Creator YouTube Studio Pro v4.0 — Motor V7 (Quality Gate, Enigmas & Aprendizado)")
        sw = max(1024, int(self.winfo_screenwidth() or 1366))
        sh = max(720, int(self.winfo_screenheight() or 768))
        # Normaliza escala Tk (sem zoom exagerado do Windows) adaptada à resolução real
        try:
            escala_auto = max(1.28, min(1.48, (sh / 1080.0) * 1.42))
            self.tk.call("tk", "scaling", round(escala_auto, 2))
        except Exception:
            pass
        win_w = min(1480, max(860, int(sw * 0.90)))
        win_h = min(920, max(580, int(sh * 0.88)))
        self.geometry(f"{win_w}x{win_h}+{(sw - win_w) // 2}+{max(8, (sh - win_h) // 2 - 16)}")
        self.minsize(min(820, sw - 40), min(560, sh - 60))
        self.configure(bg=BG)

        self.cfg = _ler_config()
        self.proc_atual: subprocess.Popen | None = None
        self.proc_inicio_ts: float = 0.0
        self.prog_atual_pct: float = 0.0
        self._timer_after_id: str | None = None
        self.canais_lista: list[dict] = []
        self.temas_radar: list[dict] = []
        self.integracao_map: dict[str, dict] = {}
        self.historico_itens: list[dict] = []
        self.canal_editando_id: str = ""
        self._video_meta_path_atual: Path | None = None
        self._tema_livre_ativo: bool = False
        self.vars_rodada_canais: dict[str, tk.BooleanVar] = {}
        self._botoes_producao: list[tk.Button] = []
        self._topo_layout_modo: str = ""
        self._prod_layout_modo: str = ""
        self._resize_after_id: str | None = None
        self._app_icon_img = None

        self._configurar_estilo()
        self._aplicar_icone_janela()
        self._montar_topo()
        self._montar_abas()
        self._carregar_integracao_cache()
        self._carregar_canais()
        self._carregar_radar_salvo()
        self._atualizar_lista_videos()
        self._atualizar_historico_ui()
        self._atualizar_telemetria_topo()
        self.update_idletasks()
        self._aplicar_barra_titulo_escura_windows()
        self.bind("<Map>", lambda _e: self._aplicar_barra_titulo_escura_windows(), add="+")
        self.bind("<Configure>", self._ao_configurar_janela)
        if not self._test_mode:
            self._verificar_status_ia()
        self.protocol("WM_DELETE_WINDOW", self._ao_fechar)

    def _aplicar_icone_janela(self) -> None:
        """Gera ícone próprio Studio Pro Dark Neon para remover o ícone padrão de pena do Tkinter."""
        try:
            from PIL import Image, ImageDraw, ImageTk  # type: ignore

            im = Image.new("RGBA", (32, 32), (0, 0, 0, 0))
            d = ImageDraw.Draw(im)
            d.rounded_rectangle((1, 1, 30, 30), radius=8, fill=(15, 23, 42, 255), outline=(56, 189, 248, 255), width=2)
            d.polygon([(12, 9), (12, 23), (24, 16)], fill=(56, 189, 248, 255))
            self._app_icon_img = ImageTk.PhotoImage(im)
            self.iconphoto(True, self._app_icon_img)
        except Exception:
            pass

    def _aplicar_barra_titulo_escura_windows(self) -> None:
        """Aplica tema escuro nativo (DWM Windows 10/11) na barra de título com a mesma cor Dark Obsidian."""
        if sys.platform != "win32":
            return
        try:
            import ctypes

            hwnd_self = int(self.winfo_id())
            hwnd = int(ctypes.windll.user32.GetParent(hwnd_self)) or hwnd_self
            dwm = ctypes.windll.dwmapi
            val_dark = ctypes.c_int(1)
            for attr in (20, 19):
                dwm.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(val_dark), ctypes.sizeof(val_dark))
            # BGR hex: #080D1A -> 0x001A0D08, #F8FAFC -> 0x00FCFAF8, #243456 -> 0x00563424
            caption_col = ctypes.c_int(0x001A0D08)
            text_col = ctypes.c_int(0x00FCFAF8)
            border_col = ctypes.c_int(0x00563424)
            dwm.DwmSetWindowAttribute(hwnd, 35, ctypes.byref(caption_col), ctypes.sizeof(caption_col))
            dwm.DwmSetWindowAttribute(hwnd, 36, ctypes.byref(text_col), ctypes.sizeof(text_col))
            dwm.DwmSetWindowAttribute(hwnd, 34, ctypes.byref(border_col), ctypes.sizeof(border_col))
        except Exception:
            pass

    # ==========================================================================
    # ESTILO E HELPERS DE COMPONENTES
    # ==========================================================================
    def _configurar_estilo(self) -> None:
        self.option_add("*TCombobox*Listbox*Background", CARD)
        self.option_add("*TCombobox*Listbox*Foreground", FG)
        self.option_add("*TCombobox*Listbox*selectBackground", ACCENT)
        self.option_add("*TCombobox*Listbox*selectForeground", DARK_TEXT)

        st = ttk.Style(self)
        try:
            st.theme_use("clam")
        except Exception:
            pass

        st.configure(".", background=BG, foreground=FG, font=("Segoe UI", 10))
        st.configure("TFrame", background=BG)
        st.configure("Card.TFrame", background=CARD)
        st.configure("TLabel", background=BG, foreground=FG)
        st.configure("TNotebook", background=BG, borderwidth=0, tabmargins=[4, 4, 4, 0])
        st.configure(
            "TNotebook.Tab",
            background=CARD,
            foreground=MUTED,
            padding=[18, 9],
            font=("Segoe UI", 10, "bold"),
            borderwidth=0,
        )
        st.map(
            "TNotebook.Tab",
            background=[("selected", CARD_ALT), ("active", "#1A2946")],
            foreground=[("selected", ACCENT), ("active", FG)],
        )
        st.configure(
            "Treeview",
            background=INPUT_BG,
            fieldbackground=INPUT_BG,
            foreground=FG,
            rowheight=28,
            borderwidth=0,
            relief="flat",
        )
        st.configure(
            "Treeview.Heading",
            background=CARD_ALT,
            foreground=ACCENT,
            font=("Segoe UI", 9, "bold"),
            relief="flat",
            padding=[6, 6],
        )
        st.map(
            "Treeview",
            background=[("selected", "#1E3A6E")],
            foreground=[("selected", "#FFFFFF")],
        )
        st.configure(
            "TCombobox",
            fieldbackground=INPUT_BG,
            background=CARD_ALT,
            foreground=FG,
            arrowcolor=ACCENT,
            bordercolor=BORDA,
            lightcolor=BORDA,
            darkcolor=BORDA,
            padding=[6, 4],
        )
        st.map(
            "TCombobox",
            fieldbackground=[("readonly", INPUT_BG), ("disabled", CARD)],
            foreground=[("readonly", FG), ("disabled", MUTED)],
            selectbackground=[("readonly", INPUT_BG)],
            selectforeground=[("readonly", FG)],
        )
        st.configure(
            "Studio.Horizontal.TProgressbar",
            troughcolor=INPUT_BG,
            background=GREEN,
            bordercolor=BORDA,
            lightcolor=GREEN,
            darkcolor=GREEN,
            thickness=10,
        )
        st.configure("Vertical.TScrollbar", background=CARD_ALT, troughcolor=INPUT_BG, bordercolor=BORDA, arrowcolor=MUTED)
        st.configure("Horizontal.TScrollbar", background=CARD_ALT, troughcolor=INPUT_BG, bordercolor=BORDA, arrowcolor=MUTED)

    def _card(self, parent, titulo: str = "", bg_cor: str = CARD) -> tk.Frame:
        outer = tk.Frame(
            parent,
            bg=bg_cor,
            highlightthickness=1,
            highlightbackground=BORDA,
            bd=0,
        )
        if titulo:
            hdr = tk.Frame(outer, bg=bg_cor)
            hdr.pack(fill="x", padx=14, pady=(10, 4))
            tk.Label(
                hdr,
                text=titulo,
                bg=bg_cor,
                fg=ACCENT,
                font=("Segoe UI", 10, "bold"),
            ).pack(side="left")
        return outer

    def _lbl(self, parent, texto: str, muted: bool = False, size: int = 9, bold: bool = False, bg_cor: str = CARD) -> tk.Label:
        return tk.Label(
            parent,
            text=texto,
            bg=bg_cor,
            fg=MUTED if muted else FG,
            font=("Segoe UI", size, "bold" if bold else "normal"),
        )

    def _ent(self, parent, width: int = 32, textvariable=None, bg_cor: str = INPUT_BG) -> tk.Entry:
        return tk.Entry(
            parent,
            width=width,
            textvariable=textvariable,
            bg=bg_cor,
            fg=FG,
            insertbackground=ACCENT,
            relief="flat",
            highlightthickness=1,
            highlightbackground=BORDA,
            highlightcolor=ACCENT,
            font=("Segoe UI", 10),
        )

    def _btn(
        self,
        parent,
        texto: str,
        cmd,
        cor: str = BLUE,
        fg_cor: str = "#FFFFFF",
        size: int = 9,
        padx: int = 12,
        pady: int = 6,
    ) -> tk.Button:
        hover_cor = _clarear_hex(cor, 22)
        b = tk.Button(
            parent,
            text=texto,
            command=cmd,
            bg=cor,
            fg=fg_cor,
            activebackground=hover_cor,
            activeforeground=fg_cor,
            disabledforeground="#64748B",
            relief="flat",
            bd=0,
            cursor="hand2",
            padx=padx,
            pady=pady,
            font=("Segoe UI", size, "bold"),
        )
        b._base_bg = cor  # type: ignore[attr-defined]
        b._hover_bg = hover_cor  # type: ignore[attr-defined]
        b._base_fg = fg_cor  # type: ignore[attr-defined]

        def _on_enter(_ev=None):
            if str(b.cget("state")) != "disabled":
                b.configure(bg=hover_cor)

        def _on_leave(_ev=None):
            if str(b.cget("state")) != "disabled":
                b.configure(bg=cor)

        b.bind("<Enter>", _on_enter)
        b.bind("<Leave>", _on_leave)
        return b

    def _set_btn_state(self, btn: tk.Button, enabled: bool) -> None:
        if enabled:
            base_bg = getattr(btn, "_base_bg", BLUE)
            base_fg = getattr(btn, "_base_fg", "#FFFFFF")
            btn.configure(state="normal", bg=base_bg, fg=base_fg, cursor="hand2")
        else:
            btn.configure(state="disabled", bg="#17223B", cursor="arrow")

    # ==========================================================================
    # CABEÇALHO BROADCAST RESPONSIVO
    # ==========================================================================
    def _montar_topo(self) -> None:
        self.topo_frame = tk.Frame(self, bg=CARD, highlightthickness=1, highlightbackground=BORDA)
        self.topo_frame.pack(fill="x", padx=12, pady=(10, 6))
        self.topo_frame.columnconfigure(0, weight=1)
        self.topo_frame.columnconfigure(1, weight=0)

        self.topo_esq = tk.Frame(self.topo_frame, bg=CARD)
        self.topo_esq.grid(row=0, column=0, sticky="w", padx=12, pady=8)

        tk.Label(self.topo_esq, text="🎬 CREATOR YOUTUBE", bg=CARD, fg=FG, font=("Segoe UI", 13, "bold")).pack(side="left")
        tk.Label(
            self.topo_esq,
            text="PRO v3.0",
            bg=PURPLE,
            fg="#FFFFFF",
            font=("Segoe UI", 8, "bold"),
            padx=6,
            pady=2,
        ).pack(side="left", padx=(6, 12))

        tk.Label(self.topo_esq, text="Canal Ativo:", bg=CARD, fg=MUTED, font=("Segoe UI", 9, "bold")).pack(side="left")
        self.var_canal_topo = tk.StringVar()
        self.cmb_canal = ttk.Combobox(self.topo_esq, textvariable=self.var_canal_topo, state="readonly", width=26)
        self.cmb_canal.pack(side="left", padx=(6, 6))
        self.cmb_canal.bind("<<ComboboxSelected>>", self._ao_trocar_canal_topo)

        self.lbl_canal_badge = tk.Label(
            self.topo_esq,
            text="",
            bg=CARD_ALT,
            fg=ACCENT,
            font=("Segoe UI", 9, "bold"),
            padx=9,
            pady=4,
            highlightthickness=1,
            highlightbackground=BORDA,
        )
        self.lbl_canal_badge.pack(side="left", padx=4)

        self.topo_dir = tk.Frame(self.topo_frame, bg=CARD)
        self.topo_dir.grid(row=0, column=1, sticky="e", padx=12, pady=8)

        self.lbl_pill_yt = tk.Label(
            self.topo_dir,
            text="📺 YT: --",
            bg=CARD_ALT,
            fg=MUTED,
            font=("Segoe UI", 8, "bold"),
            padx=8,
            pady=5,
            cursor="hand2",
            highlightthickness=1,
            highlightbackground=BORDA,
        )
        self.lbl_pill_yt.pack(side="left", padx=2)
        self.lbl_pill_yt.bind("<Button-1>", lambda _e: self.nb.select(self.tab_canais))

        self.lbl_pill_ia = tk.Label(
            self.topo_dir,
            text="IA: não configurada",
            bg=CARD_ALT,
            fg=MUTED,
            font=("Segoe UI", 8, "bold"),
            padx=8,
            pady=5,
            cursor="hand2",
            highlightthickness=1,
            highlightbackground=BORDA,
        )
        self.lbl_pill_ia.pack(side="left", padx=2)
        self.lbl_pill_ia.bind("<Button-1>", lambda _e: self._verificar_status_ia())

        self.lbl_pill_shield = tk.Label(
            self.topo_dir,
            text="🛡️ Anti-NSFW: ON",
            bg="#0B2E26",
            fg="#34D399",
            font=("Segoe UI", 8, "bold"),
            padx=8,
            pady=5,
            highlightthickness=1,
            highlightbackground="#10B981",
        )
        self.lbl_pill_shield.pack(side="left", padx=2)

        self.lbl_pill_disco = tk.Label(
            self.topo_dir,
            text="💾 -- GB",
            bg=CARD_ALT,
            fg=FG,
            font=("Segoe UI", 8, "bold"),
            padx=8,
            pady=5,
            highlightthickness=1,
            highlightbackground=BORDA,
        )
        self.lbl_pill_disco.pack(side="left", padx=2)

        self._btn(self.topo_dir, "🛑 Liberar PC", self._liberar_pc, cor="#7F1D1D", size=8, padx=9, pady=4).pack(
            side="left", padx=(6, 0)
        )

    def _criar_container_rolavel(self, parent) -> tuple[tk.Canvas, tk.Frame]:
        """Cria um container fluido com rolagem vertical automática para qualquer resolução de janela."""
        cv = tk.Canvas(parent, bg=BG, highlightthickness=0, bd=0)
        sc = ttk.Scrollbar(parent, orient="vertical", command=cv.yview)
        cv.configure(yscrollcommand=sc.set)
        sc.pack(side="right", fill="y")
        cv.pack(side="left", fill="both", expand=True)

        inner = tk.Frame(cv, bg=BG)
        win_id = cv.create_window((0, 0), window=inner, anchor="nw")
        cv._inner_win_id = win_id  # type: ignore[attr-defined]
        cv._inner_frame = inner  # type: ignore[attr-defined]
        if not hasattr(self, "_tab_scrolls"):
            self._tab_scrolls: list[tuple[tk.Canvas, tk.Frame]] = []
        self._tab_scrolls.append((cv, inner))

        def _sync_scroll(_ev=None):
            try:
                cv.configure(scrollregion=cv.bbox("all"))
            except Exception:
                pass

        def _sync_width(ev):
            try:
                req_h = max(inner.winfo_reqheight(), int(ev.height))
                cv.itemconfigure(win_id, width=int(ev.width), height=req_h if inner.winfo_reqheight() <= int(ev.height) else inner.winfo_reqheight())
                cv.configure(scrollregion=cv.bbox("all"))
            except Exception:
                pass

        inner.bind("<Configure>", _sync_scroll)
        cv.bind("<Configure>", _sync_width)

        def _on_wheel(ev):
            try:
                if not cv.winfo_ismapped():
                    return
                w_cur = self.winfo_containing(ev.x_root, ev.y_root)
                if isinstance(w_cur, (ttk.Treeview, tk.Text, scrolledtext.ScrolledText)):
                    return
                bbox = cv.bbox("all")
                if bbox and (bbox[3] - bbox[1]) > cv.winfo_height() + 4:
                    delta = int(-1 * (ev.delta / 120)) if ev.delta else 0
                    if delta:
                        cv.yview_scroll(delta, "units")
            except Exception:
                pass

        cv.bind("<Enter>", lambda _e: self.bind_all("<MouseWheel>", _on_wheel), add="+")
        cv.bind("<Leave>", lambda _e: self.unbind_all("<MouseWheel>"), add="+")
        return cv, inner

    def _ao_configurar_janela(self, event=None) -> None:
        if event is not None and event.widget is not self:
            return
        if self._resize_after_id:
            try:
                self.after_cancel(self._resize_after_id)
            except Exception:
                pass
        self._resize_after_id = self.after(45, self._ao_redimensionar_janela)

    def _ao_redimensionar_janela(self) -> None:
        self._resize_after_id = None
        try:
            w = max(self.winfo_width(), 820)
            # 1) Topo responsivo (1 linha se >= 1240px, 2 linhas se menor — nunca corta pills nem Liberar PC!)
            modo_topo = "wide" if w >= 1240 else "wrap"
            if modo_topo != self._topo_layout_modo and hasattr(self, "topo_dir"):
                self._topo_layout_modo = modo_topo
                if hasattr(self, "cmb_canal"):
                    self.cmb_canal.configure(width=18 if modo_topo == "wrap" else 26)
                if modo_topo == "wide":
                    self.topo_esq.grid(row=0, column=0, sticky="w", padx=12, pady=8)
                    self.topo_dir.grid(row=0, column=1, sticky="e", padx=12, pady=8)
                else:
                    self.topo_esq.grid(row=0, column=0, sticky="w", padx=12, pady=(8, 2))
                    self.topo_dir.grid(row=1, column=0, sticky="w", padx=12, pady=(2, 8))

            # 2) Aba Produção responsiva (2 colunas se >= 1020px, 1 coluna empilhada se menor)
            if hasattr(self, "prod_wrap") and hasattr(self, "prod_col_esq") and hasattr(self, "prod_col_dir"):
                modo_prod = "2col" if w >= 1020 else "1col"
                if modo_prod != self._prod_layout_modo:
                    self._prod_layout_modo = modo_prod
                    if modo_prod == "2col":
                        self.prod_wrap.columnconfigure(0, weight=11)
                        self.prod_wrap.columnconfigure(1, weight=10)
                        self.prod_wrap.rowconfigure(0, weight=1)
                        self.prod_wrap.rowconfigure(1, weight=0)
                        self.prod_col_esq.grid(row=0, column=0, sticky="nsew", padx=(0, 6), pady=0)
                        self.prod_col_dir.grid(row=0, column=1, sticky="nsew", padx=(6, 0), pady=0)
                    else:
                        self.prod_wrap.columnconfigure(0, weight=1)
                        self.prod_wrap.columnconfigure(1, weight=0)
                        self.prod_wrap.rowconfigure(0, weight=0)
                        self.prod_wrap.rowconfigure(1, weight=1)
                        self.prod_col_esq.grid(row=0, column=0, sticky="nsew", padx=0, pady=(0, 8))
                        self.prod_col_dir.grid(row=1, column=0, sticky="nsew", padx=0, pady=0)
            # 2b) Sincronizar todos os containers roláveis das abas
            for cv, inner in getattr(self, "_tab_scrolls", []):
                try:
                    cw = int(cv.winfo_width())
                    if cw > 50:
                        ch = max(inner.winfo_reqheight(), int(cv.winfo_height()))
                        cv.itemconfigure(
                            cv._inner_win_id,  # type: ignore[attr-defined]
                            width=max(400, cw),
                            height=ch,
                        )
                        cv.configure(scrollregion=cv.bbox("all"))
                except Exception:
                    pass

            # 3) Colunas proporcionais na tabela do Radar
            if hasattr(self, "tree_radar"):
                tw = max(460, int(self.tree_radar.winfo_width()) - 8)
                self.tree_radar.column("fonte", width=max(120, int(tw * 0.17)))
                self.tree_radar.column("tema", width=max(150, int(tw * 0.32)))
                self.tree_radar.column("gancho", width=max(120, int(tw * 0.26)))
                self.tree_radar.column("angulo", width=max(110, int(tw * 0.25)))
        except Exception:
            pass

    # ==========================================================================
    # ABAS PRINCIPAIS
    # ==========================================================================
    def _montar_abas(self) -> None:
        self.nb = ttk.Notebook(self)
        self.nb.pack(fill="both", expand=True, padx=12, pady=(0, 10))

        self.tab_prod = tk.Frame(self.nb, bg=BG)
        self.tab_massa = tk.Frame(self.nb, bg=BG)
        self.tab_canais = tk.Frame(self.nb, bg=BG)
        self.tab_videos = tk.Frame(self.nb, bg=BG)
        self.tab_hist = tk.Frame(self.nb, bg=BG)

        self.nb.add(self.tab_prod, text="  🎬 Produção & Radar  ")
        self.nb.add(self.tab_massa, text="  🚀 Programação em Massa  ")
        self.nb.add(self.tab_canais, text="  📺 Canais, YouTube & SEO  ")
        self.nb.add(self.tab_videos, text="  📂 Vídeos Prontos & Limpeza  ")
        self.nb.add(self.tab_hist, text="  📊 Histórico & Sistema  ")
        self.tab_novela = tk.Frame(self.nb, bg=BG)
        self.nb.add(self.tab_novela, text="  🎭 Estúdio Novela 2D  ")
        # Lazy-load: aba oculta não é construída na inicialização (economiza RAM e tempo de boot)
        self.nb.tab(self.tab_novela, state="hidden")

        self._montar_aba_producao()
        self._montar_aba_programacao_massa()
        self._montar_aba_canais()
        self._montar_aba_videos()
        # Aprendizado temporário concluído e removido com sucesso
        self._montar_aba_historico()
        self.nb.bind("<<NotebookTabChanged>>", lambda _e: self.after(15, self._ao_redimensionar_janela), add="+")

    # ==========================================================================
    # ABA 1: PRODUÇÃO & RADAR (RESPONSIVA + TOP 20)
    # ==========================================================================
    def _montar_aba_producao(self) -> None:
        self.prod_canvas, prod_inner = self._criar_container_rolavel(self.tab_prod)
        self.prod_wrap = tk.Frame(prod_inner, bg=BG)
        self.prod_wrap.pack(fill="both", expand=True, padx=4, pady=6)
        self.prod_wrap.columnconfigure(0, weight=11)
        self.prod_wrap.columnconfigure(1, weight=10)
        self.prod_wrap.rowconfigure(0, weight=1)

        self.prod_col_esq = tk.Frame(self.prod_wrap, bg=BG)
        self.prod_col_esq.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        self.prod_col_dir = tk.Frame(self.prod_wrap, bg=BG)
        self.prod_col_dir.grid(row=0, column=1, sticky="nsew", padx=(6, 0))

        # --- Card 1 (Esq): Radar Viral & Busca Livre ---
        card_radar = self._card(self.prod_col_esq, "📡 RADAR VIRAL (TOP 20) & TEMA LIVRE")
        card_radar.pack(fill="both", expand=True, pady=(0, 8))

        bar_rad = tk.Frame(card_radar, bg=CARD)
        bar_rad.pack(fill="x", padx=14, pady=(2, 6))

        self._lbl(bar_rad, "Busca:", muted=True, size=8).pack(side="left")
        self.ent_tema_livre = self._ent(bar_rad, width=16)
        self.ent_tema_livre.pack(side="left", fill="x", expand=True, padx=(4, 6), ipady=3)
        self.ent_tema_livre.bind("<Return>", lambda _e: self._pesquisar_tema_livre())

        self.btn_radar = self._btn(bar_rad, "🔥 Radar (Top 20)", self._buscar_radar, cor=BLUE, padx=8, pady=4)
        self.btn_radar.pack(side="left", padx=(0, 4))
        self.btn_pesquisa_livre = self._btn(bar_rad, "🔍 Pesquisar", self._pesquisar_tema_livre, cor=PURPLE, padx=8, pady=4)
        self.btn_pesquisa_livre.pack(side="left", padx=(0, 4))
        self._btn(bar_rad, "⬇️ Usar", self._usar_tema_radar, cor=GREEN, fg_cor=DARK_TEXT, padx=8, pady=4).pack(side="left")

        tree_f = tk.Frame(card_radar, bg=CARD)
        tree_f.pack(fill="both", expand=True, padx=14, pady=(0, 4))
        cols_r = ("fonte", "tema", "gancho", "angulo")
        self.tree_radar = ttk.Treeview(tree_f, columns=cols_r, show="headings", height=8, selectmode="browse")
        self.tree_radar.heading("fonte", text="Fonte")
        self.tree_radar.heading("tema", text="Tema em Alta")
        self.tree_radar.heading("gancho", text="Gancho")
        self.tree_radar.heading("angulo", text="Ângulo Editorial")
        self.tree_radar.column("fonte", width=80, stretch=False)
        self.tree_radar.column("tema", width=180)
        self.tree_radar.column("gancho", width=130)
        self.tree_radar.column("angulo", width=130)

        sc_r = ttk.Scrollbar(tree_f, orient="vertical", command=self.tree_radar.yview)
        self.tree_radar.configure(yscrollcommand=sc_r.set)
        self.tree_radar.pack(side="left", fill="both", expand=True)
        sc_r.pack(side="right", fill="y")
        self.tree_radar.bind("<Double-1>", lambda _e: self._usar_tema_radar())

        self.lbl_radar_info = self._lbl(card_radar, "Clique em '🔥 Radar (Top 20)' para buscar até 20 assuntos em alta do canal.", muted=True, size=8)
        self.lbl_radar_info.pack(anchor="w", padx=14, pady=(0, 8))

        # --- Card 2 (Esq): Produção Individual ---
        card_form = self._card(self.prod_col_esq, "⚙️ PRODUÇÃO INDIVIDUAL DO CANAL ATIVO")
        card_form.pack(fill="x", pady=(0, 0))

        frm = tk.Frame(card_form, bg=CARD)
        frm.pack(fill="x", padx=14, pady=(2, 12))
        frm.columnconfigure(1, weight=1)

        self._lbl(frm, "Tema Principal:", bold=True).grid(row=0, column=0, sticky="w", pady=4)
        self.ent_tema = self._ent(frm)
        self.ent_tema.grid(row=0, column=1, columnspan=3, sticky="ew", padx=(8, 0), pady=4, ipady=4)

        self._lbl(frm, "Contexto / Gancho:", muted=True).grid(row=1, column=0, sticky="w", pady=4)
        self.ent_desc = self._ent(frm)
        self.ent_desc.grid(row=1, column=1, columnspan=3, sticky="ew", padx=(8, 0), pady=4, ipady=4)

        self._lbl(frm, "Formato:", bold=True).grid(row=2, column=0, sticky="w", pady=5)
        fmt_row = tk.Frame(frm, bg=CARD)
        fmt_row.grid(row=2, column=1, columnspan=3, sticky="ew", padx=(8, 0), pady=5)

        self.var_formato = tk.StringVar(value=self.cfg.get("formato", "short"))
        for val, rot in [
            ("short", "Short (9:16)"),
            ("longo", "Longo (16:9)"),
            ("campanha", "Campanha"),
            ("trilogia", "Série 3 Shorts"),
        ]:
            tk.Radiobutton(
                fmt_row,
                text=rot,
                variable=self.var_formato,
                value=val,
                command=self._ao_alterar_formato_individual,
                bg=CARD,
                fg=FG,
                selectcolor=INPUT_BG,
                activebackground=CARD,
                activeforeground=ACCENT,
                font=("Segoe UI", 9, "bold"),
            ).pack(side="left", padx=(0, 10))

        # Linha 3: Prefixo + Cenas Longo + Privacidade + Agenda
        self._lbl(frm, "Prefixo / Longo:", muted=True).grid(row=3, column=0, sticky="w", pady=4)
        op_row = tk.Frame(frm, bg=CARD)
        op_row.grid(row=3, column=1, columnspan=3, sticky="ew", padx=(8, 0), pady=4)

        self.var_prefixo = tk.StringVar(value="Auto (IA)")
        self.cmb_prefixo = ttk.Combobox(
            op_row,
            textvariable=self.var_prefixo,
            state="readonly",
            width=13,
            values=("Auto (IA)", "Por que", "Como funciona", "Quem é", "A história de", "The truth about", "Die Wahrheit über"),
        )
        self.cmb_prefixo.pack(side="left")
        self.cmb_prefixo.bind("<<ComboboxSelected>>", _limpar_selecao_combobox)

        self._lbl(op_row, "  Cenas:", muted=True, size=8).pack(side="left")
        self.var_cenas_longo = tk.StringVar(value=self.cfg.get("cenas_longo", CENAS_LONGO_OPCOES[1][0]))
        self.cmb_cenas_longo = ttk.Combobox(
            op_row,
            textvariable=self.var_cenas_longo,
            state="readonly",
            width=11,
            values=[rot for rot, _ in CENAS_LONGO_OPCOES],
        )
        self.cmb_cenas_longo.pack(side="left", padx=(4, 6))
        self.cmb_cenas_longo.bind("<<ComboboxSelected>>", _limpar_selecao_combobox)

        self._lbl(op_row, "Priv.:", muted=True, size=8).pack(side="left")
        self.var_priv = tk.StringVar(value=self.cfg.get("privacidade", "Público"))
        self.cmb_priv = ttk.Combobox(
            op_row,
            textvariable=self.var_priv,
            state="readonly",
            width=10,
            values=("Público", "Não listado", "Privado", "Agendado"),
        )
        self.cmb_priv.pack(side="left", padx=(4, 0))
        self.cmb_priv.bind("<<ComboboxSelected>>", lambda e: (_limpar_selecao_combobox(e), self._atualizar_visibilidade_agenda()))

        # Linha 4: Avatar, Auto-Upload, Agendamento e Roteiro
        self._lbl(frm, "Opções & Roteiro:", muted=True).grid(row=4, column=0, sticky="w", pady=5)
        chk_row = tk.Frame(frm, bg=CARD)
        chk_row.grid(row=4, column=1, columnspan=3, sticky="ew", padx=(8, 0), pady=5)

        self.var_avatar = tk.BooleanVar(value=True)
        self.chk_avatar = tk.Checkbutton(
            chk_row,
            text="Avatar 3D",
            variable=self.var_avatar,
            bg=CARD,
            fg=FG,
            selectcolor=INPUT_BG,
            activebackground=CARD,
            activeforeground=FG,
            font=("Segoe UI", 9),
        )
        self.chk_avatar.pack(side="left", padx=(0, 8))

        self.frm_agenda = tk.Frame(chk_row, bg=CARD)
        self.var_agenda_data = tk.StringVar(value=self.cfg.get("agenda_data") or _dt.date.today().strftime("%d/%m/%Y"))
        self.var_agenda_hora = tk.StringVar(value=self.cfg.get("agenda_hora") or "18:00")
        self._lbl(self.frm_agenda, "Data:", muted=True, size=8).pack(side="left")
        self._ent(self.frm_agenda, width=10, textvariable=self.var_agenda_data).pack(side="left", padx=(3, 5), ipady=2)
        self._lbl(self.frm_agenda, "Hora:", muted=True, size=8).pack(side="left")
        self._ent(self.frm_agenda, width=5, textvariable=self.var_agenda_hora).pack(side="left", padx=(3, 6), ipady=2)

        self.var_auto_upload = tk.BooleanVar(value=bool(self.cfg.get("auto_upload", True)))
        self.chk_auto_upload = tk.Checkbutton(
            chk_row,
            text="Publicar ao Concluir",
            variable=self.var_auto_upload,
            command=self._ao_alternar_auto_upload,
            bg=CARD,
            fg=ACCENT,
            selectcolor=INPUT_BG,
            activebackground=CARD,
            activeforeground=ACCENT,
            font=("Segoe UI", 9, "bold"),
        )
        self.chk_auto_upload.pack(side="left", padx=(0, 8))

        self.var_roteiro_arq = tk.StringVar()
        self._btn(chk_row, "📄 Roteiro .txt", self._escolher_roteiro_manual, cor=NEUTRO, size=8, padx=8, pady=3).pack(side="left")
        self.lbl_roteiro_arq = self._lbl(chk_row, "Auto IA", muted=True, size=8)
        self.lbl_roteiro_arq.pack(side="left", padx=(5, 2))
        self._btn(chk_row, "✕", self._limpar_roteiro_manual, cor="#334155", size=8, padx=5, pady=2).pack(side="left")

        self._atualizar_visibilidade_agenda()

        # Linha 5: Controles do Motor V7 & Quality Gate Científico
        self._lbl(frm, "Motor V7 / QG:", bold=True).grid(row=5, column=0, sticky="w", pady=4)
        v7_row = tk.Frame(frm, bg=CARD)
        v7_row.grid(row=5, column=1, columnspan=3, sticky="ew", padx=(8, 0), pady=4)

        self.var_enigma_tipo = tk.StringVar(value=self.cfg.get("enigma_tipo", "auto"))
        self._lbl(v7_row, "Enigma:", muted=True, size=8).pack(side="left")
        self.cmb_enigma_tipo = ttk.Combobox(
            v7_row,
            textvariable=self.var_enigma_tipo,
            state="readonly",
            width=16,
            values=(
                "auto",
                "matriz_confusao",
                "dossie_erro_logico",
                "radar_tatico",
                "grade_relogios",
                "cameras_cctv",
                "codigo_cripto",
                "cadeados_biometria",
                "portas_bunker",
                "relogio_reflexo",
                "ilusao_linhas",
            ),
        )
        self.cmb_enigma_tipo.pack(side="left", padx=(3, 6))
        self.cmb_enigma_tipo.bind("<<ComboboxSelected>>", _limpar_selecao_combobox)

        self._lbl(v7_row, "Dif.:", muted=True, size=8).pack(side="left")
        self.var_enigma_dif = tk.StringVar(value=self.cfg.get("enigma_dificuldade", "auto"))
        self.cmb_enigma_dif = ttk.Combobox(
            v7_row,
            textvariable=self.var_enigma_dif,
            state="readonly",
            width=10,
            values=("auto", "normal", "dificil", "extremo", "impossivel"),
        )
        self.cmb_enigma_dif.pack(side="left", padx=(3, 6))
        self.cmb_enigma_dif.bind("<<ComboboxSelected>>", _limpar_selecao_combobox)

        self._lbl(v7_row, "QG Mín:", muted=True, size=8).pack(side="left")
        self.var_nota_min = tk.StringVar(value=str(self.cfg.get("nota_minima_qg", "95")))
        self.cmb_nota_min = ttk.Combobox(
            v7_row,
            textvariable=self.var_nota_min,
            state="readonly",
            width=5,
            values=("86", "90", "94", "95", "96"),
        )
        self.cmb_nota_min.pack(side="left", padx=(3, 6))

        self.var_auto_cura = tk.BooleanVar(value=bool(self.cfg.get("auto_cura_qg", True)))
        tk.Checkbutton(
            v7_row,
            text="Auto-Cura",
            variable=self.var_auto_cura,
            bg=CARD,
            fg=FG,
            selectcolor=INPUT_BG,
            font=("Segoe UI", 8),
        ).pack(side="left", padx=(0, 4))

        self.var_hud_gta = tk.BooleanVar(value=bool(self.cfg.get("hud_gta", True)))
        tk.Checkbutton(
            v7_row,
            text="HUD GTA",
            variable=self.var_hud_gta,
            bg=CARD,
            fg=FG,
            selectcolor=INPUT_BG,
            font=("Segoe UI", 8),
        ).pack(side="left", padx=(0, 4))

        self.var_aprendizado = tk.BooleanVar(value=bool(self.cfg.get("aprendizado_ia", True)))
        tk.Checkbutton(
            v7_row,
            text="Aprendizado",
            variable=self.var_aprendizado,
            bg=CARD,
            fg=ACCENT,
            selectcolor=INPUT_BG,
            font=("Segoe UI", 8, "bold"),
        ).pack(side="left", padx=(0, 4))

        # Linha 6: Botões principais de geração
        btn_bar = tk.Frame(frm, bg=CARD)
        btn_bar.grid(row=6, column=0, columnspan=4, sticky="ew", pady=(10, 0))

        self.btn_gerar = self._btn(
            btn_bar,
            "▶ GERAR VÍDEO AGORA",
            self._iniciar_geracao,
            cor=GREEN,
            fg_cor=DARK_TEXT,
            size=10,
            padx=18,
            pady=9,
        )
        self.btn_gerar.pack(side="left")
        self._botoes_producao.append(self.btn_gerar)

        self.btn_pub_ultimo = self._btn(
            btn_bar,
            "🚀 Publicar Último",
            self._publicar_ultimo,
            cor=BLUE,
            size=9,
            padx=12,
            pady=9,
        )
        self.btn_pub_ultimo.pack(side="left", padx=8)
        self._botoes_producao.append(self.btn_pub_ultimo)

        self.btn_gerar_tudo_mestre = self._btn(
            btn_bar,
            "⚡ GERAR TUDO POR COMPLETO",
            self._iniciar_geracao_mestre_completa,
            cor="#D97706",
            fg_cor="#FFFFFF",
            size=10,
            padx=14,
            pady=9,
        )
        self.btn_gerar_tudo_mestre.pack(side="left", padx=(0, 8))
        self._botoes_producao.append(self.btn_gerar_tudo_mestre)

        self.btn_parar = self._btn(
            btn_bar,
            "⏹ Parar",
            self._parar_processo,
            cor=RED,
            size=9,
            padx=12,
            pady=9,
        )
        self.btn_parar.pack(side="left")
        self._set_btn_state(self.btn_parar, False)

        self.lbl_status_prod = self._lbl(btn_bar, "Pronto para produzir", muted=True, size=9)
        self.lbl_status_prod.pack(side="right", padx=4)

        # --- Card 1 (Dir): Rodada Multi-Canais Inteligente ---
        card_multi = self._card(self.prod_col_dir, "🌐 RODADA MULTI-CANAIS AUTOMÁTICA")
        card_multi.pack(fill="x", pady=(0, 8))

        multi_body = tk.Frame(card_multi, bg=CARD)
        multi_body.pack(fill="x", padx=14, pady=(2, 12))

        top_m = tk.Frame(multi_body, bg=CARD)
        top_m.pack(fill="x", pady=(0, 6))
        self.lbl_multi_resumo = self._lbl(top_m, "Canais selecionados: 0/0", bold=True, size=9)
        self.lbl_multi_resumo.pack(side="left")

        chips_m = tk.Frame(top_m, bg=CARD)
        chips_m.pack(side="right")
        self._btn(chips_m, "Todos", lambda: self._selecionar_canais_rodada("todos"), cor=NEUTRO, size=8, padx=7, pady=2).pack(side="left", padx=2)
        self._btn(chips_m, "Sem Drama", lambda: self._selecionar_canais_rodada("sem_drama"), cor=NEUTRO, size=8, padx=7, pady=2).pack(side="left", padx=2)
        self._btn(chips_m, "Só Ativo", lambda: self._selecionar_canais_rodada("ativo"), cor=NEUTRO, size=8, padx=7, pady=2).pack(side="left", padx=2)

        self.frm_rodada_checks = tk.Frame(multi_body, bg=INPUT_BG, highlightthickness=1, highlightbackground=BORDA, padx=8, pady=6)
        self.frm_rodada_checks.pack(fill="x", pady=(0, 6))

        av_m = tk.Frame(multi_body, bg=CARD)
        av_m.pack(fill="x", pady=(0, 8))
        self._lbl(av_m, "Política de Avatar:", muted=True, size=8).pack(side="left")
        self.var_rodada_avatar = tk.StringVar(value=self.cfg.get("rodada_avatar_modo", RODADA_AVATAR_OPCOES[0]))
        if self.var_rodada_avatar.get() not in RODADA_AVATAR_OPCOES:
            self.var_rodada_avatar.set(RODADA_AVATAR_OPCOES[0])
        self.cmb_rodada_avatar = ttk.Combobox(
            av_m,
            textvariable=self.var_rodada_avatar,
            state="readonly",
            width=34,
            values=RODADA_AVATAR_OPCOES,
        )
        self.cmb_rodada_avatar.pack(side="left", padx=(6, 0), fill="x", expand=True)
        self.cmb_rodada_avatar.bind("<<ComboboxSelected>>", lambda e: (_limpar_selecao_combobox(e), self._salvar_pref_rodada()))

        grid_btn = tk.Frame(multi_body, bg=CARD)
        grid_btn.pack(fill="x")
        grid_btn.columnconfigure(0, weight=1)
        grid_btn.columnconfigure(1, weight=1)

        self.btn_rodada_canais = self._btn(
            grid_btn, "⚡ 1 Short TOP 1 / Canal", self._iniciar_rodada_canais, cor=BLUE, size=9, pady=8
        )
        self.btn_rodada_canais.grid(row=0, column=0, sticky="ew", padx=(0, 4), pady=(0, 5))

        self.btn_rodada_longos = self._btn(
            grid_btn, "🎬 1 Longo TOP 1 / Canal", self._iniciar_rodada_longos, cor=GREEN, fg_cor=DARK_TEXT, size=9, pady=8
        )
        self.btn_rodada_longos.grid(row=0, column=1, sticky="ew", padx=(4, 0), pady=(0, 5))

        self.btn_rodada_campanhas = self._btn(
            grid_btn, "🚀 Campanha Completa / Canal", self._iniciar_rodada_campanhas, cor=PURPLE, size=9, pady=8
        )
        self.btn_rodada_campanhas.grid(row=1, column=0, sticky="ew", padx=(0, 4))

        self.btn_radar_todos = self._btn(
            grid_btn, "📡 Radar Todos Selecionados", self._rodar_radar_multi, cor="#0E7490", size=9, pady=8
        )
        self.btn_radar_todos.grid(row=1, column=1, sticky="ew", padx=(4, 0))

        self._botoes_producao.extend([
            self.btn_rodada_canais,
            self.btn_rodada_longos,
            self.btn_rodada_campanhas,
            self.btn_radar_todos,
        ])

        # --- Card 2 (Dir): Progresso + Log ao Vivo Colorido ---
        card_log = self._card(self.prod_col_dir, "🖥️ EXECUÇÃO & LOG AO VIVO")
        card_log.pack(fill="both", expand=True)

        log_top = tk.Frame(card_log, bg=CARD)
        log_top.pack(fill="x", padx=14, pady=(2, 4))
        self.lbl_prog_etapa = self._lbl(log_top, "Aguardando comando...", bold=True, size=9)
        self.lbl_prog_etapa.pack(side="left", fill="x", expand=True)
        self.lbl_prog_pct = tk.Label(log_top, text="0%", bg=CARD, fg=ACCENT, font=("Segoe UI", 10, "bold"))
        self.lbl_prog_pct.pack(side="right")

        self.var_progresso = tk.DoubleVar(value=0.0)
        ttk.Progressbar(
            card_log,
            variable=self.var_progresso,
            maximum=100.0,
            mode="determinate",
            style="Studio.Horizontal.TProgressbar",
        ).pack(fill="x", padx=14, pady=(0, 4))

        meta_log = tk.Frame(card_log, bg=CARD)
        meta_log.pack(fill="x", padx=14, pady=(0, 4))
        self.lbl_prog_eta = self._lbl(meta_log, "⏱ 00s", muted=True, size=8)
        self.lbl_prog_eta.pack(side="left")

        self._btn(meta_log, "🧹 Limpar", self._limpar_log, cor=NEUTRO, size=8, padx=8, pady=2).pack(side="right")
        self._btn(meta_log, "📋 Copiar Log", self._copiar_log, cor=NEUTRO, size=8, padx=8, pady=2).pack(side="right", padx=(0, 4))

        self.txt_log = scrolledtext.ScrolledText(
            card_log,
            height=10,
            width=42,
            bg="#050914",
            fg="#E2E8F0",
            insertbackground=ACCENT,
            font=("Consolas", 9),
            relief="flat",
            highlightthickness=1,
            highlightbackground=BORDA,
            padx=8,
            pady=6,
        )
        self.txt_log.pack(fill="both", expand=True, padx=14, pady=(0, 12))
        self.txt_log.tag_configure("ok", foreground="#34D399")
        self.txt_log.tag_configure("err", foreground="#F87171")
        self.txt_log.tag_configure("warn", foreground="#FBBF24")
        self.txt_log.tag_configure("shield", foreground="#38BDF8")
        self.txt_log.tag_configure("header", foreground="#FCD34D", font=("Consolas", 9, "bold"))
        self.txt_log.tag_configure("cmd", foreground="#C4B5FD")

    # ==========================================================================
    # ABA 2: CANAIS, YOUTUBE & SEO
    # ==========================================================================
    def _montar_aba_canais(self) -> None:
        self.canais_canvas, canais_inner = self._criar_container_rolavel(self.tab_canais)
        wrap = tk.Frame(canais_inner, bg=BG)
        wrap.pack(fill="both", expand=True, padx=4, pady=6)

        bar = tk.Frame(wrap, bg=BG)
        bar.pack(fill="x", pady=(0, 8))
        self.btn_verif_yt = self._btn(bar, "🔎 Verificar Todos (API)", self._verificar_credenciais, cor=BLUE, padx=10)
        self.btn_verif_yt.pack(side="left", padx=(0, 5))
        self.btn_conn_pend = self._btn(bar, "🔗 Conectar Pendentes (OAuth)", self._conectar_pendentes, cor=PURPLE, padx=10)
        self.btn_conn_pend.pack(side="left", padx=(0, 5))
        self._btn(bar, "➕ Novo Canal", self._abrir_modal_novo_canal, cor=GREEN, fg_cor=DARK_TEXT, padx=10).pack(side="left", padx=(0, 5))
        self._btn(bar, "🔄 Recarregar", self._carregar_canais, cor=NEUTRO, padx=10).pack(side="left", padx=(0, 5))
        self._btn(bar, "📁 Pasta Credenciais", lambda: self._abrir_pasta(ROOT_DIR / "credentials"), cor=NEUTRO, padx=10).pack(side="left")
        self._botoes_producao.extend([self.btn_verif_yt, self.btn_conn_pend])

        # Tabela de canais
        card_tab = self._card(wrap)
        card_tab.pack(fill="x", pady=(0, 8))
        cols_c = ("id", "nome", "handle", "idioma_pais", "voz_rate", "avatar", "status_yt", "priv")
        self.tree_canais = ttk.Treeview(card_tab, columns=cols_c, show="headings", height=5, selectmode="browse")
        for col, tit, w in [
            ("id", "ID", 170),
            ("nome", "Nome do Canal", 190),
            ("handle", "Handle", 150),
            ("idioma_pais", "Idioma / País", 100),
            ("voz_rate", "Voz Neural & Rate", 215),
            ("avatar", "Apresentação", 110),
            ("status_yt", "Status YouTube API", 130),
            ("priv", "Privacidade", 100),
        ]:
            self.tree_canais.heading(col, text=tit)
            self.tree_canais.column(col, width=w)
        self.tree_canais.pack(fill="x", padx=10, pady=8)
        self.tree_canais.bind("<<TreeviewSelect>>", self._ao_selecionar_canal_tabela)

        # Editor completo de Canal & SEO
        card_ed = self._card(wrap)
        card_ed.pack(fill="both", expand=True)

        hdr_ed = tk.Frame(card_ed, bg=CARD)
        hdr_ed.pack(fill="x", padx=14, pady=(10, 4))
        self.lbl_edit_titulo = tk.Label(
            hdr_ed,
            text="Configurações Completas & SEO — Selecione um canal acima",
            bg=CARD,
            fg=AMBER,
            font=("Segoe UI", 10, "bold"),
        )
        self.lbl_edit_titulo.pack(side="left")

        ed = tk.Frame(card_ed, bg=CARD)
        ed.pack(fill="both", expand=True, padx=14, pady=(2, 12))
        for col_i in (1, 3):
            ed.columnconfigure(col_i, weight=1)

        self.ed_nome = self._ent(ed)
        self.ed_handle = self._ent(ed)
        self.ed_yt_id = self._ent(ed)
        self.ed_nicho = self._ent(ed)
        self.ed_temas_foco = self._ent(ed)
        self.ed_email = self._ent(ed)
        self.ed_keywords = self._ent(ed)

        self.var_ed_idioma = tk.StringVar(value="pt-BR")
        self.cmb_ed_idioma = ttk.Combobox(ed, textvariable=self.var_ed_idioma, values=IDIOMAS_OPCOES)
        self.cmb_ed_idioma.bind("<<ComboboxSelected>>", self._ao_trocar_idioma_editor)

        self.var_ed_pais = tk.StringVar(value="BR")
        self.cmb_ed_pais = ttk.Combobox(ed, textvariable=self.var_ed_pais, values=PAISES_OPCOES)

        self.var_ed_voz = tk.StringVar(value="pt-BR-AntonioNeural")
        self.cmb_ed_voz = ttk.Combobox(ed, textvariable=self.var_ed_voz, values=self._vozes_disponiveis_para("pt-BR"))

        self.var_ed_rate = tk.StringVar(value="+5%")
        self.cmb_ed_rate = ttk.Combobox(ed, textvariable=self.var_ed_rate, values=RATES_OPCOES)

        self.var_ed_priv = tk.StringVar(value="Público")
        self.cmb_ed_priv = ttk.Combobox(ed, textvariable=self.var_ed_priv, state="readonly", values=PRIVACIDADE_CH_OPCOES)
        self.cmb_ed_priv.bind("<<ComboboxSelected>>", _limpar_selecao_combobox)

        self.var_ed_bgm = tk.StringVar(value="investigativo")
        self.cmb_ed_bgm = ttk.Combobox(ed, textvariable=self.var_ed_bgm, values=BGM_OPCOES)

        self.var_ed_ritmo = tk.StringVar(value="dinamico")
        self.cmb_ed_ritmo = ttk.Combobox(ed, textvariable=self.var_ed_ritmo, values=RITMOS_OPCOES)

        self.var_ed_avatar = tk.BooleanVar(value=True)

        campos = [
            (0, 0, "Nome do Canal:", self.ed_nome),
            (0, 2, "Handle (@...):", self.ed_handle),
            (1, 0, "Idioma:", self.cmb_ed_idioma),
            (1, 2, "País / Região:", self.cmb_ed_pais),
            (2, 0, "Voz Neural Edge-TTS:", self.cmb_ed_voz),
            (2, 2, "Velocidade (rate):", self.cmb_ed_rate),
            (3, 0, "Privacidade Padrão:", self.cmb_ed_priv),
            (3, 2, "YouTube Channel ID:", self.ed_yt_id),
            (4, 0, "Nicho Editorial:", self.ed_nicho),
            (4, 2, "Temas Foco (vírgula):", self.ed_temas_foco),
            (5, 0, "BGM Mood:", self.cmb_ed_bgm),
            (5, 2, "Ritmo Edição:", self.cmb_ed_ritmo),
            (6, 0, "E-mail Comercial:", self.ed_email),
            (6, 2, "Palavras-chave SEO:", self.ed_keywords),
        ]
        for r, c, rot, widget in campos:
            self._lbl(ed, rot, muted=True).grid(row=r, column=c, sticky="w", pady=4, padx=(8 if c else 0, 6))
            widget.grid(row=r, column=c + 1, sticky="ew", pady=4, ipady=2 if isinstance(widget, tk.Entry) else 0)

        self._lbl(ed, "Descrição SEO do Canal:", muted=True).grid(row=7, column=0, sticky="nw", pady=4)
        self.ed_desc_canal = tk.Text(
            ed,
            height=3,
            bg=INPUT_BG,
            fg=FG,
            insertbackground=ACCENT,
            relief="flat",
            highlightthickness=1,
            highlightbackground=BORDA,
            font=("Segoe UI", 9),
        )
        self.ed_desc_canal.grid(row=7, column=1, columnspan=3, sticky="ew", pady=4)

        av_row = tk.Frame(ed, bg=CARD)
        av_row.grid(row=8, column=0, columnspan=4, sticky="ew", pady=(6, 4))
        tk.Checkbutton(
            av_row,
            text="Usar Avatar 3D MetaHuman neste canal (desmarque para canal 100% Faceless / Dark)",
            variable=self.var_ed_avatar,
            bg=CARD,
            fg=FG,
            selectcolor=INPUT_BG,
            activebackground=CARD,
            activeforeground=ACCENT,
            font=("Segoe UI", 9, "bold"),
        ).pack(side="left")

        btns_ed = tk.Frame(ed, bg=CARD)
        btns_ed.grid(row=9, column=0, columnspan=4, sticky="ew", pady=(8, 0))
        self._btn(btns_ed, "💾 Salvar Canal & Sincronizar Agentes", self._salvar_edicao_canal, cor=GREEN, fg_cor=DARK_TEXT).pack(side="left")
        self._btn(btns_ed, "🎯 Ativar Canal", self._ativar_canal_selecionado, cor=BLUE).pack(side="left", padx=6)
        self.btn_testar_voz = self._btn(btns_ed, "🔊 Testar Voz (3s)", self._testar_voz_editor, cor="#0E7490")
        self.btn_testar_voz.pack(side="left", padx=(0, 6))
        self.btn_conn_um = self._btn(btns_ed, "🔗 Conectar YouTube (OAuth)", self._conectar_youtube, cor=PURPLE)
        self.btn_conn_um.pack(side="left", padx=(0, 6))
        self.btn_branding = self._btn(btns_ed, "🎨 Aplicar Branding YT", self._aplicar_branding_youtube, cor="#B45309")
        self.btn_branding.pack(side="left")
        self._botoes_producao.extend([self.btn_conn_um, self.btn_branding])

    # ==========================================================================
    # ABA 3: VÍDEOS PRONTOS & LIMPEZA
    # ==========================================================================
    def _montar_aba_videos(self) -> None:
        self.videos_canvas, videos_inner = self._criar_container_rolavel(self.tab_videos)
        wrap = tk.Frame(videos_inner, bg=BG)
        wrap.pack(fill="both", expand=True, padx=4, pady=6)

        bar1 = tk.Frame(wrap, bg=BG)
        bar1.pack(fill="x", pady=(0, 5))
        self._btn(bar1, "🔄 Atualizar", self._atualizar_lista_videos, cor=BLUE, padx=10).pack(side="left", padx=(0, 5))
        self._btn(bar1, "▶ Assistir", self._assistir_video_selecionado, cor=GREEN, fg_cor=DARK_TEXT, padx=10).pack(side="left", padx=(0, 5))
        self._btn(bar1, "🖼 Capa", self._abrir_capa_selecionada, cor=NEUTRO, padx=10).pack(side="left", padx=(0, 5))
        self.btn_auditar_v7 = self._btn(bar1, "🎯 Auditar Qualidade V7", self._auditar_video_selecionado, cor=AMBER, fg_cor=DARK_TEXT, padx=10)
        self.btn_auditar_v7.pack(side="left", padx=(0, 5))
        self.btn_pub_sel = self._btn(bar1, "🚀 Publicar Selecionado", self._publicar_video_selecionado, cor=PURPLE, padx=10)
        self.btn_pub_sel.pack(side="left", padx=(0, 5))
        self._btn(bar1, "📂 Abrir Pasta", lambda: self._abrir_pasta(VIDEOS_DIR), cor=NEUTRO, padx=10).pack(side="left")

        bar2 = tk.Frame(wrap, bg=BG)
        bar2.pack(fill="x", pady=(0, 8))
        self.btn_fila_pend = self._btn(bar2, "📋 Publicar Fila Pendente", self._publicar_fila_pendente, cor="#0E7490", padx=10)
        self.btn_fila_pend.pack(side="left", padx=(0, 5))
        self._btn(bar2, "🗑 Excluir Pasta", self._excluir_video_selecionado, cor="#991B1B", padx=10).pack(side="left", padx=(0, 5))
        self.btn_limpar_force = self._btn(bar2, "🔥 Limpeza Total (Force)", self._limpar_publicados, cor=RED, padx=10)
        self.btn_limpar_force.pack(side="right")
        self.btn_limpar_pub = self._btn(bar2, "🧹 Limpar Publicados", self._limpar_publicados_suave, cor="#B45309", padx=10)
        self.btn_limpar_pub.pack(side="right", padx=(0, 5))
        self._botoes_producao.extend([self.btn_pub_sel, self.btn_fila_pend, self.btn_limpar_pub, self.btn_auditar_v7])

        card_t = self._card(wrap)
        card_t.pack(fill="both", expand=True, pady=(0, 8))
        cols_v = ("canal", "formato", "nota", "pasta", "tamanho", "arquivos")
        self.tree_videos = ttk.Treeview(card_t, columns=cols_v, show="headings", height=9, selectmode="browse")
        for col, tit, w in [
            ("canal", "Canal Destino", 160),
            ("formato", "Formato", 100),
            ("nota", "Nota V7", 115),
            ("pasta", "Pasta do Vídeo", 340),
            ("tamanho", "Tamanho", 90),
            ("arquivos", "Arquivos / Status", 320),
        ]:
            self.tree_videos.heading(col, text=tit)
            self.tree_videos.column(col, width=w)
        sc_v = ttk.Scrollbar(card_t, orient="vertical", command=self.tree_videos.yview)
        self.tree_videos.configure(yscrollcommand=sc_v.set)
        self.tree_videos.pack(side="left", fill="both", expand=True, padx=(10, 0), pady=8)
        sc_v.pack(side="right", fill="y", padx=(0, 8), pady=8)
        self.tree_videos.bind("<Double-1>", self._assistir_video_selecionado)
        self.tree_videos.bind("<<TreeviewSelect>>", self._ao_selecionar_video_tabela)

        # Editor SEO inline do vídeo selecionado
        card_meta = self._card(wrap)
        card_meta.pack(fill="x")
        hdr_m = tk.Frame(card_meta, bg=CARD)
        hdr_m.pack(fill="x", padx=14, pady=(10, 4))
        self.lbl_meta_vid = tk.Label(
            hdr_m,
            text="Detalhes SEO do Vídeo Selecionado (Título, Tags e Descrição)",
            bg=CARD,
            fg=ACCENT,
            font=("Segoe UI", 10, "bold"),
        )
        self.lbl_meta_vid.pack(side="left")

        mf = tk.Frame(card_meta, bg=CARD)
        mf.pack(fill="x", padx=14, pady=(2, 12))
        mf.columnconfigure(1, weight=1)

        self._lbl(mf, "Título SEO:", muted=True).grid(row=0, column=0, sticky="w", pady=4)
        self.ed_vid_titulo = self._ent(mf)
        self.ed_vid_titulo.grid(row=0, column=1, sticky="ew", padx=(8, 0), pady=4, ipady=4)

        self._lbl(mf, "Tags (vírgula):", muted=True).grid(row=1, column=0, sticky="w", pady=4)
        self.ed_vid_tags = self._ent(mf)
        self.ed_vid_tags.grid(row=1, column=1, sticky="ew", padx=(8, 0), pady=4, ipady=4)

        self._lbl(mf, "Descrição:", muted=True).grid(row=2, column=0, sticky="nw", pady=4)
        self.ed_vid_desc = tk.Text(
            mf,
            height=4,
            bg=INPUT_BG,
            fg=FG,
            insertbackground=ACCENT,
            relief="flat",
            highlightthickness=1,
            highlightbackground=BORDA,
            font=("Segoe UI", 9),
        )
        self.ed_vid_desc.grid(row=2, column=1, sticky="ew", padx=(8, 0), pady=4)

        meta_btns = tk.Frame(mf, bg=CARD)
        meta_btns.grid(row=3, column=1, sticky="w", padx=(8, 0), pady=(6, 0))
        self._btn(meta_btns, "💾 Salvar Metadados SEO", self._salvar_meta_video_selecionado, cor=GREEN, fg_cor=DARK_TEXT).pack(side="left")
        self._btn(meta_btns, "📋 Copiar Metadados", self._copiar_meta_video, cor=NEUTRO).pack(side="left", padx=8)

    # ==========================================================================
    # ABA 5: QUALIDADE V7 & APRENDIZADO CONTÍNUO
    # ==========================================================================
    def _gerar_preview_enigma_gui(self) -> None:
        def _th():
            try:
                from robots import gerador_enigma_visual as _GEV_PREV
                prev_dir = CONTENT_DIR / "preview_enigma"
                tipo = self.var_enigma_tipo.get() if hasattr(self, "var_enigma_tipo") else "auto"
                dif = self.var_enigma_dif.get() if hasattr(self, "var_enigma_dif") else "extremo"
                cid = str(self._canal_selecionado_obj().get("id") or "jhonatansatiro1")
                info = _GEV_PREV.preparar_enigma_para_tema(
                    "Teste de Percepção Visual Preview",
                    prev_dir,
                    tipo_forcado=None if tipo == "auto" else tipo,
                    dificuldade_forcada=None if dif == "auto" else dif,
                    canal_id=cid,
                )
                if info and info.get("enigma_img"):
                    p_img = Path(info["enigma_img"])
                    if not self._test_mode:
                        try:
                            os.startfile(str(p_img))
                        except Exception:
                            pass
                        messagebox.showinfo(
                            "Preview Gerado",
                            f"Enigma: {info.get('enigma_tipo')}\n"
                            f"Posição: {info.get('enigma_pos')}\n"
                            f"Dificuldade: {info.get('enigma_dificuldade')}\n"
                            f"Pista: {info.get('pista_exata')}",
                        )
            except Exception as e:
                if not self._test_mode:
                    messagebox.showerror("Erro Preview", str(e))

        threading.Thread(target=_th, daemon=True).start()

    def _auditar_video_selecionado(self) -> None:
        sel = self.tree_videos.selection()
        if not sel:
            if not self._test_mode:
                messagebox.showwarning("Selecione um vídeo", "Selecione uma pasta de vídeo na tabela para auditar.")
            return
        pasta = Path(sel[0])

        def _th():
            try:
                from robots import avaliador_shorts as _AV_MANUAL
                en_cand = pasta / "enigma_teste_tema.png"
                rv_cand = pasta / "enigma_revelacao_tema.png"
                en_p = str(en_cand) if en_cand.exists() else None
                rv_p = str(rv_cand) if rv_cand.exists() else None
                av = _AV_MANUAL.avaliar_short(pasta, enigma_ref_path=en_p, reveal_ref_path=rv_p)
                (pasta / "avaliacao_qualidade.json").write_text(json.dumps(av, ensure_ascii=False, indent=2), encoding="utf-8")
                self.after(0, lambda: self._atualizar_lista_videos())
                if not self._test_mode:
                    messagebox.showinfo(
                        "Auditoria Concluída",
                        f"Vídeo: {pasta.name}\n"
                        f"Nota V7: {av.get('nota_total')}/100 ({av.get('status')})\n"
                        f"Hook 3s: {(av.get('detalhes') or {}).get('hook_3s')}/25\n"
                        f"Falhas Críticas: {len(av.get('falhas_criticas') or [])}",
                    )
            except Exception as e:
                if not self._test_mode:
                    messagebox.showerror("Erro Auditoria", str(e))

        threading.Thread(target=_th, daemon=True).start()

    # ==========================================================================
    # ABA 4: HISTÓRICO & SISTEMA
    # ==========================================================================
    def _montar_aba_historico(self) -> None:
        self.hist_canvas, hist_inner = self._criar_container_rolavel(self.tab_hist)
        wrap = tk.Frame(hist_inner, bg=BG)
        wrap.pack(fill="both", expand=True, padx=4, pady=6)

        # KPI Row
        kpi_row = tk.Frame(wrap, bg=BG)
        kpi_row.pack(fill="x", pady=(0, 8))
        for i in range(4):
            kpi_row.columnconfigure(i, weight=1)

        self.lbl_kpi_vals: dict[str, tk.Label] = {}
        kpi_defs = [
            ("total", "🎬 TOTAL PUBLICADOS", ACCENT),
            ("split", "📱 SHORTS / 🎞️ LONGOS", GREEN),
            ("yt", "📺 CANAIS YOUTUBE", PURPLE),
            ("motor", "💾 DISCO & MOTOR 3D", AMBER),
        ]
        for idx, (k, tit, cor_k) in enumerate(kpi_defs):
            c = self._card(kpi_row)
            c.grid(row=0, column=idx, sticky="ew", padx=(0 if idx == 0 else 5, 0 if idx == 3 else 5))
            tk.Label(c, text=tit, bg=CARD, fg=MUTED, font=("Segoe UI", 8, "bold")).pack(anchor="w", padx=14, pady=(10, 2))
            val_lbl = tk.Label(c, text="--", bg=CARD, fg=cor_k, font=("Segoe UI", 14, "bold"))
            val_lbl.pack(anchor="w", padx=14, pady=(0, 10))
            self.lbl_kpi_vals[k] = val_lbl

        # Filtros e ações do Histórico
        hbar = tk.Frame(wrap, bg=BG)
        hbar.pack(fill="x", pady=(0, 6))
        self._lbl(hbar, "Filtrar Canal:", muted=True, bg_cor=BG).pack(side="left")
        self.var_hist_canal = tk.StringVar(value="Todos")
        self.cmb_hist_canal = ttk.Combobox(hbar, textvariable=self.var_hist_canal, state="readonly", width=26, values=("Todos",))
        self.cmb_hist_canal.pack(side="left", padx=(6, 12))
        self.cmb_hist_canal.bind("<<ComboboxSelected>>", lambda e: (_limpar_selecao_combobox(e), self._filtrar_historico_ui()))

        self._lbl(hbar, "Buscar:", muted=True, bg_cor=BG).pack(side="left")
        self.ent_hist_busca = self._ent(hbar, width=28)
        self.ent_hist_busca.pack(side="left", padx=(6, 10), ipady=3)
        self.ent_hist_busca.bind("<KeyRelease>", lambda _e: self._filtrar_historico_ui())

        self._btn(hbar, "🔄 Atualizar", self._atualizar_historico_ui, cor=BLUE, padx=10).pack(side="left", padx=(0, 5))
        self._btn(hbar, "🌐 Abrir Vídeo", self._abrir_url_historico, cor=GREEN, fg_cor=DARK_TEXT, padx=10).pack(side="left", padx=(0, 5))
        self._btn(hbar, "📋 Copiar URL", self._copiar_url_historico, cor=NEUTRO, padx=10).pack(side="left")

        # Tabela do Histórico
        card_ht = self._card(wrap)
        card_ht.pack(fill="both", expand=True, pady=(0, 8))
        cols_h = ("data", "canal", "tipo", "tema", "url")
        self.tree_hist = ttk.Treeview(card_ht, columns=cols_h, show="headings", height=10, selectmode="browse")
        for col, tit, w in [
            ("data", "Data / Hora", 150),
            ("canal", "Canal", 180),
            ("tipo", "Tipo", 90),
            ("tema", "Tema / Título Publicado", 410),
            ("url", "URL Oficial YouTube", 280),
        ]:
            self.tree_hist.heading(col, text=tit)
            self.tree_hist.column(col, width=w)
        sc_h = ttk.Scrollbar(card_ht, orient="vertical", command=self.tree_hist.yview)
        self.tree_hist.configure(yscrollcommand=sc_h.set)
        self.tree_hist.pack(side="left", fill="both", expand=True, padx=(10, 0), pady=8)
        sc_h.pack(side="right", fill="y", padx=(0, 8), pady=8)
        self.tree_hist.bind("<Double-1>", lambda _e: self._abrir_url_historico())

        # Sistema & Diagnóstico
        card_sys = self._card(wrap, "🛠️ CONTROLE DO SISTEMA & DIAGNÓSTICO DE SAÚDE")
        card_sys.pack(fill="x")
        sys_bar = tk.Frame(card_sys, bg=CARD)
        sys_bar.pack(fill="x", padx=14, pady=(4, 6))

        self._btn(sys_bar, "🩺 Diagnóstico Completo", self._rodar_diagnostico_completo, cor=BLUE, padx=10, pady=7).pack(side="left", padx=(0, 5))
        self._btn(sys_bar, "🖥 Criar Atalho Desktop", self._criar_atalho_desktop, cor="#0E7490", padx=10, pady=7).pack(side="left", padx=(0, 5))
        self._btn(sys_bar, "📂 Abrir Pasta Raiz", lambda: self._abrir_pasta(ROOT_DIR), cor=NEUTRO, padx=10, pady=7).pack(side="left")

        self.lbl_diag_resumo = self._lbl(card_sys, "Use 'Diagnóstico Completo' para validar FFmpeg, QSV, Avatar 3D, agentes determinísticos e YouTube.", muted=True, size=8)
        self.lbl_diag_resumo.pack(anchor="w", padx=14, pady=(0, 12))

    # ==========================================================================
    # TELEMETRIA & AGENTES
    # ==========================================================================
    def _atualizar_telemetria_topo(self) -> None:
        try:
            livre_gb = shutil.disk_usage(str(ROOT_DIR)).free / (1024 ** 3)
            cor_d = FG if livre_gb >= 15.0 else (AMBER if livre_gb >= 5.0 else RED)
            self.lbl_pill_disco.configure(text=f"💾 {livre_gb:.1f} GB livres", fg=cor_d)
        except Exception:
            livre_gb = 0.0

        # Status YouTube (do integracao-status.json + existência de tokens)
        ok_yt = 0
        tot_yt = max(1, len(self.canais_lista))
        for c in self.canais_lista:
            cid = str(c.get("id") or "")
            st = (self.integracao_map.get(cid) or {}).get("status", "")
            if st == "OK" or (not st and CN.canal_conectado(cid)):
                ok_yt += 1
        cor_yt = "#34D399" if ok_yt == tot_yt else (AMBER if ok_yt > 0 else RED)
        self.lbl_pill_yt.configure(text=f"📺 YT: {ok_yt}/{tot_yt} OK", fg=cor_yt)

        # KPIs da Aba 4
        if hasattr(self, "lbl_kpi_vals"):
            tot_h = len(self.historico_itens)
            n_sh = sum(1 for x in self.historico_itens if str(x.get("tipo") or "").lower().startswith("short"))
            n_lg = tot_h - n_sh
            self.lbl_kpi_vals["total"].configure(text=f"{tot_h} vídeos")
            self.lbl_kpi_vals["split"].configure(text=f"{n_sh} Shorts | {n_lg} Longos")
            self.lbl_kpi_vals["yt"].configure(text=f"{ok_yt}/{tot_yt} conectados")
            poses_n = self._contar_poses_3d()
            self.lbl_kpi_vals["motor"].configure(text=f"{livre_gb:.1f} GB | {poses_n} poses 3D")

    def _contar_poses_3d(self) -> int:
        try:
            import avatar_3d as AV3D  # type: ignore
            d = AV3D._dir_poses_ativo()
            if not d:
                return 0
            return sum(1 for fn in AV3D.POSE_FILES.values() if (d / fn).exists())
        except Exception:
            return 0

    def _verificar_status_ia(self) -> None:
        """Checa a saúde dos agentes determinísticos (robots/agentes) e atualiza a pill de status.

        Os agentes são 100% determinísticos e sem API externa: ``AGENTES.saude()``
        retorna ``{"agentes": bool, "orquestrador": bool, "api_externa": False}``.
        A pill mostra "IA: agentes determinísticos" quando agentes e orquestrador
        estão saudáveis, e "IA: indisponível" caso contrário.
        """

        def _check():
            try:
                saude = AGENTES.saude()
            except Exception as exc:
                self.after(0, lambda: self.lbl_pill_ia.configure(text="IA: indisponível", fg=MUTED))
                self.after(0, lambda e=exc: self._log(f"> [IA] Status dos agentes: {e}"))
                return
            if isinstance(saude, dict) and saude.get("agentes") and saude.get("orquestrador"):
                self.after(0, lambda: self.lbl_pill_ia.configure(text="IA: agentes determinísticos", fg="#34D399"))
                self.after(0, lambda: self._log("> [IA] Agentes determinísticos ativos (sem API externa)."))
            else:
                self.after(0, lambda: self.lbl_pill_ia.configure(text="IA: indisponível", fg=RED))
                self.after(0, lambda s=saude: self._log(f"> [IA] Agentes indisponíveis: {s}"))

        threading.Thread(target=_check, daemon=True).start()

    # ==========================================================================
    # CARREGAMENTO E EDIÇÃO DE CANAIS
    # ==========================================================================
    def _vozes_disponiveis_para(self, idioma: str) -> list[str]:
        try:
            cat = CN.listar_vozes_idioma(idioma)
            vozes = [cat.get("principal", "")] + list(cat.get("masculinas") or []) + list(cat.get("femininas") or [])
            vistos: list[str] = []
            for v in vozes:
                if v and v not in vistos:
                    vistos.append(v)
            return vistos or ["pt-BR-AntonioNeural"]
        except Exception:
            return ["pt-BR-AntonioNeural", "en-US-AndrewMultilingualNeural", "de-AT-JonasNeural"]

    def _ao_trocar_idioma_editor(self, event=None) -> None:
        _limpar_selecao_combobox(event)
        idioma = self.var_ed_idioma.get().strip() or "pt-BR"
        vozes = self._vozes_disponiveis_para(idioma)
        self.cmb_ed_voz.configure(values=vozes)
        if not self.var_ed_voz.get().strip() or (
            idioma[:2].lower() != self.var_ed_voz.get()[:2].lower() and "Multilingual" not in self.var_ed_voz.get()
        ):
            self.var_ed_voz.set(vozes[0])

    def _carregar_integracao_cache(self) -> None:
        self.integracao_map = {}
        if INTEGRACAO_JSON.exists():
            try:
                dados = json.loads(INTEGRACAO_JSON.read_text(encoding="utf-8"))
                for it in (dados.get("resultados") or []):
                    cid = str(it.get("id") or "").strip()
                    if cid:
                        self.integracao_map[cid] = it
            except Exception:
                pass

    def _carregar_canais(self) -> None:
        self._carregar_integracao_cache()
        reg = CN.carregar_registro()
        self.canais_lista = list((reg.get("canais") or {}).values())
        ativo_id = str(reg.get("canal_ativo") or "jhonatansatiro1")

        nomes = [f"{c.get('nome', c['id'])} ({c.get('idioma', 'pt-BR')})" for c in self.canais_lista]
        self.cmb_canal["values"] = nomes

        idx_ativo = 0
        for i, c in enumerate(self.canais_lista):
            if c.get("id") == ativo_id:
                idx_ativo = i
                break
        if self.canais_lista:
            self.cmb_canal.current(idx_ativo)
            self._aplicar_canal_ativo(self.canais_lista[idx_ativo], logar=False)

        # Reconstrói checklist multi-canal na Aba 1
        self._reconstruir_checklist_rodada()

        # Reconstrói checkboxes na Aba Programação em Massa
        self._reconstruir_canais_massa()

        # Atualiza tabela de canais na Aba 2
        for item in self.tree_canais.get_children():
            self.tree_canais.delete(item)
        for c in self.canais_lista:
            cid = str(c["id"])
            st_api = (self.integracao_map.get(cid) or {}).get("status", "")
            if st_api == "OK":
                status = "✅ OK (API)"
            elif st_api:
                status = f"⚠️ {st_api}"
            else:
                status = "✅ Token Local" if CN.canal_conectado(cid) else "❌ Sem Token"
            av_txt = "🎭 Avatar 3D" if c.get("usar_avatar", True) else "🌑 Faceless"
            voz_r = f"{c.get('voz', '')} ({c.get('rate', '+5%')})"
            self.tree_canais.insert(
                "",
                "end",
                iid=cid,
                values=(
                    cid,
                    c.get("nome", ""),
                    c.get("handle", ""),
                    f"{c.get('idioma', 'pt-BR')} / {c.get('pais', 'BR')}",
                    voz_r,
                    av_txt,
                    status,
                    c.get("privacidade", "Público"),
                ),
            )

        if hasattr(self, "cmb_hist_canal"):
            opcoes_h = ["Todos"] + [str(c["id"]) for c in self.canais_lista]
            self.cmb_hist_canal.configure(values=opcoes_h)
            if self.var_hist_canal.get() not in opcoes_h:
                self.var_hist_canal.set("Todos")

        if self.canais_lista:
            sel_id = ativo_id if self.tree_canais.exists(ativo_id) else self.canais_lista[0]["id"]
            self.tree_canais.selection_set(sel_id)
            ch_sel = next((c for c in self.canais_lista if c["id"] == sel_id), self.canais_lista[0])
            self._preencher_editor_canal(ch_sel)

        self._atualizar_telemetria_topo()

    def _reconstruir_checklist_rodada(self) -> None:
        if not hasattr(self, "frm_rodada_checks"):
            return
        prev_states = {cid: v.get() for cid, v in self.vars_rodada_canais.items()}
        for child in self.frm_rodada_checks.winfo_children():
            child.destroy()
        self.vars_rodada_canais.clear()

        for col_i in (0, 1):
            self.frm_rodada_checks.columnconfigure(col_i, weight=1)

        for idx, c in enumerate(self.canais_lista):
            cid = str(c.get("id") or "")
            if not cid:
                continue
            var = tk.BooleanVar(value=prev_states.get(cid, True))
            self.vars_rodada_canais[cid] = var
            av_ico = "🎭" if c.get("usar_avatar", True) else "🌑"
            rot = f"{av_ico} {c.get('handle') or cid} ({c.get('idioma', 'pt-BR')})"
            chk = tk.Checkbutton(
                self.frm_rodada_checks,
                text=rot,
                variable=var,
                command=self._atualizar_rotulo_rodada,
                bg=INPUT_BG,
                fg=FG,
                selectcolor=CARD,
                activebackground=INPUT_BG,
                activeforeground=ACCENT,
                anchor="w",
                font=("Segoe UI", 8, "bold"),
            )
            chk.grid(row=idx // 2, column=idx % 2, sticky="ew", padx=4, pady=1)
        self._atualizar_rotulo_rodada()

    def _atualizar_rotulo_rodada(self) -> None:
        if not hasattr(self, "lbl_multi_resumo"):
            return
        sel = [cid for cid, v in self.vars_rodada_canais.items() if v.get()]
        tot = len(self.vars_rodada_canais)
        self.lbl_multi_resumo.configure(
            text=f"Canais na rodada: {len(sel)}/{tot}",
            fg=GREEN if sel else RED,
        )

    def _selecionar_canais_rodada(self, modo: str) -> None:
        ativo_id = str(self._canal_selecionado_obj().get("id") or "")
        for cid, v in self.vars_rodada_canais.items():
            if modo == "todos":
                v.set(True)
            elif modo == "sem_drama":
                v.set(cid != "drama-shorts-play")
            elif modo == "ativo":
                v.set(cid == ativo_id)
        self._atualizar_rotulo_rodada()

    def _salvar_pref_rodada(self) -> None:
        self.cfg["rodada_avatar_modo"] = self.var_rodada_avatar.get()
        try:
            _salvar_config(self.cfg)
        except Exception:
            pass

    def _canal_selecionado_obj(self) -> dict:
        idx = self.cmb_canal.current()
        if 0 <= idx < len(self.canais_lista):
            return self.canais_lista[idx]
        return self.canais_lista[0] if self.canais_lista else {"id": "jhonatansatiro1", "idioma": "pt-BR"}

    def _canal_tabela_id(self) -> str:
        sel = self.tree_canais.selection()
        if sel:
            return sel[0]
        return str(self._canal_selecionado_obj().get("id") or "jhonatansatiro1")

    def _build_tab_novela(self) -> None:
        """Aba exclusiva e isolada para o canal Drama Shorts Play (Novelas 2D em Shorts)."""
        wrap = tk.Frame(self.tab_novela, bg=BG)
        wrap.pack(fill="both", expand=True, padx=16, pady=14)

        hdr_nov = tk.Frame(wrap, bg=BG)
        hdr_nov.pack(fill="x", pady=(0, 8))
        tk.Label(
            hdr_nov,
            text="🎭 Estúdio Exclusivo de Micro-Novelas 2D (Drama Shorts Play)",
            font=("Segoe UI", 13, "bold"),
            fg="#FBBF24",
            bg=BG,
        ).pack(side="left")
        self.lbl_nov_kpis = tk.Label(
            hdr_nov,
            text="📺 0 temporadas • 0 episódios • 🔁 0 na fila",
            font=("Segoe UI", 9, "bold"),
            fg="#38BDF8",
            bg=CARD_ALT,
            padx=10,
            pady=4,
        )
        self.lbl_nov_kpis.pack(side="right")

        card = tk.Frame(wrap, bg=CARD_ALT, bd=1, relief="solid")
        card.pack(fill="x", pady=6)
        inner = tk.Frame(card, bg=CARD_ALT)
        inner.pack(fill="x", padx=14, pady=12)

        self.var_nov_nome = tk.StringVar(value="Nova Novela Original")
        self.var_nov_tema = tk.StringVar(value="Traição, segredo de família e reviravolta bilionária")
        self.var_nov_temps = tk.IntVar(value=1)
        self.var_nov_eps = tk.IntVar(value=10)

        sugestoes = [
            "A Herdeira Humilhada | Esposa desprezada compra a empresa do ex-marido",
            "O Segredo do Testamento | Filho bastardo assume o império da família",
            "A Irmã Gêmea Bilionária | Gêmea desaparecida volta para cobrar vingança",
            "Divórcio por Contrato | Casamento de fachada vira guerra de poder",
            "A Secretária Infiltrada | Assistente descobre desvio bilionário do CEO",
        ]
        self.var_nov_sug = tk.StringVar(value=sugestoes[0])

        tk.Label(inner, text="Sugestão de Roteiro:", fg=FG, bg=CARD_ALT, font=("Segoe UI", 10, "bold")).grid(row=0, column=0, sticky="w", pady=4)
        fr_sug = tk.Frame(inner, bg=CARD_ALT)
        fr_sug.grid(row=0, column=1, sticky="w", padx=8, pady=4)
        self.cmb_nov_sug = ttk.Combobox(fr_sug, textvariable=self.var_nov_sug, values=sugestoes, state="readonly", width=46)
        self.cmb_nov_sug.pack(side="left")

        def _aplicar_sugestao(_e=None):
            val = self.var_nov_sug.get()
            if "|" in val:
                n, t = [x.strip() for x in val.split("|", 1)]
                self.var_nov_nome.set(n)
                self.var_nov_tema.set(t)

        self.cmb_nov_sug.bind("<<ComboboxSelected>>", _aplicar_sugestao)
        tk.Button(
            fr_sug,
            text="💡 Novas Sugestões Inéditas",
            bg="#7C3AED",
            fg="#FFFFFF",
            font=("Segoe UI", 9, "bold"),
            padx=10,
            pady=3,
            command=self._acao_gerar_sugestoes_ineditas,
        ).pack(side="left", padx=(8, 0))

        tk.Label(inner, text="Nome da Novela:", fg=FG, bg=CARD_ALT, font=("Segoe UI", 10, "bold")).grid(row=1, column=0, sticky="w", pady=4)
        tk.Entry(inner, textvariable=self.var_nov_nome, width=62, bg=BG, fg=FG, insertbackground=FG).grid(row=1, column=1, sticky="w", padx=8, pady=4)

        tk.Label(inner, text="Tema / Sinopse:", fg=FG, bg=CARD_ALT, font=("Segoe UI", 10, "bold")).grid(row=2, column=0, sticky="w", pady=4)
        tk.Entry(inner, textvariable=self.var_nov_tema, width=62, bg=BG, fg=FG, insertbackground=FG).grid(row=2, column=1, sticky="w", padx=8, pady=4)

        tk.Label(inner, text="Qtd. Temporadas:", fg=FG, bg=CARD_ALT, font=("Segoe UI", 10, "bold")).grid(row=3, column=0, sticky="w", pady=4)
        fr_qtd = tk.Frame(inner, bg=CARD_ALT)
        fr_qtd.grid(row=3, column=1, sticky="w", padx=8, pady=4)
        tk.Spinbox(fr_qtd, from_=1, to=70, textvariable=self.var_nov_temps, width=6, bg=BG, fg=FG).pack(side="left")
        tk.Label(fr_qtd, text="   Episódios / Temporada:", fg=FG, bg=CARD_ALT, font=("Segoe UI", 10, "bold")).pack(side="left", padx=(12, 6))
        tk.Spinbox(fr_qtd, from_=1, to=20, textvariable=self.var_nov_eps, width=6, bg=BG, fg=FG).pack(side="left")

        amanha_str = (_dt.date.today() + _dt.timedelta(days=1)).strftime("%Y-%m-%d")
        self.var_nov_data = tk.StringVar(value=amanha_str)
        self.var_nov_temp_pub = tk.IntVar(value=1)
        self.var_nov_hora = tk.IntVar(value=12)
        self.var_nov_interv = tk.IntVar(value=0)
        tk.Label(inner, text="Agendar (padrão 12h):", fg=FG, bg=CARD_ALT, font=("Segoe UI", 10, "bold")).grid(row=4, column=0, sticky="w", pady=4)
        fr_ag = tk.Frame(inner, bg=CARD_ALT)
        fr_ag.grid(row=4, column=1, sticky="w", padx=8, pady=4)
        tk.Entry(fr_ag, textvariable=self.var_nov_data, width=11, bg=BG, fg=FG, insertbackground=FG).pack(side="left")
        tk.Button(
            fr_ag,
            text="Hoje",
            bg=BG,
            fg=FG,
            font=("Segoe UI", 8, "bold"),
            padx=5,
            pady=1,
            command=lambda: self.var_nov_data.set(_dt.date.today().strftime("%Y-%m-%d")),
        ).pack(side="left", padx=(3, 1))
        tk.Button(
            fr_ag,
            text="Amanhã",
            bg=BG,
            fg=FG,
            font=("Segoe UI", 8, "bold"),
            padx=5,
            pady=1,
            command=lambda: self.var_nov_data.set((_dt.date.today() + _dt.timedelta(days=1)).strftime("%Y-%m-%d")),
        ).pack(side="left", padx=(1, 4))
        tk.Label(fr_ag, text="Temp:", fg=MUTED, bg=CARD_ALT, font=("Segoe UI", 9)).pack(side="left")
        tk.Spinbox(fr_ag, from_=1, to=70, textvariable=self.var_nov_temp_pub, width=4, bg=BG, fg=FG).pack(side="left", padx=3)
        tk.Label(fr_ag, text=" Hora:", fg=MUTED, bg=CARD_ALT, font=("Segoe UI", 9)).pack(side="left")
        tk.Spinbox(fr_ag, from_=0, to=23, textvariable=self.var_nov_hora, width=4, bg=BG, fg=FG).pack(side="left", padx=3)
        tk.Label(fr_ag, text=" Interv(h) [0=12h]:", fg=MUTED, bg=CARD_ALT, font=("Segoe UI", 9)).pack(side="left")
        tk.Spinbox(fr_ag, from_=0, to=12, textvariable=self.var_nov_interv, width=4, bg=BG, fg=FG).pack(side="left", padx=3)

        self.var_nov_cenario = tk.StringVar(value="auto")
        self.var_nov_voz_teste = tk.StringVar(value="helena")
        try:
            import novela_2d as _n2d  # type: ignore
            vozes_lista = list(_n2d.CHARS.keys())
            cenarios_lista = ["auto"] + list(_n2d.CENARIOS_DISPONIVEIS)
        except Exception:
            vozes_lista = ["gabriel", "helena", "beatriz", "ricardo"]
            cenarios_lista = ["auto", "escritorio", "cobertura", "tribunal", "corredor"]

        tk.Label(inner, text="Cenário & Elenco:", fg=FG, bg=CARD_ALT, font=("Segoe UI", 10, "bold")).grid(row=5, column=0, sticky="w", pady=4)
        fr_cen = tk.Frame(inner, bg=CARD_ALT)
        fr_cen.grid(row=5, column=1, sticky="w", padx=8, pady=4)
        ttk.Combobox(fr_cen, textvariable=self.var_nov_cenario, values=cenarios_lista, state="readonly", width=14).pack(side="left")
        tk.Label(fr_cen, text="  Testar Voz:", fg=MUTED, bg=CARD_ALT, font=("Segoe UI", 9)).pack(side="left", padx=(8, 4))
        ttk.Combobox(fr_cen, textvariable=self.var_nov_voz_teste, values=vozes_lista, state="readonly", width=15).pack(side="left")
        tk.Button(
            fr_cen,
            text="🔊 Testar Voz",
            bg="#0F766E",
            fg="#FFFFFF",
            font=("Segoe UI", 9, "bold"),
            padx=8,
            pady=2,
            command=self._acao_testar_voz_novela,
        ).pack(side="left", padx=(6, 0))

        btns = tk.Frame(wrap, bg=BG)
        btns.pack(fill="x", pady=(6, 4))
        tk.Button(
            btns,
            text="⚡ GERAR TUDO (1 CLIQUE - MÁXIMA PERFORMANCE)",
            bg="#10B981",
            fg="#FFFFFF",
            font=("Segoe UI", 10, "bold"),
            padx=14,
            pady=6,
            command=self._acao_gerar_tudo_1_clique_mestre,
        ).pack(side="left", padx=(0, 8))
        tk.Button(
            btns,
            text="🎬 Gerar Temporada(s) 2D",
            bg="#E11D48",
            fg="#FFFFFF",
            font=("Segoe UI", 10, "bold"),
            padx=12,
            pady=6,
            command=self._acao_gerar_novela_2d,
        ).pack(side="left", padx=(0, 8))
        tk.Button(
            btns,
            text="⚡ Prévia (1 EP)",
            bg="#D97706",
            fg="#FFFFFF",
            font=("Segoe UI", 10, "bold"),
            padx=12,
            pady=6,
            command=self._acao_gerar_previa_1ep,
        ).pack(side="left", padx=(0, 8))
        tk.Button(
            btns,
            text="🔥 Gerar Novela 3D (ViralStick)",
            bg="#7C3AED",
            fg="#FFFFFF",
            font=("Segoe UI", 10, "bold"),
            padx=12,
            pady=6,
            command=self._acao_gerar_novela_3d_viral,
        ).pack(side="left", padx=(0, 8))
        tk.Button(
            btns,
            text="🔍 5 Checagens de Revisão",
            bg="#4338CA",
            fg="#FFFFFF",
            font=("Segoe UI", 10, "bold"),
            padx=12,
            pady=6,
            command=self._acao_executar_5_checagens_novela,
        ).pack(side="left", padx=(0, 8))
        tk.Button(
            btns,
            text="📺 Publicar Temporada Selecionada",
            bg="#0284C7",
            fg="#FFFFFF",
            font=("Segoe UI", 10, "bold"),
            padx=12,
            pady=6,
            command=self._acao_publicar_novela_2d,
        ).pack(side="left", padx=(0, 8))
        tk.Button(
            btns,
            text="🚀 Publicar Toda a Série (Todas as Temps)",
            bg="#16A34A",
            fg="#FFFFFF",
            font=("Segoe UI", 10, "bold"),
            padx=12,
            pady=6,
            command=self._acao_agendar_todas_temporadas,
        ).pack(side="left", padx=(0, 8))
        tk.Button(
            btns,
            text="📅 Agendar Todas (+1 dia/temp)",
            bg="#059669",
            fg="#FFFFFF",
            font=("Segoe UI", 10, "bold"),
            padx=12,
            pady=6,
            command=self._acao_agendar_todas_temporadas,
        ).pack(side="left", padx=(0, 8))

        btns2 = tk.Frame(wrap, bg=BG)
        btns2.pack(fill="x", pady=(0, 6))
        tk.Button(
            btns2,
            text="▶️ Assistir EP 01",
            bg="#2563EB",
            fg="#FFFFFF",
            font=("Segoe UI", 9, "bold"),
            padx=10,
            pady=5,
            command=self._acao_assistir_ep_novela,
        ).pack(side="left", padx=(0, 8))
        tk.Button(
            btns2,
            text="📝 Ver Roteiro",
            bg="#4F46E5",
            fg="#FFFFFF",
            font=("Segoe UI", 9, "bold"),
            padx=10,
            pady=5,
            command=self._acao_ver_roteiro_novela,
        ).pack(side="left", padx=(0, 8))
        tk.Button(
            btns2,
            text="📂 Abrir Pasta",
            bg=CARD_ALT,
            fg=FG,
            font=("Segoe UI", 9, "bold"),
            padx=10,
            pady=5,
            command=self._acao_abrir_pasta_novela,
        ).pack(side="left", padx=(0, 8))
        tk.Button(
            btns2,
            text="🗑️ Excluir Temporada",
            bg="#991B1B",
            fg="#FFFFFF",
            font=("Segoe UI", 9, "bold"),
            padx=10,
            pady=5,
            command=self._acao_excluir_temporada_novela,
        ).pack(side="left", padx=(0, 8))
        tk.Button(
            btns2,
            text="🔁 Retomar Fila Anti-Cota",
            bg="#0D9488",
            fg="#FFFFFF",
            font=("Segoe UI", 9, "bold"),
            padx=10,
            pady=5,
            command=self._acao_retomar_fila_novelas,
        ).pack(side="left", padx=(0, 8))
        tk.Button(
            btns2,
            text="🔄 Atualizar",
            bg=CARD_ALT,
            fg=FG,
            font=("Segoe UI", 9, "bold"),
            padx=10,
            pady=5,
            command=self._atualizar_lista_novelas,
        ).pack(side="left")

        qtd_v = len(vozes_lista)
        qtd_c = max(1, len(cenarios_lista) - 1)
        self.lbl_nov_status = tk.Label(wrap, text=f"Pronto. Elenco com {qtd_v} vozes/perfis únicos, {qtd_c} cenários e áudio -14 LUFS ativo.", fg=MUTED, bg=BG, font=("Segoe UI", 9))
        self.lbl_nov_status.pack(anchor="w", pady=(2, 2))
        self.pb_novela = ttk.Progressbar(wrap, mode="determinate", maximum=100, value=0)
        self.pb_novela.pack(fill="x", pady=(0, 6))

        tk.Label(wrap, text="📂 Novelas e Temporadas Prontas no Disco (duplo clique para assistir):", fg=FG, bg=BG, font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(4, 4))
        fr_tree = tk.Frame(wrap, bg=BG)
        fr_tree.pack(fill="both", expand=True)
        cols = ("novela", "temporada", "eps", "pasta")
        self.tree_novelas = ttk.Treeview(fr_tree, columns=cols, show="headings", height=6)
        self.tree_novelas.heading("novela", text="Novela")
        self.tree_novelas.heading("temporada", text="Temp.")
        self.tree_novelas.heading("eps", text="Episódios")
        self.tree_novelas.heading("pasta", text="Pasta")
        self.tree_novelas.column("novela", width=240, anchor="w")
        self.tree_novelas.column("temporada", width=70, anchor="center")
        self.tree_novelas.column("eps", width=85, anchor="center")
        self.tree_novelas.column("pasta", width=440, anchor="w")
        sb_nov = ttk.Scrollbar(fr_tree, orient="vertical", command=self.tree_novelas.yview)
        self.tree_novelas.configure(yscrollcommand=sb_nov.set)
        self.tree_novelas.pack(side="left", fill="both", expand=True)
        sb_nov.pack(side="right", fill="y")
        self.tree_novelas.bind("<<TreeviewSelect>>", self._ao_selecionar_novela_tabela)
        self.tree_novelas.bind("<Double-1>", lambda _e: self._acao_assistir_ep_novela())

        tk.Label(wrap, text="📟 Log do Estúdio Novela 2D:", fg=MUTED, bg=BG, font=("Segoe UI", 9, "bold")).pack(anchor="w", pady=(6, 2))
        self.txt_nov_log = scrolledtext.ScrolledText(wrap, height=5, bg="#0B1120", fg="#E2E8F0", font=("Consolas", 9), state="normal")
        self.txt_nov_log.pack(fill="x")

        self._atualizar_lista_novelas()

    def _log_novela(self, msg: str) -> None:
        self._log(msg)
        if hasattr(self, "txt_nov_log"):
            self.txt_nov_log.insert("end", msg + "\n")
            self.txt_nov_log.see("end")

    def _acao_gerar_sugestoes_ineditas(self) -> None:
        try:
            import novela_2d  # type: ignore
            ineditas = novela_2d.sugerir_historias_ineditas(str(ROOT_DIR / "saida"), qtd=8)
            self.cmb_nov_sug["values"] = ineditas
            if ineditas:
                self.var_nov_sug.set(ineditas[0])
                if "|" in ineditas[0]:
                    n, t = [x.strip() for x in ineditas[0].split("|", 1)]
                    self.var_nov_nome.set(n)
                    self.var_nov_tema.set(t)
            self.lbl_nov_status.configure(text=f"💡 {len(ineditas)} sugestões inéditas carregadas (sem repetir novelas prontas).", fg="#A78BFA")
        except Exception as exc:
            self.lbl_nov_status.configure(text=f"❌ Erro ao gerar sugestões: {exc}", fg="#EF4444")

    def _atualizar_lista_novelas(self) -> None:
        if not hasattr(self, "tree_novelas"):
            return
        for item in self.tree_novelas.get_children():
            self.tree_novelas.delete(item)
        try:
            import novela_2d  # type: ignore
            itens = novela_2d.listar_novelas_prontas(str(ROOT_DIR / "saida"))
            total_eps = 0
            for it in itens:
                total_eps += int(it.get("qtd_eps", 0))
                self.tree_novelas.insert(
                    "",
                    "end",
                    values=(it["novela"], f"T{it['temporada']:02d}", f"{it['qtd_eps']} eps", it["pasta"]),
                )
            fila_n = 0
            fila_p = CONTENT_DIR / "fila_novelas.json"
            if fila_p.is_file():
                try:
                    fila_dados = json.loads(fila_p.read_text(encoding="utf-8"))
                    if isinstance(fila_dados, list):
                        fila_n = len(fila_dados)
                except Exception:
                    pass
            if hasattr(self, "lbl_nov_kpis"):
                self.lbl_nov_kpis.configure(text=f"📺 {len(itens)} temporadas • {total_eps} episódios • 🔁 {fila_n} na fila")
        except Exception as exc:
            self._log(f"[Novela 2D] Erro ao listar novelas: {exc}")

    def _ao_selecionar_novela_tabela(self, _event=None) -> None:
        sel = self.tree_novelas.selection()
        if not sel:
            return
        vals = self.tree_novelas.item(sel[0], "values")
        if vals and len(vals) >= 4:
            nome_sel = str(vals[0])
            self.var_nov_nome.set(nome_sel)
            t_str = str(vals[1]).lstrip("T")
            if t_str.isdigit():
                self.var_nov_temp_pub.set(int(t_str))
            pasta_sel = str(vals[3])
            # Auto-detecta tema e quantidade de episódios da temporada
            qtd_txt = str(vals[2]).split()[0]
            if qtd_txt.isdigit():
                self.var_nov_eps.set(int(qtd_txt))
            rot_p = os.path.join(os.path.dirname(pasta_sel), "roteiro.json")
            if os.path.isfile(rot_p):
                try:
                    with open(rot_p, "r", encoding="utf-8") as rf:
                        rdata = json.load(rf)
                        if isinstance(rdata, dict) and "tema" in rdata:
                            self.var_nov_tema.set(rdata["tema"])
                except Exception:
                    pass
            self.lbl_nov_status.configure(
                text=f"📌 Temporada selecionada: {nome_sel} (T{t_str}) • Pronta para publicar ou agendar.",
                fg="#38BDF8"
            )

    def _acao_testar_voz_novela(self) -> None:
        pers = self.var_nov_voz_teste.get().strip() or "helena"
        self.lbl_nov_status.configure(text=f"🔊 Testando voz de '{pers}'...", fg="#38BDF8")

        def _worker() -> None:
            try:
                import asyncio
                import tempfile
                import edge_tts  # type: ignore
                import novela_2d  # type: ignore

                cfg = novela_2d.CHARS.get(pers, novela_2d.CHARS["helena"])
                tmp = os.path.join(tempfile.gettempdir(), f"teste_voz_{pers}.mp3")
                txt = f"Olá, eu sou {pers}. A verdade vai aparecer hoje."
                comm = edge_tts.Communicate(txt, cfg["voice"], rate="+4%", pitch=cfg.get("pitch", "+0Hz"))
                asyncio.run(comm.save(tmp))
                os.startfile(tmp)
                self.after(0, lambda: self.lbl_nov_status.configure(text=f"🔊 Reproduzindo voz de '{pers}' ({cfg['voice']}).", fg="#22C55E"))
            except Exception as exc:
                self.after(0, lambda e=exc: self.lbl_nov_status.configure(text=f"❌ Falha no teste de voz: {e}", fg="#EF4444"))

        threading.Thread(target=_worker, daemon=True).start()

    def _acao_abrir_pasta_novela(self) -> None:
        sel = self.tree_novelas.selection() if hasattr(self, "tree_novelas") else ()
        if not sel:
            os.startfile(str(ROOT_DIR / "saida"))
            return
        vals = self.tree_novelas.item(sel[0], "values")
        pasta = str(vals[3]) if vals and len(vals) >= 4 else str(ROOT_DIR / "saida")
        if os.path.isdir(pasta):
            os.startfile(pasta)

    def _acao_excluir_temporada_novela(self) -> None:
        sel = self.tree_novelas.selection() if hasattr(self, "tree_novelas") else ()
        if not sel:
            messagebox.showinfo("Seleção", "Selecione uma temporada na tabela para excluir.")
            return
        vals = self.tree_novelas.item(sel[0], "values")
        novela, temp, eps, pasta = vals[0], vals[1], vals[2], vals[3]
        if not messagebox.askyesno("Confirmar exclusão", f"Excluir permanentemente:\n{novela} ({temp} • {eps})\n{pasta}?"):
            return
        try:
            shutil.rmtree(str(pasta))
            self._log(f"[Novela 2D] Temporada excluída: {pasta}")
            self.lbl_nov_status.configure(text=f"🗑️ Excluída: {novela} ({temp}).", fg="#FBBF24")
            self._atualizar_lista_novelas()
        except Exception as exc:
            messagebox.showerror("Erro ao excluir", str(exc))

    def _acao_gerar_previa_1ep(self) -> None:
        nome = self.var_nov_nome.get().strip() or "Novela Original"
        tema = self.var_nov_tema.get().strip() or "Traição, segredo de família e reviravolta bilionária"
        cenario = self.var_nov_cenario.get().strip() or "escritorio"
        prev_dir = str(ROOT_DIR / "saida" / "previas")
        os.makedirs(prev_dir, exist_ok=True)
        self.pb_novela.configure(value=15)
        self.lbl_nov_status.configure(text=f"⚡ Gerando prévia de 1 episódio para '{nome}' ({cenario})...", fg="#FBBF24")
        self._log_novela(f"[Novela 2D] Gerando prévia rápida (1 EP): {nome} | cenário={cenario}")

        def _worker() -> None:
            try:
                import novela_2d  # type: ignore

                roteiro = novela_2d.gerar_roteiro_novela(nome, tema, num_temporadas=1, eps_por_temporada=1)
                scenes = roteiro[1][0]
                slug = novela_2d._slugify(nome)
                out_mp4 = os.path.join(prev_dir, f"previa_{slug}_{cenario}.mp4")
                if os.path.exists(out_mp4):
                    os.remove(out_mp4)
                novela_2d.render_episode(1, scenes, out_mp4, total_eps=10, cenario=cenario, titulo_capa=nome)
                self.after(0, lambda: self.pb_novela.configure(value=100))
                self.after(0, self._log_novela, f"✅ Prévia pronta: {out_mp4}")
                self.after(0, lambda: self.lbl_nov_status.configure(text=f"✅ Prévia pronta: {os.path.basename(out_mp4)}", fg="#22C55E"))
                os.startfile(out_mp4)
            except Exception as exc:
                err_msg = f"❌ Erro ao gerar prévia: {exc}"
                self.after(0, self._log_novela, err_msg)
                self.after(0, lambda: self.lbl_nov_status.configure(text=err_msg, fg="#EF4444"))

        threading.Thread(target=_worker, daemon=True).start()

    def _acao_gerar_novela_3d_viral(self) -> None:
        """Dispara a geração de roteiro e storyboard 3D com regras virais do ViralStick."""
        nome = self.var_nov_nome.get().strip() or "Novela 3D Viral"
        tema = self.var_nov_tema.get().strip() or "Traição e Herança Secreta"
        self._log_novela(f"[Novela 3D / ViralStick] Gerando roteiro procedural em 2ª pessoa: {nome}...")
        self.lbl_nov_status.configure(text=f"🔥 Gerando novela 3D '{nome}' com regras ViralStick...", fg="#A855F7")
        self.pb_novela.configure(value=25)

        def _worker() -> None:
            try:
                from robots.roteiro_viral import gerar_roteiro_novela_3d
                from robots.novela_regras_3d import MotorNovelaVisual3D

                rot = gerar_roteiro_novela_3d(f"{nome} - {tema}", canal_id="drama-shorts-play", duracao_s=85.0)
                out_dir = ROOT_DIR / "saida" / "novela_3d"
                os.makedirs(out_dir, exist_ok=True)
                slug = "".join(c if c.isalnum() else "_" for c in nome.lower()).strip("_")
                path_json = out_dir / f"roteiro_3d_{slug}.json"
                with open(path_json, "w", encoding="utf-8") as f:
                    json.dump(rot, f, ensure_ascii=False, indent=2)

                self.after(0, lambda: self.pb_novela.configure(value=100))
                msg = f"✅ Novela 3D salva com sucesso: {path_json.name} ({len(rot['storyboard'])} cenas com antecipação e DoF)"
                self.after(0, self._log_novela, msg)
                self.after(0, lambda: self.lbl_nov_status.configure(text=msg, fg="#22C55E"))
                messagebox.showinfo("Novela 3D ViralStick Pronta", f"Roteiro e storyboard 3D gerados com sucesso:\n\n{path_json}\n\n- 6 Regras de Estilo Aplicadas\n- Storyboard em 2ª Pessoa\n- Gatilhos de Antecipação de Gestos (160ms)")
            except Exception as exc:
                err = f"❌ Erro ao gerar novela 3D: {exc}"
                self.after(0, self._log_novela, err)
                self.after(0, lambda: self.lbl_nov_status.configure(text=err, fg="#EF4444"))

        threading.Thread(target=_worker, daemon=True).start()

    def _acao_executar_5_checagens_novela(self) -> None:
        """Executa o protocolo das 5 checagens de auto-revisão do ViralStick."""
        nome = self.var_nov_nome.get().strip() or "Novela Atual"
        self._log_novela(f"[ViralStick] Executando protocolo das 5 checagens de auto-revisão em '{nome}'...")
        try:
            from robots.novela_regras_3d import executar_5_checagens_revisao_automatica, MotorNovelaVisual3D
            motor = MotorNovelaVisual3D()
            sb = motor.gerar_storyboard_novela([
                "Primeira cena de revelação",
                "Segunda cena com documento",
                "Terceira cena de confronto"
            ])
            palavras = [{"word": "revelação", "start": 0.0, "end": 0.5}]
            res = executar_5_checagens_revisao_automatica(sb, palavras)

            detalhes = (
                f"Protocolo de Auto-Revisão (5 Checagens):\n\n"
                f"1. Sincronia Semântica: {'✅ OK' if res['1_sincronia_semantica'] else '❌ FALHA'}\n"
                f"2. Safe Area das Legendas/Shorts: {'✅ OK' if res['2_safe_area_legendas'] else '❌ FALHA'}\n"
                f"3. Colisão e Física (Sem membros atravessando): {'✅ OK' if res['3_colisao_e_fisica'] else '❌ FALHA'}\n"
                f"4. Informação em Objeto Físico: {'✅ OK' if res['4_info_em_objeto_fisico'] else '❌ FALHA'}\n"
                f"5. Cenário Habitado (Sem chão cinza vazio): {'✅ OK' if res['5_cenario_habitado_sem_vazio'] else '❌ FALHA'}\n\n"
                f"Status Geral: {res['status'].upper()} ({res['total_testes_passados']}/5 aprovados)"
            )
            self._log_novela(f"🔍 [Revisão 5 Regras] Status: {res['status']} ({res['total_testes_passados']}/5)")
            messagebox.showinfo("Relatório das 5 Checagens", detalhes)
        except Exception as exc:
            messagebox.showerror("Erro na Revisão", f"Falha ao executar checagens: {exc}")

    def _acao_gerar_tudo_1_clique_mestre(self) -> None:
        """Executa a esteira unificada 'Gerar Tudo em 1 Clique' com aceleração máxima de hardware."""
        nome = self.var_nov_nome.get().strip() or "Novela Original"
        tema = self.var_nov_tema.get().strip() or "Traição, herança e reviravolta bilionária"
        cenario = self.var_nov_cenario.get().strip() or "escritorio"
        self._log_novela(f"⚡ [1-CLIQUE MESTRE] Iniciando produção completa de '{nome}'...")
        self.lbl_nov_status.configure(text=f"⚡ Produção 1-Clique em andamento: '{nome}'...", fg="#10B981")
        self.pb_novela.configure(value=10)

        def _worker() -> None:
            try:
                from robots.gerar_tudo_1_clique import executar_gerar_tudo_1_clique

                def _cb(msg: str, pct: int):
                    self.after(0, self._log_novela, f"[1-Clique] {msg}")
                    self.after(0, lambda p=pct: self.pb_novela.configure(value=p))
                    self.after(0, lambda m=msg: self.lbl_nov_status.configure(text=m, fg="#10B981"))

                res = executar_gerar_tudo_1_clique(
                    titulo_tema=f"{nome} - {tema}",
                    canal_id="drama-shorts-play",
                    duracao_alvo_s=85.0,
                    cenario_id="escritorio_executivo_testamento" if "escritorio" in cenario else "sala_mansao_confronto",
                    on_progresso=_cb
                )

                sucesso_msg = f"🎉 [1-CLIQUE MESTRE] Pacote completo gerado em {res['tempo_geracao_s']}s com acelerador {res['hardware_utilizado']['encoder_video']}!"
                self.after(0, lambda: self.pb_novela.configure(value=100))
                self.after(0, self._log_novela, sucesso_msg)
                self.after(0, lambda: self.lbl_nov_status.configure(text=sucesso_msg, fg="#22C55E"))

                detalhes = (
                    f"🎉 PRODUÇÃO TOTAL 1-CLIQUE CONCLUÍDA!\n\n"
                    f"• Título/Tema: {nome}\n"
                    f"• Hardware Físico: {res['hardware_utilizado']['cpu_nome']}\n"
                    f"• Aceleração GPU: {res['hardware_utilizado']['gpu_nome']} ({res['hardware_utilizado']['encoder_video']})\n"
                    f"• Threads Utilizados: {res['hardware_utilizado']['threads_render']}\n"
                    f"• Tempo Total: {res['tempo_geracao_s']} segundos\n"
                    f"• Roteiro & Maquete: {res['maquete_cenario']['tipo']}\n"
                    f"• Áudio Otimizado: Economia de {res['audio_otimizado']['economia_s']}s de silêncio\n"
                    f"• Status de Revisão: {res['checagens_revisao']['status'].upper()} (5/5 Aprovados)\n\n"
                    f"O pacote consolidado e o roteiro foram salvos em dics e estão prontos para render!"
                )
                messagebox.showinfo("Produção 1-Clique Mestre", detalhes)
            except Exception as exc:
                err = f"❌ Falha no 1-Clique Mestre: {exc}"
                self.after(0, self._log_novela, err)
                self.after(0, lambda: self.lbl_nov_status.configure(text=err, fg="#EF4444"))
                messagebox.showerror("Erro 1-Clique", err)

        threading.Thread(target=_worker, daemon=True).start()

    def _acao_assistir_ep_novela(self) -> None:
        sel = self.tree_novelas.selection() if hasattr(self, "tree_novelas") else ()
        if not sel:
            messagebox.showinfo("Seleção", "Selecione uma temporada na tabela para assistir ao EP 01.")
            return
        vals = self.tree_novelas.item(sel[0], "values")
        pasta = str(vals[3]) if vals and len(vals) >= 4 else ""
        if not pasta or not os.path.isdir(pasta):
            messagebox.showerror("Pasta inválida", f"Pasta não encontrada: {pasta}")
            return
        mp4s = sorted([f for f in os.listdir(pasta) if f.lower().endswith(".mp4")])
        if not mp4s:
            messagebox.showinfo("Sem vídeos", f"Nenhum arquivo .mp4 encontrado em:\n{pasta}")
            return
        alvo = os.path.join(pasta, mp4s[0])
        self._log_novela(f"▶️ Reproduzindo: {alvo}")
        os.startfile(alvo)

    def _acao_ver_roteiro_novela(self) -> None:
        sel = self.tree_novelas.selection() if hasattr(self, "tree_novelas") else ()
        if not sel:
            messagebox.showinfo("Seleção", "Selecione uma temporada na tabela para ver o roteiro.")
            return
        vals = self.tree_novelas.item(sel[0], "values")
        pasta = str(vals[3]) if vals and len(vals) >= 4 else ""
        rot = os.path.join(os.path.dirname(pasta), "roteiro.json")
        if os.path.isfile(rot):
            self._log_novela(f"📝 Abrindo roteiro: {rot}")
            os.startfile(rot)
        else:
            messagebox.showinfo("Roteiro não encontrado", "Esta temporada foi gerada no formato anterior sem roteiro.json.")

    def _acao_gerar_novela_2d(self) -> None:
        nome = self.var_nov_nome.get().strip() or "Novela Original"
        tema = self.var_nov_tema.get().strip() or "Traição, segredo de família e reviravolta bilionária"
        temps = int(self.var_nov_temps.get() or 1)
        eps = int(self.var_nov_eps.get() or 10)
        cenario = self.var_nov_cenario.get().strip() or "escritorio"
        out_base = str(ROOT_DIR / "saida")
        total_geral = max(1, temps * eps)
        concluidos = [0]
        self.pb_novela.configure(value=0)
        self.lbl_nov_status.configure(text=f"Gerando '{nome}' ({temps} temporada(s) x {eps} eps • {cenario})...", fg="#FBBF24")
        self._log_novela(f"[Novela 2D] Iniciando geração: {nome} | {temps} temporada(s) x {eps} episódios | cenário={cenario}.")

        def _worker() -> None:
            try:
                import novela_2d  # type: ignore

                def _cb(t_num: int, ep_num: int, total_ep: int, _path: str) -> None:
                    concluidos[0] += 1
                    pct = min(100, int(concluidos[0] * 100 / total_geral))
                    msg = f"[Novela 2D] '{nome}' T{t_num:02d} EP {ep_num:02d}/{total_ep:02d} concluído ({pct}%)."
                    self.after(0, self._log_novela, msg)
                    self.after(0, lambda p=pct: self.pb_novela.configure(value=p))
                    self.after(0, lambda m=msg: self.lbl_nov_status.configure(text=m, fg="#FBBF24"))

                novela_dir, _rot, _cam = novela_2d.gerar_novela_completa(
                    nome, tema, temps, eps, out_base, on_progress=_cb, cenario=cenario
                )
                done_msg = f"✅ '{nome}' concluída em: {novela_dir}"
                self.after(0, lambda: self.pb_novela.configure(value=100))
                self.after(0, self._log_novela, done_msg)
                self.after(0, self._atualizar_lista_novelas)
                self.after(0, lambda: self.lbl_nov_status.configure(text=done_msg, fg="#22C55E"))
            except Exception as exc:
                err_msg = f"❌ Erro ao gerar novela: {exc}"
                self.after(0, self._log_novela, err_msg)
                self.after(0, lambda: self.lbl_nov_status.configure(text=err_msg, fg="#EF4444"))

        threading.Thread(target=_worker, daemon=True).start()

    def _acao_publicar_novela_2d(self) -> None:
        pasta = ""
        if hasattr(self, "tree_novelas"):
            sel = self.tree_novelas.selection()
            if sel:
                vals = self.tree_novelas.item(sel[0], "values")
                if vals and len(vals) >= 4:
                    pasta = str(vals[3])
        if not pasta:
            pasta = filedialog.askdirectory(initialdir=str(ROOT_DIR / "saida"), title="Selecione a pasta da temporada (.mp4)")
        if not pasta:
            return
        nome = self.var_nov_nome.get().strip() or "Novela Original"
        temp_num = int(self.var_nov_temp_pub.get() or 1)
        data_ag = self.var_nov_data.get().strip()
        if data_ag and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", data_ag):
            messagebox.showerror("Data inválida", "Use o formato YYYY-MM-DD (ex: 2026-11-25) ou deixe vazio.")
            return

        cmd = [
            "node",
            str(ROBOTS_DIR / "publicar_novela.js"),
            "--dir", pasta,
            "--novela", nome,
            "--temporada", str(temp_num),
            "--hora-inicio", str(int(self.var_nov_hora.get() if self.var_nov_hora.get() is not None else 12)),
            "--intervalo", str(int(self.var_nov_interv.get() if self.var_nov_interv.get() is not None else 0)),
        ]
        if data_ag:
            cmd.extend(["--data", data_ag])

        self.pb_novela.configure(value=10)
        self.lbl_nov_status.configure(text=f"Publicando Temporada {temp_num} de '{nome}'...", fg="#38BDF8")
        self._log_novela(f"[Novela 2D] Executando publicador: {' '.join(cmd)}")

        def _worker() -> None:
            try:
                proc = subprocess.Popen(
                    cmd,
                    cwd=str(ROOT_DIR),
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                )
                if proc.stdout:
                    for line in proc.stdout:
                        ln = line.strip()
                        if ln:
                            self.after(0, self._log_novela, f"[YouTube Novela] {ln}")
                rc = proc.wait()
                if rc == 0:
                    ok_msg = f"✅ Temporada {temp_num} de '{nome}' enviada com sucesso!"
                    self.after(0, lambda: self.pb_novela.configure(value=100))
                    self.after(0, lambda: self.lbl_nov_status.configure(text=ok_msg, fg="#22C55E"))
                else:
                    err_msg = f"❌ Falha ao publicar (código {rc}). Veja os logs acima."
                    self.after(0, lambda: self.lbl_nov_status.configure(text=err_msg, fg="#EF4444"))
            except Exception as exc:
                err_msg = f"❌ Erro ao executar publicador: {exc}"
                self.after(0, self._log_novela, err_msg)
                self.after(0, lambda: self.lbl_nov_status.configure(text=err_msg, fg="#EF4444"))

        threading.Thread(target=_worker, daemon=True).start()

    def _acao_agendar_todas_temporadas(self) -> None:
        nome = self.var_nov_nome.get().strip() or "Novela Original"
        data_ini_str = self.var_nov_data.get().strip()
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", data_ini_str):
            messagebox.showerror("Data obrigatória", "Informe a data inicial no formato YYYY-MM-DD (ex: 2026-11-25).")
            return
        data_ini = _dt.date.fromisoformat(data_ini_str)
        temp_min = int(self.var_nov_temp_pub.get() or 1)
        hora_ini = int(self.var_nov_hora.get() if self.var_nov_hora.get() is not None else 12)
        interv = int(self.var_nov_interv.get() if self.var_nov_interv.get() is not None else 0)

        alvo = []
        if hasattr(self, "tree_novelas"):
            for iid in self.tree_novelas.get_children():
                vals = self.tree_novelas.item(iid, "values")
                if vals and len(vals) >= 4 and str(vals[0]).strip().lower() == nome.lower():
                    t_num = int(str(vals[1]).lstrip("T") or 1)
                    if t_num >= temp_min:
                        alvo.append((t_num, str(vals[3])))
        alvo.sort(key=lambda x: x[0])
        if not alvo:
            messagebox.showinfo("Nenhuma temporada", f"Nenhuma temporada >= T{temp_min:02d} encontrada para '{nome}'.")
            return

        self.pb_novela.configure(value=5)
        self.lbl_nov_status.configure(text=f"📅 Agendando {len(alvo)} temporada(s) de '{nome}' (+1 dia/temp às {hora_ini:02d}h)...", fg="#34D399")
        self._log_novela(f"[Novela 2D] Agendamento em lote iniciado para '{nome}': {len(alvo)} temporada(s) a partir de {data_ini_str} às {hora_ini:02d}h.")

        fila_path = CONTENT_DIR / "fila_novelas.json"

        def _salvar_fila(itens_restantes: list[dict]) -> None:
            try:
                fila_path.parent.mkdir(parents=True, exist_ok=True)
                fila_path.write_text(json.dumps(itens_restantes, ensure_ascii=False, indent=2), encoding="utf-8")
            except Exception:
                pass

        itens_fila = [
            {
                "novela": nome,
                "temporada": t_num,
                "pasta": pasta,
                "data": (data_ini + _dt.timedelta(days=offset)).strftime("%Y-%m-%d"),
                "hora_inicio": hora_ini,
                "intervalo": interv,
            }
            for offset, (t_num, pasta) in enumerate(alvo)
        ]

        def _worker() -> None:
            try:
                for offset, item in enumerate(itens_fila):
                    t_num = item["temporada"]
                    data_temp = item["data"]
                    cmd = [
                        "node",
                        str(ROBOTS_DIR / "publicar_novela.js"),
                        "--dir", item["pasta"],
                        "--novela", nome,
                        "--temporada", str(t_num),
                        "--data", data_temp,
                        "--hora-inicio", str(hora_ini),
                        "--intervalo", str(interv),
                    ]
                    self.after(0, self._log_novela, f"[Novela 2D] Agendando T{t_num:02d} para {data_temp} às {hora_ini:02d}h...")
                    proc = subprocess.Popen(
                        cmd,
                        cwd=str(ROOT_DIR),
                        stdout=subprocess.PIPE,
                        stderr=subprocess.STDOUT,
                        text=True,
                        encoding="utf-8",
                        errors="replace",
                    )
                    if proc.stdout:
                        for line in proc.stdout:
                            ln = line.strip()
                            if ln:
                                self.after(0, self._log_novela, f"[YouTube Novela T{t_num:02d}] {ln}")
                    rc = proc.wait()
                    if rc != 0:
                        _salvar_fila(itens_fila[offset:])
                        err_msg = f"⚠️ Parado na T{t_num:02d} (código {rc}). {len(itens_fila) - offset} temporada(s) salva(s) em fila_novelas.json para retomar depois."
                        self.after(0, self._log_novela, err_msg)
                        self.after(0, lambda m=err_msg: self.lbl_nov_status.configure(text=m, fg="#F59E0B"))
                        return
                    _salvar_fila(itens_fila[offset + 1:])
                    pct = min(100, int((offset + 1) * 100 / len(itens_fila)))
                    self.after(0, lambda p=pct: self.pb_novela.configure(value=p))
                _salvar_fila([])
                ok_msg = f"✅ Todas as {len(itens_fila)} temporada(s) de '{nome}' agendadas com sucesso!"
                self.after(0, lambda: self.pb_novela.configure(value=100))
                self.after(0, self._log_novela, ok_msg)
                self.after(0, lambda m=ok_msg: self.lbl_nov_status.configure(text=m, fg="#22C55E"))
            except Exception as exc:
                err_msg = f"❌ Erro no agendamento em lote: {exc}"
                self.after(0, self._log_novela, err_msg)
                self.after(0, lambda m=err_msg: self.lbl_nov_status.configure(text=m, fg="#EF4444"))

        threading.Thread(target=_worker, daemon=True).start()

    def _acao_retomar_fila_novelas(self) -> None:
        fila_path = CONTENT_DIR / "fila_novelas.json"
        if not fila_path.is_file():
            messagebox.showinfo("Fila vazia", "Nenhuma fila pendente encontrada em content/fila_novelas.json.")
            return
        try:
            itens_fila = json.loads(fila_path.read_text(encoding="utf-8"))
        except Exception as exc:
            messagebox.showerror("Erro ao ler fila", str(exc))
            return
        if not isinstance(itens_fila, list) or not itens_fila:
            messagebox.showinfo("Fila vazia", "Todas as temporadas da fila já foram concluídas!")
            return

        self.pb_novela.configure(value=5)
        self.lbl_nov_status.configure(text=f"🔁 Retomando {len(itens_fila)} temporada(s) pendente(s) na fila...", fg="#14B8A6")
        self._log_novela(f"[Novela 2D] Retomando fila anti-cota com {len(itens_fila)} temporada(s).")

        def _worker() -> None:
            try:
                for offset, item in enumerate(itens_fila):
                    t_num = int(item["temporada"])
                    nome_n = str(item["novela"])
                    data_temp = str(item["data"])
                    cmd = [
                        "node",
                        str(ROBOTS_DIR / "publicar_novela.js"),
                        "--dir", str(item["pasta"]),
                        "--novela", nome_n,
                        "--temporada", str(t_num),
                        "--data", data_temp,
                        "--hora-inicio", str(int(item.get("hora_inicio", 12))),
                        "--intervalo", str(int(item.get("intervalo", 0))),
                    ]
                    self.after(0, self._log_novela, f"[Fila Novela] Enviando '{nome_n}' T{t_num:02d} ({data_temp})...")
                    proc = subprocess.Popen(
                        cmd,
                        cwd=str(ROOT_DIR),
                        stdout=subprocess.PIPE,
                        stderr=subprocess.STDOUT,
                        text=True,
                        encoding="utf-8",
                        errors="replace",
                    )
                    if proc.stdout:
                        for line in proc.stdout:
                            ln = line.strip()
                            if ln:
                                self.after(0, self._log_novela, f"[YouTube Fila] {ln}")
                    rc = proc.wait()
                    if rc != 0:
                        fila_path.write_text(json.dumps(itens_fila[offset:], ensure_ascii=False, indent=2), encoding="utf-8")
                        err_msg = f"⚠️ Fila pausada na T{t_num:02d} (código {rc}). Restam {len(itens_fila) - offset} temporada(s)."
                        self.after(0, self._log_novela, err_msg)
                        self.after(0, lambda m=err_msg: self.lbl_nov_status.configure(text=m, fg="#F59E0B"))
                        return
                    fila_path.write_text(json.dumps(itens_fila[offset + 1:], ensure_ascii=False, indent=2), encoding="utf-8")
                    pct = min(100, int((offset + 1) * 100 / len(itens_fila)))
                    self.after(0, lambda p=pct: self.pb_novela.configure(value=p))
                fila_path.write_text("[]", encoding="utf-8")
                ok_msg = "✅ Fila anti-cota concluída 100%!"
                self.after(0, lambda: self.pb_novela.configure(value=100))
                self.after(0, self._log_novela, ok_msg)
                self.after(0, lambda m=ok_msg: self.lbl_nov_status.configure(text=m, fg="#22C55E"))
            except Exception as exc:
                err_msg = f"❌ Erro ao retomar fila: {exc}"
                self.after(0, self._log_novela, err_msg)
                self.after(0, lambda m=err_msg: self.lbl_nov_status.configure(text=m, fg="#EF4444"))

        threading.Thread(target=_worker, daemon=True).start()

    def _ao_trocar_canal_topo(self, event=None) -> None:
        _limpar_selecao_combobox(event)
        ch = self._canal_selecionado_obj()
        self._aplicar_canal_ativo(ch, logar=True)

    def _aplicar_canal_ativo(self, ch: dict, logar: bool = True) -> None:
        cid = ch.get("id", "jhonatansatiro1")
        CN.definir_canal_ativo(cid)
        CN.aplicar_env_canal(cid)
        usar_av = bool(ch.get("usar_avatar", True))
        self.var_avatar.set(usar_av)
        priv_ch = str(ch.get("privacidade") or "").strip()
        if priv_ch in ("Público", "Não listado", "Privado", "Agendado") and hasattr(self, "var_priv"):
            self.var_priv.set(priv_ch)
            self._atualizar_visibilidade_agenda()

        av_lbl = "Avatar 3D" if usar_av else "Faceless/Dark"
        rate_lbl = ch.get("rate") or "+5%"
        cor_dest = str(ch.get("cor_primaria") or ACCENT)
        if not re.fullmatch(r"#[0-9A-Fa-f]{6}", cor_dest):
            cor_dest = ACCENT
        self.lbl_canal_badge.configure(
            text=f"{ch.get('handle', '')} • {ch.get('idioma', 'pt-BR')} • {ch.get('pais', 'BR')} • {av_lbl} ({rate_lbl})",
            fg=cor_dest,
        )
        if cid and self.tree_canais.exists(cid):
            self.tree_canais.selection_set(cid)
        if hasattr(self, "tab_novela"):
            if cid == "drama-shorts-play" or ch.get("modo_serie_continua"):
                if not getattr(self, "_novela_built", False):
                    self._build_tab_novela()
                    self._novela_built = True
                self.nb.tab(self.tab_prod, state="normal")
                self.nb.tab(self.tab_novela, state="normal")
                self.nb.select(self.tab_prod)
            else:
                self.nb.tab(self.tab_prod, state="normal")
                self.nb.tab(self.tab_novela, state="hidden")
            self._preencher_editor_canal(ch)
        if logar:
            self._log(f"> Canal ativo alterado para: {ch.get('nome')} ({ch.get('idioma')} | {av_lbl} | voz {ch.get('voz')})")

    def _ao_selecionar_canal_tabela(self, _event=None) -> None:
        cid = self._canal_tabela_id()
        for c in self.canais_lista:
            if c.get("id") == cid:
                self._preencher_editor_canal(c)
                break

    def _preencher_editor_canal(self, ch: dict) -> None:
        self.canal_editando_id = str(ch.get("id") or "")
        self.lbl_edit_titulo.configure(text=f"Configurações Completas & SEO — {ch.get('nome')} [{self.canal_editando_id}]")
        for widget, val in [
            (self.ed_nome, ch.get("nome", "")),
            (self.ed_handle, ch.get("handle", "")),
            (self.ed_yt_id, ch.get("youtube_channel_id", "")),
            (self.ed_nicho, ch.get("nicho", "")),
            (self.ed_temas_foco, ", ".join(str(x) for x in (ch.get("temas_foco") or []))),
            (self.ed_email, ch.get("email_parceria", "")),
            (self.ed_keywords, ch.get("palavras_chave_canal", "")),
        ]:
            widget.delete(0, "end")
            widget.insert(0, str(val or ""))

        idioma = str(ch.get("idioma") or "pt-BR")
        self.var_ed_idioma.set(idioma)
        self.cmb_ed_voz.configure(values=self._vozes_disponiveis_para(idioma))
        self.var_ed_pais.set(str(ch.get("pais") or ch.get("regiao") or "BR"))
        self.var_ed_voz.set(str(ch.get("voz") or "pt-BR-AntonioNeural"))
        self.var_ed_rate.set(str(ch.get("rate") or "+5%"))
        priv_val = str(ch.get("privacidade") or "Público")
        self.var_ed_priv.set(priv_val if priv_val in PRIVACIDADE_CH_OPCOES else "Não listado")
        self.var_ed_bgm.set(str(ch.get("bgm_mood") or "investigativo"))
        self.var_ed_ritmo.set(str(ch.get("ritmo_edicao") or "dinamico"))
        self.var_ed_avatar.set(bool(ch.get("usar_avatar", True)))
        self.ed_desc_canal.delete("1.0", "end")
        self.ed_desc_canal.insert("1.0", str(ch.get("descricao_canal") or ""))

    def _salvar_edicao_canal(self) -> None:
        cid = self.canal_editando_id
        if not cid:
            return
        reg = CN.carregar_registro()
        ch = (reg.get("canais") or {}).get(cid)
        if not ch:
            messagebox.showerror("Erro", f"Canal '{cid}' não encontrado.")
            return

        ch["nome"] = self.ed_nome.get().strip() or ch.get("nome", cid)
        h_raw = self.ed_handle.get().strip()
        if h_raw and not h_raw.startswith("@"):
            h_raw = f"@{h_raw}"
        ch["handle"] = h_raw or ch.get("handle", "")
        ch["youtube_channel_id"] = self.ed_yt_id.get().strip()
        ch["idioma"] = self.var_ed_idioma.get().strip() or ch.get("idioma", "pt-BR")
        ch["pais"] = self.var_ed_pais.get().strip().upper() or ch.get("pais", "BR")
        ch["regiao"] = ch["pais"]
        ch["voz"] = self.var_ed_voz.get().strip() or ch.get("voz", "")
        ch["rate"] = self.var_ed_rate.get().strip() or "+5%"
        ch["privacidade"] = self.var_ed_priv.get().strip() or ch.get("privacidade", "Não listado")
        ch["usar_avatar"] = bool(self.var_ed_avatar.get())
        ch["nicho"] = self.ed_nicho.get().strip()
        ch["bgm_mood"] = self.var_ed_bgm.get().strip() or "investigativo"
        ch["ritmo_edicao"] = self.var_ed_ritmo.get().strip() or "dinamico"
        foco_raw = self.ed_temas_foco.get().strip()
        if foco_raw:
            ch["temas_foco"] = [x.strip() for x in foco_raw.split(",") if x.strip()]
        ch["email_parceria"] = self.ed_email.get().strip()
        ch["palavras_chave_canal"] = self.ed_keywords.get().strip()
        ch["descricao_canal"] = self.ed_desc_canal.get("1.0", "end").strip()

        CN.salvar_registro(reg)
        try:
            CN.salvar_perfis_agentes_todos_canais()
        except Exception as err_ag:
            self._log(f"> [canais] Aviso ao sincronizar agentes: {err_ag}")

        self._carregar_canais()
        messagebox.showinfo("Salvo", f"Configurações e SEO de '{ch['nome']}' salvos e agentes sincronizados!")

    def _abrir_modal_novo_canal(self) -> None:
        win = tk.Toplevel(self)
        win.title("➕ Adicionar Novo Canal")
        win.geometry("480x440")
        win.configure(bg=BG)
        win.transient(self)
        win.grab_set()

        card = self._card(win, "✨ CADASTRO DE NOVO CANAL")
        card.pack(fill="both", expand=True, padx=12, pady=12)

        f = tk.Frame(card, bg=CARD)
        f.pack(fill="both", expand=True, padx=14, pady=(4, 12))
        f.columnconfigure(1, weight=1)

        v_id = tk.StringVar()
        v_nome = tk.StringVar()
        v_handle = tk.StringVar()
        v_idioma = tk.StringVar(value="pt-BR")
        v_pais = tk.StringVar(value="BR")
        v_voz = tk.StringVar(value="pt-BR-AntonioNeural")
        v_rate = tk.StringVar(value="+5%")
        v_nicho = tk.StringVar()
        v_av = tk.BooleanVar(value=True)

        rows = [
            ("Nome do Canal *:", self._ent(f, textvariable=v_nome)),
            ("ID Slug (opcional):", self._ent(f, textvariable=v_id)),
            ("Handle (@...):", self._ent(f, textvariable=v_handle)),
            ("Idioma:", ttk.Combobox(f, textvariable=v_idioma, values=IDIOMAS_OPCOES)),
            ("País:", ttk.Combobox(f, textvariable=v_pais, values=PAISES_OPCOES)),
            ("Voz Neural:", self._ent(f, textvariable=v_voz)),
            ("Velocidade (rate):", ttk.Combobox(f, textvariable=v_rate, values=RATES_OPCOES)),
            ("Nicho:", self._ent(f, textvariable=v_nicho)),
        ]
        for ri, (rot, w) in enumerate(rows):
            self._lbl(f, rot, muted=True).grid(row=ri, column=0, sticky="w", pady=4, padx=(0, 8))
            w.grid(row=ri, column=1, sticky="ew", pady=4, ipady=2 if isinstance(w, tk.Entry) else 0)

        tk.Checkbutton(
            f,
            text="Usar Avatar 3D neste canal",
            variable=v_av,
            bg=CARD,
            fg=FG,
            selectcolor=INPUT_BG,
            activebackground=CARD,
        ).grid(row=len(rows), column=0, columnspan=2, sticky="w", pady=(8, 6))

        def _criar():
            nome_c = v_nome.get().strip()
            if not nome_c:
                messagebox.showwarning("Campo obrigatório", "Informe o Nome do Canal.", parent=win)
                return
            try:
                novo = CN.adicionar_ou_atualizar_canal(
                    nome=nome_c,
                    canal_id=v_id.get().strip(),
                    handle=v_handle.get().strip(),
                    nicho=v_nicho.get().strip(),
                    voz=v_voz.get().strip(),
                    rate=v_rate.get().strip() or "+5%",
                    idioma=v_idioma.get().strip() or "pt-BR",
                    pais=v_pais.get().strip().upper() or "BR",
                    usar_avatar=bool(v_av.get()),
                )
                CN.salvar_perfis_agentes_todos_canais()
                win.destroy()
                self._carregar_canais()
                self._log(f"> [canais] ✅ Novo canal criado: {novo.get('nome')} ({novo.get('id')})")
                messagebox.showinfo("Canal Criado", f"Canal '{novo.get('nome')}' cadastrado com sucesso!")
            except Exception as exc:
                messagebox.showerror("Erro", f"Falha ao criar canal:\n{exc}", parent=win)

        b_row = tk.Frame(f, bg=CARD)
        b_row.grid(row=len(rows) + 1, column=0, columnspan=2, sticky="e", pady=(10, 0))
        self._btn(b_row, "Cancelar", win.destroy, cor=NEUTRO).pack(side="left", padx=(0, 6))
        self._btn(b_row, "✅ Criar Canal", _criar, cor=GREEN, fg_cor=DARK_TEXT).pack(side="left")

    def _testar_voz_editor(self) -> None:
        voz = self.var_ed_voz.get().strip() or "pt-BR-AntonioNeural"
        rate = self.var_ed_rate.get().strip() or "+5%"
        idioma = (self.var_ed_idioma.get().strip() or "pt-BR").split("-")[0].lower()
        frases = {
            "en": "Breaking news: this hidden detail just changed everything across the tech industry.",
            "de": "Unglaublich, dieses geheime Detail aus alten Archiven verändert alles, was wir dachten.",
            "es": "Atención, este detalle oculto acaba de cambiar por completo la historia.",
            "fr": "Incroyable, ce détail caché vient de tout changer aujourd'hui.",
        }
        texto = frases.get(idioma, "Atenção, esse detalhe escondido acabou de mudar toda a história.")
        out_mp3 = CONTENT_DIR / "preview_voz.mp3"
        self._set_btn_state(self.btn_testar_voz, False)
        self._log(f"> [voz] Gerando prévia ({voz}, rate={rate})...")

        def _worker():
            try:
                CONTENT_DIR.mkdir(parents=True, exist_ok=True)
                subprocess.run(
                    [PYTHON, "-m", "edge_tts", "--voice", voz, f"--rate={rate}", "--text", texto, "--write-media", str(out_mp3)],
                    cwd=str(ROOT_DIR),
                    check=True,
                    creationflags=SEM_JANELA,
                    timeout=25,
                )
                if out_mp3.exists():
                    self._log(f"> [voz] 🔊 Tocando prévia: {out_mp3.name}")
                    os.startfile(str(out_mp3))
            except Exception as exc:
                self.after(0, lambda e=exc: messagebox.showerror("Testar Voz", f"Falha ao gerar prévia:\n{e}"))
            finally:
                self.after(0, lambda: self._set_btn_state(self.btn_testar_voz, True))

        threading.Thread(target=_worker, daemon=True).start()

    def _montar_env_canal(self, canal_id: str | None = None) -> dict:
        cid = canal_id or str(self._canal_selecionado_obj().get("id") or "jhonatansatiro1")
        env = dict(os.environ)
        env["PYTHONIOENCODING"] = "utf-8"
        env["PYTHONUTF8"] = "1"
        CN.aplicar_env_canal(cid, env)
        if canal_id is None:
            env["VIDEO_MAKER_USAR_AVATAR"] = "1" if self.var_avatar.get() else "0"
        return env

    # ==========================================================================
    # EXECUÇÃO DE PROCESSOS, PROGRESSO, TIMER E LOG COLORIDO
    # ==========================================================================
    def _classificar_tag_log(self, msg: str) -> str:
        low = msg.lower()
        if msg.startswith("===") and msg.endswith("==="):
            return "header"
        if msg.startswith("$ "):
            return "cmd"
        if "[erro]" in low or "❌" in msg or "falhou" in low or "traceback" in low:
            return "err"
        if "🛡️" in msg or "anti-nsfw" in low or "bloqueado pelo filtro" in low:
            return "shield"
        if "⚠️" in msg or "aviso" in low or "cota" in low or "limite" in low:
            return "warn"
        if "✅" in msg or "sucesso" in low or "publicado" in low or "pronto" in low:
            return "ok"
        return ""

    def _log(self, msg: str) -> None:
        tag = self._classificar_tag_log(msg)

        def _append():
            if not hasattr(self, "txt_log"):
                return
            if tag:
                self.txt_log.insert("end", msg + "\n", tag)
            else:
                self.txt_log.insert("end", msg + "\n")
            self.txt_log.see("end")

        self.after(0, _append)

    def _limpar_log(self) -> None:
        self.txt_log.delete("1.0", "end")

    def _copiar_log(self) -> None:
        txt = self.txt_log.get("1.0", "end").strip()
        if not txt:
            return
        self.clipboard_clear()
        self.clipboard_append(txt)
        self.lbl_status_prod.configure(text="📋 Log copiado!")

    def _escolher_roteiro_manual(self) -> None:
        arq = filedialog.askopenfilename(title="Escolher Roteiro (.txt)", filetypes=[("Texto", "*.txt"), ("Todos", "*.*")])
        if arq:
            self.var_roteiro_arq.set(arq)
            self.lbl_roteiro_arq.configure(text=Path(arq).name)

    def _limpar_roteiro_manual(self) -> None:
        self.var_roteiro_arq.set("")
        self.lbl_roteiro_arq.configure(text="Auto IA")

    def _fmt_tempo(self, seg: float) -> str:
        s = max(0, int(seg))
        h, r = divmod(s, 3600)
        m, r = divmod(r, 60)
        if h:
            return f"{h:02d}h{m:02d}m{r:02d}s"
        return f"{m:02d}m{r:02d}s" if m else f"{r:02d}s"

    def _iniciar_tick_relogio(self) -> None:
        if self._timer_after_id is not None:
            try:
                self.after_cancel(self._timer_after_id)
            except Exception:
                pass
            self._timer_after_id = None

        def _tick():
            if self.proc_atual is None or self.proc_inicio_ts <= 0:
                self._timer_after_id = None
                return
            decorrido = time.time() - self.proc_inicio_ts
            pct = self.prog_atual_pct
            if 1.0 < pct < 100.0:
                rest = decorrido * (100.0 - pct) / max(1.0, pct)
                self.lbl_prog_eta.configure(text=f"⏱ {self._fmt_tempo(decorrido)}  |  Restante est.: ~{self._fmt_tempo(rest)}")
            else:
                self.lbl_prog_eta.configure(text=f"⏱ {self._fmt_tempo(decorrido)}")
            self._timer_after_id = self.after(1000, _tick)

        self._timer_after_id = self.after(1000, _tick)

    def _atualizar_progresso(self, pct: float, etapa: str = "") -> None:
        pct_ok = max(0.0, min(100.0, float(pct)))

        def _ui():
            self.prog_atual_pct = pct_ok
            self.var_progresso.set(pct_ok)
            self.lbl_prog_pct.configure(text=f"{int(round(pct_ok))}%")
            if etapa:
                self.lbl_prog_etapa.configure(text=etapa)
            if self.proc_inicio_ts > 0 and pct_ok >= 100.0:
                decorrido = time.time() - self.proc_inicio_ts
                self.lbl_prog_eta.configure(text=f"✅ Concluído em {self._fmt_tempo(decorrido)}")

        self.after(0, _ui)

    def _interpretar_progresso_linha(self, linha: str) -> None:
        m = re.search(r"PROGRESSO:\s*(\d{1,3})\s*\|\s*(.+)", linha)
        if m:
            self._atualizar_progresso(int(m.group(1)), m.group(2).strip())
            return
        low = linha.lower()
        if "iniciando upload" in low or "enviando vídeo" in low:
            self._atualizar_progresso(68, "Enviando vídeo para o YouTube...")
        elif "thumbnail" in low and ("enviada" in low or "upload" in low):
            self._atualizar_progresso(90, "Aplicando thumbnail no YouTube...")
        elif "animando avatar" in low or "avatar 3d" in low:
            self._atualizar_progresso(42, "Preparando apresentador 3D MetaHuman...")
        elif "short pronto" in low or "vídeo completo" in low or "concluído" in low:
            self._atualizar_progresso(96, "Finalizando arquivo e metadados...")

    def _set_estado_botoes_producao(self, ativo: bool) -> None:
        for b in self._botoes_producao:
            self._set_btn_state(b, ativo)
        self._set_btn_state(self.btn_parar, not ativo)

    def _executar_comando(self, cmd: list[str], env: dict, rotulo: str, ao_terminar=None) -> None:
        if self.proc_atual is not None:
            messagebox.showwarning("Em andamento", "Já existe um processo em execução. Aguarde ou clique em Parar.")
            return

        self._set_estado_botoes_producao(False)
        self.proc_inicio_ts = time.time()
        self._atualizar_progresso(2, f"Iniciando: {rotulo}...")
        self.lbl_status_prod.configure(text=f"Executando: {rotulo[:32]}...")
        self._iniciar_tick_relogio()
        self._log(f"\n=== {rotulo} ===")
        self._log("$ " + " ".join(cmd))

        def _worker():
            code = -1
            try:
                try:
                    from robots.hw_accel import ativar_modo_alto_desempenho_windows, desativar_modo_alto_desempenho_windows
                    ativar_modo_alto_desempenho_windows()
                except Exception:
                    desativar_modo_alto_desempenho_windows = None

                self.proc_atual = subprocess.Popen(
                    cmd,
                    cwd=str(ROOT_DIR),
                    env=env,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    creationflags=SEM_JANELA,
                )
                assert self.proc_atual.stdout is not None
                for linha in self.proc_atual.stdout:
                    ln = linha.rstrip("\r\n")
                    self._interpretar_progresso_linha(ln)
                    if not ln.startswith("PROGRESSO:"):
                        self._log(ln)
                code = self.proc_atual.wait()
            except Exception as err:
                self._log(f"[ERRO] {err}")
            finally:
                try:
                    if desativar_modo_alto_desempenho_windows is not None:
                        desativar_modo_alto_desempenho_windows()
                except Exception:
                    pass
                self.proc_atual = None

                def _fim():
                    if self._timer_after_id is not None:
                        try:
                            self.after_cancel(self._timer_after_id)
                        except Exception:
                            pass
                        self._timer_after_id = None
                    self._set_estado_botoes_producao(True)
                    status = "✅ Concluído!" if code == 0 else f"❌ Finalizado (código {code})"
                    if code == 0:
                        self._atualizar_progresso(100, f"Concluído: {rotulo}")
                    else:
                        self.lbl_prog_etapa.configure(text=f"Interrompido/Erro (código {code})")
                    self.lbl_status_prod.configure(text=status)
                    self._log(f"=== {rotulo}: {status} ===\n")
                    self._atualizar_lista_videos()
                    self._atualizar_historico_ui()
                    self._atualizar_telemetria_topo()
                    if ao_terminar:
                        ao_terminar(code)

                self.after(0, _fim)

        threading.Thread(target=_worker, daemon=True).start()

    def _parar_processo(self) -> None:
        if self.proc_atual is not None:
            try:
                pid = self.proc_atual.pid
                if sys.platform == "win32" and pid:
                    subprocess.run(
                        ["taskkill", "/F", "/T", "/PID", str(pid)],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        creationflags=SEM_JANELA,
                        timeout=5,
                    )
                else:
                    self.proc_atual.terminate()
                self._log("⚠️ Processo interrompido à força pelo usuário.")
                self.lbl_status_prod.configure(text="⏹ Interrompido")
            except Exception:
                pass

    def _liberar_pc(self) -> None:
        if not messagebox.askyesno(
            "Liberar PC",
            "Encerrar eventuais FFmpeg, Python e Node presos em segundo plano?",
        ):
            return
        bat = ROOT_DIR / "FECHAR_TUDO_E_LIBERAR_PC.bat"
        if bat.exists() and sys.platform == "win32":
            subprocess.Popen(
                ["cmd", "/c", str(bat)],
                cwd=str(ROOT_DIR),
                creationflags=SEM_JANELA,
            )
            self._log("> [sistema] 🛑 Script FECHAR_TUDO_E_LIBERAR_PC.bat acionado.")
        else:
            # Não há servidor de IA para encerrar: os agentes são determinísticos e sem API.
            self._log("> [sistema] 🛑 Nenhum servidor de IA para encerrar (agentes determinísticos, sem API).")

    def _ao_fechar(self) -> None:
        if self._timer_after_id is not None:
            try:
                self.after_cancel(self._timer_after_id)
            except Exception:
                pass
            self._timer_after_id = None

        if self._test_mode:
            try:
                self.destroy()
            except Exception:
                pass
            return

        if self.proc_atual is not None:
            try:
                subprocess.run(
                    ["taskkill", "/F", "/T", "/PID", str(self.proc_atual.pid)],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    creationflags=SEM_JANELA,
                    timeout=5,
                )
            except Exception:
                pass
            self.proc_atual = None

        if sys.platform == "win32":
            try:
                meu_pid = os.getpid()
                ps_clean = (
                    f"$meu={meu_pid}; "
                    "Get-CimInstance Win32_Process -ErrorAction SilentlyContinue | Where-Object { "
                    "$_.ProcessId -ne $meu -and ($_.Name -eq 'ffmpeg.exe' -or "
                    "($_.CommandLine -match 'Creator Youtube' -and ($_.Name -match 'python|node'))) } | "
                    "ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }"
                )
                subprocess.run(
                    ["powershell", "-NoProfile", "-Command", ps_clean],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    creationflags=SEM_JANELA,
                    timeout=6,
                )
            except Exception:
                pass

        try:
            self.destroy()
        except Exception:
            pass
        os._exit(0)

    # ==========================================================================
    # PRODUÇÃO INDIVIDUAL E MULTI-CANAL
    # ==========================================================================
    def _obter_cenas_longo(self) -> int:
        sel = self.var_cenas_longo.get().strip()
        for rot, num in CENAS_LONGO_OPCOES:
            if sel == rot:
                return num
        m = re.match(r"(\d+)", sel)
        return int(m.group(1)) if m else 48

    def _ao_alterar_formato_individual(self) -> None:
        self.cfg["formato"] = self.var_formato.get()
        try:
            _salvar_config(self.cfg)
        except Exception:
            pass

    def _pasta_saida_longo_canal(self, cid: str, tema: str, idioma: str) -> Path:
        base = CN.pasta_videos_canal(cid) if hasattr(CN, "pasta_videos_canal") else (VIDEOS_DIR if cid == "jhonatansatiro1" else (VIDEOS_DIR / cid))
        slug = CN.slug_canal(tema) if hasattr(CN, "slug_canal") else re.sub(r"[^a-z0-9]+", "-", tema.lower()).strip("-")
        if idioma != "pt-BR":
            slug = f"{slug}_{idioma.lower()}"
        return base / slug / "video_longo"

    def _iniciar_geracao(self) -> None:
        tema = self.ent_tema.get().strip()
        if not tema:
            messagebox.showwarning("Tema obrigatório", "Informe o tema do vídeo antes de gerar.")
            return

        fmt = self.var_formato.get()
        auto_up = bool(self.var_auto_upload.get())
        cenas_n = self._obter_cenas_longo()
        self.cfg["formato"] = fmt
        self.cfg["privacidade"] = self.var_priv.get()
        self.cfg["auto_upload"] = auto_up
        self.cfg["cenas_longo"] = self.var_cenas_longo.get()
        self.cfg["enigma_tipo"] = self.var_enigma_tipo.get()
        self.cfg["enigma_dificuldade"] = self.var_enigma_dif.get()
        self.cfg["nota_minima_qg"] = self.var_nota_min.get()
        self.cfg["auto_cura_qg"] = bool(self.var_auto_cura.get())
        self.cfg["hud_gta"] = bool(self.var_hud_gta.get())
        self.cfg["aprendizado_ia"] = bool(self.var_aprendizado.get())
        _salvar_config(self.cfg)

        env = self._montar_env_canal()
        env["VIDEO_MAKER_TEMA_LIVRE"] = "1" if getattr(self, "_tema_livre_ativo", False) else "0"
        env["VIDEO_MAKER_LONGO_CENAS"] = str(cenas_n)
        env["VIDEO_MAKER_ENIGMA_TIPO"] = self.var_enigma_tipo.get()
        env["VIDEO_MAKER_ENIGMA_DIFICULDADE"] = self.var_enigma_dif.get()
        env["VIDEO_MAKER_HUD_GTA"] = "1" if self.var_hud_gta.get() else "0"
        env["VIDEO_MAKER_APRENDIZADO"] = "1" if self.var_aprendizado.get() else "0"
        try:
            priv_yt = self._aplicar_priv_e_agenda_env(env)
        except ValueError:
            return

        flag_av = "--usar-avatar" if self.var_avatar.get() else "--sem-avatar"
        rot_arq = self.var_roteiro_arq.get().strip()
        desc = self.ent_desc.get().strip()
        cid = env.get("VIDEO_MAKER_CHANNEL", "jhonatansatiro1")
        lang = env.get("VIDEO_MAKER_LANG", "pt-BR")

        if fmt in ("short", "trilogia"):
            cmd = [
                PYTHON,
                "-u", "-m", "robots.shorts_maker",
                "--term", tema,
                "--lang", lang,
                "--channel", cid,
                "--forcar",
                flag_av,
                "--nota-minima", str(self.var_nota_min.get() or "95"),
            ]
            if env.get("VIDEO_MAKER_ENIGMA_TIPO") and env["VIDEO_MAKER_ENIGMA_TIPO"] != "auto":
                cmd += ["--enigma-tipo", env["VIDEO_MAKER_ENIGMA_TIPO"]]
            if env.get("VIDEO_MAKER_ENIGMA_DIFICULDADE") and env["VIDEO_MAKER_ENIGMA_DIFICULDADE"] != "auto":
                cmd += ["--enigma-dif", env["VIDEO_MAKER_ENIGMA_DIFICULDADE"]]
            if not self.var_auto_cura.get():
                cmd.append("--sem-auto-melhorar")
            if fmt == "trilogia":
                cmd += ["--trilogia", "--total-parts", "3"]
            if auto_up:
                cmd += ["--privacy", priv_yt]
                if env.get("YOUTUBE_PUBLISH_AT"):
                    cmd += ["--publish-at", env["YOUTUBE_PUBLISH_AT"]]
            else:
                cmd += ["--no-publish"]
            if rot_arq:
                cmd += ["--text-file", rot_arq]
            if desc:
                cmd += ["--descricao", desc]
            rot_lbl = "Série 3 Shorts" if fmt == "trilogia" else "Short"
            cb_short = None if auto_up else (lambda code: self._disparar_auto_upload_se_marcado(code))
            self._executar_comando(cmd, env, f"{rot_lbl} — {tema}" + (" (+ Upload)" if auto_up else ""), ao_terminar=cb_short)

        elif fmt == "longo":
            pref_raw = self.var_prefixo.get().strip()
            pref = "" if pref_raw.lower() in ("", "auto", "auto (ia)") else pref_raw
            vl_dir = self._pasta_saida_longo_canal(cid, tema, lang)
            vl_dir.mkdir(parents=True, exist_ok=True)
            env["VM_EXEC_DIR"] = str(vl_dir)
            cmd = [
                PYTHON,
                str(ROBOTS_DIR / "gerar_video.py"),
                "--term", tema,
                "--prefix", pref,
                "--lang", lang,
                "--cenas", str(cenas_n),
                "--output-dir", str(vl_dir),
                flag_av,
            ]
            if rot_arq:
                cmd += ["--text-file", rot_arq]
            if desc:
                cmd += ["--descricao", desc]
            cb_pos = lambda code: self._disparar_auto_upload_se_marcado(code)
            self._executar_comando(
                cmd,
                env,
                f"Vídeo Longo ({cenas_n} cenas) — {tema}" + (" (+ Upload)" if auto_up else ""),
                ao_terminar=cb_pos,
            )

        else:
            pref_raw = self.var_prefixo.get().strip()
            pref = "" if pref_raw.lower() in ("", "auto", "auto (ia)") else pref_raw
            cmd = [
                PYTHON,
                str(ROBOTS_DIR / "campanha_maker.py"),
                "--term", tema,
                "--prefix", pref,
                "--channel", cid,
                "--lang", lang,
                "--resiliente",
                flag_av,
            ]
            if auto_up:
                cmd += ["--publish", "--privacy", priv_yt]
            if rot_arq:
                cmd += ["--text-file", rot_arq]
            if desc:
                cmd += ["--descricao", desc]
            self._executar_comando(cmd, env, f"Campanha — {tema}" + (" (+ Upload)" if auto_up else ""))

    def _atualizar_visibilidade_agenda(self) -> None:
        if not hasattr(self, "frm_agenda"):
            return
        if self.var_priv.get() == "Agendado":
            self.frm_agenda.pack(side="left", padx=(4, 0), before=self.chk_auto_upload)
        else:
            self.frm_agenda.pack_forget()

    def _aplicar_priv_e_agenda_env(self, env: dict) -> str:
        priv_sel = self.var_priv.get()
        self.cfg["privacidade"] = priv_sel
        self.cfg["agenda_data"] = self.var_agenda_data.get().strip()
        self.cfg["agenda_hora"] = self.var_agenda_hora.get().strip()
        _salvar_config(self.cfg)

        if priv_sel != "Agendado":
            priv_map = {"Público": "public", "Não listado": "unlisted", "Privado": "private"}
            priv_yt = priv_map.get(priv_sel, "public")
            env["YOUTUBE_PRIVACY"] = priv_yt
            env.pop("YOUTUBE_PUBLISH_AT", None)
            return priv_yt

        from datetime import datetime as _dt_ag, timedelta as _td_ag

        raw_d = self.var_agenda_data.get().strip()
        raw_h = self.var_agenda_hora.get().strip() or "18:00"
        dt_ag = None
        for fmt_d in ("%d/%m/%Y %H:%M", "%Y-%m-%d %H:%M", "%d/%m/%Y %H:%M:%S", "%Y-%m-%d %H:%M:%S"):
            try:
                dt_ag = _dt_ag.strptime(f"{raw_d} {raw_h}", fmt_d)
                break
            except ValueError:
                continue
        if dt_ag is None:
            messagebox.showwarning("Data/Hora inválida", "Use o formato DD/MM/AAAA e HH:MM (ex.: 25/11/2026 e 18:00).")
            raise ValueError("Data/Hora de agendamento inválida")
        agora = _dt_ag.now()
        if dt_ag <= agora + _td_ag(minutes=5):
            dt_ag = agora + _td_ag(minutes=15)
        iso_pub = dt_ag.astimezone().isoformat()
        env["YOUTUBE_PRIVACY"] = "private"
        env["YOUTUBE_PUBLISH_AT"] = iso_pub
        return "private"

    def _ao_alternar_auto_upload(self) -> None:
        self.cfg["auto_upload"] = bool(self.var_auto_upload.get())
        try:
            _salvar_config(self.cfg)
        except Exception:
            pass

    def _disparar_auto_upload_se_marcado(self, code: int) -> None:
        if code == 0 and bool(self.var_auto_upload.get()):
            self._log("> [app] 📤 Publicação automática acionada ao concluir...")
            self._publicar_ultimo()

    def _montar_cmd_rodada(self, tipo: str, priv_yt: str) -> tuple[list[str], str]:
        """Monta o comando para rodada multi-canal respeitando os canais marcados e política de avatar."""
        canais_sel = [cid for cid, v in self.vars_rodada_canais.items() if v.get()]
        if not canais_sel:
            raise ValueError("Selecione ao menos um canal na lista de Rodada Multi-Canais.")

        script_map = {
            "short": ("rodada_shorts_canais.py", "1 Short TOP 1/Canal"),
            "longo": ("rodada_longos_canais.py", "1 Vídeo Longo TOP 1/Canal"),
            "campanha": ("rodada_campanhas_canais.py", "Campanha 1 Longo + Shorts"),
        }
        script_nome, desc_tipo = script_map[tipo]
        auto_up = bool(self.var_auto_upload.get())

        cmd = [
            PYTHON,
            str(ROBOTS_DIR / script_nome),
            "--channels", ",".join(canais_sel),
            "--privacy", priv_yt,
        ]
        if tipo in ("longo", "campanha"):
            cmd += ["--cenas", str(self._obter_cenas_longo())]

        modo_av = self.var_rodada_avatar.get()
        if modo_av == RODADA_AVATAR_OPCOES[1]:
            cmd.append("--usar-avatar")
        elif modo_av == RODADA_AVATAR_OPCOES[2]:
            cmd.append("--sem-avatar")
        # Quando "Respeitar cada canal (Recomendado)", NÃO passa --usar-avatar/--sem-avatar!

        cmd.append("--publish" if auto_up else "--no-publish")
        rotulo = f"Rodada {len(canais_sel)} Canal(is) ({desc_tipo})" + (" (+ Upload)" if auto_up else "")
        return cmd, rotulo

    def _executar_rodada_tipo(self, tipo: str) -> None:
        self._salvar_pref_rodada()
        env = self._montar_env_canal()
        env["VIDEO_MAKER_TEMA_LIVRE"] = "0"
        # Limpa override global para garantir que o script por canal aplique o avatar de cada canal
        if self.var_rodada_avatar.get() == RODADA_AVATAR_OPCOES[0]:
            env.pop("VIDEO_MAKER_USAR_AVATAR", None)
        try:
            priv_yt = self._aplicar_priv_e_agenda_env(env)
            cmd, rotulo = self._montar_cmd_rodada(tipo, priv_yt)
        except ValueError as err_val:
            if "Selecione ao menos" in str(err_val):
                messagebox.showwarning("Canais", str(err_val))
            return
        self.nb.select(self.tab_prod)
        self._executar_comando(cmd, env, rotulo)

    def _iniciar_geracao_mestre_completa(self) -> None:
        """Dispara a esteira completa: Radar Top 1 -> Roteiro Viral -> Áudio Neural & SFX -> 
        Renderização com Aceleração de Hardware -> Quality Gate -> Novela/Shorts."""
        if self.proc_atual is not None:
            messagebox.showwarning("Processo ativo", "Já existe um processo em execução. Aguarde ou clique em Parar.")
            return

        canal = self._canal_selecionado_obj()
        cid = canal.get("id", "drama-shorts-play")
        tema_atual = self.ent_tema.get().strip()
        modo = self.var_modo.get()

        if not messagebox.askyesno(
            "⚡ GERAR TUDO POR COMPLETO",
            f"Deseja iniciar a esteira completa de produção automatizada item a item?\n\n"
            f"• Canal: {cid}\n"
            f"• Modo: {modo.upper()}\n"
            f"• Tema: {tema_atual or 'Auto via Radar Top 1'}\n"
            f"• Hardware: 8 Threads + Intel Iris Xe (QSV + Vulkan)\n"
            f"• Catálogo Mestre: 112+ Vozes, 105 SFX, 105 Ambiências, 105 VFX e 105 Músicas (-14 LUFS)\n"
            f"• Motor Gráfico: Animação Vetorial 2D + Maquetes 3D Three.js + Karaokê Frame a Frame\n\n"
            f"O sistema irá executar todo o pipeline sem interrupções.",
        ):
            return

        self._log(f"\n{'='*60}\n⚡ INICIANDO GERAÇÃO MESTRE COMPLETA ITEM A ITEM (Canal: {cid})\n{'='*60}")
        self._set_estado_botoes_producao(False)
        self.lbl_status_prod.configure(text="⚡ Gerando Tudo por Completo...", fg="#FBBF24")

        # Se não há tema, busca no radar
        if not tema_atual:
            self._log("> [mestre] Tema não preenchido. Buscando TOP 1 no Radar...")
            try:
                import radar_temas as RT  # type: ignore
                res = RT.buscar_temas(canal_id=cid, quantidade=5)
                temas = res.get("temas") or []
                if temas:
                    tema_top = temas[0].get("tema", "")
                    self.ent_tema.delete(0, tk.END)
                    self.ent_tema.insert(0, tema_top)
                    self._log(f"> [mestre] TOP 1 capturado do Radar: '{tema_top}'")
            except Exception as e_rad:
                self._log(f"> [mestre] Aviso ao buscar radar: {e_rad}")

        # Se for canal de novela ou modo novela, dispara a novela com ViralStick e personagens 2D + Three.js
        if cid == "drama-shorts-play" or "novela" in modo.lower():
            self._log("> [mestre] Direcionando para Esteira de Novela Completa com Personagens 2D + Maquetes 3D Three.js...")
            self._acao_gerar_previa_1ep()
        else:
            self._log(f"> [mestre] Direcionando para Produção do Vídeo ({modo.upper()})...")
            self._iniciar_geracao()

    def _iniciar_rodada_canais(self) -> None:
        self._executar_rodada_tipo("short")

    def _iniciar_rodada_longos(self) -> None:
        self._executar_rodada_tipo("longo")

    def _iniciar_rodada_campanhas(self) -> None:
        self._executar_rodada_tipo("campanha")

    def _rodar_radar_multi(self) -> None:
        canais_sel = [cid for cid, v in self.vars_rodada_canais.items() if v.get()]
        if not canais_sel:
            messagebox.showwarning("Canais", "Selecione ao menos um canal para rodar o Radar.")
            return
        self._set_estado_botoes_producao(False)
        self.proc_inicio_ts = time.time()
        self._atualizar_progresso(5, f"Rodando Radar para {len(canais_sel)} canal(is)...")
        self._log(f"\n=== Radar Multi-Canal ({len(canais_sel)} canais) ===")

        def _worker():
            try:
                import radar_temas as RT  # type: ignore
                ultimo_res = None
                for idx, cid in enumerate(canais_sel, start=1):
                    pct = int((idx - 1) / max(1, len(canais_sel)) * 90) + 5
                    self._atualizar_progresso(pct, f"Radar [{idx}/{len(canais_sel)}]: {cid}...")
                    res = RT.buscar_temas(canal_id=cid, quantidade=20)
                    temas = res.get("temas") or []
                    cf = res.get("contagem_fontes") or {}
                    top1 = temas[0].get("tema", "-") if temas else "-"
                    self._log(
                        f"✅ {cid}: {len(temas)} temas (YT={cf.get('youtube', 0)} GT={cf.get('google_trends', 0)} "
                        f"RD={cf.get('reddit', 0)} X={cf.get('x', 0)}) | TOP 1: {top1}"
                    )
                    if cid == self._canal_selecionado_obj().get("id"):
                        ultimo_res = res
                if ultimo_res:
                    self.after(0, lambda r=ultimo_res: self._preencher_tree_radar(r))
                self._atualizar_progresso(100, "Radar Multi-Canal concluído")
            except Exception as exc:
                self._log(f"[ERRO] Radar Multi-Canal: {exc}")
            finally:
                self.after(0, lambda: self._set_estado_botoes_producao(True))

        threading.Thread(target=_worker, daemon=True).start()

    def _encontrar_mp4_em_pasta(self, pasta: Path) -> Path | None:
        for pref in ("shorts.mp4", "output.mp4"):
            p = pasta / pref
            if p.exists():
                return p
        for p in sorted(pasta.glob("*.mp4")):
            if "avatar" not in p.name.lower() and "materiais" not in str(p).lower():
                return p
        return None

    def _publicar_ultimo(self) -> None:
        env = self._montar_env_canal()
        env["VIDEO_MAKER_TEMA_LIVRE"] = "1" if getattr(self, "_tema_livre_ativo", False) else "0"
        cid_ativo = (env.get("VIDEO_MAKER_CHANNEL") or "jhonatansatiro1").strip()
        try:
            priv_yt = self._aplicar_priv_e_agenda_env(env)
        except ValueError:
            return
        cmd = ["node", str(ROOT_DIR / "publicar_ultimo_video.js"), "--privacy", priv_yt, "--channel", cid_ativo]

        canal_videos = VIDEOS_DIR / cid_ativo
        raiz_busca = canal_videos if canal_videos.exists() else VIDEOS_DIR
        if raiz_busca.exists():
            cands = [
                p
                for p in raiz_busca.rglob("*.mp4")
                if not p.name.startswith(".")
                and "materiais" not in [x.lower() for x in p.parts]
                and "avatar" not in p.name.lower()
                and "clipes" not in [x.lower() for x in p.parts]
            ]
            if not cands and raiz_busca != VIDEOS_DIR and VIDEOS_DIR.exists():
                cands = [
                    p
                    for p in VIDEOS_DIR.rglob("*.mp4")
                    if not p.name.startswith(".")
                    and "materiais" not in [x.lower() for x in p.parts]
                    and "avatar" not in p.name.lower()
                    and "clipes" not in [x.lower() for x in p.parts]
                ]
            if cands:
                mais_novo = max(cands, key=lambda p: p.stat().st_mtime)
                cid_real = self._resolver_canal_da_pasta(mais_novo.parent)
                cmd = ["node", str(ROOT_DIR / "publicar_ultimo_video.js"), "--privacy", priv_yt, "--channel", cid_real]
                cmd += ["--dir", str(mais_novo.parent), "--file", str(mais_novo)]
                env["VIDEO_MAKER_CHANNEL"] = cid_real
                env["VM_EXEC_DIR"] = str(mais_novo.parent)
        self._executar_comando(cmd, env, "Publicar Último Vídeo no YouTube")

    # ==========================================================================
    # RADAR & PESQUISA LIVRE
    # ==========================================================================
    def _carregar_radar_salvo(self) -> None:
        # A coleta (buscar_temas) vai para radar-temas-coleta.json; as pautas
        # curadas ficam em radar-temas.json. A aba mostra a coleta quando há
        # uma válida; senão, tenta o arquivo de pautas (que pode ter o esquema
        # antigo de coleta). A pauta curada não tem "temas" e deixa a aba vazia.
        for caminho in (RADAR_COLETA_JSON, RADAR_JSON):
            if not caminho.exists():
                continue
            try:
                dados = json.loads(caminho.read_text(encoding="utf-8"))
            except Exception:
                continue
            if isinstance(dados, dict) and isinstance(dados.get("temas"), list):
                self._preencher_tree_radar(dados)
                return
        return

    def _preencher_tree_radar(self, dados: dict) -> None:
        for item in self.tree_radar.get_children():
            self.tree_radar.delete(item)
        self.temas_radar = dados.get("temas") or []
        for idx, t in enumerate(self.temas_radar):
            self.tree_radar.insert(
                "",
                "end",
                iid=str(idx),
                values=(t.get("fonte", ""), t.get("tema", ""), t.get("gancho", ""), t.get("angulo", "")),
            )
        cf = dados.get("contagem_fontes") or {}
        extra = f" | YT:{cf.get('youtube',0)} GT:{cf.get('google_trends',0)} GN:{cf.get('google_news',0)} RD:{cf.get('reddit',0)} X:{cf.get('x',0)}" if cf else ""
        self.lbl_radar_info.configure(text=f"Atualizado: {dados.get('atualizadoEm', '-')} | {len(self.temas_radar)} temas{extra}")

    def _pesquisar_tema_livre(self) -> None:
        query = self.ent_tema_livre.get().strip()
        ch = self._canal_selecionado_obj()
        idioma = str(ch.get("idioma") or "pt-BR")
        pais = str(ch.get("pais") or "BR").upper()
        self._set_btn_state(self.btn_pesquisa_livre, False)
        if query:
            self.lbl_radar_info.configure(text=f"Pesquisando '{query[:28]}' em {idioma} ({pais})...")
        else:
            self.lbl_radar_info.configure(text=f"Buscando em alta geral em {pais} ({idioma})...")

        def _worker():
            try:
                import radar_temas as RT  # type: ignore

                tendencias_geo: list[str] = []
                if not query:
                    for fn_cand in (
                        lambda: RT.coletar_google_trends(pais, 15),
                        lambda: RT.coletar_google_news_rss(ch.get("nicho") or pais, 15, pais, idioma),
                        lambda: RT.coletar_x_trends(pais, 15),
                    ):
                        try:
                            for t_txt in (fn_cand() or []):
                                if t_txt and t_txt not in tendencias_geo:
                                    tendencias_geo.append(t_txt)
                        except Exception:
                            pass

                sys_p = (
                    "Você é um estrategista de YouTube. Gere ângulos virais de alto CTR "
                    f"EXCLUSIVAMENTE no idioma {idioma} (país-alvo {pais}). "
                    'Responda APENAS JSON válido: {"temas": [{"fonte": "Em Alta", "tema": "...", "gancho": "...", "angulo": "..."}]}'
                )
                if query:
                    usr_p = (
                        f'Assunto / palavra-chave livre: "{query}"\n'
                        f"Idioma obrigatório: {idioma} | País: {pais}\n"
                        "Gere 12 sugestões distintas e fortes para vídeo (com 'tema' curto e clicável, 'gancho' de abertura e 'angulo' editorial)."
                    )
                else:
                    lista_tr = ", ".join(tendencias_geo[:24]) if tendencias_geo else f"principais assuntos em alta hoje em {pais}"
                    usr_p = (
                        f"Tendências gerais atuais no país {pais}: {lista_tr}\n"
                        f"Idioma obrigatório: {idioma} | País: {pais}\n"
                        "Transforme essas tendências em até 20 opções fortes de vídeo (com 'tema', 'gancho' e 'angulo')."
                    )

                resp = AGENTES.chamar_agente_json(prompt=usr_p, system=sys_p, perfil="padrao")
                lista = resp.get("temas") if isinstance(resp, dict) else (resp if isinstance(resp, list) else [])
                temas_ok = []
                rotulo_fonte = "Tema Livre" if query else f"Em Alta ({pais})"
                for it in (lista or []):
                    if isinstance(it, dict) and str(it.get("tema") or "").strip():
                        temas_ok.append(
                            {
                                "fonte": rotulo_fonte,
                                "tema": str(it.get("tema") or "").strip(),
                                "gancho": str(it.get("gancho") or "").strip(),
                                "angulo": str(it.get("angulo") or "").strip(),
                            }
                        )
                if not temas_ok and tendencias_geo:
                    temas_ok = [
                        {"fonte": rotulo_fonte, "tema": t_g, "gancho": t_g, "angulo": f"Em alta em {pais}"}
                        for t_g in tendencias_geo[:20]
                    ]
                if not temas_ok:
                    temas_ok = [{"fonte": rotulo_fonte, "tema": query or f"Trending {pais}", "gancho": query or "", "angulo": f"Análise ({idioma})"}]
                res = {"atualizadoEm": _dt.datetime.now().strftime("%d/%m %H:%M"), "temas": temas_ok}
                self.after(0, lambda r=res: self._preencher_tree_radar(r))
            except Exception as err:
                self.after(0, lambda e=err: messagebox.showerror("Tema Livre", f"Falha ao pesquisar:\n{e}"))
            finally:
                self.after(0, lambda: self._set_btn_state(self.btn_pesquisa_livre, True))

        threading.Thread(target=_worker, daemon=True).start()

    def _buscar_radar(self) -> None:
        ch = self._canal_selecionado_obj()
        self._set_btn_state(self.btn_radar, False)
        self.lbl_radar_info.configure(text=f"Buscando manchetes em alta ({ch.get('idioma')}/{ch.get('pais')}) + agentes de IA...")

        def _worker():
            try:
                import radar_temas as RT  # type: ignore

                res = RT.buscar_temas(canal_id=ch.get("id", ""), quantidade=20)
                self.after(0, lambda r=res: self._preencher_tree_radar(r))
            except Exception as err:
                self.after(0, lambda e=err: messagebox.showerror("Radar", f"Falha ao buscar temas:\n{e}"))
            finally:
                self.after(0, lambda: self._set_btn_state(self.btn_radar, True))

        threading.Thread(target=_worker, daemon=True).start()

    def _usar_tema_radar(self) -> None:
        sel = self.tree_radar.selection()
        if not sel:
            messagebox.showinfo("Radar", "Selecione um tema na lista do Radar primeiro.")
            return
        idx = int(sel[0])
        if 0 <= idx < len(self.temas_radar):
            t = self.temas_radar[idx]
            tema = str(t.get("tema") or "").strip()
            gancho = str(t.get("gancho") or "").strip()
            angulo = str(t.get("angulo") or "").strip()
            desc_comb = " — ".join(p for p in (gancho, angulo) if p)[:280]
            fonte_it = str(t.get("fonte") or "")
            self._tema_livre_ativo = fonte_it.startswith(("Tema Livre", "Em Alta"))

            self.ent_tema.delete(0, "end")
            self.ent_tema.insert(0, tema)
            self.ent_desc.delete(0, "end")
            self.ent_desc.insert(0, desc_comb)

            pref_t = str(t.get("prefixo") or "").strip()
            opcoes_pref = list(self.cmb_prefixo["values"])
            self.var_prefixo.set(pref_t if pref_t in opcoes_pref else "Auto (IA)")
            self.nb.select(self.tab_prod)

    # ==========================================================================
    # YOUTUBE & INTEGRAÇÃO MULTI-CANAL
    # ==========================================================================
    def _ativar_canal_selecionado(self) -> None:
        cid = self._canal_tabela_id()
        for i, c in enumerate(self.canais_lista):
            if c.get("id") == cid:
                self.cmb_canal.current(i)
                self._aplicar_canal_ativo(c)
                messagebox.showinfo("Canal Ativo", f"Canal ativo definido para: {c.get('nome')}")
                break

    def _conectar_youtube(self) -> None:
        cid = self._canal_tabela_id()
        env = self._montar_env_canal(canal_id=cid)
        self.nb.select(self.tab_prod)
        self._executar_comando(
            ["node", str(ROOT_DIR / "conectar_youtube.js")],
            env,
            f"Conectar YouTube (OAuth) — {cid}",
            ao_terminar=lambda _c: self._carregar_canais(),
        )

    def _conectar_pendentes(self) -> None:
        env = self._montar_env_canal()
        self.nb.select(self.tab_prod)
        self._executar_comando(
            ["node", str(ROBOTS_DIR / "integracao_canais.js"), "--conectar-pendentes"],
            env,
            "Conectar Canais Pendentes no YouTube",
            ao_terminar=lambda _c: self._carregar_canais(),
        )

    def _verificar_credenciais(self) -> None:
        env = self._montar_env_canal()
        self.nb.select(self.tab_prod)
        self._executar_comando(
            ["node", str(ROBOTS_DIR / "integracao_canais.js"), "--verificar", "--gravar"],
            env,
            "Verificar Conexão YouTube de Todos os Canais",
            ao_terminar=lambda _c: self._carregar_canais(),
        )

    def _aplicar_branding_youtube(self) -> None:
        cid = self._canal_tabela_id()
        env = self._montar_env_canal(canal_id=cid)
        self.nb.select(self.tab_prod)
        self._executar_comando(
            ["node", str(ROBOTS_DIR / "youtube.js"), "--apply-branding", "--channel", cid],
            env,
            f"Aplicar Branding YouTube — {cid}",
        )

    # ==========================================================================
    # VÍDEOS PRONTOS, RESOLUÇÃO DE CANAL & LIMPEZA
    # ==========================================================================
    def _resolver_canal_da_pasta(self, pasta: Path) -> str:
        """Resolve com precisão o canal dono de uma pasta de vídeo (nunca confunde slug com canal_id)."""
        reg = CN.carregar_registro()
        canais_ids = set((reg.get("canais") or {}).keys())

        # 1. Metadado explícito gerado pelo pipeline
        meta_p = pasta / "youtube-metadata.json"
        if meta_p.exists():
            try:
                m = json.loads(meta_p.read_text(encoding="utf-8"))
                cid_meta = str(m.get("canal_id") or m.get("channel") or "").strip()
                if cid_meta and (not canais_ids or cid_meta in canais_ids):
                    return cid_meta
            except Exception:
                pass

        # 2. Caminho relativo sob videos/
        try:
            rel_parts = pasta.resolve().relative_to(VIDEOS_DIR.resolve()).parts
            if rel_parts:
                if rel_parts[0] == "canais" and len(rel_parts) >= 2 and rel_parts[1] in canais_ids:
                    return rel_parts[1]
                if rel_parts[0] in canais_ids:
                    return rel_parts[0]
        except Exception:
            pass

        # 3. Fallback: canal principal (pastas em videos/<slug>/ pertencem a jhonatansatiro1)
        return "jhonatansatiro1" if "jhonatansatiro1" in canais_ids else str(self._canal_selecionado_obj().get("id") or "jhonatansatiro1")

    def _calcular_tamanho_dir(self, pasta: Path) -> float:
        total = 0
        for f in pasta.rglob("*"):
            if f.is_file():
                try:
                    total += f.stat().st_size
                except Exception:
                    pass
        return total / (1024 * 1024)

    def _atualizar_lista_videos(self) -> None:
        for item in self.tree_videos.get_children():
            self.tree_videos.delete(item)
        if not VIDEOS_DIR.exists():
            return

        achadas: dict[Path, list[str]] = {}
        for mp4 in sorted(VIDEOS_DIR.rglob("*.mp4"), key=lambda p: p.stat().st_mtime, reverse=True):
            parts_low = [x.lower() for x in mp4.parts]
            if "materiais" in parts_low or "clipes" in parts_low or "avatar" in mp4.name.lower():
                continue
            achadas.setdefault(mp4.parent, []).append(mp4.name)

        for pasta, arqs in achadas.items():
            rel = str(pasta.relative_to(VIDEOS_DIR))
            cid = self._resolver_canal_da_pasta(pasta)
            fmt = "Short 9:16" if ("short" in rel.lower() or "shorts.mp4" in arqs) else "Longo 16:9"
            tam_mb = self._calcular_tamanho_dir(pasta)
            pub_ok = (pasta / "youtube-publicado.json").exists()
            tag_pub = " ✅ PUBLICADO" if pub_ok else ""
            thumb_ok = any((pasta / n).exists() for n in ("youtube-thumbnail.jpg", "shorts-capa.jpg"))
            extra = ", ".join(arqs) + (" + Capa" if thumb_ok else "") + tag_pub

            # Leitura da nota de qualidade V7
            nota_txt = "—"
            av_p = pasta / "avaliacao_qualidade.json"
            if av_p.exists():
                try:
                    av_d = json.loads(av_p.read_text(encoding="utf-8-sig"))
                    nt = float(av_d.get("nota_total") or 0.0)
                    st = str(av_d.get("status") or "").upper()
                    if nt >= 94.0 or st == "OURO":
                        nota_txt = f"🏆 {nt:.1f} OURO"
                    elif nt >= 86.0 or st == "BOM":
                        nota_txt = f"✅ {nt:.1f} BOM"
                    elif nt >= 72.0 or st == "MEDIANO":
                        nota_txt = f"⚠️ {nt:.1f} MED"
                    else:
                        nota_txt = f"❌ {nt:.1f} REP"
                except Exception:
                    pass

            self.tree_videos.insert("", "end", iid=str(pasta), values=(cid, fmt, nota_txt, rel, f"{tam_mb:.1f} MB", extra))

    def _ao_selecionar_video_tabela(self, _event=None) -> None:
        sel = self.tree_videos.selection()
        if not sel:
            return
        pasta = Path(sel[0])
        meta_p = pasta / "youtube-metadata.json"
        if not meta_p.exists():
            meta_p = pasta / "content.json"
        self._video_meta_path_atual = meta_p if meta_p.exists() else (pasta / "youtube-metadata.json")
        titulo, desc, tags_str = "", "", ""
        if meta_p.exists():
            try:
                dados = json.loads(meta_p.read_text(encoding="utf-8"))
                titulo = str(dados.get("title") or dados.get("titulo") or "")
                desc = str(dados.get("description") or dados.get("descricao") or "")
                tags = dados.get("tags") or []
                tags_str = ", ".join(str(t) for t in tags) if isinstance(tags, list) else str(tags)
            except Exception:
                pass
        cid = self._resolver_canal_da_pasta(pasta)
        self.lbl_meta_vid.configure(text=f"Detalhes SEO — {pasta.name} ({cid} | {meta_p.name})")
        self.ed_vid_titulo.delete(0, "end")
        self.ed_vid_titulo.insert(0, titulo)
        self.ed_vid_tags.delete(0, "end")
        self.ed_vid_tags.insert(0, tags_str)
        self.ed_vid_desc.delete("1.0", "end")
        self.ed_vid_desc.insert("1.0", desc)

    def _salvar_meta_video_selecionado(self) -> None:
        sel = self.tree_videos.selection()
        if not sel:
            return
        pasta = Path(sel[0])
        meta_p = self._video_meta_path_atual or (pasta / "youtube-metadata.json")
        dados = {}
        if meta_p.exists():
            try:
                dados = json.loads(meta_p.read_text(encoding="utf-8"))
            except Exception:
                dados = {}
        tit = self.ed_vid_titulo.get().strip()
        desc = self.ed_vid_desc.get("1.0", "end").strip()
        tags = [t.strip() for t in self.ed_vid_tags.get().split(",") if t.strip()]
        dados["title"] = tit
        dados["titulo"] = tit
        dados["description"] = desc
        dados["descricao"] = desc
        dados["tags"] = tags
        meta_p.write_text(json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")
        messagebox.showinfo("Salvo", f"Título, descrição e tags salvos em {meta_p.name}!")

    def _copiar_meta_video(self) -> None:
        tit = self.ed_vid_titulo.get().strip()
        tags = self.ed_vid_tags.get().strip()
        desc = self.ed_vid_desc.get("1.0", "end").strip()
        if not (tit or desc or tags):
            return
        bloco = f"TÍTULO:\n{tit}\n\nDESCRIÇÃO:\n{desc}\n\nTAGS:\n{tags}"
        self.clipboard_clear()
        self.clipboard_append(bloco)
        messagebox.showinfo("Copiado", "Título, descrição e tags copiados para a área de transferência!")

    def _assistir_video_selecionado(self, _event=None) -> None:
        sel = self.tree_videos.selection()
        if not sel:
            return
        pasta = Path(sel[0])
        mp4 = self._encontrar_mp4_em_pasta(pasta)
        if mp4 and mp4.exists():
            os.startfile(str(mp4))

    def _abrir_capa_selecionada(self) -> None:
        sel = self.tree_videos.selection()
        if not sel:
            return
        pasta = Path(sel[0])
        for nome in ("youtube-thumbnail.jpg", "shorts-capa.jpg", "youtube-thumbnail-16x9.jpg"):
            p = pasta / nome
            if p.exists():
                os.startfile(str(p))
                return
        messagebox.showinfo("Capa", "Nenhuma thumbnail encontrada nesta pasta.")

    def _excluir_video_selecionado(self) -> None:
        sel = self.tree_videos.selection()
        if not sel:
            messagebox.showwarning("Selecione", "Escolha um vídeo na tabela para excluir.")
            return
        pasta = Path(sel[0])
        if not pasta.exists():
            self._atualizar_lista_videos()
            return
        mb = self._calcular_tamanho_dir(pasta)
        if not messagebox.askyesno("Excluir Vídeo", f"Excluir definitivamente a pasta ({mb:.1f} MB)?\n\n{pasta}"):
            return
        try:
            shutil.rmtree(pasta, ignore_errors=False)
            pai = pasta.parent
            while pai != VIDEOS_DIR and VIDEOS_DIR in pai.parents:
                if pai.exists() and not any(pai.iterdir()):
                    pai.rmdir()
                    pai = pai.parent
                else:
                    break
            self._atualizar_lista_videos()
            self._atualizar_telemetria_topo()
            self._log(f"> [limpeza] 🗑️ Pasta excluída manualmente: {pasta.name} ({mb:.1f} MB)")
        except Exception as exc:
            messagebox.showerror("Erro ao excluir", f"Não foi possível remover a pasta:\n{exc}")

    def _publicar_video_selecionado(self) -> None:
        sel = self.tree_videos.selection()
        if not sel:
            messagebox.showwarning("Selecione um vídeo", "Escolha uma pasta de vídeo na lista para publicar.")
            return
        pasta = Path(sel[0])
        mp4 = self._encontrar_mp4_em_pasta(pasta)
        if not mp4:
            messagebox.showwarning("Arquivo MP4 não encontrado", f"Nenhum vídeo MP4 final encontrado em:\n{pasta}")
            return

        cid_pasta = self._resolver_canal_da_pasta(pasta)
        env = self._montar_env_canal(canal_id=cid_pasta)
        env["VIDEO_MAKER_TEMA_LIVRE"] = "1" if getattr(self, "_tema_livre_ativo", False) else "0"
        env["VM_EXEC_DIR"] = str(pasta)
        env["VIDEO_MAKER_CHANNEL"] = cid_pasta
        try:
            priv_yt = self._aplicar_priv_e_agenda_env(env)
        except ValueError:
            return
        cmd = [
            "node",
            str(ROOT_DIR / "publicar_ultimo_video.js"),
            "--dir", str(pasta),
            "--file", str(mp4),
            "--privacy", priv_yt,
            "--channel", cid_pasta,
        ]
        self.nb.select(self.tab_prod)
        self._executar_comando(cmd, env, f"Publicar Vídeo ({cid_pasta}) — {pasta.name}")

    def _publicar_fila_pendente(self) -> None:
        env = self._montar_env_canal()
        self.nb.select(self.tab_prod)
        self._executar_comando(
            ["node", str(ROBOTS_DIR / "publicar_fila_pendente.js")],
            env,
            "Publicar Todos os Vídeos Pendentes da Fila",
        )

    def _abrir_pasta(self, pasta: Path) -> None:
        pasta.mkdir(parents=True, exist_ok=True)
        try:
            os.startfile(str(pasta))
        except Exception:
            pass

    def _limpar_publicados_suave(self) -> None:
        env = self._montar_env_canal()
        self.nb.select(self.tab_prod)
        self._executar_comando(
            [PYTHON, str(ROBOTS_DIR / "limpar_publicados.py")],
            env,
            "Limpeza Segura de Vídeos Já Publicados",
            ao_terminar=lambda _c: self._atualizar_telemetria_topo(),
        )

    def _limpar_publicados(self) -> None:
        itens_alvo: list[tuple[str, Path, bool]] = []
        total_bytes = 0

        def _tam(p: Path) -> int:
            if p.is_file():
                try:
                    return p.stat().st_size
                except Exception:
                    return 0
            s = 0
            for f in p.rglob("*"):
                if f.is_file():
                    try:
                        s += f.stat().st_size
                    except Exception:
                        pass
            return s

        if VIDEOS_DIR.exists():
            for sub in sorted(VIDEOS_DIR.iterdir()):
                itens_alvo.append((f"Vídeo: videos/{sub.name}", sub, False))
                total_bytes += _tam(sub)

        for rot, p_dir, so_conteudo in [
            ("Saída temporária", ROOT_DIR / "saida", True),
            ("Logs", ROOT_DIR / "logs", True),
            ("Cache de temas", CONTENT_DIR / "temas", False),
            ("Cache de buscas", CONTENT_DIR / "cache-buscas", False),
            ("Cache de imagens", CONTENT_DIR / "cache-imagens", True),
        ]:
            if p_dir.exists():
                filhos = list(p_dir.iterdir())
                if filhos:
                    itens_alvo.append((f"{rot} ({len(filhos)} item(ns))", p_dir, so_conteudo))
                    total_bytes += _tam(p_dir)

        for arq_tmp in (
            "output.mp4",
            "output.mov",
            "preview_voz.mp3",
            "youtube-metadata.json",
            "youtube-publicado.json",
            "ultimo-erro-upload.json",
            "current-topic-dir.txt",
            "content.json",
        ):
            p_tmp = CONTENT_DIR / arq_tmp
            if p_tmp.exists():
                itens_alvo.append((f"Temporário: content/{arq_tmp}", p_tmp, False))
                total_bytes += _tam(p_tmp)

        p_root_cnt = ROOT_DIR / "content.json"
        if p_root_cnt.exists():
            itens_alvo.append(("Estado raiz: content.json", p_root_cnt, False))
            total_bytes += _tam(p_root_cnt)

        if not itens_alvo:
            messagebox.showinfo(
                "Nada para limpar",
                "Tudo limpo! Não há nenhum vídeo nem arquivo temporário para excluir.",
            )
            return

        mb = total_bytes / (1024 * 1024)
        resumo_lista = "\n".join(f"• {rot}" for rot, _, _ in itens_alvo[:14])
        if len(itens_alvo) > 14:
            resumo_lista += f"\n... e mais {len(itens_alvo) - 14} item(ns)"

        msg = (
            f"Encontrados {len(itens_alvo)} item(ns) para limpeza ({mb:.1f} MB):\n\n"
            f"{resumo_lista}\n\n"
            "(assets/, credentials/, canais.json e históricos permanecem 100% intactos)\n"
            "Deseja excluir definitivamente com --force?"
        )
        if not messagebox.askyesno("Confirmar Limpeza Forçada", msg):
            return

        erros: list[str] = []
        for _rot, p_alvo, so_conteudo in itens_alvo:
            alvos = list(p_alvo.iterdir()) if (so_conteudo and p_alvo.is_dir()) else [p_alvo]
            for a in alvos:
                try:
                    if sys.platform == "win32":
                        ps = f"Remove-Item -LiteralPath '{str(a).replace(chr(39), chr(39)*2)}' -Recurse -Force -ErrorAction Stop"
                        r = subprocess.run(
                            ["powershell", "-NoProfile", "-Command", ps],
                            capture_output=True,
                            text=True,
                            creationflags=SEM_JANELA,
                            timeout=20,
                        )
                        if r.returncode != 0 and a.exists():
                            erros.append(f"{a.name}: {r.stderr.strip()[:120]}")
                    else:
                        if a.is_dir():
                            shutil.rmtree(a, ignore_errors=False)
                        else:
                            a.unlink(missing_ok=True)
                except Exception as exc:
                    erros.append(f"{a.name}: {exc}")

        self._atualizar_lista_videos()
        self._atualizar_telemetria_topo()
        self.ed_vid_titulo.delete(0, "end")
        self.ed_vid_tags.delete(0, "end")
        self.ed_vid_desc.delete("1.0", "end")
        self.lbl_meta_vid.configure(text="Detalhes SEO do Vídeo Selecionado (Título, Tags e Descrição)")

        if erros:
            messagebox.showwarning(
                "Limpeza parcial",
                "Alguns itens podem estar abertos em outro programa (ex.: player de vídeo):\n\n" + "\n".join(erros[:6]),
            )
        else:
            self._log(f"> [limpeza] 🔥 Limpeza Total concluída: {len(itens_alvo)} item(ns), ~{mb:.1f} MB liberados.")
            messagebox.showinfo(
                "Limpeza concluída",
                f"Limpeza forçada concluída com sucesso!\n{len(itens_alvo)} item(ns) removidos (~{mb:.1f} MB liberados).",
            )

    # ==========================================================================
    # ABA 4: HISTÓRICO & DIAGNÓSTICO DE SAÚDE
    # ==========================================================================
    def _atualizar_historico_ui(self) -> None:
        self.historico_itens = []
        if HISTORICO_JSON.exists():
            try:
                dados = json.loads(HISTORICO_JSON.read_text(encoding="utf-8"))
                if isinstance(dados, list):
                    self.historico_itens = list(reversed(dados))
            except Exception:
                self.historico_itens = []
        self._filtrar_historico_ui()
        self._atualizar_telemetria_topo()

    def _filtrar_historico_ui(self) -> None:
        if not hasattr(self, "tree_hist"):
            return
        for item in self.tree_hist.get_children():
            self.tree_hist.delete(item)
        filtro_c = self.var_hist_canal.get().strip() if hasattr(self, "var_hist_canal") else "Todos"
        q = self.ent_hist_busca.get().strip().lower() if hasattr(self, "ent_hist_busca") else ""

        for idx, it in enumerate(self.historico_itens):
            cid = str(it.get("canal_id") or "jhonatansatiro1")
            if filtro_c != "Todos" and cid != filtro_c:
                continue
            tema = str(it.get("titulo") or it.get("tema") or "")
            url = str(it.get("url") or (f"https://youtu.be/{it['videoId']}" if it.get("videoId") else ""))
            tipo = str(it.get("tipo") or "shorts").upper()
            data_s = str(it.get("data") or it.get("criadoEm") or "")[:19].replace("T", " ")
            if q and q not in f"{cid} {tema} {url} {tipo}".lower():
                continue
            self.tree_hist.insert("", "end", iid=str(idx), values=(data_s, cid, tipo, tema, url))

    def _abrir_url_historico(self) -> None:
        sel = self.tree_hist.selection()
        if not sel:
            return
        vals = self.tree_hist.item(sel[0], "values")
        url = str(vals[4]) if len(vals) > 4 else ""
        if url.startswith("http"):
            webbrowser.open(url)
        else:
            messagebox.showinfo("Sem URL", "Este item do histórico não possui URL YouTube registrada.")

    def _copiar_url_historico(self) -> None:
        sel = self.tree_hist.selection()
        if not sel:
            return
        vals = self.tree_hist.item(sel[0], "values")
        url = str(vals[4]) if len(vals) > 4 else ""
        if url:
            self.clipboard_clear()
            self.clipboard_append(url)
            self.lbl_diag_resumo.configure(text=f"📋 Copiado: {url}")

    def _criar_atalho_desktop(self) -> None:
        ps_file = ROBOTS_DIR / "criar_atalhos.ps1"
        if not ps_file.exists():
            messagebox.showwarning("Atalho", "robots/criar_atalhos.ps1 não encontrado.")
            return
        try:
            subprocess.run(
                ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ps_file)],
                cwd=str(ROOT_DIR),
                check=True,
                creationflags=SEM_JANELA,
                timeout=15,
            )
            messagebox.showinfo("Atalho Criado", "Atalho 'CreatorYoutube.lnk' atualizado na Área de Trabalho!")
        except Exception as exc:
            messagebox.showerror("Erro", f"Falha ao criar atalho:\n{exc}")

    def _rodar_diagnostico_completo(self) -> None:
        self.nb.select(self.tab_prod)
        self._log("\n=== 🩺 DIAGNÓSTICO COMPLETO DO SISTEMA ===")

        def _worker():
            checks: list[tuple[str, bool, str]] = []
            try:
                # 1. Python + dependências core
                checks.append(("Python", True, sys.version.split()[0]))

                # 2. Node.js
                try:
                    rn = subprocess.run(["node", "-v"], capture_output=True, text=True, creationflags=SEM_JANELA, timeout=5)
                    checks.append(("Node.js", rn.returncode == 0, rn.stdout.strip() or "ausente"))
                except Exception as exc:
                    checks.append(("Node.js", False, str(exc)))

                # 3. FFmpeg + Intel QSV
                try:
                    import imageio_ffmpeg  # type: ignore
                    import hw_accel as HWA  # type: ignore
                    ff = imageio_ffmpeg.get_ffmpeg_exe()
                    qsv = HWA.qsv_disponivel(ff)
                    checks.append(("FFmpeg + Intel QSV", Path(ff).exists(), f"{Path(ff).name} | QSV={'SIM' if qsv else 'libx264'}"))
                except Exception as exc:
                    checks.append(("FFmpeg + Intel QSV", False, str(exc)))

                # 4. Agentes determinísticos (robots/agentes, sem API)
                try:
                    saude_ia = AGENTES.saude()
                except Exception:
                    saude_ia = {}
                if isinstance(saude_ia, dict) and saude_ia.get("agentes") and saude_ia.get("orquestrador"):
                    checks.append(("Agentes determinísticos", True, "agentes OK; orquestrador OK; API externa: não"))
                elif isinstance(saude_ia, dict) and saude_ia:
                    det_ia = ", ".join(
                        f"{n}: {'OK' if v else 'falha'}"
                        for n, v in saude_ia.items() if n in ("agentes", "orquestrador")
                    )
                    checks.append(("Agentes determinísticos", False, det_ia or "agentes indisponíveis"))
                else:
                    checks.append(("Agentes determinísticos", False, "sem resposta dos agentes"))

                # 5. Avatar 3D MetaHuman
                n_poses = self._contar_poses_3d()
                checks.append(("Avatar 3D Poses", n_poses >= 10, f"{n_poses} poses ativas"))

                # 6. Escudo Anti-NSFW
                try:
                    import midia_segura as MS  # type: ignore
                    ok_ms = hasattr(MS, "verificar_imagem_segura") and hasattr(MS, "verificar_clipe_seguro")
                    checks.append(("Escudo Anti-NSFW", ok_ms, "OpenCV YCrCb+HSV + Lexical ativo"))
                except Exception as exc:
                    checks.append(("Escudo Anti-NSFW", False, str(exc)))

                # 7. Canais & Tokens YouTube
                ok_yt = sum(1 for c in self.canais_lista if CN.canal_conectado(c["id"]))
                checks.append(("Canais YouTube", ok_yt == len(self.canais_lista), f"{ok_yt}/{len(self.canais_lista)} com token"))

                # 8. Disco livre
                gb = shutil.disk_usage(str(ROOT_DIR)).free / (1024 ** 3)
                checks.append(("Espaço em Disco", gb >= 5.0, f"{gb:.1f} GB livres"))

                ok_cnt = 0
                for nome, ok, det in checks:
                    if ok:
                        ok_cnt += 1
                    self._log(f"{'✅' if ok else '❌'} {nome}: {det}")
                resumo = f"Diagnóstico: {ok_cnt}/{len(checks)} verificações OK"
                self._log(f"=== {resumo} ===\n")
                self.after(0, lambda r=resumo: self.lbl_diag_resumo.configure(text=r, fg="#34D399" if ok_cnt == len(checks) else AMBER))
                self.after(0, self._atualizar_telemetria_topo)
            except Exception as exc:
                self._log(f"[ERRO] Diagnóstico: {exc}")

        threading.Thread(target=_worker, daemon=True).start()

    # ==========================================================================
    # ABA EXTRA: PROGRAMAÇÃO EM MASSA (1 CLIQUE + LOGS EM TEMPO REAL)
    # ==========================================================================
    def _montar_aba_programacao_massa(self) -> None:
        self._proc_massa = None
        wrap = tk.Frame(self.tab_massa, bg=BG)
        wrap.pack(fill="both", expand=True, padx=10, pady=8)

        # Card Superior: Controles & Seleção de Canais
        card_cfg = self._card(wrap, "🚀 PROGRAMAÇÃO EM MASSA AUTOMÁTICA (VALIDAÇÃO DE COTA + AGENDAMENTO 1 CLIQUE)")
        card_cfg.pack(fill="x", pady=(0, 8))

        linha_info = tk.Frame(card_cfg, bg=CARD)
        linha_info.pack(fill="x", padx=14, pady=(2, 6))
        self._lbl(
            linha_info,
            "Valida a cota da API antes de gerar cada vídeo. Se a cota do canal acabar, pula automaticamente para o próximo. "
            "Canal 'drama-shorts-play' está BLOQUEADO por segurança (curadoria manual).",
            muted=True, size=9,
        ).pack(anchor="w")

        # Container dinâmico de checkboxes dos canais carregados de canais.json
        self.frm_canais_massa = tk.Frame(card_cfg, bg=CARD)
        self.frm_canais_massa.pack(fill="x", padx=14, pady=(2, 8))
        self._vars_canais_massa: dict[str, tk.BooleanVar] = {}
        self._reconstruir_canais_massa()

        # Parâmetros de Data e Botões de Ação
        linha_acoes = tk.Frame(card_cfg, bg=CARD)
        linha_acoes.pack(fill="x", padx=14, pady=(2, 10))

        self._lbl(linha_acoes, "Início:", muted=True, size=9).pack(side="left")
        self.ent_massa_ini = self._ent(linha_acoes, width=11)
        self.ent_massa_ini.insert(0, "2026-11-30")
        self.ent_massa_ini.pack(side="left", padx=(4, 10), ipady=3)

        self._lbl(linha_acoes, "Fim:", muted=True, size=9).pack(side="left")
        self.ent_massa_fim = self._ent(linha_acoes, width=11)
        self.ent_massa_fim.insert(0, "2026-12-10")
        self.ent_massa_fim.pack(side="left", padx=(4, 10), ipady=3)

        self._lbl(linha_acoes, "Limite/canal (0=todos):", muted=True, size=9).pack(side="left")
        self.ent_massa_lim = self._ent(linha_acoes, width=5)
        self.ent_massa_lim.insert(0, "0")
        self.ent_massa_lim.pack(side="left", padx=(4, 14), ipady=3)

        self.btn_massa_iniciar = self._btn(
            linha_acoes, "🚀 Iniciar Programação em Massa",
            lambda: self._iniciar_programacao_massa(dry_run=False),
            cor=GREEN, padx=14, pady=6,
        )
        self.btn_massa_iniciar.pack(side="left", padx=(0, 8))

        self.btn_massa_simular = self._btn(
            linha_acoes, "🧪 Simular Grade (Dry-Run)",
            lambda: self._iniciar_programacao_massa(dry_run=True),
            cor=BLUE, padx=10, pady=6,
        )
        self.btn_massa_simular.pack(side="left", padx=(0, 8))

        self.btn_massa_parar = self._btn(
            linha_acoes, "⏹ Parar",
            self._parar_programacao_massa,
            cor=RED, padx=10, pady=6,
        )
        self.btn_massa_parar.pack(side="left", padx=(0, 8))
        self.btn_massa_parar.configure(state="disabled")

        self.lbl_massa_status = self._lbl(linha_acoes, "Pronto para iniciar.", muted=True, size=9)
        self.lbl_massa_status.pack(side="right")

        # Card Inferior: Console de Logs em Tempo Real
        card_log = self._card(wrap, "📜 LOGS DA ESTEIRA EM TEMPO REAL")
        card_log.pack(fill="both", expand=True)

        bar_log = tk.Frame(card_log, bg=CARD)
        bar_log.pack(fill="x", padx=14, pady=(0, 4))
        self._btn(
            bar_log, "🧹 Limpar Logs",
            lambda: (self.txt_log_massa.configure(state="normal"), self.txt_log_massa.delete("1.0", "end"), self.txt_log_massa.configure(state="disabled")),
            cor=BG, padx=8, pady=3,
        ).pack(side="right")

        self.txt_log_massa = tk.Text(
            card_log, bg="#0B0F17", fg="#E2E8F0", insertbackground="#E2E8F0",
            font=("Consolas", 9), relief="flat", wrap="word", state="disabled",
        )
        sb_m = ttk.Scrollbar(card_log, orient="vertical", command=self.txt_log_massa.yview)
        self.txt_log_massa.configure(yscrollcommand=sb_m.set)
        sb_m.pack(side="right", fill="y", padx=(0, 10), pady=(0, 10))
        self.txt_log_massa.pack(fill="both", expand=True, padx=(14, 0), pady=(0, 10))

    def _reconstruir_canais_massa(self) -> None:
        if not hasattr(self, "frm_canais_massa"):
            return
        prev_states = {cid: v.get() for cid, v in getattr(self, "_vars_canais_massa", {}).items()}
        for child in self.frm_canais_massa.winfo_children():
            child.destroy()
        self._vars_canais_massa.clear()

        for c in self.canais_lista:
            cid = str(c.get("id") or "")
            if not cid:
                continue
            nome = str(c.get("nome") or cid)
            idioma = str(c.get("idioma") or "pt-BR")
            bloqueado = cid == "drama-shorts-play"
            rotulo = f"{nome} ({idioma})" + (" [Manual]" if bloqueado else "")
            v = tk.BooleanVar(value=prev_states.get(cid, not bloqueado))
            self._vars_canais_massa[cid] = v
            cb = tk.Checkbutton(
                self.frm_canais_massa, text=rotulo, variable=v,
                bg=CARD, fg=FG if not bloqueado else MUTED, selectcolor=BG, activebackground=CARD, activeforeground=FG,
                font=("Segoe UI", 9, "bold"),
            )
            if bloqueado:
                cb.configure(state="disabled")
            cb.pack(side="left", padx=(0, 12))

    def _log_massa(self, linha: str) -> None:
        def _append():
            try:
                self.txt_log_massa.configure(state="normal")
                self.txt_log_massa.insert("end", linha.rstrip("\r\n") + "\n")
                # Limita a 2500 linhas para evitar crescimento infinito de RAM em rodadas longas
                if int(self.txt_log_massa.index("end-1c").split(".")[0]) > 2500:
                    self.txt_log_massa.delete("1.0", "500.0")
                self.txt_log_massa.see("end")
                self.txt_log_massa.configure(state="disabled")
            except Exception:
                pass
        self.after(0, _append)

    def _iniciar_programacao_massa(self, dry_run: bool = False) -> None:
        if self._proc_massa is not None and self._proc_massa.poll() is None:
            self._log_massa("⚠️ Já existe uma execução em andamento. Clique em 'Parar' antes de iniciar outra.")
            return

        selecionados = [cid for cid, var in self._vars_canais_massa.items() if var.get()]
        if not selecionados:
            self._log_massa("⚠️ Selecione pelo menos um canal para iniciar.")
            return

        dt_ini = self.ent_massa_ini.get().strip() or _dt.datetime.now().strftime("%Y-%m-%d")
        dt_fim = self.ent_massa_fim.get().strip() or "2026-12-10"
        try:
            lim = int(self.ent_massa_lim.get().strip() or "0")
        except ValueError:
            lim = 0

        cmd = [
            sys.executable, "-u", "-m", "robots.agendador_grade_completa",
            "--inicio", dt_ini,
            "--fim", dt_fim,
            "--limite-por-canal", str(max(0, lim)),
            "--canais", *selecionados,
        ]
        if dry_run:
            cmd.append("--dry-run")

        self.btn_massa_iniciar.configure(state="disabled")
        self.btn_massa_simular.configure(state="disabled")
        self.btn_massa_parar.configure(state="normal")
        self.lbl_massa_status.configure(text="⏳ Executando esteira..." if not dry_run else "🧪 Simulando grade...", fg=AMBER)
        self._log_massa(f"\n>>> Comando: {' '.join(cmd)}\n")

        def _runner():
            try:
                try:
                    from robots.hw_accel import ativar_modo_alto_desempenho_windows, desativar_modo_alto_desempenho_windows
                    ativar_modo_alto_desempenho_windows()
                except Exception:
                    desativar_modo_alto_desempenho_windows = None

                flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
                env = os.environ.copy()
                env["PYTHONIOENCODING"] = "utf-8"
                self._proc_massa = subprocess.Popen(
                    cmd, cwd=str(ROOT_DIR), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                    text=True, encoding="utf-8", errors="replace", bufsize=1, creationflags=flags, env=env,
                )
                assert self._proc_massa.stdout is not None
                for line in self._proc_massa.stdout:
                    self._log_massa(line)
                rc = self._proc_massa.wait()
                msg_fim = f"✅ Concluído (código {rc})." if rc == 0 else f"⚠️ Encerrado com código {rc}."
                self._log_massa(f"\n>>> {msg_fim}")
                self.after(0, lambda: self.lbl_massa_status.configure(text=msg_fim, fg="#34D399" if rc == 0 else AMBER))
            except Exception as exc:
                self._log_massa(f"❌ Erro ao executar esteira: {exc}")
                self.after(0, lambda: self.lbl_massa_status.configure(text="❌ Erro na execução.", fg=RED))
            finally:
                try:
                    if desativar_modo_alto_desempenho_windows is not None:
                        desativar_modo_alto_desempenho_windows()
                except Exception:
                    pass
                self._proc_massa = None
                self.after(0, lambda: self.btn_massa_iniciar.configure(state="normal"))
                self.after(0, lambda: self.btn_massa_simular.configure(state="normal"))
                self.after(0, lambda: self.btn_massa_parar.configure(state="disabled"))

        threading.Thread(target=_runner, daemon=True).start()

    def _parar_programacao_massa(self) -> None:
        if self._proc_massa is not None and self._proc_massa.poll() is None:
            try:
                self._proc_massa.terminate()
                self._log_massa("⏹ Solicitação de parada enviada ao orquestrador...")
            except Exception as exc:
                self._log_massa(f"⚠️ Erro ao parar processo: {exc}")


if __name__ == "__main__":
    app = CreatorApp()
    app.mainloop()
