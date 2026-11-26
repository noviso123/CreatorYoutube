"""
Roteiros Completos das Temporadas 1 e 2 (20 Episódios Shorts) de "A Vingança de Helena".
- Temporada 1 (Ep 01 a 10): "A Traição no 13º Andar" (do salto perdido no elevador ao despertar grávida no hospital).
- Temporada 2 (Ep 01 a 10): "O Contra-Ataque de Helena" (do pacto secreto com a médica à queda de Gabriel e Beatriz).
"""

TITULO_NOVELA = "A VINGANÇA DE HELENA"

ASSETS_PRO = {
    "elevador": "assets/novela_2d_pro/prova_elevador_helena.png",
    "beijo": "assets/novela_2d_pro/prova_casal_beijo.png",
    "cama": "assets/novela_2d_pro/prova_quarto_flagrante.png",
    "porta": "assets/novela_2d_pro/cena_porta_flagrante.png",
    "confronto": "assets/novela_2d_pro/cena_confronto_quarto.png",
    "carro": "assets/novela_2d_pro/cena_carro_chuva.png",
    "acidente": "assets/novela_2d_pro/cena_acidente_estrada.png",
    "hospital": "assets/novela_2d_pro/cena_hospital_quarto.png",
}


def _cena(act, local, asset, char, text, camera="zoom_in", weather="none", rate="+2%", sfx="none", pause=0.22):
    return {
        "act": act,
        "local": local,
        "asset": asset,
        "char": char,
        "text": text,
        "camera": camera,
        "weather": weather,
        "rate": rate,
        "sfx": sfx,
        "pause": pause,
    }


def obter_temporada_1() -> list[dict]:
    """Retorna os 10 episódios completos da Temporada 1."""
    t_label = "T1 • A VINGANÇA DE HELENA"
    return [
        # ---------------- T01 EP 01 ----------------
        {
            "temporada": 1,
            "episodio": 1,
            "titulo": "EPISÓDIO 01: O SALTO PERDIDO",
            "gancho": "CONTINUA NO EPISÓDIO 02...",
            "falas": [
                _cena(t_label, "ELEVADOR PRIVATIVO • 13º ANDAR", "elevador", "helena", "Finalmente voltei de viagem mais cedo! O Gabriel vai amar essa surpresa.", "zoom_out", "gold_dust", "+2%", "chime"),
                _cena(t_label, "ELEVADOR PRIVATIVO • 13º ANDAR", "elevador", "helena", "Espera aí... o que é esse salto alto roxo jogado aqui no chão?!", "close_bottom", "none", "+2%", "boom"),
                _cena(t_label, "ELEVADOR PRIVATIVO • 13º ANDAR", "elevador", "helena", "Esse elevador só sobe para a nossa cobertura! Quem entrou aqui com ele?!", "close_center", "none", "+3%", "heartbeat"),
                _cena(t_label, "ELEVADOR PRIVATIVO • 13º ANDAR", "elevador", "narrador", "Helena tirou os sapatos e subiu em silêncio sem imaginar o choque atrás da porta!", "shake", "none", "+0%", "boom", 0.30),
            ],
        },
        # ---------------- T01 EP 02 ----------------
        {
            "temporada": 1,
            "episodio": 2,
            "titulo": "EPISÓDIO 02: O BEIJO PROIBIDO",
            "gancho": "CONTINUA NO EPISÓDIO 03...",
            "falas": [
                _cena(t_label, "SUÍTE MASTER • MINUTOS ANTES", "beijo", "narrador", "Enquanto o elevador subia, dentro da suíte Gabriel e Beatriz não desconfiavam de nada!", "zoom_in", "gold_dust", "+0%", "none"),
                _cena(t_label, "SUÍTE MASTER • MINUTOS ANTES", "beijo", "beatriz", "Tem certeza de que a ingênua da Helena só chega de avião amanhã à tarde?", "close_right", "gold_dust", "+2%", "none"),
                _cena(t_label, "SUÍTE MASTER • MINUTOS ANTES", "beijo", "gabriel", "Fica calma! Até perdi meu tempo fingindo saudade. Hoje a cobertura inteira é nossa!", "close_left", "gold_dust", "+2%", "none"),
                _cena(t_label, "SUÍTE MASTER • MINUTOS ANTES", "beijo", "beatriz", "E o meu salto que caiu no elevador?! Amanhã o motorista pega... agora me beija!", "zoom_in", "gold_dust", "+2%", "boom", 0.30),
            ],
        },
        # ---------------- T01 EP 03 ----------------
        {
            "temporada": 1,
            "episodio": 3,
            "titulo": "EPISÓDIO 03: O GOLPE NA CAMA",
            "gancho": "CONTINUA NO EPISÓDIO 04...",
            "falas": [
                _cena(t_label, "SUÍTE MASTER • NA CAMA", "cama", "beatriz", "Eu sinto um prazer enorme sabendo que ela confia em mim como se eu fosse irmã dela!", "close_right", "none", "+2%", "none"),
                _cena(t_label, "SUÍTE MASTER • NA CAMA", "cama", "gabriel", "Ela já assinou a procuração sem ler! Até sexta-feira a empresa inteira passa para o nosso nome.", "close_left", "none", "+2%", "boom"),
                _cena(t_label, "SUÍTE MASTER • NA CAMA", "cama", "beatriz", "E depois do golpe, o que você vai fazer com a Helena?", "close_right", "none", "+2%", "none"),
                _cena(t_label, "SUÍTE MASTER • NA CAMA", "cama", "gabriel", "Estradas molhadas à noite costumam ser muito perigosas... ninguém vai desconfiar!", "close_left", "none", "+0%", "heartbeat", 0.30),
            ],
        },
        # ---------------- T01 EP 04 ----------------
        {
            "temporada": 1,
            "episodio": 4,
            "titulo": "EPISÓDIO 04: ATRÁS DA PORTA",
            "gancho": "CONTINUA NO EPISÓDIO 05...",
            "falas": [
                _cena(t_label, "CORREDOR • PORTA DA SUÍTE", "porta", "narrador", "Do outro lado da porta dupla, Helena congelou ouvindo cada palavra daquela confissão!", "zoom_in", "none", "+0%", "heartbeat"),
                _cena(t_label, "CORREDOR • PORTA DA SUÍTE", "porta", "helena", "Meu Deus... eles estão rindo juntos na minha cama e planejando roubar tudo o que meu pai construiu!", "close_right", "none", "+3%", "boom"),
                _cena(t_label, "CORREDOR • PORTA DA SUÍTE", "porta", "helena", "Na minha própria casa?! Com a minha melhor amiga desde a faculdade?!", "shake", "none", "+4%", "none"),
                _cena(t_label, "CORREDOR • PORTA DA SUÍTE", "porta", "narrador", "Tremendo de fúria, Helena segurou a maçaneta dourada e escancarou a porta!", "zoom_in", "none", "+2%", "boom", 0.30),
            ],
        },
        # ---------------- T01 EP 05 ----------------
        {
            "temporada": 1,
            "episodio": 5,
            "titulo": "EPISÓDIO 05: O FLAGRANTE",
            "gancho": "CONTINUA NO EPISÓDIO 06...",
            "falas": [
                _cena(t_label, "SUÍTE MASTER • CONFRONTO", "confronto", "helena", "Cala a boca, Gabriel! Eu achei o salto da Beatriz no elevador e ouvi tudo atrás da porta!", "close_left", "none", "+4%", "boom"),
                _cena(t_label, "SUÍTE MASTER • CONFRONTO", "confronto", "gabriel", "Helena, calma! Você voltou antes da hora... não é nada do que você está pensando!", "close_right", "none", "+5%", "none"),
                _cena(t_label, "SUÍTE MASTER • CONFRONTO", "confronto", "helena", "Você é um covarde! Quer roubar a minha empresa com essa traidora debaixo do meu teto?!", "shake", "none", "+4%", "heartbeat"),
                _cena(t_label, "SUÍTE MASTER • CONFRONTO", "confronto", "gabriel", "Já que ouviu tudo, não tem por que fingir! A procuração está no cartório e você sai sem nada!", "close_right", "none", "+3%", "boom", 0.30),
            ],
        },
        # ---------------- T01 EP 06 ----------------
        {
            "temporada": 1,
            "episodio": 6,
            "titulo": "EPISÓDIO 06: DUAS FACES",
            "gancho": "CONTINUA NO EPISÓDIO 07...",
            "falas": [
                _cena(t_label, "SUÍTE MASTER • REVELAÇÃO", "confronto", "beatriz", "Para de teatro, Gabriel! É verdade sim, Helena: faz dois anos que ele me procura escondido!", "close_right", "none", "+3%", "boom"),
                _cena(t_label, "SUÍTE MASTER • REVELAÇÃO", "confronto", "helena", "Dois anos?! Eu paguei suas dívidas, Beatriz! Eu coloquei você na minha diretoria!", "close_left", "none", "+4%", "heartbeat"),
                _cena(t_label, "SUÍTE MASTER • REVELAÇÃO", "confronto", "beatriz", "Eu sempre odiei viver à sua sombra! O Gabriel nunca te amou, só queria o seu dinheiro!", "zoom_in", "none", "+3%", "none"),
                _cena(t_label, "SUÍTE MASTER • REVELAÇÃO", "confronto", "helena", "Vocês dois vão pagar caro por cada lágrima desta noite! Isso não acaba aqui!", "shake", "none", "+4%", "thunder", 0.30),
            ],
        },
        # ---------------- T01 EP 07 ----------------
        {
            "temporada": 1,
            "episodio": 7,
            "titulo": "EPISÓDIO 07: FUGA NA CHUVA",
            "gancho": "CONTINUA NO EPISÓDIO 08...",
            "falas": [
                _cena(t_label, "ESTRADA • TEMPESTADE", "carro", "narrador", "Helena arrancou a aliança e saiu na tempestade com sua amiga fiel, Sofia!", "zoom_out", "rain", "+1%", "thunder"),
                _cena(t_label, "ESTRADA • TEMPESTADE", "carro", "sofia", "Helena, reduz a velocidade! Está chovendo forte demais para você dirigir chorando!", "close_left", "rain", "+4%", "none"),
                _cena(t_label, "ESTRADA • TEMPESTADE", "carro", "helena", "Sofia, eles falsificaram meus papéis! Preciso bloquear a holding antes de o banco abrir!", "close_right", "rain", "+4%", "none"),
                _cena(t_label, "ESTRADA • TEMPESTADE", "carro", "sofia", "Segura firme no volante! O painel acabou de acender um alerta vermelho na descida!", "shake", "rain", "+5%", "boom", 0.30),
            ],
        },
        # ---------------- T01 EP 08 ----------------
        {
            "temporada": 1,
            "episodio": 8,
            "titulo": "EPISÓDIO 08: FREIOS CORTADOS",
            "gancho": "CONTINUA NO EPISÓDIO 09...",
            "falas": [
                _cena(t_label, "SERRA • DESCIDA PERIGOSA", "carro", "helena", "O pedal afundou até o assoalho! O freio não responde! Cortaram o cabo antes de eu sair!", "shake", "rain", "+6%", "heartbeat"),
                _cena(t_label, "SERRA • DESCIDA PERIGOSA", "carro", "sofia", "Meu Deus, Helena! Foi o Gabriel! Tem uma curva fechada e um caminhão vindo na pista!", "close_left", "rain", "+6%", "thunder"),
                _cena(t_label, "SERRA • DESCIDA PERIGOSA", "carro", "helena", "Ele queria simular um acidente fatal esta noite para herdar tudo amanhã!", "close_right", "rain", "+5%", "boom"),
                _cena(t_label, "SERRA • DESCIDA PERIGOSA", "carro", "helena", "Segura firme no cinto, Sofia! Vou jogar o carro para o guardrail!", "shake", "rain", "+7%", "crash", 0.35),
            ],
        },
        # ---------------- T01 EP 09 ----------------
        {
            "temporada": 1,
            "episodio": 9,
            "titulo": "EPISÓDIO 09: A CURVA FATAL",
            "gancho": "CONTINUA NO EPISÓDIO 10...",
            "falas": [
                _cena(t_label, "RODOVIA • PÓS-ACIDENTE", "acidente", "narrador", "O impacto destruiu a frente do carro contra o guardrail enquanto a chuva lavava a pista!", "shake", "siren", "+0%", "crash"),
                _cena(t_label, "RODOVIA • PÓS-ACIDENTE", "acidente", "narrador", "Sirenes de emergência iluminaram a serra e os paramédicos retiraram Helena e Sofia com vida.", "zoom_out", "siren", "+0%", "heartbeat"),
                _cena(t_label, "RODOVIA • PERÍCIA POLICIAL", "acidente", "narrador", "Mas a perícia policial encontrou algo macabro embaixo do chassi destruído...", "pan_left", "siren", "-1%", "boom"),
                _cena(t_label, "RODOVIA • PERÍCIA POLICIAL", "acidente", "narrador", "Os cabos do freio tinham um corte limpo de alicate! O acidente foi uma tentativa de homicídio!", "zoom_in", "siren", "+1%", "boom", 0.35),
            ],
        },
        # ---------------- T01 EP 10 ----------------
        {
            "temporada": 1,
            "episodio": 10,
            "titulo": "EPISÓDIO 10: O SEGREDO DO HOSPITAL",
            "gancho": "CONTINUA NA TEMPORADA 2...",
            "falas": [
                _cena(t_label, "HOSPITAL CENTRAL • AMANHECER", "hospital", "medica", "Acalme-se, dona Helena. A senhora e Sofia sobreviveram apenas com ferimentos leves.", "close_right", "gold_dust", "+0%", "heartbeat"),
                _cena(t_label, "HOSPITAL CENTRAL • AMANHECER", "hospital", "helena", "Graças a Deus! O meu marido... o Gabriel já apareceu aqui no hospital?", "close_left", "none", "+1%", "none"),
                _cena(t_label, "HOSPITAL CENTRAL • AMANHECER", "hospital", "medica", "Não. Mas os seus exames de emergência revelaram uma surpresa... você está grávida de seis semanas!", "zoom_in", "gold_dust", "+0%", "chime"),
                _cena(t_label, "HOSPITAL CENTRAL • AMANHECER", "hospital", "helena", "Grávida?! Doutora, guarde segredo! Meu marido tentou me matar... mas agora quem vai cair são eles!", "close_left", "gold_dust", "+3%", "boom", 0.35),
            ],
        },
    ]


def obter_temporada_2() -> list[dict]:
    """Retorna os 10 episódios completos da Temporada 2 (O Retorno do Fundador)."""
    t_label = "T2 • O RETORNO DO FUNDADOR"
    return [
        # ---------------- T02 EP 01 ----------------
        {
            "temporada": 2,
            "episodio": 1,
            "titulo": "EPISÓDIO 01: O PACTO NO HOSPITAL",
            "gancho": "CONTINUA NO EPISÓDIO 02: O FALSO LUTO...",
            "falas": [
                _cena(t_label, "HOSPITAL CENTRAL • QUARTO SECRETO", "hospital", "helena", "Doutora, se o Gabriel souber que eu e o meu bebê sobrevivemos, ele volta para terminar o serviço!", "close_left", "none", "+3%", "heartbeat"),
                _cena(t_label, "HOSPITAL CENTRAL • QUARTO SECRETO", "hospital", "medica", "Fique calma, Helena! Seu pai, o fundador do império, deixou um cofre com documentos que você precisa ver agora!", "close_right", "gold_dust", "+1%", "chime"),
                _cena(t_label, "HOSPITAL CENTRAL • QUARTO SECRETO", "hospital", "helena", "O cofre secreto do meu pai?! Então ele já sabia que o Gabriel tentaria dar esse golpe?!", "shake", "none", "+3%", "boom"),
                _cena(t_label, "HOSPITAL CENTRAL • QUARTO SECRETO", "hospital", "narrador", "O império do fundador não morreu... e a vingança de Helena acabava de renascer!", "zoom_out", "gold_dust", "+0%", "boom", 0.35),
            ],
        },
        # ---------------- T02 EP 02 ----------------
        {
            "temporada": 2,
            "episodio": 2,
            "titulo": "EPISÓDIO 02: O FALSO LUTO",
            "gancho": "CONTINUA NO EPISÓDIO 03...",
            "falas": [
                _cena(t_label, "COBERTURA • MANHÃ SEGUINTE", "cama", "gabriel", "Você viu a notícia urgente na TV, Beatriz?! O carro da Helena destruiu o guardrail da serra!", "close_left", "none", "+3%", "boom"),
                _cena(t_label, "COBERTURA • MANHÃ SEGUINTE", "cama", "beatriz", "Sério?! Então seu plano funcionou perfeitamente! Você vai assumir tudo como viúvo inconsolável!", "close_right", "none", "+3%", "none"),
                _cena(t_label, "COBERTURA • MANHÃ SEGUINTE", "cama", "gabriel", "Calma, o hospital ainda não soltou o boletim oficial. Mas a procuração já está no banco!", "close_left", "none", "+2%", "none"),
                _cena(t_label, "COBERTURA • MANHÃ SEGUINTE", "cama", "narrador", "Eles celebravam na cama sem saber que cada movimento já estava sendo vigiado!", "zoom_out", "none", "+0%", "heartbeat", 0.30),
            ],
        },
        # ---------------- T02 EP 03 ----------------
        {
            "temporada": 2,
            "episodio": 3,
            "titulo": "EPISÓDIO 03: A PROVA DO CRIME",
            "gancho": "CONTINUA NO EPISÓDIO 04...",
            "falas": [
                _cena(t_label, "HOSPITAL • LAUDO PERICIAL", "hospital", "medica", "Helena, a perícia rodoviária acabou de deixar uma cópia confidencial deste laudo comigo!", "close_right", "none", "+2%", "chime"),
                _cena(t_label, "HOSPITAL • LAUDO PERICIAL", "hospital", "helena", "Deixa eu ver... Corte reto de alicate industrial nos dois cabos do freio hidráulico?!", "close_left", "none", "+3%", "boom"),
                _cena(t_label, "RODOVIA • EVIDÊNCIA", "acidente", "narrador", "As câmeras do pedágio também registraram o mecânico contratado por Gabriel horas antes.", "zoom_in", "siren", "+1%", "none"),
                _cena(t_label, "HOSPITAL • LAUDO PERICIAL", "hospital", "helena", "Agora o Gabriel não vai perder só a minha empresa. Ele vai direto para trás das grades!", "shake", "gold_dust", "+3%", "boom", 0.30),
            ],
        },
        # ---------------- T02 EP 04 ----------------
        {
            "temporada": 2,
            "episodio": 4,
            "titulo": "EPISÓDIO 04: DONA DA MANSÃO",
            "gancho": "CONTINUA NO EPISÓDIO 05...",
            "falas": [
                _cena(t_label, "SUÍTE MASTER • AMBIÇÃO", "beijo", "beatriz", "Agora ninguém mais manda nessa cobertura além de nós dois, Gabriel!", "close_right", "gold_dust", "+2%", "none"),
                _cena(t_label, "SUÍTE MASTER • AMBIÇÃO", "beijo", "gabriel", "Às quatro horas eu vou até a holding assinar a transferência de todas as ações.", "close_left", "gold_dust", "+2%", "none"),
                _cena(t_label, "SUÍTE MASTER • AMBIÇÃO", "beijo", "beatriz", "Promete que semana que vem você queima todas as fotos da Helena e anuncia o nosso noivado?", "close_right", "gold_dust", "+2%", "none"),
                _cena(t_label, "SUÍTE MASTER • AMBIÇÃO", "beijo", "narrador", "Mal sabiam eles que o banco havia congelado todas as contas naquela madrugada!", "zoom_out", "gold_dust", "+0%", "boom", 0.30),
            ],
        },
        # ---------------- T02 EP 05 ----------------
        {
            "temporada": 2,
            "episodio": 5,
            "titulo": "EPISÓDIO 05: A TESTEMUNHA",
            "gancho": "CONTINUA NO EPISÓDIO 06...",
            "falas": [
                _cena(t_label, "ESTRADA • DEPOIMENTO", "carro", "sofia", "Helena, eu contei ao delegado cada segundo do que aconteceu dentro daquele carro na chuva!", "close_left", "rain", "+3%", "none"),
                _cena(t_label, "ESTRADA • DEPOIMENTO", "carro", "helena", "Obrigada por não soltar a minha mão, Sofia. Você arriscou a sua vida para salvar a minha e a do meu filho.", "close_right", "rain", "+2%", "heartbeat"),
                _cena(t_label, "HOSPITAL • ALIANÇA", "hospital", "medica", "As gravações das câmeras da garagem da cobertura já foram anexadas ao inquérito.", "close_right", "none", "+1%", "chime"),
                _cena(t_label, "HOSPITAL • ALIANÇA", "hospital", "helena", "Está na hora de voltar para aquela cobertura e olhar nos olhos dos dois traidores!", "zoom_in", "gold_dust", "+3%", "boom", 0.30),
            ],
        },
        # ---------------- T02 EP 06 ----------------
        {
            "temporada": 2,
            "episodio": 6,
            "titulo": "EPISÓDIO 06: O SALTO PROVA TUDO",
            "gancho": "CONTINUA NO EPISÓDIO 07...",
            "falas": [
                _cena(t_label, "COBERTURA • ELEVADOR 13", "elevador", "narrador", "De volta ao prédio acompanhada pela perícia, Helena apontou para a prova que iniciou tudo.", "zoom_out", "none", "+0%", "none"),
                _cena(t_label, "COBERTURA • ELEVADOR 13", "elevador", "helena", "O salto roxo italiano da Beatriz! Tem DNA dela e registro da biometria na hora da sabotagem!", "close_bottom", "none", "+3%", "boom"),
                _cena(t_label, "COBERTURA • ELEVADOR 13", "elevador", "helena", "E o elevador registrou o horário exato em que ela desceu às pressas antes de eu sair de carro!", "close_center", "none", "+3%", "heartbeat"),
                _cena(t_label, "COBERTURA • ELEVADOR 13", "elevador", "narrador", "Cada peça do quebra-cabeça acabava de incriminar os dois amantes sem chance de fuga!", "zoom_in", "gold_dust", "+1%", "chime", 0.30),
            ],
        },
        # ---------------- T02 EP 07 ----------------
        {
            "temporada": 2,
            "episodio": 7,
            "titulo": "EPISÓDIO 07: A ARMADILHA",
            "gancho": "CONTINUA NO EPISÓDIO 08...",
            "falas": [
                _cena(t_label, "SUÍTE MASTER • ÚLTIMA MENTIRA", "cama", "gabriel", "Estranho... o gerente do banco acabou de recusar minha senha provisória da holding!", "close_left", "none", "+3%", "boom"),
                _cena(t_label, "SUÍTE MASTER • ÚLTIMA MENTIRA", "cama", "beatriz", "Deve ser só burocracia por causa do acidente. Espera até amanhã quando o atestado sair!", "close_right", "none", "+2%", "none"),
                _cena(t_label, "SUÍTE MASTER • ÚLTIMA MENTIRA", "cama", "gabriel", "Se alguém mexer nos meus contratos agora, eu desapareço com os documentos originais!", "close_left", "none", "+3%", "heartbeat"),
                _cena(t_label, "CORREDOR • O RETORNO", "porta", "narrador", "Nesse exato instante, passos firmes ecoaram no corredor do décimo terceiro andar!", "zoom_in", "none", "+0%", "boom", 0.30),
            ],
        },
        # ---------------- T02 EP 08 ----------------
        {
            "temporada": 2,
            "episodio": 8,
            "titulo": "EPISÓDIO 08: VOLTA DOS MORTOS",
            "gancho": "CONTINUA NO EPISÓDIO 09...",
            "falas": [
                _cena(t_label, "PORTA DA SUÍTE • CHOQUE", "porta", "narrador", "Helena respirou fundo, protegeu a barriga com uma mão e girou a chave da própria suíte!", "zoom_out", "gold_dust", "+0%", "heartbeat"),
                _cena(t_label, "PORTA DA SUÍTE • CHOQUE", "porta", "helena", "Surpresa, Gabriel! Esqueceram de trancar a porta antes de comemorar a minha morte?!", "shake", "none", "+4%", "boom"),
                _cena(t_label, "SUÍTE MASTER • PÂNICO", "confronto", "gabriel", "Helena?! Como você está viva?! O jornal disse que o carro caiu da serra!", "close_right", "none", "+6%", "boom"),
                _cena(t_label, "SUÍTE MASTER • PÂNICO", "confronto", "helena", "Eu sobrevivi para ver a cara de vocês dois quando descobrirem o que a polícia achou!", "close_left", "none", "+4%", "thunder", 0.30),
            ],
        },
        # ---------------- T02 EP 09 ----------------
        {
            "temporada": 2,
            "episodio": 9,
            "titulo": "EPISÓDIO 09: MÃOS AO ALTO",
            "gancho": "CONTINUA NO EPISÓDIO 10...",
            "falas": [
                _cena(t_label, "SUÍTE MASTER • VERDADE", "confronto", "beatriz", "Não me olha assim! Você não tem prova nenhuma contra mim, sua maluca!", "close_right", "none", "+4%", "none"),
                _cena(t_label, "SUÍTE MASTER • VERDADE", "confronto", "helena", "Eu tenho o salto roxo, as câmeras da garagem e o laudo dos freios cortados!", "close_left", "none", "+4%", "boom"),
                _cena(t_label, "SUÍTE MASTER • VERDADE", "confronto", "helena", "E tem mais uma coisa, Gabriel: você quase matou o seu próprio filho! Eu estou grávida!", "shake", "gold_dust", "+4%", "heartbeat"),
                _cena(t_label, "SUÍTE MASTER • VERDADE", "confronto", "gabriel", "Um filho?! Não... eu não sabia... Beatriz, foi você quem mandou cortar aqueles cabos!", "close_right", "none", "+6%", "boom", 0.30),
            ],
        },
        # ---------------- T02 EP 10 ----------------
        {
            "temporada": 2,
            "episodio": 10,
            "titulo": "EPISÓDIO 10: A QUEDA FINAL",
            "gancho": "CONTINUA NA TEMPORADA 3...",
            "falas": [
                _cena(t_label, "SUÍTE MASTER • FIM DA LINHA", "confronto", "beatriz", "Seu mentiroso covarde! Agora você quer jogar a culpa inteira nas minhas costas?!", "close_right", "none", "+5%", "boom"),
                _cena(t_label, "SUÍTE MASTER • FIM DA LINHA", "confronto", "helena", "Muito obrigada pela confissão ao vivo! Os policiais na sala ouviram cada palavra!", "close_left", "none", "+3%", "chime"),
                _cena(t_label, "SAÍDA DA COBERTURA • PRISÃO", "acidente", "narrador", "Com as sirenes cercando o prédio, Gabriel e Beatriz perderam tudo na mesma noite.", "zoom_out", "siren", "+0%", "heartbeat"),
                _cena(t_label, "HOSPITAL • NOVO COMEÇO", "hospital", "helena", "O meu filho vai nascer livre! Mas quem era o sócio oculto por trás dessa conspiração?!", "close_left", "gold_dust", "+2%", "boom", 0.40),
            ],
        },
    ]
