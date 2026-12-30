#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Indovina chi: dal testo unico del .md al campo `indizi` del template.

Nel .md la domanda resta su una riga:
    Indovina chi. Primo indizio: ... Secondo: ... Terzo: ... Quarto: ... Quinto: ...
Nel JSON della puntata diventa:
    {"q": "Indovina chi", "indizi": [{"t": "..."}, ... 5], ...}

Negli script di build: `item = separa_indizi(item)` su ogni domanda.
testo_completo() e' l'inversa e corrisponde a testoDomanda() del template:
nei risultati inviati la domanda ha lo stesso testo del .md.
"""
import re

ORDINALI = ["Primo indizio", "Secondo", "Terzo", "Quarto", "Quinto"]
_RE = re.compile(r"^(Indovina chi)\. " + " ".join(rf"{o}: (.+?)" for o in ORDINALI) + "$")


def testo_completo(domanda):
    if "indizi" not in domanda:
        return domanda["q"]
    return domanda["q"] + ". " + " ".join(
        f"{o}: {x['t']}" for o, x in zip(ORDINALI, domanda["indizi"]))


def separa_indizi(domanda):
    """Ritorna la domanda con `indizi` separati; invariata se non e' un Indovina chi a 5 indizi."""
    m = _RE.match(domanda["q"])
    if not m:
        return domanda
    nuova = {}
    for k, v in domanda.items():
        if k == "q":
            nuova["q"] = m.group(1)
            nuova["indizi"] = [{"t": t} for t in m.groups()[1:]]
        else:
            nuova[k] = v
    assert testo_completo(nuova) == domanda["q"], domanda["q"]
    return nuova
