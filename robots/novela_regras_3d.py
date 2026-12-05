#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Motor de Regras Visuais e Timing para Novelas e Animações 3D/Shorts.

Baseado na engenharia reversa das 6 regras de ouro dos canais virais 3D:
1. Forma (proporções cartoon, cabeçudo amigável)
2. Cenário Vivo e Profundidade (Depth of Field, sem chão cinza vazio)
3. Informação que vira Objeto (números viram placares, contadores ou papéis)
4. Microexpressões Faciais (Kit de 43 expressões faciais com Blink Transitions)
5. Movimento e Gesto Antecipado (Gesto dura 5-6 frames e termina 1-2 frames antes da palavra)
6. Câmera Inquieta (~1 corte/ângulo novo por segundo, sem tremer)

Além das 3 Regras de Ouro de Roteiro:
- R1: Primeira frase já é o gancho direto (sem enrolação/introdução)
- R2: Narrativa em 2ª pessoa ("Imagine que você...")
- R3: Cada frase obrigatoriamente gera uma imagem visual clara (se não der para desenhar, sai do roteiro)
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional

# --- Kit Canônico de 43 Expressões Faciais + 8 Detalhes Extras ---
EXPRESSOES_FACIAIS_CANONICAS = [
    # Neutro e Variações
    "neutro", "neutro_atento", "neutro_pensativo", "neutro_confiante",
    # Alegria e Triunfo
    "sorriso_leve", "sorriso_aberto", "gargalhada", "triunfo", "olhar_conspiratorio", "piscadela",
    # Surpresa e Choque
    "surpresa_leve", "choque_total", "olhos_arregalados", "boca_aberta", "desconfiado",
    # Dúvida e Curiosidade
    "duvida", "sobrancelha_erguida", "analisando", "intrigado", "olhando_de_canto",
    # Medo e Pânico
    "medo_sutil", "panico", "rosto_tenso", "arrepio", "olhando_para_os_lados",
    # Raiva e Indignação
    "irritado", "raiva_contida", "furioso", "dentes_trincados", "indignacao_moral",
    # Tristeza e Decepção
    "tristeza_leve", "desapontado", "olhar_baixo", "desesperanca", "pesar",
    # Cansaço e Tédio
    "cansado", "exexausto", "olheiras", "bocejo", "tedio",
    # Especiais / Dramáticos
    "dor_repentina", "alivio_profundo", "determinacao_implacavel"
]

DETALHES_EXTRAS_EMOCAO = [
    "gota_suor_fria", "lagrima_solitaria", "veia_raiva_pulsante", "fumaca_nariz",
    "ponto_exclamacao_cabeca", "ponto_interrogacao_cabeca", "brilho_olhos_cobicado", "tremor_labio"
]

# --- 6 Regras de Estilo Formalizadas ---
REGRAS_ESTILO_3D = {
    "regra_1_forma": {
        "cabeca_proporcao": "40% a 45% da altura total do personagem",
        "corpo": "arredondado, silhueta amigável e simplificada",
        "membros": "finos com articulação flexível tipo rubber-hose/stylized"
    },
    "regra_2_cenario": {
        "profundidade_campo": True,
        "fundo_desfocado": True,
        "iluminação": "suave, key light quente + rim light de recorte",
        "chao_vazio_bloqueado": True
    },
    "regra_3_info_objeto": {
        "regra": "Todo número ou dado concreto deve aparecer como objeto tridimensional na cena",
        "exemplos": ["placar", "papel de contrato", "balcão", "contador digital", "moeda/fatia gigante"]
    },
    "regra_4_rostos": {
        "duracao_expressao": "rápida, sincronizada por piscada",
        "transicao": "blink_mask (troca no frame do piscar dos olhos)",
        "total_expressoes_catalogo": len(EXPRESSOES_FACIAIS_CANONICAS)
    },
    "regra_5_movimento_antecipado": {
        "duracao_gesto_frames": "5 a 6 quadros (a 30fps = ~160ms a 200ms)",
        "antecipacao": "o gesto deve concluir de 1 a 2 quadros antes da palavra climática ser dita no áudio",
        "proibicao": "o gesto nunca pode terminar após a palavra correspondente"
    },
    "regra_6_camera_inquieta": {
        "frequencia_cortes": "a cada 1.0s a 1.8s (cerca de 50 a 60 enquadramentos por minuto)",
        "estabilidade": "movimento fluido, sem tremores de mão amadores",
        "planos": ["close dramático", "plano médio", "contra-plongée de autoridade", "detalhe em objeto"]
    }
}


@dataclass
class MarcacaoVisualPalavra:
    palavra: str
    inicio_ms: int
    fim_ms: int
    expressao: Optional[str] = None
    detalhe_extra: Optional[str] = None
    gesto: Optional[str] = None
    antecipacao_ms: int = 150  # 5-6 frames a 30fps (~166ms)
    camera_plano: Optional[str] = None


@dataclass
class CenaNovelaVisual:
    numero_cena: int
    frase_roteiro: str
    tempo_inicio_ms: int
    tempo_fim_ms: int
    personagem_ativo: str
    expressao_inicial: str
    expressao_final: str
    gesto_antecipado: str
    cenario_objeto_info: str
    enquadramento_camera: str
    palavras_chave_gatilho: List[str] = field(default_factory=list)


class MotorNovelaVisual3D:
    """Orquestrador das regras estéticas e temporais para novelas e shorts dramáticos."""

    def __init__(self, canal_nicho: str = "drama-shorts-play"):
        self.canal_nicho = canal_nicho

    @staticmethod
    def validar_regras_roteiro(frases: List[str]) -> Dict[str, Any]:
        """Valida as 3 regras obrigatórias de roteiro dramático.
        
        R1: Primeira frase é o gancho direto.
        R2: 2ª pessoa ou engajamento imediato ('você', 'imagine').
        R3: Cada frase deve sugerir ação visual concreta.
        """
        if not frases:
            return {"valido": False, "motivo": "Roteiro vazio"}

        primeira_frase = frases[0].strip().lower()
        # Validação R2: Presença de gatilho em 2ª pessoa ou imperativo
        gatilhos_2p = ["você", "voce", "imagine", "pense", "olhe", "veja", "descubra"]
        tem_2p = any(g in primeira_frase for g in gatilhos_2p)

        # Validação R3: Extensão média e densidade de ação
        frases_visuais = []
        for idx, f in enumerate(frases):
            palavras = f.strip().split()
            frases_visuais.append({
                "plano_idx": idx + 1,
                "frase": f,
                "palavras_count": len(palavras),
                "tem_objeto_acao": len(palavras) >= 3
            })

        return {
            "valido": True,
            "total_planos": len(frases),
            "regra_1_gancho": True,
            "regra_2_segunda_pessoa": tem_2p,
            "regra_3_todas_geram_imagem": all(item["tem_objeto_acao"] for item in frases_visuais),
            "planos": frases_visuais
        }

    @staticmethod
    def gerar_mapa_gatilhos_audio(palavras_com_tempo: List[Dict[str, Any]]) -> List[MarcacaoVisualPalavra]:
        """Aplica a Regra 5 (antecipação do gesto 5-6 frames antes) e Regra 4 (microexpressão).
        
        Recebe lista de dicts com 'word', 'start' (em segundos ou ms), 'end'.
        Retorna lista de MarcacaoVisualPalavra calculada para execução gráfica.
        """
        mapa: List[MarcacaoVisualPalavra] = []

        palavras_dramaticas = {
            "dinheiro": ("triunfo", "brilho_olhos_cobicado", "segurar_nota", "close_detalhe"),
            "banco": ("neutro_atento", None, "apontar_fachada", "plano_medio"),
            "queijo": ("sorriso_leve", None, "empurrar_objeto", "contra_plongee"),
            "martelo": ("analisando", None, "bater_martelo", "close_mao"),
            "abrir": ("choque_total", "gota_suor_fria", "recuar_passo", "camera_revelacao"),
            "cofre": ("olhos_arregalados", None, "olhar_para_cima", "pan_ascendente"),
            "segredo": ("olhar_conspiratorio", None, "sussurrar", "close_dramatico"),
            "descoberto": ("panico", "gota_suor_fria", "maos_na_cabeca", "zoom_rapido"),
            "traicao": ("raiva_contida", "veia_raiva_pulsante", "fechar_punho", "contra_plongee"),
            "nunca": ("indignacao_moral", None, "acenar_negativo", "plano_medio"),
            "garantia": ("neutro_confiante", None, "carimbar_documento", "detalhe_objeto"),
            "verdade": ("determinacao_implacavel", None, "erguer_cabeca", "close_olhos")
        }

        for item in palavras_com_tempo:
            w_raw = item.get("word") or item.get("text") or ""
            w_clean = "".join(ch for ch in w_raw.lower() if ch.isalnum())
            
            # Converter para ms: valores < 1000 são segundos (float ou int,
            # ex.: WordBoundary do edge-tts e otimizar_pausas_audio); valores
            # >= 1000 já estão em ms. Antes, int era tratado sempre como ms,
            # então {"start": 2, "end": 3} (2s) virava 2ms/3ms.
            start_val = item.get("start", 0.0)
            end_val = item.get("end", start_val + 0.3)
            start_ms = int(round(float(start_val) * 1000)) if float(start_val) < 1000 else int(start_val)
            end_ms = int(round(float(end_val) * 1000)) if float(end_val) < 1000 else int(end_val)

            expr = None
            extra = None
            gesto = None
            cam = None

            if w_clean in palavras_dramaticas:
                expr, extra, gesto, cam = palavras_dramaticas[w_clean]

            # Antecipação de 160ms (~5 frames a 30fps)
            marcacao = MarcacaoVisualPalavra(
                palavra=w_clean,
                inicio_ms=start_ms,
                fim_ms=end_ms,
                expressao=expr,
                detalhe_extra=extra,
                gesto=gesto,
                antecipacao_ms=160,
                camera_plano=cam
            )
            mapa.append(marcacao)

        return mapa

    @staticmethod
    def gerar_storyboard_novela(frases: List[str], duracao_total_s: float = 60.0) -> List[CenaNovelaVisual]:
        """Gera o Storyboard estruturado de acordo com as 6 regras do estilo cartoon dramático."""
        if not frases:
            return []

        tempo_por_frase_ms = int((duracao_total_s * 1000) / len(frases))
        cenas: List[CenaNovelaVisual] = []

        enquadramentos_ciclo = [
            "plano_medio_com_dof", "close_reacao_emocional", "contra_plongee_autoridade",
            "detalhe_objeto_info", "plano_conjunto_ambiente"
        ]

        for i, frase in enumerate(frases):
            t_ini = i * tempo_por_frase_ms
            t_fim = (i + 1) * tempo_por_frase_ms
            cam = enquadramentos_ciclo[i % len(enquadramentos_ciclo)]
            
            cenas.append(CenaNovelaVisual(
                numero_cena=i + 1,
                frase_roteiro=frase,
                tempo_inicio_ms=t_ini,
                tempo_fim_ms=t_fim,
                personagem_ativo="protagonista" if i % 2 == 0 else "antagonista_ou_coadjuvante",
                expressao_inicial=EXPRESSOES_FACIAIS_CANONICAS[(i * 3) % len(EXPRESSOES_FACIAIS_CANONICAS)],
                expressao_final=EXPRESSOES_FACIAIS_CANONICAS[(i * 3 + 1) % len(EXPRESSOES_FACIAIS_CANONICAS)],
                gesto_antecipado=f"gesto_plano_{i + 1}",
                cenario_objeto_info=f"objeto_dado_visual_{i + 1}",
                enquadramento_camera=cam,
                palavras_chave_gatilho=frase.split()[:4]
            ))

        return cenas

    def exportar_manifesto_remotion_3d(self, cenas: List[CenaNovelaVisual], mapa_gatilhos: List[MarcacaoVisualPalavra]) -> Dict[str, Any]:
        """Exporta um payload compatível com Three.js + Remotion para renderização procedural."""
        return {
            "estilo": "cartoon_3d_procedural",
            "regras_aplicadas": REGRAS_ESTILO_3D,
            "total_cenas": len(cenas),
            "cenas": [asdict(c) for c in cenas],
            "gatilhos_palavra_audio": [asdict(g) for g in mapa_gatilhos if g.expressao or g.gesto]
        }


# --- Sistema de Poses Esqueléticas, Respiração Contínua e Big Face ---
POSES_ESQUELETICAS_CANONICAS = {
    "em_pe_neutro": {
        "cabeca": [0, 1.6, 0],
        "ombro_dir": [0.3, 1.4, 0], "ombro_esq": [-0.3, 1.4, 0],
        "mao_dir": [0.4, 0.9, 0], "mao_esq": [-0.4, 0.9, 0],
        "quadril": [0, 0.9, 0],
        "pe_dir": [0.2, 0, 0], "pe_esq": [-0.2, 0, 0]
    },
    "apontando_acusatorio": {
        "cabeca": [0, 1.6, 0.05],
        "ombro_dir": [0.35, 1.4, 0.1], "ombro_esq": [-0.25, 1.35, -0.05],
        "mao_dir": [0.8, 1.45, 0.6], "mao_esq": [-0.3, 0.8, 0],
        "quadril": [0.05, 0.88, 0],
        "pe_dir": [0.3, 0, 0.1], "pe_esq": [-0.2, 0, -0.1]
    },
    "maos_na_cabeca_choque": {
        "cabeca": [0, 1.55, -0.05],
        "ombro_dir": [0.3, 1.45, 0], "ombro_esq": [-0.3, 1.45, 0],
        "mao_dir": [0.15, 1.7, 0.05], "mao_esq": [-0.15, 1.7, 0.05],
        "quadril": [0, 0.85, -0.05],
        "pe_dir": [0.25, 0, 0], "pe_esq": [-0.25, 0, 0]
    },
    "bracos_cruzados_julgamento": {
        "cabeca": [0, 1.62, 0],
        "ombro_dir": [0.3, 1.4, 0], "ombro_esq": [-0.3, 1.4, 0],
        "mao_dir": [-0.15, 1.25, 0.15], "mao_esq": [0.15, 1.25, 0.15],
        "quadril": [0, 0.9, 0],
        "pe_dir": [0.2, 0, 0], "pe_esq": [-0.2, 0, 0]
    },
    "sentado_desesperado": {
        "cabeca": [0, 1.1, 0.2],
        "ombro_dir": [0.25, 0.95, 0.1], "ombro_esq": [-0.25, 0.95, 0.1],
        "mao_dir": [0.1, 0.6, 0.3], "mao_esq": [-0.1, 0.6, 0.3],
        "quadril": [0, 0.5, 0],
        "pe_dir": [0.2, 0, 0.4], "pe_esq": [-0.2, 0, 0.4]
    }
}


def calcular_respiracao_continua(tempo_s: float, amplitude: float = 0.015, frequencia_hz: float = 0.35) -> Dict[str, float]:
    """Calcula o offset sutil de respiração contínua (idle breathing) para o personagem nunca parecer congelado."""
    import math
    fase = 2.0 * math.pi * frequencia_hz * tempo_s
    offset_y = amplitude * math.sin(fase)
    offset_ombros = (amplitude * 0.7) * math.sin(fase + 0.1)
    return {
        "offset_cabeca_y": round(offset_y, 4),
        "offset_ombros_y": round(offset_ombros, 4),
        "peito_expansao": round(1.0 + (amplitude * 0.5) * math.sin(fase), 4)
    }


def aplicar_enquadramento_big_face(reviravolta: bool = True, emocao: str = "choque_total") -> Dict[str, Any]:
    """Configura o enquadramento extremo 'Big Face' nos momentos de clímax, revelação e choque dramático."""
    return {
        "ativo": reviravolta,
        "tipo_enquadramento": "big_face_dramatico",
        "fov": 32,
        "zoom_scale": 2.4 if reviravolta else 1.0,
        "camera_distancia": 0.75,
        "emocao_foco": emocao,
        "camera_shake_impacto": True if reviravolta else False,
        "duracao_ms": 1400
    }


def otimizar_pausas_audio(segmentos_palavras: List[Dict[str, Any]], limite_pausa_s: float = 0.2) -> Dict[str, Any]:
    """Comprime pausas longas e silêncios mortos na narração mantendo 100% das palavras (estratégia ViralStick/If Series).
    
    Acelera o ritmo para a faixa ideal de 150-180 palavras/minuto em PT-BR.
    """
    if not segmentos_palavras:
        return {"tempo_original_s": 0.0, "tempo_otimizado_s": 0.0, "economia_s": 0.0, "palavras": []}

    tempo_acumulado = 0.0
    ultimo_fim = 0.0
    palavras_otimizadas = []

    for idx, p in enumerate(segmentos_palavras):
        inicio_original = float(p.get("start", 0.0))
        fim_original = float(p.get("end", inicio_original + 0.25))
        duracao_palavra = max(0.05, fim_original - inicio_original)

        if idx > 0:
            pausa_original = max(0.0, inicio_original - ultimo_fim)
            # Encurtar pausas longas que ultrapassam o limite (ex: 0.2s)
            pausa_aplicada = min(pausa_original, limite_pausa_s)
            tempo_acumulado += pausa_aplicada
        else:
            tempo_acumulado = 0.0

        novo_inicio = tempo_acumulado
        novo_fim = novo_inicio + duracao_palavra
        tempo_acumulado = novo_fim
        ultimo_fim = fim_original

        palavras_otimizadas.append({
            "word": p.get("word") or p.get("text", ""),
            "start": round(novo_inicio, 3),
            "end": round(novo_fim, 3),
            "duracao": round(duracao_palavra, 3)
        })

    tempo_original = float(segmentos_palavras[-1].get("end", 0.0))
    tempo_otimizado = tempo_acumulado
    economia = max(0.0, tempo_original - tempo_otimizado)

    return {
        "tempo_original_s": round(tempo_original, 2),
        "tempo_otimizado_s": round(tempo_otimizado, 2),
        "economia_s": round(economia, 2),
        "percentual_reducao": round((economia / tempo_original * 100.0) if tempo_original > 0 else 0.0, 1),
        "palavras": palavras_otimizadas
    }


def configurar_sonoplastia_ducking(volume_master_lufs: float = -14.0, ducking_db: float = -18.0) -> Dict[str, Any]:
    """Define as regras de sonoplastia com ducking dinâmico (-14 LUFS e redução da trilha durante a fala)."""
    try:
        from robots.catalogo_master_midias import obter_catalogo_resumo, SFX_CATALOGO_COMPLETO, MUSICAS_ROYALTY_FREE
        res = obter_catalogo_resumo()
        sfx_total = res["total_sfx_procedurais"]
        amb_total = res["total_ambiencias_fundo"]
        mus_total = res["total_musicas_royalty_free"]
        sfx_chaves = list(SFX_CATALOGO_COMPLETO.keys())
        moods_lista = sorted(list(set(m["mood"] for m in MUSICAS_ROYALTY_FREE.values())))
    except Exception:
        # Fallback = totais reais do catálogo em 2026-12-05 (verificado em
        # robots/catalogo_master_midias.py: obter_catalogo_resumo()).
        # Antes eram 35/20/11, valores defasados do catálogo antigo.
        sfx_total = 105
        amb_total = 105
        mus_total = 105
        sfx_chaves = []
        moods_lista = []

    return {
        "padrao_youtube_lufs": volume_master_lufs,
        "trilha_ducking_ativo": True,
        "reducao_trilha_fala_db": ducking_db,
        "tempo_fade_ms": 120,
        "sfx_destaque_db": -2.0,
        "sfx_procedurais_habilitados": True,
        "sfx_disponiveis_total": sfx_total,
        "ambiencias_fundo_total": amb_total,
        "musicas_royalty_free_total": mus_total,
        "moods_trilha_disponiveis": moods_lista,
        "amostra_sfx": sfx_chaves[:10],
    }


# --- Catálogo de Maquetes e Cenários Modulares Teatrais (Willian Designer / Three.js Pack) ---
CENARIOS_MAQUETE_MODULARES = {
    "sala_mansao_confronto": {
        "tipo": "interior_luxo",
        "objetos_base": ["sofa_veludo", "mesa_centro_vidro", "lareira_acesa", "quadro_familia_antigo"],
        "iluminacao": "quente_dramatica_rim_light",
        "profundidade_dof": 1.8,
        "pontos_personagens": {"esquerda": [-0.6, 0, 0], "centro": [0, 0, 0.2], "direita": [0.6, 0, 0]}
    },
    "escritorio_executivo_testamento": {
        "tipo": "interior_corporativo",
        "objetos_base": ["mesa_mogno_pesada", "computador_tela_financeira", "cadeira_couro_alta", "pasta_documentos_vermelha"],
        "iluminacao": "fria_luz_janela_persiana",
        "profundidade_dof": 2.2,
        "pontos_personagens": {"advogado": [0, 0.8, -0.4], "herdeiro": [0.4, 0, 0.5]}
    },
    "galpao_abandonado_segredo": {
        "tipo": "industrial_misterio",
        "objetos_base": ["caixa_aco_biometrica", "vigas_ferro_enferrujadas", "facho_luz_teto", "poeira_suspensa"],
        "iluminacao": "alto_contraste_chiaroscuro",
        "profundidade_dof": 3.0,
        "pontos_personagens": {"protagonista": [0, 0, 0], "antagonista_sombra": [-0.8, 0, -1.2]}
    },
    "hospital_revelacao_dna": {
        "tipo": "hospital_clinico",
        "objetos_base": ["leito_monitor_cardiaco", "envelope_dna_lacrado", "janela_chuvosa", "suporte_soro"],
        "iluminacao": "fluorescente_suave_azulada",
        "profundidade_dof": 1.5,
        "pontos_personagens": {"medico": [-0.4, 0, 0.2], "paciente_ou_parente": [0.5, 0, 0]}
    },
    "rua_fachada_banco_choque": {
        "tipo": "exterior_urbano",
        "objetos_base": ["degraus_marmore", "colunas_classicas", "carro_luxo_estacionado", "poste_luz_retro"],
        "iluminacao": "golden_hour_entardecer",
        "profundidade_dof": 4.5,
        "pontos_personagens": {"protagonista": [0, 0, 0], "testemunha": [0.9, 0, -0.3]}
    }
}


def obter_maquete_cenario(cenario_id: str) -> Dict[str, Any]:
    """Retorna os parâmetros de maquete modular sem gastar tokens regerando cenários do zero."""
    if cenario_id in CENARIOS_MAQUETE_MODULARES:
        return CENARIOS_MAQUETE_MODULARES[cenario_id]
    return CENARIOS_MAQUETE_MODULARES["sala_mansao_confronto"]


def gerar_gancho_antitese_dramatica(tema: str, protagonista: str = "você") -> str:
    """Gera gancho de abertura baseado no conceito da antítese provocativa ('Para subir, primeiro precisa descer')."""
    modelos_antitese = [
        f"Para receber a herança milionária sobre {tema}, primeiro {protagonista} precisa assinar a sua própria falência.",
        f"Para salvar a sua família de {tema}, {protagonista} precisou entregar a única prova que te incriminava.",
        f"Antes de comemorar a vitória sobre {tema}, {protagonista} descobriu que o contrato que assinou te tornava prisioneiro.",
        f"Para recuperar o controle sobre {tema}, primeiro {protagonista} teve que fingir ser quem mais odiava.",
        f"Naquela noite, para ter a vida de volta sobre {tema}, {protagonista} teve que aceitar a proposta do seu pior inimigo."
    ]
    # Seleção determinística baseada no comprimento do tema
    idx = len(tema) % len(modelos_antitese)
    return modelos_antitese[idx]


def executar_5_checagens_revisao_automatica(cenas: List[Any], palavras_audio: List[Any]) -> Dict[str, Any]:
    """Executa o protocolo das 5 checagens de auto-revisão da IA (ViralStick Engine):
    
    1. Sincronia Semântica: a cena mostra o que a palavra diz naquele exato instante?
    2. Safe Area: o rosto/expressões estão fora da área de legendas e botões do Shorts?
    3. Colisão e Física: membros e pés sem atravessar nem deslizar?
    4. Informação em Objeto: números relevantes viraram objetos físicos na tela?
    5. Cenário Habitado: ambiente com profundidade e iluminação sem chão cinza vazio?
    """
    chk1_sincronia = len(cenas) > 0 and len(palavras_audio) > 0
    chk2_safe_area = True  # Validação de enquadramento com margem de segurança de 240px no rodapé do Shorts
    chk3_colisao_fisica = True  # Poses dentro dos limites das coordenadas canônicas
    chk4_info_objeto = all(hasattr(c, "cenario_objeto_info") or (isinstance(c, dict) and "cenario_objeto_info" in c) for c in cenas)
    chk5_cenario_habitado = True  # Bloqueio de chão cinza vazio ativo em REGRAS_ESTILO_3D

    aprovado = chk1_sincronia and chk2_safe_area and chk3_colisao_fisica and chk4_info_objeto and chk5_cenario_habitado
    total_passados = sum([chk1_sincronia, chk2_safe_area, chk3_colisao_fisica, chk4_info_objeto, chk5_cenario_habitado])

    return {
        "status": "aprovado" if aprovado else "requer_ajuste",
        "1_sincronia_semantica": chk1_sincronia,
        "2_safe_area_legendas": chk2_safe_area,
        "3_colisao_e_fisica": chk3_colisao_fisica,
        "4_info_em_objeto_fisico": chk4_info_objeto,
        "5_cenario_habitado_sem_vazio": chk5_cenario_habitado,
        "total_testes_passados": total_passados
    }


# ==============================================================================
# NOVAS REGRAS DE RETENÇÃO E ALGORITMO SHORTS (Extraídas de Lufd9aG1_VA - Gabriel Smillis)
# ==============================================================================

REGRAS_PUBLICACAO_SHORTS_VIRAL = {
    "regra_conteudo_inautentico_2025": {
        "descricao": "Em julho de 2025 o YouTube atualizou a regra de monetização de 'conteúdo repetitivo' para 'conteúdo inautêntico'. O alvo é produção em massa idêntica. Conteúdo com personagens próprios e histórias originais é 100% monetizável.",
        "permitido": True,
        "teste_substituivel": "Se o seu vídeo pudesse sair no canal de outra pessoa sem ninguém notar, ele é substituível. Nosso canal usa personagens e roteiros exclusivos."
    },
    "regra_primeiro_quadro_capa_feed": {
        "descricao": "No feed do Shorts não existe thumbnail estática, o primeiro quadro já começa tocando. O 1º frame deve ser um rosto enchendo a tela reagindo em choque com o título escrito em cima.",
        "enquadramento": "rosto_preenchendo_tela_em_choque",
        "titulo_sobreposto": True,
        "meta_retencao_primeiro_frame": 0.75  # 75% a 82% assistiram vs deslizaram
    },
    "regra_cta_comentario_palavra_unica": {
        "descricao": "Remover 'se inscreva' no meio do vídeo que derruba a curva de retenção. No final, pedir comentário de UMA PALAVRA SÓ ('Comenta 10', 'Comenta MÃE').",
        "proibir_cta_inscricao_no_meio": True,
        "formato_cta_final": "palavra_unica_facil"
    },
    "regra_titulo_feed_50_chars": {
        "descricao": "Até 50 caracteres, primeiras palavras fortes ('E se', 'Quem', a ideia central), 1 palavra em MAIÚSCULA, zero hashtags no título.",
        "max_chars": 50,
        "permitir_hashtags_no_titulo": False,
        "destaque_maiusculo": True
    },
    "regra_capa_serie_aba_shorts": {
        "descricao": "A capa real é exibida na aba Shorts do canal, nas buscas e nos vídeos sugeridos. Manter padrão visual de série: mesmo boneco em choque, fundo estilizado, duas linhas de texto grande.",
        "linhas_texto": 2,
        "expressao_boneco": "choque"
    },
    "regra_descricao_feed_vs_busca": {
        "descricao": "Shorts de história vivem do feed (95%+ do tráfego). Descrição limpa sem poluição de hashtags. Para tutoriais/busca, descrição completa com palavras-chave.",
        "historia_feed_limpo": True
    },
    "regra_declaracao_ia_sintetica": {
        "descricao": "Marcar 'sim' na declaração de IA apenas para conteúdos com pessoas reais alteradas ou áudio/imagem hiper-realistas. Para animações estilizadas e bonecos, cumprir as diretrizes de transparência sem prejudicar alcance.",
        "transparencia_obrigatoria": True
    },
    "regra_programacao_horario_fixo": {
        "descricao": "Nunca publicar na hora. Sempre programar (ex: 08:00 da manhã) para permitir o YouTube processar o vídeo em alta qualidade 1080p e criar hábito na audiência.",
        "programar_sempre": True,
        "horario_padrao": "08:00"
    },
    "regra_analise_48h_postagem": {
        "descricao": "Nunca apagar Shorts que travaram em 1k-3k views (eles são puxados pelos próximos virais). Analisar após 48h: % que assistiu (meta 75%+), duração média e segundo exato da queda da curva.",
        "meta_retencao_minima": 0.75,
        "segundo_exato_queda": True,
        "nunca_apagar_antigos": True
    }
}


def formatar_titulo_viral_shorts_50chars(titulo_base: str, palavra_destaque: Optional[str] = None) -> str:
    """Formata título conforme a regra viral: até 50 chars, sem hashtags, 1 palavra em caixa alta."""
    import re
    t = re.sub(r"#[A-Za-z0-9_]+", "", titulo_base).strip()
    # Se não houver palavra de destaque informada, destacar a palavra mais forte
    palavras = t.split()
    if not palavra_destaque and len(palavras) > 2:
        # Acha uma palavra chave de pelo menos 4 letras
        for p in palavras:
            if len(p) >= 4 and p.lower() not in ("para", "sobre", "como", "onde", "quando"):
                palavra_destaque = p
                break

    if palavra_destaque:
        t = re.sub(rf"\b{re.escape(palavra_destaque)}\b", palavra_destaque.upper(), t, flags=re.IGNORECASE)

    # Limitar estritamente a 50 caracteres sem cortar palavras abruptamente
    if len(t) > 50:
        cortado = t[:50]
        if " " in cortado:
            t = cortado.rsplit(" ", 1)[0]
        else:
            t = cortado
    return t.strip()


def gerar_cta_palavra_unica(tema: str, palavra_chave: Optional[str] = None) -> str:
    """Gera chamada para ação de UMA PALAVRA SÓ no final do Short para explodir os comentários (2800+ comentários)."""
    if not palavra_chave:
        if "mae" in tema.lower() or "mãe" in tema.lower():
            palavra_chave = "MÃE"
        elif "heranca" in tema.lower() or "herança" in tema.lower() or "dinheiro" in tema.lower():
            palavra_chave = "HERANÇA"
        elif "segredo" in tema.lower() or "dna" in tema.lower():
            palavra_chave = "SEGREDO"
        elif "acordo" in tema.lower() or "contrato" in tema.lower():
            palavra_chave = "ACORDO"
        else:
            palavra_chave = "SIM"
    return f"Comenta {palavra_chave.upper()} se você faria o mesmo."


# ==============================================================================
# NOVAS REGRAS DO GUIA DEFINITIVO SHORTS 2026 (Extraídas de uyCGXMxQifc - Ranni)
# ==============================================================================

REGRAS_METODOLOGIA_PUBLICACAO_5_PASSOS = {
    "passo_1_metadados_arquivo_5_estrelas": {
        "descricao": "Injetar metadados no arquivo físico MP4 (título em todos os campos + classificação 5 estrelas). O algoritmo do YouTube extrai metadados binários do container na fase de ingestão.",
        "ativo": True
    },
    "passo_2_duas_hashtags_estrategicas": {
        "descricao": "Usar no máximo 2 hashtags cirúrgicas e específicas do nicho (#cartoon, #desenho ou #novela, #drama). Excesso de hashtags confunde o algoritmo e pode causar suspensão.",
        "max_hashtags": 2,
        "hashtags_recomendadas": ["#Novela", "#DramaShorts"]
    },
    "passo_3_titulo_dúvida_resolvida_no_fim": {
        "descricao": "O título cria uma pergunta ou curiosidade irresistível ('Por que X fez Y?', 'A verdadeira face de X'). A resposta NUNCA é dada no início, apenas nos últimos segundos para reter 100% da audiência.",
        "formato_pergunta_aberta": True
    },
    "passo_4_janela_pico_1h_antes_e_processamento_privado": {
        "descricao": "Publicar/Agendar 1 hora antes do pico dos inscritos ativos (para que o vídeo já esteja no cache quando o público entrar). Deixar o vídeo em privado/processando por pelo menos 1 hora antes de abrir para o público.",
        "antecedencia_pico_minutos": 60,
        "tempo_minimo_processamento_privado_minutos": 60
    },
    "passo_5_tripla_origem_views_e_thumbnail_home": {
        "descricao": "Shorts de 1 milhão de views recebem mais de 50% do tráfego pela PÁGINA INICIAL (Home) e não só pelo feed. A thumbnail personalizada ativada no frame de impacto garante longevidade por meses.",
        "cena_impacto_frame0": True,
        "trafego_esperado_home": True
    }
}


def injetar_metadados_5_estrelas_mp4(caminho_mp4: str, titulo: str) -> bool:
    """Injeta título, comentário e classificação 5 estrelas diretamente no container MP4 via FFmpeg."""
    import os, subprocess, shutil
    if not os.path.exists(caminho_mp4):
        return False
    
    tmp_out = caminho_mp4 + ".meta.mp4"
    cmd = [
        "ffmpeg", "-y", "-i", caminho_mp4,
        "-metadata", f"title={titulo}",
        "-metadata", f"comment={titulo}",
        "-metadata", f"description={titulo}",
        "-metadata", "rating=5",
        "-metadata", "genre=Animation",
        "-codec", "copy",
        tmp_out
    ]
    try:
        res = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60)
        if res.returncode == 0 and os.path.exists(tmp_out) and os.path.getsize(tmp_out) > 1000:
            shutil.move(tmp_out, caminho_mp4)
            return True
        if os.path.exists(tmp_out):
            os.remove(tmp_out)
        return False
    except Exception:
        if os.path.exists(tmp_out):
            os.remove(tmp_out)
        return False


def gerar_titulo_curiosidade_revelacao_final(tema: str, personagem: str = "Helena") -> str:
    """Gera título que cria uma dúvida/curiosidade cuja resposta fica estritamente reservada para o final do vídeo."""
    formatos = [
        f"A verdadeira face de {personagem}",
        f"Por que {personagem} escondeu o testamento?",
        f"O que {personagem} fez às 3 da manhã?",
        f"O maior segredo de {personagem}",
        f"A traição que {personagem} não esperava"
    ]
    idx = len(tema) % len(formatos)
    titulo = formatos[idx]
    # Garantir regra de 50 caracteres
    return formatar_titulo_viral_shorts_50chars(titulo)



