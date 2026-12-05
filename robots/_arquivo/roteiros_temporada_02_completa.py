"""
Roteiro Canônico Completo da Temporada 2: "O Retorno do Fundador"
Episódios 02 ao 10 de "A Vingança de Helena".

Estrutura Dramática:
- EP 02: O COFRE DO FUNDADOR (Helena encontra os documentos no cofre secreto).
- EP 03: A REUNIÃO DA DIRETORIA (Gabriel tenta forçar a posse das ações).
- EP 04: O FALSO LUTO (Beatriz desfila na mansão e comemora antes da hora).
- EP 05: A PROVA PERICIAL (Dra. Clara entrega o laudo dos freios cortados).
- EP 06: O TESTAMENTO SECRETO (Cláusula que passa o controle para o filho de Helena).
- EP 07: A APARIÇÃO SURPRESA (Helena reaparece viva diante do conselho).
- EP 08: O ACERTO DE CONTAS (Gabriel descobre que perdeu tudo e que o herdeiro vive).
- EP 09: A PRISÃO EM FLAGRANTE (A polícia fecha o cerco na cobertura).
- EP 10: O IMPÉRIO RECUPERADO (Helena assume a presidência e lança gancho para T3).
"""

ROTEIROS_T02_COMPLETA = {
    # ---------------- EP 02 ----------------
    2: {
        "titulo": "A Vingança de Helena | Temporada 2 - Episódio 02 #Shorts",
        "titulo_display": "EPISÓDIO 02: O COFRE DO FUNDADOR",
        "gancho_final": "CONTINUA NO EPISÓDIO 03: A REUNIÃO DA DIRETORIA...",
        "cenas": [
            {
                "char": "helena",
                "cenario": "cofre",
                "pos_x": 540,
                "emocao": "desafio",
                "zoom": 1.0,
                "texto_fala": "A senha que meu pai me ensinou antes de morrer... Finalmente estou dentro do cofre blindado!",
                "legenda": "A senha secreta do meu pai...\nO COFRE foi aberto!",
                "destaque": "COFRE",
                "pausa_pos": 0.2,
            },
            {
                "char": "helena",
                "cenario": "cofre",
                "pos_x": 540,
                "emocao": "desafio",
                "zoom": 1.25,
                "texto_fala": "Aqui estão! Todos os relatórios de desvio de dinheiro e a confissão assinada contra o Gabriel!",
                "legenda": "Aqui estão todas as PROVAS\ncontra o Gabriel!",
                "destaque": "PROVAS",
                "pausa_pos": 0.25,
            },
            {
                "char": "clara",
                "cenario": "cofre",
                "pos_x": 540,
                "emocao": "neutro",
                "zoom": 1.0,
                "texto_fala": "Helena, você precisa agir rápido. O Gabriel marcou a votação da presidência para amanhã cedo!",
                "legenda": "Você precisa agir rápido!\nA VOTAÇÃO é amanhã cedo!",
                "destaque": "VOTAÇÃO",
                "pausa_pos": 0.2,
            },
            {
                "char": "helena",
                "cenario": "cofre",
                "pos_x": 540,
                "emocao": "desafio",
                "zoom": 1.25,
                "texto_fala": "Deixe ele pensar que ganhou. Amanhã eu vou entrar naquela sala e tomar de volta o que é meu!",
                "legenda": "Amanhã vou entrar naquela sala\ne TOMAR O CONTROLE!",
                "destaque": "TOMAR O CONTROLE!",
                "pausa_pos": 0.35,
            },
        ]
    },
    # ---------------- EP 03 ----------------
    3: {
        "titulo": "A Vingança de Helena | Temporada 2 - Episódio 03 #Shorts",
        "titulo_display": "EPISÓDIO 03: A REUNIÃO DA DIRETORIA",
        "gancho_final": "CONTINUA NO EPISÓDIO 04: O FALSO LUTO...",
        "cenas": [
            {
                "char": "gabriel",
                "cenario": "diretoria",
                "pos_x": 540,
                "emocao": "desafio",
                "zoom": 1.0,
                "texto_fala": "Senhores acionistas, com o trágico acidente da minha esposa, as ações do Fundador agora são transferidas para mim!",
                "legenda": "Com o trágico acidente,\nas AÇÕES agora são minhas!",
                "destaque": "AÇÕES",
                "pausa_pos": 0.2,
            },
            {
                "char": "beatriz",
                "cenario": "diretoria",
                "pos_x": 540,
                "emocao": "desafio",
                "zoom": 1.25,
                "texto_fala": "Assinem a ata imediatamente! Ninguém tem poder de veto contra a nossa maioria!",
                "legenda": "Assinem a ata agora!\nO PODER é nosso!",
                "destaque": "PODER",
                "pausa_pos": 0.25,
            },
            {
                "char": "gabriel",
                "cenario": "diretoria",
                "pos_x": 540,
                "emocao": "desafio",
                "zoom": 1.25,
                "texto_fala": "Quem votar contra será demitido antes do almoço. Começa agora uma nova era nesta empresa!",
                "legenda": "Quem for contra será DEMITIDO!\nEu comando tudo agora!",
                "destaque": "DEMITIDO!",
                "pausa_pos": 0.35,
            },
        ]
    },
    # ---------------- EP 04 ----------------
    4: {
        "titulo": "A Vingança de Helena | Temporada 2 - Episódio 04 #Shorts",
        "titulo_display": "EPISÓDIO 04: O FALSO LUTO",
        "gancho_final": "CONTINUA NO EPISÓDIO 05: A PROVA PERICIAL...",
        "cenas": [
            {
                "char": "beatriz",
                "cenario": "cobertura",
                "pos_x": 540,
                "emocao": "desafio",
                "zoom": 1.0,
                "texto_fala": "Olhe só para essas joias e esses contratos, Gabriel! A Helena passou anos guardando tudo isso para nós!",
                "legenda": "Olhe só essas JOIAS!\nA Helena guardou tudo para nós!",
                "destaque": "JOIAS!",
                "pausa_pos": 0.2,
            },
            {
                "char": "gabriel",
                "cenario": "cobertura",
                "pos_x": 540,
                "emocao": "desafio",
                "zoom": 1.25,
                "texto_fala": "Mande trocar todas as fechaduras da mansão. O nome daquela mulher nunca mais será dito aqui dentro!",
                "legenda": "Troquem as FECHADURAS!\nO nome dela nunca mais será dito!",
                "destaque": "FECHADURAS!",
                "pausa_pos": 0.25,
            },
            {
                "char": "beatriz",
                "cenario": "cobertura",
                "pos_x": 540,
                "emocao": "desafio",
                "zoom": 1.25,
                "texto_fala": "Um brinde ao esquecimento eterno de Helena e à nossa fortuna bilionária!",
                "legenda": "Um brinde à nossa\nFORTUNA BILIONÁRIA!",
                "destaque": "FORTUNA",
                "pausa_pos": 0.35,
            },
        ]
    },
    # ---------------- EP 05 ----------------
    5: {
        "titulo": "A Vingança de Helena | Temporada 2 - Episódio 05 #Shorts",
        "titulo_display": "EPISÓDIO 05: A PROVA PERICIAL",
        "gancho_final": "CONTINUA NO EPISÓDIO 06: O TESTAMENTO SECRETO...",
        "cenas": [
            {
                "char": "clara",
                "cenario": "hospital",
                "pos_x": 540,
                "emocao": "neutro",
                "zoom": 1.0,
                "texto_fala": "Helena, o laudo pericial da polícia secreta acabou de sair. Os freios foram cortados por um profissional!",
                "legenda": "O LAUDO PERICIAL saiu!\nOs freios foram cortados!",
                "destaque": "LAUDO PERICIAL",
                "pausa_pos": 0.2,
            },
            {
                "char": "helena",
                "cenario": "hospital",
                "pos_x": 540,
                "emocao": "desafio",
                "zoom": 1.25,
                "texto_fala": "Eu sabia! O mecânico que mexeu no carro recebia pagamentos diretos da conta pessoal do Gabriel!",
                "legenda": "O Gabriel PAGOU o mecânico\npara me matar!",
                "destaque": "PAGOU",
                "pausa_pos": 0.25,
            },
            {
                "char": "helena",
                "cenario": "hospital",
                "pos_x": 540,
                "emocao": "desafio",
                "zoom": 1.25,
                "texto_fala": "Agora isso não é mais um divórcio... é uma acusação de tentativa de homicídio qualificado!",
                "legenda": "Isso é TENTATIVA DE HOMICÍDIO!\nEles não vão escapar!",
                "destaque": "HOMICÍDIO!",
                "pausa_pos": 0.35,
            },
        ]
    },
    # ---------------- EP 06 ----------------
    6: {
        "titulo": "A Vingança de Helena | Temporada 2 - Episódio 06 #Shorts",
        "titulo_display": "EPISÓDIO 06: O TESTAMENTO SECRETO",
        "gancho_final": "CONTINUA NO EPISÓDIO 07: A APARIÇÃO SURPRESA...",
        "cenas": [
            {
                "char": "helena",
                "cenario": "cofre",
                "pos_x": 540,
                "emocao": "desafio",
                "zoom": 1.0,
                "texto_fala": "Meu pai previu a ganância do Gabriel. Olha a cláusula 42 do testamento!",
                "legenda": "A CLÁUSULA SECRETA\ndo testamento do meu pai!",
                "destaque": "CLÁUSULA",
                "pausa_pos": 0.2,
            },
            {
                "char": "clara",
                "cenario": "cofre",
                "pos_x": 540,
                "emocao": "neutro",
                "zoom": 1.25,
                "texto_fala": "Incrível! Se Helena estiver grávida de um herdeiro legítimo, o controle total e irrevogável passa para a criança!",
                "legenda": "Se houver um HERDEIRO,\no controle passa para ele!",
                "destaque": "HERDEIRO,",
                "pausa_pos": 0.25,
            },
            {
                "char": "helena",
                "cenario": "cofre",
                "pos_x": 540,
                "emocao": "desafio",
                "zoom": 1.25,
                "texto_fala": "E como tutora legal, eu tenho o poder de destituir o Gabriel e expulsá-lo imediatamente da empresa!",
                "legenda": "Eu vou DESTITUIR O GABRIEL\ne tomar a presidência!",
                "destaque": "DESTITUIR",
                "pausa_pos": 0.35,
            },
        ]
    },
    # ---------------- EP 07 ----------------
    7: {
        "titulo": "A Vingança de Helena | Temporada 2 - Episódio 07 #Shorts",
        "titulo_display": "EPISÓDIO 07: A APARIÇÃO SURPRESA",
        "gancho_final": "CONTINUA NO EPISÓDIO 08: O ACERTO DE CONTAS...",
        "cenas": [
            {
                "char": "gabriel",
                "cenario": "diretoria",
                "pos_x": 540,
                "emocao": "desafio",
                "zoom": 1.0,
                "texto_fala": "Declaro encerrada a votação. A partir deste segundo, eu sou o presidente supremo da holding!",
                "legenda": "Declaro encerrada a sessão!\nEu sou o PRESIDENTE SUPREMO!",
                "destaque": "PRESIDENTE",
                "pausa_pos": 0.2,
            },
            {
                "char": "helena",
                "cenario": "diretoria",
                "pos_x": 540,
                "emocao": "desafio",
                "zoom": 1.25,
                "texto_fala": "Cancele essa ata agora mesmo, Gabriel! A verdadeira dona da empresa acabou de entrar pela porta!",
                "legenda": "CANCELE ESSA ATA AGORA!\nA verdadeira dona chegou!",
                "destaque": "CANCELE",
                "pausa_pos": 0.25,
            },
            {
                "char": "beatriz",
                "cenario": "diretoria",
                "pos_x": 540,
                "emocao": "desafio",
                "zoom": 1.25,
                "texto_fala": "Não pode ser! Você morreu naquela ribanceira! Isso é uma assombração!",
                "legenda": "Você MORREU no acidente!\nIsso é impossível!",
                "destaque": "MORREU",
                "pausa_pos": 0.35,
            },
        ]
    },
    # ---------------- EP 08 ----------------
    8: {
        "titulo": "A Vingança de Helena | Temporada 2 - Episódio 08 #Shorts",
        "titulo_display": "EPISÓDIO 08: O ACERTO DE CONTAS",
        "gancho_final": "CONTINUA NO EPISÓDIO 09: A PRISÃO EM FLAGRANTE...",
        "cenas": [
            {
                "char": "helena",
                "cenario": "diretoria",
                "pos_x": 540,
                "emocao": "desafio",
                "zoom": 1.0,
                "texto_fala": "Eu estou muito viva, Gabriel. E trouxe o laudo dos freios que você mandou cortar e o teste de DNA do meu bebê!",
                "legenda": "Estou muito viva!\nE com o LAUDO DOS FREIOS cortados!",
                "destaque": "LAUDO",
                "pausa_pos": 0.2,
            },
            {
                "char": "gabriel",
                "cenario": "diretoria",
                "pos_x": 540,
                "emocao": "desafio",
                "zoom": 1.25,
                "texto_fala": "Isso é falso! Segurança, expulsem essa mulher imediatamente da minha empresa!",
                "legenda": "Segurança! EXPULSEM essa mulher\nda minha sala agora!",
                "destaque": "EXPULSEM",
                "pausa_pos": 0.25,
            },
            {
                "char": "helena",
                "cenario": "diretoria",
                "pos_x": 540,
                "emocao": "desafio",
                "zoom": 1.25,
                "texto_fala": "Nenhum segurança vai me tocar. Quem vai sair algemado daqui hoje é você!",
                "legenda": "Quem vai sair ALGEMADO daqui\nhoje é você!",
                "destaque": "ALGEMADO",
                "pausa_pos": 0.35,
            },
        ]
    },
    # ---------------- EP 09 ----------------
    9: {
        "titulo": "A Vingança de Helena | Temporada 2 - Episódio 09 #Shorts",
        "titulo_display": "EPISÓDIO 09: A PRISÃO EM FLAGRANTE",
        "gancho_final": "CONTINUA NO EPISÓDIO 10: O IMPÉRIO RECUPERADO...",
        "cenas": [
            {
                "char": "gabriel",
                "cenario": "cobertura",
                "pos_x": 540,
                "emocao": "desafio",
                "zoom": 1.0,
                "texto_fala": "Rápido, Beatriz! Pegue os passaportes e o dinheiro vivo no cofre. O jato particular está nos esperando!",
                "legenda": "Pegue os PASSAPORTES!\nO jato particular está nos esperando!",
                "destaque": "PASSAPORTES!",
                "pausa_pos": 0.2,
            },
            {
                "char": "beatriz",
                "cenario": "cobertura",
                "pos_x": 540,
                "emocao": "desafio",
                "zoom": 1.25,
                "texto_fala": "A polícia já cercou o prédio! Gabriel, você disse que o plano era perfeito!",
                "legenda": "A POLÍCIA cercou o prédio!\nVocê disse que o plano era perfeito!",
                "destaque": "POLÍCIA",
                "pausa_pos": 0.25,
            },
            {
                "char": "helena",
                "cenario": "cobertura",
                "pos_x": 540,
                "emocao": "desafio",
                "zoom": 1.25,
                "texto_fala": "Ninguém vai a lugar nenhum. Delegado, prenda os dois por tentativa de homicídio e fraude contra a holding!",
                "legenda": "MÃOS AO ALTO!\nVocês estão presos em flagrante!",
                "destaque": "MÃOS AO ALTO!",
                "pausa_pos": 0.35,
            },
        ]
    },
    # ---------------- EP 10 ----------------
    10: {
        "titulo": "A Vingança de Helena | Temporada 2 - Episódio 10 #Shorts",
        "titulo_display": "EPISÓDIO 10: O IMPÉRIO RECUPERADO",
        "gancho_final": "CONTINUA NA TEMPORADA 3: O SEGREDO EM PARIS...",
        "cenas": [
            {
                "char": "helena",
                "cenario": "diretoria",
                "pos_x": 540,
                "emocao": "desafio",
                "zoom": 1.0,
                "texto_fala": "A justiça foi feita. O Gabriel e a Beatriz vão passar longos anos atrás das grades pelo que fizeram!",
                "legenda": "A JUSTIÇA foi feita!\nEles vão pagar por cada crime!",
                "destaque": "JUSTIÇA",
                "pausa_pos": 0.2,
            },
            {
                "char": "helena",
                "cenario": "diretoria",
                "pos_x": 540,
                "emocao": "desafio",
                "zoom": 1.25,
                "texto_fala": "A partir de hoje, assumo a presidência de todas as empresas do meu pai para proteger o futuro do meu filho!",
                "legenda": "Assumo a PRESIDÊNCIA\ndo império do meu pai!",
                "destaque": "PRESIDÊNCIA",
                "pausa_pos": 0.25,
            },
            {
                "char": "clara",
                "cenario": "diretoria",
                "pos_x": 540,
                "emocao": "neutro",
                "zoom": 1.0,
                "texto_fala": "Helena... acabou de chegar uma carta lacrada de Paris. O seu pai deixou uma irmã gêmea secreta!",
                "legenda": "Helena... seu pai deixou\numa IRMÃ GÊMEA secreta em Paris!",
                "destaque": "IRMÃ GÊMEA",
                "pausa_pos": 0.2,
            },
            {
                "char": "helena",
                "cenario": "diretoria",
                "pos_x": 540,
                "emocao": "desafio",
                "zoom": 1.25,
                "texto_fala": "Uma irmã gêmea?! Prepare o jato. O próximo capítulo da minha família vai começar agora!",
                "legenda": "Uma irmã secreta?!\nPREPARE O JATO PARA PARIS!",
                "destaque": "PARIS!",
                "pausa_pos": 0.4,
            },
        ]
    },
}
