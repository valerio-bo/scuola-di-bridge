#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SCUOLA DI BRIDGE - gioca, impara e mettiti alla prova.

Avvio:  python scuola_di_bridge.py
Serve solo Python 3.8 o successivo: nessuna libreria aggiuntiva.
"""
import copy
import json
import os
import queue
import random
import sys
import threading
import time

# ============================================================================
#  1. CARTE E DICHIARAZIONI
# ============================================================================
# Carta = intero 0..51: seme*13 + rango (rango 0 = Due ... 12 = Asso)
# Semi: 0 fiori, 1 quadri, 2 cuori, 3 picche.  4 = senza atout.
SIMB = ["♣", "♦", "♥", "♠", "SA"]
NOMI_SEMI = ["fiori", "quadri", "cuori", "picche", "senza atout"]
RANGHI = ["2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K", "A"]
NOMI_RANGHI = ["Due", "Tre", "Quattro", "Cinque", "Sei", "Sette", "Otto", "Nove",
               "Dieci", "Fante", "Dama", "Re", "Asso"]
# Posti in senso orario: 0 Nord, 1 Est, 2 Sud, 3 Ovest
POSTI = ["Nord", "Est", "Sud", "Ovest"]
SUD = 2
PASSO, CONTRO, SURCONTRO = -1, -2, -3
FIORI, QUADRI, CUORI, PICCHE, SA = range(5)


def carta(testo):
    """'♠A', 'SA'... -> intero. Il seme si scrive anche f q c p."""
    seme = {"f": 0, "q": 1, "c": 2, "p": 3, "♣": 0, "♦": 1, "♥": 2, "♠": 3}[testo[0]]
    return seme * 13 + RANGHI.index(testo[1:].replace("T", "10"))


def nome_carta(c):
    return RANGHI[c % 13] + SIMB[c // 13]


def nome_carta_estesa(c):
    return "%s di %s" % (NOMI_RANGHI[c % 13], NOMI_SEMI[c // 13])


def mano_da_testo(testo):
    """'AKJ4.Q32.K5.8765' (picche.cuori.quadri.fiori) -> lista di carte."""
    out = []
    for seme, blocco in zip((3, 2, 1, 0), testo.split(".")):
        for ch in blocco.replace("10", "T"):
            if ch != "-":
                out.append(seme * 13 + RANGHI.index("10" if ch == "T" else ch))
    return out


def liv(livello, seme):
    return (livello - 1) * 5 + seme


def nome_dich(d):
    if d == PASSO:
        return "Passo"
    if d == CONTRO:
        return "Contro"
    if d == SURCONTRO:
        return "Surcontro"
    return "%d%s" % (d // 5 + 1, SIMB[d % 5])


def dich(testo):
    """'1NT','1SA','3♥','P','X' -> dichiarazione"""
    t = testo.upper()
    if t in ("P", "PASSO"):
        return PASSO
    if t == "X":
        return CONTRO
    if t == "XX":
        return SURCONTRO
    r = t[1:]
    seme = {"C": 0, "D": 1, "H": 2, "S": 3, "♣": 0, "♦": 1, "♥": 2, "♠": 3, "SA": 4, "NT": 4}[r]
    return liv(int(t[0]), seme)


def lunghezze(mano):
    n = [0, 0, 0, 0]
    for c in mano:
        n[c // 13] += 1
    return n


def punti(mano):
    return sum(max(0, c % 13 - 8) for c in mano)


def punti_sostegno(mano, seme):
    """Punti onori + punti di corto, da usare quando si e' trovato il fit."""
    n = lunghezze(mano)
    tab = {0: 5, 1: 3, 2: 1} if n[seme] >= 4 else {0: 3, 1: 2, 2: 1}
    if n[seme] < 3:
        return punti(mano)
    return punti(mano) + sum(tab.get(n[s], 0) for s in range(4) if s != seme)


def bilanciata(n):
    m = sorted(n)
    return m[0] >= 2 and m[1] >= 3 or m == [2, 3, 3, 5]


def fermo(mano, seme):
    """Fermo: Asso, Re secondo, Dama terza, Fante quarto."""
    r = [c % 13 for c in mano if c // 13 == seme]
    n = len(r)
    return 12 in r or (11 in r and n >= 2) or (10 in r and n >= 3) or (9 in r and n >= 4)


def descrivi_mano(mano):
    n = lunghezze(mano)
    forma = "-".join(str(n[s]) for s in (3, 2, 1, 0))
    return "%d punti onori, distribuzione %s (♠-♥-♦-♣)%s" % (
        punti(mano), forma, ", bilanciata" if bilanciata(n) else ", sbilanciata")


def distribuisci(rng=random):
    mazzo = list(range(52))
    rng.shuffle(mazzo)
    return [sorted(mazzo[i * 13:(i + 1) * 13], reverse=True) for i in range(4)]


# ============================================================================
#  2. LICITA
#  Sistema: naturale, quinta nobile, miglior minore, 1SA 15-17, 2♣ forte,
#  sottoaperture a 2♦/2♥/2♠, Stayman e transfer.
#  Le stesse regole servono a scegliere la dichiarazione, a dare il consiglio
#  e a spiegare che cosa significano le dichiarazioni degli altri.
# ============================================================================
class Asta:
    def __init__(self, mazziere, chiamate=()):
        self.mazziere = mazziere
        self.chiamate = list(chiamate)

    def turno(self):
        return (self.mazziere + len(self.chiamate)) % 4

    def di_turno(self, i):
        return (self.mazziere + i) % 4

    def ultima(self):
        """(dichiarazione, posto, moltiplicatore) dell'ultimo contratto."""
        molt = 1
        for i in range(len(self.chiamate) - 1, -1, -1):
            c = self.chiamate[i]
            if c >= 0:
                return c, self.di_turno(i), molt
            if c == CONTRO:
                molt = max(molt, 2)
            elif c == SURCONTRO:
                molt = 4
        return None, None, 1

    def finita(self):
        c = self.chiamate
        return len(c) >= 4 and c[-3:] == [PASSO] * 3

    def legale(self, d):
        ult, chi, molt = self.ultima()
        if d == PASSO:
            return True
        if d >= 0:
            return d < 35 and (ult is None or d > ult)
        if ult is None:
            return False
        avv = (chi - self.turno()) % 2 == 1
        if d == CONTRO:
            return avv and molt == 1
        return (not avv) and molt == 2

    def contratto(self):
        """dict con contratto finale, oppure None se tutti passano."""
        ult, chi, molt = self.ultima()
        if ult is None:
            return None
        seme = ult % 5
        for i, c in enumerate(self.chiamate):
            p = self.di_turno(i)
            if c >= 0 and c % 5 == seme and (p - chi) % 2 == 0:
                return {"livello": ult // 5 + 1, "seme": seme, "dichiarante": p, "molt": molt}

    def piu(self, d):
        return Asta(self.mazziere, self.chiamate + [d])


class Info:
    """Cio' che la licita ha rivelato di una mano."""

    def __init__(self):
        self.lo, self.hi = 0, 37
        self.minimo = [0] * 4
        self.massimo = [13] * 4
        self.bil = False
        self.forzante = False
        self.sistema = None      # stato convenzionale (es. 'stayman')

    def stima(self):
        if self.hi - self.lo <= 4:
            return (self.lo + self.hi) / 2.0
        if self.lo == 0 and self.hi <= 9:
            return 4                # risposta obbligata
        if self.hi <= 17 and self.lo >= 8:
            return self.lo + 2      # interventi 8-16
        return self.lo + (1 if self.hi - self.lo <= 7 else 0)


class Regola:
    __slots__ = ("d", "lo", "hi", "lung", "bil", "testo", "forz", "sost", "extra", "sis", "maxl", "gen")

    def __init__(self, d, lo, hi, testo, lung=None, maxl=None, bil=None, forz=False,
                 sost=None, extra=None, sis=None):
        self.d, self.lo, self.hi, self.testo = d, lo, hi, testo
        self.lung = lung or {}
        self.maxl = maxl or {}
        self.bil, self.forz, self.sost, self.extra, self.sis = bil, forz, sost, extra, sis
        self.gen = False

    def vale(self, mano, n, pt):
        p = punti_sostegno(mano, self.sost) if self.sost is not None else pt
        if not self.lo <= p <= self.hi:
            return False
        for s, m in self.lung.items():
            if n[s] < m:
                return False
        for s, m in self.maxl.items():
            if n[s] > m:
                return False
        if self.bil and not bilanciata(n):
            return False
        return self.extra is None or self.extra(mano, n)


def seme_apertura(n):
    """Seme in cui aprire a livello di 1 (quinta nobile, miglior minore)."""
    m = max(n)
    if m >= 5:
        return max(s for s in range(4) if n[s] == m)
    if n[QUADRI] == 4:
        return QUADRI
    if n[FIORI] == 4:
        return FIORI
    return QUADRI if n[QUADRI] > n[FIORI] else FIORI


def _r_apertura(quarto):
    R = Regola
    out = [
        R(liv(2, FIORI), 22, 37, "2♣ è l'apertura forte: 22 o più punti, qualsiasi distribuzione. Il compagno non può passare.",
          forz=True, sis="2f"),
        R(liv(2, SA), 20, 21, "2SA: mano bilanciata di 20-21 punti.", bil=True, sis="2sa",
          extra=lambda m, n: n[2] < 5 and n[3] < 5),
        R(liv(1, SA), 15, 17, "1SA: mano bilanciata di 15-17 punti senza un nobile quinto.", bil=True, sis="1sa",
          extra=lambda m, n: n[2] < 5 and n[3] < 5),
    ]
    for s in (PICCHE, CUORI):
        out.append(R(liv(1, s), 12, 21, "1%s: 12-21 punti e almeno 5 carte di %s (quinta nobile)." % (SIMB[s], NOMI_SEMI[s]),
                     {s: 5}, extra=lambda m, n, s=s: seme_apertura(n) == s))
    out.append(R(liv(1, QUADRI), 12, 21, "1♦: 12-21 punti, nessun nobile quinto, quadri almeno terze (di solito 4 o più).",
                 {QUADRI: 3}, extra=lambda m, n: seme_apertura(n) == QUADRI))
    out.append(R(liv(1, FIORI), 12, 21, "1♣: 12-21 punti, nessun nobile quinto, fiori almeno terze.",
                 {FIORI: 3}, extra=lambda m, n: seme_apertura(n) == FIORI))
    for s in (PICCHE, CUORI, QUADRI, FIORI):
        out.append(R(liv(3, s), 6, 10, "3%s: apertura di sbarramento, 6-10 punti e almeno 7 carte di %s. Toglie spazio agli avversari." % (SIMB[s], NOMI_SEMI[s]),
                     {s: 7}))
    if not quarto:
        for s in (PICCHE, CUORI, QUADRI):
            out.append(R(liv(2, s), 6, 10, "2%s: sottoapertura, 6-10 punti e un seme sesto di %s." % (SIMB[s], NOMI_SEMI[s]),
                         {s: 6}, {s: 6}))
    out.append(R(PASSO, 0, 11, "Passo: meno di 12 punti e nessuna mano adatta a uno sbarramento."))
    return out


def _r_intervento(asta, ult, semi_avv):
    """Gli avversari hanno aperto, la nostra linea non ha ancora parlato."""
    R = Regola
    out = []
    lv, sm = ult // 5 + 1, ult % 5
    if sm == SA:
        out.append(R(CONTRO, 16 if lv == 1 else 19, 37, "Contro su senza atout: mano forte, per punire."))
        for s in (PICCHE, CUORI, QUADRI, FIORI):
            d = liv(lv + 1, s)
            if lv == 1:
                out.append(R(d, 10, 15, "Intervento a %s: buon seme almeno sesto e 10-15 punti." % nome_dich(d), {s: 6}))
        out.append(R(PASSO, 0, 37, "Passo: non c'è una mano adatta per intervenire."))
        return out
    ferm = lambda m, n: all(fermo(m, s) for s in semi_avv)
    if lv == 1:
        out.append(R(liv(1, SA), 15, 18, "Intervento a 1SA: 15-18 punti, mano bilanciata e fermo nel seme avversario.",
                     bil=True, extra=ferm))
    altri = [s for s in range(4) if s not in semi_avv]
    if lv <= 3:
        for s in sorted(altri, reverse=True):
            d = s + (lv - 1) * 5
            if d <= ult:
                d += 5
            l2 = d // 5 + 1
            if l2 <= 3:
                minp = 8 if l2 == 1 else (11 if l2 == 2 else 13)
                out.append(R(d, minp, 16, "Intervento a %s: %d-16 punti e almeno %d carte di %s." % (
                    nome_dich(d), minp, 5 if l2 < 3 else 6, NOMI_SEMI[s]), {s: 5 if l2 < 3 else 6},
                    extra=lambda m, n, s=s: n[s] == max(n[x] for x in altri)))
            if d + 5 < liv(4, 0) and l2 <= 2 and l2 + 1 <= 3 and lv == 1:
                out.append(R(d + 5, 5, 10, "Intervento a salto: sbarramento con %d carte di %s e pochi punti." % (
                    6 if l2 == 1 else 7, NOMI_SEMI[s]), {s: 6 if l2 == 1 else 7}))
        cond = {s: 3 for s in altri}
        out.append(R(CONTRO, 12 + max(0, lv - 1), 37,
                     "Contro informativo: apertura con almeno 3 carte in ogni seme non dichiarato. Chiede al compagno di scegliere il seme.",
                     cond, {s: 2 for s in semi_avv}, forz=True, sis="info"))
        out.append(R(CONTRO, 17, 37, "Contro informativo con mano forte (17 o più punti).", forz=True, sis="info"))
    out.append(R(PASSO, 0, 37, "Passo: mancano i punti, la lunghezza o la distribuzione per intervenire."))
    return out


def _r_risposta_sa(lv, base):
    """Risposte a 1SA (lv=1) o 2SA (lv=2), senza interferenza."""
    R = Regola
    k = 8 if lv == 1 else 4
    sub = lv + 1
    out = [
        R(liv(sub, QUADRI), 0, 37, "%d♦ è transfer: promette almeno 5 carte di cuori. L'apertore dichiara cuori." % sub,
          {CUORI: 5}, extra=lambda m, n: n[2] >= n[3], forz=True, sis="tr2"),
        R(liv(sub, CUORI), 0, 37, "%d♥ è transfer: promette almeno 5 carte di picche. L'apertore dichiara picche." % sub,
          {PICCHE: 5}, forz=True, sis="tr3"),
        R(liv(sub, FIORI), k, 37, "%d♣ è la Stayman: chiede all'apertore se ha un nobile quarto. Promette %d o più punti e un nobile quarto." % (sub, k),
          extra=lambda m, n: n[2] == 4 or n[3] == 4, forz=True, sis="stay"),
    ]
    if lv == 1:
        out += [R(liv(2, SA), 8, 9, "2SA: invito a manche, 8-9 punti senza nobili quarti."),
                R(liv(3, SA), 10, 15, "3SA: 10-15 punti. Insieme ne avete almeno 25: manche."),
                R(liv(4, SA), 16, 17, "4SA: invito a slam (non chiede gli Assi quando segue un'apertura a senza atout)."),
                R(liv(6, SA), 18, 21, "6SA: almeno 33 punti in linea, piccolo slam."),
                R(liv(7, SA), 22, 37, "7SA: almeno 37 punti in linea, grande slam."),
                R(PASSO, 0, 7, "Passo: con 0-7 punti la manche è lontana.")]
    else:
        out += [R(liv(3, SA), 4, 10, "3SA: con 4-10 punti la linea ne ha almeno 24, manche."),
                R(liv(4, SA), 11, 12, "4SA: invito a slam."),
                R(liv(6, SA), 13, 16, "6SA: almeno 33 punti in linea, piccolo slam."),
                R(liv(7, SA), 17, 37, "7SA: almeno 37 punti in linea."),
                R(PASSO, 0, 3, "Passo: troppo pochi punti per la manche.")]
    return out


def _r_risposta_seme(s, ult_avv):
    """Risposte all'apertura di 1 a seme s. ult_avv = intervento o None."""
    R = Regola
    out = []
    libero = ult_avv is None
    fmn = (lambda m, n: fermo(m, ult_avv % 5)) if (not libero and ult_avv % 5 != SA) else None
    if s >= CUORI:
        out += [R(liv(2, s), 6, 9, "2%s: appoggio semplice, almeno 3 carte e 6-9 punti di sostegno." % SIMB[s], {s: 3}, sost=s),
                R(liv(3, s), 10, 12, "3%s: appoggio invitante, almeno 3 carte e 10-12 punti di sostegno." % SIMB[s], {s: 3}, sost=s),
                R(liv(4, s), 13, 15, "4%s: fit e 13-15 punti di sostegno, si chiude a manche." % SIMB[s], {s: 3}, sost=s)]

    def cerca(m, n, x):
        """il seme giusto da mostrare: il piu' lungo; con due quinte il piu' alto; con quarte il piu' economico"""
        cand = []
        for y in range(4):
            if y == s:
                continue
            uno = y > s
            if uno and n[y] >= 4:
                cand.append(y)
        if cand:
            mx = max(n[y] for y in cand)
            best = [y for y in cand if n[y] == mx]
            return x == (max(best) if mx >= 5 else min(best))
        return False

    for x in range(s + 1, 4):
        d = liv(1, x)
        nota = " Forzante: l'apertore deve parlare."
        out.append(R(d, 6, 37, "1%s: almeno 4 carte di %s e 6 o più punti." % (SIMB[x], NOMI_SEMI[x]) + nota, {x: 4},
                     extra=lambda m, n, x=x: cerca(m, n, x) and not (
                         punti(m) >= 11 and any(n[y] > n[x] and n[y] >= 5 for y in range(4) if y < s)), forz=True))
    for x in sorted(range(s), key=lambda y: -y):
        serve = 5 if x == CUORI else 4
        d = liv(2, x)
        out.append(R(d, 11, 37, "2%s: seme nuovo a livello di 2, almeno %d carte e 11 o più punti. Forzante." % (SIMB[x], serve),
                     {x: serve}, extra=lambda m, n, x=x: n[x] == max(n[y] for y in range(s)) and (
                         s < CUORI or n[s] < 3 or punti_sostegno(m, s) >= 16), forz=True))
    if not libero and ult_avv % 5 != SA and ult_avv < liv(3, 0):
        nob = [x for x in (CUORI, PICCHE) if x != s and x != ult_avv % 5]
        if nob:
            out.append(R(CONTRO, 8, 37, "Contro sputnik: promette %s quarte e almeno 8 punti." % " e ".join(NOMI_SEMI[x] for x in nob),
                         {x: 4 for x in nob}, forz=True, sis="info"))
    if s < CUORI:
        q = 5 if s == FIORI else 4
        out += [R(liv(2, s), 6, 9, "2%s: appoggio al minore, almeno %d carte e 6-9 punti." % (SIMB[s], q), {s: q}, sost=s),
                R(liv(3, s), 10, 12, "3%s: appoggio invitante, almeno %d carte e 10-12 punti." % (SIMB[s], q), {s: q}, sost=s)]
    out += [R(liv(3, SA), 13, 17, "3SA: 13-17 punti senza fit, manche.", extra=fmn),
            R(liv(2, SA), 11, 12, "2SA: 11-12 punti senza fit, invito a manche.", extra=fmn),
            R(liv(1, SA), 6, 10, "1SA: 6-10 punti, senza fit e senza un seme da mostrare a livello di 1.", extra=fmn),
            R(liv(6, SA), 18, 37, "6SA: mano fortissima di fronte a un'apertura.", extra=fmn),
            R(PASSO, 0, 5 if libero else 10, "Passo: con 0-5 punti non si risponde." if libero else
              "Passo: non c'è una dichiarazione adatta dopo l'intervento.")]
    return out


def _r_ridichiarazione(s, y, lvr):
    """Apertore: 1s - (cambio di seme y a livello lvr) - ?"""
    R = Regola
    out = []
    mano_ap = 4 if (lvr == 1 or y != CUORI) else 3
    if lvr == 1:
        out += [R(liv(4, y), 19, 37, "4%s: fit quarto e 19 o più punti di sostegno, manche." % SIMB[y], {y: 4}, sost=y),
                R(liv(3, y), 16, 18, "3%s: fit quarto e 16-18 punti di sostegno, invito." % SIMB[y], {y: 4}, sost=y),
                R(liv(2, y), 12, 15, "2%s: fit quarto e mano minima (12-15 punti di sostegno)." % SIMB[y], {y: 4}, sost=y)]
        if y == CUORI:
            out.append(R(liv(1, PICCHE), 12, 18, "1♠: secondo seme, almeno 4 carte di picche.", {PICCHE: 4}, forz=False))
        if y == QUADRI:
            out.append(R(liv(1, CUORI), 12, 18, "1♥: secondo seme, almeno 4 carte di cuori.", {CUORI: 4}))
            out.append(R(liv(1, PICCHE), 12, 18, "1♠: secondo seme, almeno 4 carte di picche.", {PICCHE: 4}))
        out += [R(liv(2, SA), 18, 19, "2SA: mano bilanciata di 18-19 punti.", bil=True),
                R(liv(1, SA), 12, 14, "1SA: mano bilanciata minima, 12-14 punti.", bil=True)]
        for x in range(s):
            if x != y:
                out.append(R(liv(3, x), 19, 37, "3%s: secondo seme a salto, 19 o più punti. Forzante a manche." % SIMB[x], {x: 4}, forz=True))
                out.append(R(liv(2, x), 12, 18, "2%s: secondo seme, almeno 4 carte di %s." % (SIMB[x], NOMI_SEMI[x]), {x: 4, s: 4 if s < CUORI else 5}))
        for x in range(s + 1, 4):
            if x != y and liv(1, x) < liv(1, y):
                out.append(R(liv(2, x), 16, 37, "2%s: rovescio, 16 o più punti con il primo seme più lungo del secondo." % SIMB[x],
                             {x: 4, s: 5}, forz=True))
        if s >= CUORI:
            out.append(R(liv(4, s), 19, 37, "4%s: seme sesto e 19 o più punti, manche." % SIMB[s], {s: 6}))
        out += [R(liv(3, s), 16, 37, "3%s: seme sesto e 16-18 punti, invito." % SIMB[s], {s: 6}),
                R(liv(2, s), 12, 17, "2%s: ripetizione del seme, mano minima e di solito 6 carte." % SIMB[s], {s: 5}),
                R(liv(3, SA), 18, 37, "3SA: mano forte senza altre descrizioni."),
                R(liv(1, SA), 12, 17, "1SA: nessun seme da ripetere, mano minima.")]
    else:
        out += [R(liv(4, y), 15, 37, "4%s: fit e mano non minima, manche." % SIMB[y], {y: mano_ap}, sost=y)] if y == CUORI else []
        if s >= CUORI:
            out.append(R(liv(4, s), 17, 37, "4%s: seme sesto e mano forte." % SIMB[s], {s: 6}))
            out.append(R(liv(2, s), 12, 16, "2%s: seme sesto, mano minima." % SIMB[s], {s: 6}))
        out += [R(liv(3, SA), 18, 19, "3SA: mano bilanciata di 18-19 punti.", bil=True),
                R(liv(2, SA), 12, 14, "2SA: mano bilanciata minima, 12-14 punti.", bil=True)]
        for x in range(s):
            if x != y and liv(2, x) > liv(2, y):
                out.append(R(liv(2, x), 12, 21, "2%s: secondo seme, almeno 4 carte." % SIMB[x], {x: 4}, forz=True))
        out += [R(liv(3, y), 12, 21, "3%s: fit nel seme del compagno, almeno %d carte." % (SIMB[y], mano_ap), {y: mano_ap}, forz=True),
                R(liv(2, s), 12, 21, "2%s: ripetizione del primo seme." % SIMB[s], {s: 5}, forz=True),
                R(liv(2, SA), 12, 17, "2SA: mano senza altre descrizioni."),
                R(liv(3, SA), 18, 37, "3SA: mano forte, manche.")]
    return out


def _r_generale(asta, io, comp, ult, chi, semi_avv, comp_forz, comp_sa=False):
    """Seguito della licita: ragiona su punti combinati e fit."""
    R = Regola
    nostro = chi is not None and (chi - asta.turno()) % 2 == 0
    e = comp.stima()
    out = []

    def lo(x):
        v = x - e
        return max(0, int(v) + (1 if v > int(v) else 0))

    def econ(s):
        d = s if ult is None else (ult // 5) * 5 + s
        return d if ult is None or d > ult else d + 5
    fit = [(s, max(0, 8 - comp.minimo[s])) for s in range(4)
           if comp.minimo[s] >= 2 and s not in semi_avv]
    fit = [(s, k) for s, k in fit if k <= 6]
    ferm = lambda m, n: comp_sa or all(fermo(m, s) for s in semi_avv)
    livello = -1 if ult is None else ult // 5 + 1
    manche = nostro and (ult >= liv(4, CUORI) or ult == liv(3, SA))
    nob = [f for f in fit if f[0] >= CUORI]
    minr = [f for f in fit if f[0] < CUORI]

    if nostro and livello >= 6:
        return [R(PASSO, 0, 37, "Passo: lo slam è dichiarato.")]
    # slam: i punti di corto valgono meno, servono punti onori veri
    for s, k in nob + minr:
        out.append(R(liv(7, s), lo(39), 37, "Grande slam: insieme avete circa 37 punti e il fit a %s." % NOMI_SEMI[s], {s: k}, sost=s,
                     extra=lambda m, n: punti(m) >= lo(36)))
        out.append(R(liv(6, s), lo(34), 37, "Piccolo slam: insieme avete circa 33 punti e il fit a %s." % NOMI_SEMI[s], {s: k}, sost=s,
                     extra=lambda m, n: punti(m) >= lo(32)))
    out.append(R(liv(7, SA), lo(37.5), 37, "Grande slam a senza: circa 37 punti in linea.", extra=ferm))
    out.append(R(liv(6, SA), lo(33), 37, "Piccolo slam a senza: circa 33 punti in linea.", extra=ferm))
    if manche:
        for s, k in nob:
            if ult == liv(3, SA):
                out.append(R(liv(4, s), 0, 37, "4%s: con otto carte in linea nel nobile si preferisce l'atout ai senza." % SIMB[s],
                             {s: k}, sost=s, extra=lambda m, n: not bilanciata(n) or sorted(n)[0] < 3))
        out.append(R(PASSO, 0, 37, "Passo: la manche è raggiunta e non ci sono i punti per lo slam."))
        return out
    # manche
    for s, k in nob:
        out.append(R(liv(4, s), lo(25), 37, "4%s: fit nobile e almeno 25 punti in linea, manche." % SIMB[s], {s: k}, sost=s))
    # nobile quinto/quarto non ancora mostrato
    for s in (PICCHE, CUORI):
        d = econ(s)
        if s not in semi_avv and io.minimo[s] < 4 and comp.massimo[s] >= 3 and d <= liv(3, PICCHE) and io.lo > 0:
            if d // 5 + 1 <= 2 or comp_forz or io.lo >= 11:
                out.append(R(d, max(lo(25), io.lo), 37, "%s: seme nuovo naturale, per cercare il fit nobile. Forzante." % nome_dich(d),
                             {s: 5}, forz=True))
    out.append(R(liv(3, SA), lo(25), 37, "3SA: almeno 25 punti in linea e nessun fit nobile, manche.", extra=ferm))
    for s, k in minr:
        out.append(R(liv(5, s), lo(28), 37, "5%s: fit nel minore e circa 28 punti in linea." % SIMB[s], {s: k}, sost=s))
    # inviti
    for s, k in nob:
        d = liv(3, s)
        if econ(s) < d or (econ(s) == d and nostro and ult % 5 == s):
            out.append(R(d, lo(23), max(lo(23), lo(25) - 1), "3%s: invito a manche con il fit." % SIMB[s], {s: k}, sost=s))
    if econ(SA) <= liv(2, SA) and nostro and ult % 5 != SA:
        out.append(R(liv(2, SA), lo(23), max(lo(23), lo(25) - 1), "2SA: invito a manche.", extra=ferm))
    if ult == liv(1, SA) and nostro:
        out.append(R(liv(2, SA), lo(23), max(lo(23), lo(25) - 1), "2SA: invito a manche."))
    # contro punitivo
    if not nostro and ult is not None and (livello >= 4 or ult == liv(3, SA)) and ult % 5 != SA:
        out.append(R(CONTRO, max(10, lo(22)), 37, "Contro punitivo: avete la maggioranza dei punti e buone atout.", {ult % 5: 4}))
    # parziali
    for s, k in nob + minr:
        d = econ(s)
        l2 = d // 5 + 1
        if nostro and ult % 5 == s:
            continue
        if nostro and l2 <= 3 and not (ult % 5 == SA and s < CUORI and not comp_forz):
            if l2 <= 2 or comp_forz:
                out.append(R(d, 0, 37, "%s: si torna nel fit trovato, contratto parziale." % nome_dich(d), {s: k}, sost=s))
        elif not nostro:
            if l2 == 2:
                out.append(R(d, lo(17), 37, "%s: otto atout in linea, si compete a livello di 2." % nome_dich(d), {s: k}, sost=s))
            elif l2 == 3:
                out.append(R(d, lo(19), 37, "%s: nove atout in linea, si compete a livello di 3." % nome_dich(d), {s: k + 1}, sost=s))
    if not comp_forz and nostro:
        # preferenza fra i due semi del compagno
        if ult % 5 < 4:
            for s in range(4):
                d = econ(s)
                if s != ult % 5 and comp.minimo[s] >= 4 and d // 5 + 1 <= 2:
                    out.append(R(d, 0, 37, "%s: preferenza per il primo seme del compagno." % nome_dich(d), {s: 2},
                                 extra=lambda m, n, s=s, u=ult % 5: n[s] + comp.minimo[s] > n[u] + comp.minimo[u]))
        for s in range(4):
            d = econ(s)
            if d // 5 + 1 <= 2 and s not in semi_avv and ult % 5 != s and comp.minimo[ult % 5 if ult % 5 < 4 else 0] < 6:
                out.append(R(d, 0, 37, "%s: seme almeno sesto, contratto parziale." % nome_dich(d), {s: 6},
                             extra=lambda m, n, u=ult % 5: u == SA or n[u] + comp.minimo[u] < 8))
        if econ(SA) == liv(1, SA):
            out.append(R(liv(1, SA), 6, 10, "1SA: nessun fit, mano minima e bilanciata.", bil=True, maxl={ult % 5: 3},
                         extra=ferm))
        out.append(R(PASSO, 0, 37, "Passo: il contratto va bene e mancano i punti per salire."))
        return out
    if not comp_forz:
        for s in range(4):
            d = econ(s)
            if s not in semi_avv and d // 5 + 1 <= 2 and io.lo >= 12:
                out.append(R(d, 14, 37, "%s: seme sesto e qualche punto in più, si compete." % nome_dich(d), {s: 6}))
        out.append(R(PASSO, 0, 37, "Passo: non conviene competere oltre."))
        return out
    # obbligati a parlare
    cand = []
    for s in range(4):
        if s in semi_avv:
            continue
        d = econ(s)
        cand.append((d, s))
    cand.sort()
    for d, s in cand:
        if comp.minimo[s] >= 5:
            out.append(R(d, 0, 37, "%s: preferenza per il seme del compagno." % nome_dich(d), {s: 3}))
    for d, s in cand:
        if d < liv(4, 0):
            out.append(R(d, 0, 37, "%s: il compagno ha forzato, si mostra il seme più lungo." % nome_dich(d),
                         {s: 5 if io.minimo[s] < 5 else 6}))
    out.append(R(econ(SA), 0, 37, "%s: il compagno ha forzato, mano senza altro da mostrare." % nome_dich(econ(SA)), extra=ferm))
    for d, s in cand:
        out.append(R(d, 0, 37, "%s: il compagno ha forzato, si dichiara il seme quarto più economico." % nome_dich(d), {s: 4}))
    if cand:
        out.append(R(cand[0][0], 0, 37, "%s: dichiarazione obbligata dalla forzante del compagno." % nome_dich(cand[0][0])))
    out.append(R(PASSO, 0, 37, "Passo."))
    return out


def _r_risposta_contro(semi_avv, ult):
    """Il compagno ha fatto un contro informativo e l'avversario e' passato."""
    R = Regola
    out = []

    def econ(s):
        d = (ult // 5) * 5 + s
        return d if d > ult else d + 5
    altri = [s for s in range(4) if s not in semi_avv]
    migliore = lambda n, s: (n[s], s) == max((n[x], x) for x in altri)
    ferm = lambda m, n: all(fermo(m, s) for s in semi_avv)
    for s in (PICCHE, CUORI):
        if s in altri:
            out.append(R(liv(4, s), 12, 37, "4%s: il compagno ha un'apertura, con 12 punti e un nobile si va a manche." % SIMB[s],
                         {s: 4}, extra=lambda m, n, s=s: migliore(n, s) or n[s] >= 5))
    out.append(R(liv(3, SA), 13, 37, "3SA: 13 o più punti e fermo nel seme avversario.", extra=ferm))
    for s in reversed(altri):
        d = econ(s) + 5
        if d // 5 + 1 <= 3:
            out.append(R(d, 9, 12, "%s: risposta a salto, 9-11 punti e almeno 4 carte." % nome_dich(d), {s: 4},
                         extra=lambda m, n, s=s: migliore(n, s)))
    if ult < liv(1, SA):
        out.append(R(liv(1, SA), 6, 10, "1SA: 6-10 punti con il fermo e senza nobile quarto.",
                     maxl={s: 3 for s in altri if s >= CUORI}, extra=ferm))
    if ult < liv(2, SA):
        out.append(R(liv(2, SA), 11, 12, "2SA: 11-12 punti con il fermo.", extra=ferm))
    for s in reversed(altri):
        d = econ(s)
        out.append(R(d, 0, 8 if d + 5 < liv(4, 0) else 11, "%s: risposta obbligata al contro del compagno nel seme più lungo, anche con zero punti." % nome_dich(d),
                     {s: 3}, extra=lambda m, n, s=s: migliore(n, s)))
    d = min(econ(s) for s in altri)
    out.append(R(d, 0, 37, "%s: risposta obbligata al contro del compagno." % nome_dich(d)))
    return out


def regole(asta, infos=None):
    """Elenco ordinato di regole legali per chi è di turno."""
    if infos is None:
        infos = analizza(asta)
    me = asta.turno()
    comp = (me + 2) % 4
    ult, chi, molt = asta.ultima()
    nn = len(asta.chiamate)
    nostre = [(i, c) for i, c in enumerate(asta.chiamate) if (asta.di_turno(i) - me) % 2 == 0 and c != PASSO]
    loro = [(i, c) for i, c in enumerate(asta.chiamate) if (asta.di_turno(i) - me) % 2 == 1 and c != PASSO]
    semi_avv = sorted({c % 5 for i, c in loro if c >= 0 and c % 5 != SA})
    mie = [c for i, c in nostre if asta.di_turno(i) == me]
    sue = [c for i, c in nostre if asta.di_turno(i) == comp]
    interf = bool(loro)
    pc = infos[comp]
    dx_passa = nn > 0 and asta.chiamate[-1] == PASSO
    comp_forz = pc.forzante and nn >= 2 and asta.chiamate[-1] == PASSO and asta.chiamate[-2] == (sue[-1] if sue else None)
    R = Regola

    def gen():
        g = _r_generale(asta, infos[me], pc, ult, chi, semi_avv, comp_forz, any(c >= 0 and c % 5 == SA for c in sue))
        for x in g:
            x.gen = True
        return g

    if ult is None:
        out = _r_apertura(nn == 3)
    elif not nostre:
        if len([1 for i, c in loro if c >= 0]) and ult // 5 + 1 <= 4:
            out = _r_intervento(asta, ult, semi_avv)
        else:
            out = [R(PASSO, 0, 37, "Passo: gli avversari sono già troppo in alto.")]
    elif len(sue) == 1 and not mie:
        a = sue[0]
        sis = pc.sistema
        if sis == "1sa" and not interf:
            out = _r_risposta_sa(1, None) + gen()
        elif sis == "2sa" and not interf:
            out = _r_risposta_sa(2, None) + gen()
        elif sis == "2f" and not interf:
            out = [R(liv(2, PICCHE), 8, 37, "2♠: almeno 5 carte e 8 o più punti di fronte all'apertura forte.", {PICCHE: 5}, forz=True),
                   R(liv(2, CUORI), 8, 37, "2♥: almeno 5 carte e 8 o più punti di fronte all'apertura forte.", {CUORI: 5}, forz=True),
                   R(liv(2, SA), 8, 37, "2SA: 8 o più punti senza un nobile quinto.", forz=True),
                   R(liv(2, QUADRI), 0, 37, "2♦: risposta di attesa, 0-7 punti. Il 2♣ non si può passare.", forz=True, sis="attesa")]
            out[3].hi = 7
        elif a == CONTRO and sis == "info" and dx_passa:
            out = _r_risposta_contro(semi_avv, ult)
        elif a >= 0 and a // 5 == 0 and a % 5 < 4 and pc.lo >= 12 and sis is None:
            out = _r_risposta_seme(a % 5, loro[-1][1] if (loro and loro[-1][1] >= 0) else None) + (gen() if interf else [])
            if not interf:
                out.append(R(liv(2, SA), 6, 37, "2SA: mano di ripiego."))
        elif a >= 0 and pc.hi <= 10 and pc.lo <= 6:     # sbarramento del compagno
            s, l = a % 5, a // 5 + 1
            out = []
            if s >= CUORI:
                out += [R(liv(4, s), 15, 37, "4%s: fit e apertura forte di fronte allo sbarramento, manche." % SIMB[s], {s: 2}),
                        R(liv(4, s), 6, 14, "4%s: con 4 atout si alza lo sbarramento." % SIMB[s], {s: 4})]
                if l == 2:
                    out.append(R(liv(3, s), 6, 14, "3%s: fit terzo, si prolunga lo sbarramento (non è un invito)." % SIMB[s], {s: 3}))
            elif l == 2:
                out.append(R(liv(3, s), 6, 14, "3%s: fit, si prolunga lo sbarramento." % SIMB[s], {s: 3}))
            out += [R(liv(3, SA), 17, 37, "3SA: 17 o più punti di fronte allo sbarramento.", bil=True,
                      extra=lambda m, n: all(fermo(m, x) for x in range(4) if x != s)),
                    R(PASSO, 0, 37, "Passo: il compagno ha una mano debole, non c'è manche.")]
        else:
            out = gen()
    elif not interf and len(mie) == 1 and len(sue) == 1 and mie[0] >= 0 and sue[0] >= 0 and asta.di_turno(nostre[0][0]) == me:
        a, r = mie[0], sue[0]
        sis = pc.sistema
        if sis == "stay":
            L = r // 5 + 1
            out = [R(liv(L, CUORI), 0, 37, "%d♥: ho 4 carte di cuori." % L, {CUORI: 4}, sis="risp"),
                   R(liv(L, PICCHE), 0, 37, "%d♠: ho 4 carte di picche, non di cuori." % L, {PICCHE: 4}, sis="risp"),
                   R(liv(L, QUADRI), 0, 37, "%d♦: nessun nobile quarto." % L, maxl={CUORI: 3, PICCHE: 3}, sis="risp")]
        elif sis in ("tr2", "tr3"):
            t = int(sis[2])
            out = [R(liv(r // 5 + 1, t), 0, 37, "%d%s: si completa il transfer, obbligatorio." % (r // 5 + 1, SIMB[t]), sis="trok")]
        elif infos[me].sistema == "2f":
            if r == liv(2, QUADRI):
                out = [R(liv(2, SA), 22, 24, "2SA dopo 2♣: mano bilanciata di 22-24 punti.", bil=True, sis="2sa")]
                out += [R(liv(2, s), 22, 37, "2%s: seme almeno quinto, mano forte." % SIMB[s], {s: 5}, forz=True,
                          extra=lambda m, n, s=s: n[s] == max(n)) for s in (PICCHE, CUORI)]
                out += [R(liv(3, s), 22, 37, "3%s: seme naturale, mano forte." % SIMB[s], {s: 5}, forz=True) for s in (QUADRI, FIORI)]
                out += [R(liv(3, SA), 25, 37, "3SA: mano bilanciata di 25 o più punti."),
                        R(liv(2, SA), 22, 37, "2SA: mano forte senza un seme quinto.", sis="2sa")]
            else:
                out = gen()
        elif infos[me].sistema in ("1sa", "2sa") and r in (liv(2, SA), liv(4, SA)):
            if r == liv(2, SA):
                out = [R(liv(3, SA), 16, 37, "3SA: con 16-17 punti si accetta l'invito."),
                       R(PASSO, 0, 15, "Passo: con il minimo (15) si rifiuta l'invito.")]
            else:
                mx = 17 if infos[me].sistema == "1sa" else 21
                out = [R(liv(6, SA), mx, 37, "6SA: con il massimo si accetta l'invito a slam."),
                       R(PASSO, 0, mx - 1, "Passo: senza il massimo si rifiuta l'invito.")]
        elif a // 5 == 0 and a % 5 < 4 and r % 5 != a % 5 and r % 5 != SA and pc.forzante:
            out = _r_ridichiarazione(a % 5, r % 5, r // 5 + 1) + gen()
        else:
            out = gen()
    elif interf and dx_passa and comp_forz and len(mie) == 1 and len(sue) == 1 and mie[0] < liv(1, SA) and mie[0] >= 0 \
            and infos[me].lo >= 12 and sue[0] >= 0 and sue[0] % 5 not in (SA, mie[0] % 5):
        ferma = lambda m, n: all(fermo(m, x) for x in semi_avv)
        out = [x for x in _r_ridichiarazione(mie[0] % 5, sue[0] % 5, sue[0] // 5 + 1) if x.d % 5 not in semi_avv]
        for x in out:
            if x.d % 5 == SA:
                x.extra = ferma
        out += gen()
    elif not interf and len(mie) == 1 and len(sue) == 2 and pc.sistema in ("risp", "trok") and mie[0] >= 0:
        L = mie[0] // 5 + 1
        forte = 0 if L == 2 else 4
        sfx = 10 if L == 2 else 4
        r2 = sue[1]
        if pc.sistema == "risp":
            out = []
            if r2 % 5 in (CUORI, PICCHE):
                s = r2 % 5
                out += [R(liv(6, s), 18, 37, "6%s: fit e punti da slam." % SIMB[s], {s: 4}, sost=s),
                        R(liv(4, s), sfx, 37, "4%s: trovato il fit 4-4, manche." % SIMB[s], {s: 4}, sost=s)]
                if L == 2:
                    out.append(R(liv(3, s), 0, 9, "3%s: trovato il fit, invito con 8-9 punti." % SIMB[s], {s: 4}, sost=s))
            out += [R(liv(6, SA), 18, 37, "6SA: niente fit, ma punti da slam."),
                    R(liv(3, SA), sfx, 17, "3SA: niente fit nobile, manche a senza."),
                    R(liv(2, SA), 0, 9, "2SA: niente fit nobile, invito con 8-9 punti."),
                    R(PASSO, 0, 37, "Passo.")]
        else:
            s = r2 % 5
            out = [R(liv(6, s), 17, 37, "6%s: seme sesto e punti da slam." % SIMB[s], {s: 6}),
                   R(liv(6, SA), 18, 37, "6SA: punti da slam."),
                   R(liv(4, s), 9 if L == 2 else 3, 17, "4%s: seme sesto, manche." % SIMB[s], {s: 6}),
                   R(liv(3, SA), sfx, 17, "3SA: 5 carte nel nobile, l'apertore corregge a 4%s con 3 carte." % SIMB[s], {s: 5}, sis="scelta")]
            if L == 2:
                out += [R(liv(3, s), 7, 8, "3%s: seme sesto, invito." % SIMB[s], {s: 6}),
                        R(liv(2, SA), 8, 9, "2SA: 5 carte nel nobile e 8-9 punti, invito.", {s: 5})]
            out.append(R(PASSO, 0, 37, "Passo: mano debole, il transfer ha trovato il contratto migliore."))
    elif not interf and pc.sistema == "scelta":
        s = max((x for x in (2, 3)), key=lambda x: pc.minimo[x])
        out = [R(liv(4, s), 0, 37, "4%s: con 3 carte nel seme del transfer il fit è 5-3." % SIMB[s], {s: 3}),
               R(PASSO, 0, 37, "Passo: solo 2 carte nel seme del compagno, si gioca 3SA.")]
    else:
        out = gen()
    return [r for r in out if asta.legale(r.d)]


def significato(rr, d, prima=None):
    """Quel che promette la dichiarazione d: la regola di sistema, se esiste,
    altrimenti l'unione delle regole generali con lo stesso nome."""
    v = [r for r in rr if r.d == d]
    if not v:
        return None
    if not v[0].gen or len(v) == 1:
        return v[0]
    u = copy.copy(v[0])
    u.lo, u.hi = min(r.lo for r in v), max(r.hi for r in v)
    u.lung = {s: min(r.lung.get(s, 0) for r in v) for s in range(4)}
    u.maxl = {s: max(r.maxl.get(s, 13) for r in v) for s in range(4)}
    u.bil = all(r.bil for r in v)
    u.forz = any(r.forz for r in v)
    if u.lo != v[0].lo:
        u.testo = v[-1].testo
    return u


def aggiorna(info, r, d, livello_ok=True):
    """Nuova Info dopo la dichiarazione d spiegata dalla regola r (o None)."""
    x = copy.copy(info)
    x.minimo, x.massimo = list(info.minimo), list(info.massimo)
    x.forzante = False
    if r is None:                      # dichiarazione fuori sistema: significato naturale minimo
        if d >= 0 and d % 5 < 4:
            x.minimo[d % 5] = max(x.minimo[d % 5], 4)
            x.lo = max(x.lo, min(6 + 2 * (d // 5), 14)) if x.hi > 10 else x.lo
        x.hi = max(x.hi, x.lo)
        return x
    lo, hi = max(x.lo, r.lo), min(x.hi, r.hi)
    x.lo, x.hi = (lo, hi) if lo <= hi else (r.lo, max(r.lo, r.hi))
    for s, m in r.lung.items():
        x.minimo[s] = max(x.minimo[s], m)
    for s, m in r.maxl.items():
        x.massimo[s] = min(x.massimo[s], m)
    if r.bil:
        x.bil = True
        x.minimo = [max(2, m) for m in x.minimo]
    x.forzante = r.forz
    if r.sis or d != PASSO:
        x.sistema = r.sis
    return x


_cache_analisi = {}


def analizza(asta, spiegazioni=None):
    """Ripercorre la licita e ricava le informazioni su ogni giocatore."""
    chiave = (asta.mazziere, tuple(asta.chiamate))
    pronta = _cache_analisi.get(chiave)
    if spiegazioni is None and pronta is not None:
        return pronta
    infos = [Info() for _ in range(4)]
    parz = Asta(asta.mazziere)
    for d in asta.chiamate:
        rr = regole(parz, infos)
        r = significato(rr, d, parz)
        t = parz.turno()
        if spiegazioni is not None:
            spiegazioni.append(r.testo if r else "%s: dichiarazione fuori dal sistema; di solito mostra lunghezza nel seme." % nome_dich(d))
        infos = list(infos)
        infos[t] = aggiorna(infos[t], r, d)
        parz = parz.piu(d)
    if len(_cache_analisi) > 400:
        _cache_analisi.clear()
    _cache_analisi[chiave] = infos
    return infos


def scegli_dichiarazione(asta, mano):
    """(dichiarazione, spiegazione) consigliata per la mano."""
    n, pt = lunghezze(mano), punti(mano)
    for r in regole(asta):
        if r.vale(mano, n, pt):
            return r.d, r.testo
    return PASSO, "Passo: nessuna dichiarazione adatta."


# ============================================================================
#  3. PUNTEGGIO (duplicato)
# ============================================================================
def punteggio(livello, seme, molt, zona, prese):
    """Punti per la linea del dichiarante. Restituisce (totale, dettaglio)."""
    serve = livello + 6
    det = []
    if prese >= serve:
        base = {0: 20, 1: 20, 2: 30, 3: 30, 4: 30}[seme] * livello + (10 if seme == SA else 0)
        base *= molt
        tot = base
        det.append(("Prese dichiarate", base))
        if base >= 100:
            b = 500 if zona else 300
            det.append(("Premio di manche" + (" in zona" if zona else " in prima"), b))
        else:
            b = 50
            det.append(("Premio di parziale", b))
        tot += b
        if livello == 6:
            b = 750 if zona else 500
            det.append(("Premio di piccolo slam", b))
            tot += b
        if livello == 7:
            b = 1500 if zona else 1000
            det.append(("Premio di grande slam", b))
            tot += b
        if molt > 1:
            b = 50 if molt == 2 else 100
            det.append(("Premio per contratto contrato", b))
            tot += b
        extra = prese - serve
        if extra:
            if molt == 1:
                b = extra * (20 if seme < 2 else 30)
            else:
                b = extra * (100 if molt == 2 else 200) * (2 if zona else 1)
            det.append(("Prese in più (%d)" % extra, b))
            tot += b
        return tot, det
    sotto = serve - prese
    if molt == 1:
        t = sotto * (100 if zona else 50)
    else:
        t = 0
        for i in range(1, sotto + 1):
            if zona:
                t += 200 if i == 1 else 300
            else:
                t += 100 if i == 1 else (200 if i <= 3 else 300)
        t *= molt // 2
    det.append(("Prese in meno (%d)" % sotto, -t))
    return -t, det


def zona_board(num):
    """Vulnerabilità e mazziere come nei board di torneo. -> (mazziere, NS, EO)"""
    maz = (num - 1) % 4
    v = [(0, 0), (1, 0), (0, 1), (1, 1), (1, 0), (0, 1), (1, 1), (0, 0),
         (0, 1), (1, 1), (0, 0), (1, 0), (1, 1), (0, 0), (1, 0), (0, 1)][(num - 1) % 16]
    return maz, bool(v[0]), bool(v[1])


# ============================================================================
#  4. GIOCO DELLA CARTA
# ============================================================================
def vincitore(presa, atout):
    """presa = lista di (posto, carta). Restituisce il posto vincente."""
    vp, vc = presa[0]
    for p, c in presa[1:]:
        if c // 13 == vc // 13:
            if c > vc:
                vp, vc = p, c
        elif c // 13 == atout:
            vp, vc = p, c
    return vp


def carte_legali(mano, presa):
    if presa:
        s = presa[0][1] // 13
        ok = [c for c in mano if c // 13 == s]
        if ok:
            return ok
    return list(mano)


class Mano:
    """Stato completo di una smazzata: licita, gioco, risultato."""

    def __init__(self, mani, mazziere=0, zona_ns=False, zona_eo=False, numero=1):
        self.originali = [sorted(m, reverse=True) for m in mani]
        self.mani = [list(m) for m in self.originali]
        self.numero = numero
        self.zona = (zona_ns, zona_eo)
        self.asta = Asta(mazziere)
        self.fase = "licita"        # licita, gioco, fine
        self.contratto = None
        self.presa = []
        self.prese = []             # [(vincitore, [(posto, carta)...])]
        self.vinte = [0, 0]         # NS, EO
        self.turno = mazziere
        self.vuoti = [set() for _ in range(4)]
        self.ritirata = False

    # --- licita
    def dichiara(self, d):
        assert self.fase == "licita" and self.asta.legale(d)
        self.asta.chiamate.append(d)
        self.turno = self.asta.turno()
        if self.asta.finita():
            self.contratto = self.asta.contratto()
            if self.contratto is None:
                self.fase = "fine"
            else:
                self.fase = "gioco"
                self.turno = (self.contratto["dichiarante"] + 1) % 4

    @property
    def atout(self):
        return self.contratto["seme"] if self.contratto else SA

    @property
    def dichiarante(self):
        return self.contratto["dichiarante"]

    @property
    def morto(self):
        return (self.dichiarante + 2) % 4

    def morto_visibile(self):
        return self.fase != "licita" and self.contratto is not None and (self.prese or self.presa)

    def controllore(self, posto):
        """Chi decide la carta di 'posto' (il dichiarante gioca anche per il morto)."""
        if self.fase == "gioco" and posto == self.morto:
            return self.dichiarante
        return posto

    def umano(self, posto):
        """L'umano (Sud) gioca Sud e, se la sua linea ha il contratto, anche Nord."""
        if self.fase == "licita":
            return posto == SUD
        if self.dichiarante % 2 == 0:
            return posto % 2 == 0
        return posto == SUD

    def legali(self):
        return carte_legali(self.mani[self.turno], self.presa)

    def gioca(self, c):
        """Gioca la carta per il posto di turno. True se la presa e' completa."""
        p = self.turno
        assert self.fase == "gioco" and c in self.legali()
        if self.presa and c // 13 != self.presa[0][1] // 13:
            self.vuoti[p].add(self.presa[0][1] // 13)
        self.mani[p].remove(c)
        self.presa.append((p, c))
        if len(self.presa) == 4:
            v = vincitore(self.presa, self.atout)
            self.prese.append((v, self.presa))
            self.vinte[v % 2] += 1
            self.presa = []
            self.turno = v
            if len(self.prese) == 13:
                self.fase = "fine"
            return True
        self.turno = (p + 1) % 4
        return False

    def prese_dichiarante(self):
        return self.vinte[self.dichiarante % 2]

    def risultato(self):
        """(punti NS, dettaglio, prese del dichiarante)"""
        if self.contratto is None:
            return 0, [("Tutti passano", 0)], 0
        k = self.contratto
        pr = self.prese_dichiarante()
        tot, det = punteggio(k["livello"], k["seme"], k["molt"], self.zona[k["dichiarante"] % 2], pr)
        return (tot if k["dichiarante"] % 2 == 0 else -tot), det, pr

    def giocate(self):
        s = set()
        for _, t in self.prese:
            s.update(c for _, c in t)
        s.update(c for _, c in self.presa)
        return s


def nome_contratto(k):
    if not k:
        return "Tutti passano"
    return "%d%s%s" % (k["livello"], SIMB[k["seme"]], {1: "", 2: " contrato", 4: " surcontrato"}[k["molt"]])


# --- simulazione veloce ------------------------------------------------------
def _attacco_standard(mano, atout, semi_comp, semi_avv):
    """Carta d'attacco secondo le regole insegnate ai principianti."""
    per = [[c for c in sorted(mano, reverse=True) if c // 13 == s] for s in range(4)]

    def da_seme(v, contro_sa):
        r = [c % 13 for c in v]
        if len(v) >= 3 and r[0] >= 9 and r[0] - r[1] == 1 and (r[1] - r[2] <= 2 or not contro_sa):
            return v[0], "testa di sequenza: si attacca con la più alta di onori in fila"
        if len(v) == 2:
            return v[0], "doubleton: si attacca con la carta più alta"
        if len(v) == 1:
            return v[0], "singolo: si spera di tagliare al giro successivo"
        if r[0] == 12 and not contro_sa:
            return v[0], "l'Asso: contro un contratto ad atout non si attacca sotto Asso"
        if len(v) >= 4:
            return v[3], "la quarta migliore del seme lungo"
        return (v[-1], "la più bassa da tre carte con un onore") if r[0] >= 9 else (v[0], "la più alta da tre scartine")
    contro_sa = atout == SA
    # seme del compagno
    for s in semi_comp:
        if s != atout and per[s]:
            c, t = da_seme(per[s], contro_sa)
            return c, "Attacco nel seme dichiarato dal compagno, " + t + "."
    best = None
    for s in range(4):
        v = per[s]
        if s == atout or not v:
            continue
        r = [c % 13 for c in v]
        voto = 0.0
        seq = len(v) >= 3 and r[0] >= 9 and r[0] - r[1] == 1
        if contro_sa:
            voto = len(v) * 2 + sum(max(0, x - 8) for x in r) * 0.5 + (3 if seq else 0)
        else:
            voto = (6 if seq else 0) + (5 if seq and r[0] - r[2] == 2 else 0)
            if r[:2] == [12, 11]:
                voto = 12
            elif len(v) == 1:
                voto = 7 if r[0] < 10 and any(c // 13 == atout for c in mano) else 1
            elif not seq:
                voto = 2 + (2 if r[0] < 9 else 0) + len(v) * 0.4 - (4 if r[0] == 12 else 0) - (2 if r[0] == 11 else 0)
        if s in semi_avv:
            voto -= 4
        if best is None or voto > best[0]:
            best = (voto, s)
    if best is None:
        return min(mano), "Hai solo atout: si attacca con una piccola."
    c, t = da_seme(per[best[1]], contro_sa)
    return c, "Attacco a %s, %s." % (NOMI_SEMI[best[1]], t)


def _euristica(mani, p, presa, atout, dich_side, fuori):
    """Scelta rapida usata nelle simulazioni (mani = insiemi campionati)."""
    mano = mani[p]
    if presa:
        s = presa[0][1] // 13
        ok = [c for c in mano if c // 13 == s]
        # vincente attuale
        vp, vc = presa[0]
        for q, c in presa[1:]:
            if c // 13 == vc // 13:
                if c > vc:
                    vp, vc = q, c
            elif c // 13 == atout:
                vp, vc = q, c
        comp_vince = (vp - p) % 2 == 0
        pos = len(presa)
        if ok:
            if len(ok) == 1:
                return ok[0]
            basso = min(ok)
            if vc // 13 != s:
                return basso
            sopra = [c for c in ok if c > vc]
            if not sopra:
                return basso
            if pos == 3:
                return basso if comp_vince else min(sopra)
            alto = max(ok)
            resto = 0
            for q in range(p + 1, p + 4 - pos):
                for c in mani[q % 4]:
                    if c // 13 == s and c > resto:
                        resto = c
            if comp_vince and (vc > resto or alto < resto):
                return basso
            if comp_vince and alto - vc <= 1:
                return basso
            vinc = [c for c in sopra if c > resto]
            if vinc:
                if pos == 1 and len(vinc) == 1 and len(ok) > 2 and vinc[0] % 13 == 12 and (len(mani[p]) & 1):
                    return basso
                return min(vinc)
            if pos == 2:
                return min(sopra) if min(sopra) > resto else max(sopra)
            return basso
        if atout < 4:
            at = [c for c in mano if c // 13 == atout]
            if at and not (comp_vince and (pos == 3 or vc % 13 >= 10 or vc // 13 == atout)):
                if vc // 13 == atout:
                    sup = [c for c in at if c > vc]
                    if sup:
                        return min(sup)
                else:
                    return min(at)
        else:
            at = ()
        # scarto: dal seme piu' lungo la piu' bassa, evitando le vincenti
        cand = [c for c in mano if c // 13 != atout] or mano
        n = [0] * 4
        for c in cand:
            n[c // 13] += 1
        return min(cand, key=lambda c: (c % 13) * 2 - n[c // 13])
    # attacco nella presa
    if len(mano) == 1:
        return mano[0]
    massimi = [-1] * 4
    for q in range(4):
        if q != p:
            for c in mani[q]:
                if c > massimi[c // 13]:
                    massimi[c // 13] = c
    avv = mani[(p + 1) % 4] + mani[(p + 3) % 4]
    comp = mani[(p + 2) % 4]
    avv_max = [-1] * 4
    avv_n = [0] * 4
    for c in avv:
        s = c // 13
        avv_n[s] += 1
        if c > avv_max[s]:
            avv_max[s] = c
    if atout < 4 and avv_n[atout] and p % 2 == dich_side:
        at = [c for c in mano if c // 13 == atout]
        if at and len(at) + sum(1 for c in comp if c // 13 == atout) > avv_n[atout]:
            m = max(at)
            if m > avv_max[atout]:
                return m
            cm = max([c for c in comp if c // 13 == atout] or [-1])
            if cm > avv_max[atout]:
                return min(at)
            return m if m % 13 >= 9 else min(at)
    best, bv = None, -99
    per = {}
    for c in mano:
        per.setdefault(c // 13, []).append(c)
    for s, v in per.items():
        mx, mn = max(v), min(v)
        if s == atout:
            val = -1
            c = mn
        elif mx > avv_max[s]:
            val = 6 + len(v) * 0.3 - (3 if atout < 4 and avv_n[s] < 3 and avv_n[atout if atout < 4 else 0] else 0)
            c = mx
        else:
            c2 = [c for c in comp if c // 13 == s]
            if c2 and max(c2) > avv_max[s]:
                val, c = 5, mn
            else:
                val = len(v) + (1.5 if c2 and max(c2) % 13 >= 10 else 0) - (1.5 if mx % 13 >= 11 else 0)
                val *= 0.5
                c = mn
                if len(v) >= 3 and mx % 13 >= 9 and (mx - 1) in v:
                    c = mx
                    val += 1
        if val > bv:
            best, bv = c, val
    return best


def _simula(mani, turno, presa, atout, dich_side):
    """Gioca fino in fondo con l'euristica; prese della linea NS."""
    mani = [list(m) for m in mani]
    presa = list(presa)
    ns = 0
    while True:
        while len(presa) < 4:
            m = mani[turno]
            if not m:
                return ns
            c = _euristica(mani, turno, presa, atout, dich_side, None)
            m.remove(c)
            presa.append((turno, c))
            turno = (turno + 1) % 4
        turno = vincitore(presa, atout)
        if turno % 2 == 0:
            ns += 1
        presa = []


def _risolvi(mani, turno, presa, atout, memo):
    """Soluzione esatta a carte viste (finali corti). Prese NS da qui in poi."""
    if not presa:
        if not mani[turno]:
            return 0
        chiave = (turno, tuple(mani))
        v = memo.get(chiave)
        if v is not None:
            return v
    m = mani[turno]
    if presa:
        s = presa[0][1] // 13
        ok = [c for c in m if c // 13 == s] or m
    else:
        ok = m
    maxi = turno % 2 == 0
    best = -1 if maxi else 99
    prec = None
    for c in sorted(ok, reverse=True):
        if prec is not None and prec - c == 1 and prec // 13 == c // 13:
            prec = c
            continue
        prec = c
        nm = list(mani)
        nm[turno] = tuple(x for x in m if x != c)
        np = presa + ((turno, c),)
        if len(np) == 4:
            w = vincitore(np, atout)
            r = (1 if w % 2 == 0 else 0) + _risolvi(nm, w, (), atout, memo)
        else:
            r = _risolvi(nm, (turno + 1) % 4, np, atout, memo)
        if maxi:
            if r > best:
                best = r
        elif r < best:
            best = r
    if not presa:
        memo[chiave] = best
    return best


def _campione(g, vede, infos, rng):
    """Una distribuzione delle carte coperte compatibile con cio' che si sa."""
    ignoti = [q for q in range(4) if q not in vede]
    note = set(g.giocate())
    for q in vede:
        note.update(g.mani[q])
    resto = [c for c in range(52) if c not in note]
    serve = {q: len(g.mani[q]) for q in ignoti}
    giocate_da = {q: [] for q in ignoti}
    for t in [t for _, t in g.prese] + [g.presa]:
        for q, c in t:
            if q in giocate_da:
                giocate_da[q].append(c)
    migliore, voto = None, 1e9
    for _ in range(10):
        rng.shuffle(resto)
        ass = {q: [] for q in ignoti}
        ok = True
        # prima le carte con meno destinazioni possibili
        for c in sorted(resto, key=lambda c: sum(1 for q in ignoti if c // 13 not in g.vuoti[q])):
            cand = [q for q in ignoti if c // 13 not in g.vuoti[q] and len(ass[q]) < serve[q]]
            if not cand:
                ok = False
                break
            if len(cand) == 1:
                q = cand[0]
            else:
                pesi = [serve[q] - len(ass[q]) for q in cand]
                q = rng.choices(cand, pesi)[0]
            ass[q].append(c)
        if not ok:
            continue
        pen = 0
        for q in ignoti:
            tot = ass[q] + giocate_da[q]
            i = infos[q]
            pt = punti(tot)
            pen += max(0, i.lo - pt) + max(0, pt - i.hi)
            n = lunghezze(tot)
            for s in range(4):
                pen += 2 * max(0, i.minimo[s] - n[s]) + max(0, n[s] - i.massimo[s])
        if pen < voto:
            migliore, voto = ass, pen
            if pen == 0:
                break
    if migliore is None:            # vincoli troppo stretti: distribuzione qualsiasi
        rng.shuffle(resto)
        migliore, i = {}, 0
        for q in ignoti:
            migliore[q] = resto[i:i + serve[q]]
            i += serve[q]
    return [list(g.mani[q]) if q in vede else migliore[q] for q in range(4)]


def scegli_carta(g, tempo=0.5, rng=None, spiega=False):
    """(carta, spiegazione). Usa solo le carte che il giocatore può vedere."""
    rng = rng or random
    p = g.turno
    capo = g.controllore(p)
    legali = g.legali()
    if not g.prese and not g.presa:          # attacco iniziale
        inf = analizza(g.asta)
        sc = [s for s in range(3, -1, -1) if inf[(p + 2) % 4].minimo[s] >= 5]
        sa_ = [s for s in range(4) if max(inf[(p + 1) % 4].minimo[s], inf[(p + 3) % 4].minimo[s]) >= 4]
        return _attacco_standard(g.mani[p], g.atout, sc, sa_)
    if len(legali) == 1:
        return legali[0], "È l'unica carta che puoi giocare."
    vede = {capo}
    if g.morto_visibile():
        vede.add(g.morto)
    infos = analizza(g.asta)
    note = g.giocate()
    # carte equivalenti: ne basta una per gruppo
    cand, prec = [], None
    for c in sorted(legali, reverse=True):
        if prec is not None and c // 13 == prec // 13:
            if all((x in note or x in g.mani[p]) for x in range(c + 1, prec)):
                cand[-1] = c
                prec = c
                continue
        cand.append(c)
        prec = c
    if len(cand) == 1:
        return cand[0], _motivo(g, cand[0])
    tot = {c: 0.0 for c in cand}
    seg = 1 if p % 2 == 0 else -1
    fine = time.time() + tempo
    giri = 0
    restano = len(g.mani[p])
    esatto = restano <= 4
    while giri < 100 and (giri < 4 or time.time() < fine):
        w = _campione(g, vede, infos, rng)
        memo = {}
        for c in cand:
            m2 = [list(x) for x in w]
            m2[p].remove(c)
            pr = g.presa + [(p, c)]
            base = 0
            if len(pr) == 4:
                t = vincitore(pr, g.atout)
                base = 1 if t % 2 == 0 else 0
                pr = []
            else:
                t = (p + 1) % 4
            if esatto:
                r = _risolvi([tuple(sorted(x)) for x in m2], t, tuple(pr), g.atout, memo)
            else:
                r = _simula(m2, t, pr, g.atout, g.dichiarante % 2)
            tot[c] += seg * (base + r)
        giri += 1
    # a parita' (quasi) di prese, si preferisce la carta piu' bassa
    best = max(cand, key=lambda c: (round(tot[c] / giri, 1 if not esatto else 2), -(c % 13)))
    return best, _motivo(g, best)


def _motivo(g, c):
    """Spiegazione didattica di una carta consigliata."""
    p, pr, at = g.turno, g.presa, g.atout
    s = c // 13
    nome = nome_carta_estesa(c)
    if not pr:
        alte = [x for x in range(c + 1, (s + 1) * 13) if x not in g.giocate() and x not in g.mani[p]]
        if g.morto_visibile() and g.controllore(p) == g.dichiarante:
            altra = g.mani[(p + 2) % 4]
            alte_av = [x for x in alte if x not in altra]
        else:
            alte_av = alte
        if s == at and p % 2 == g.dichiarante % 2:
            return "%s: si battono le atout per toglierle agli avversari." % nome
        if not alte_av and not alte:
            return "%s: è una vincente, la più alta rimasta nel seme." % nome
        if not alte_av:
            return "%s: si gioca verso la carta vincente che hai dall'altra parte." % nome
        if p % 2 == g.dichiarante % 2:
            return "%s: si muove questo seme per affrancare prese o giocare verso un onore." % nome
        return "%s: ritorno più promettente per la difesa." % nome
    seme = pr[0][1] // 13
    prova = pr + [(p, c)]
    vince = vincitore(prova, at) == p
    comp = vincitore(pr, at) % 2 == p % 2
    if s != seme:
        if s == at:
            return "%s: non hai %s e tagli." % (nome, NOMI_SEMI[seme]) if vince else "%s: carta bassa di atout." % nome
        return "%s: scarto di una carta che non serve%s." % (nome, ", la presa è già del compagno" if comp else "")
    if len(pr) == 3:
        if vince:
            return "%s: ultimo di mano, vinci con la carta più bassa che basta." % nome
        return "%s: %s" % (nome, "la presa è già della tua linea, risparmia le alte." if comp else "non puoi vincere, gioca la più piccola.")
    if len(pr) == 1:
        return "%s: %s" % (nome, "conviene prendere subito." if vince and c % 13 >= 10 else "secondo di mano, di solito si gioca piccola.")
    return "%s: %s" % (nome, "terzo di mano, si gioca alto per vincere o forzare un onore." if vince else
                       "la presa è già del compagno o non si può superare: carta bassa.")


# ============================================================================
#  5. LEZIONI
#  Ogni pagina e' una lista di blocchi:
#   ("t", testo)  paragrafo      ("h", titolo)   sottotitolo
#   ("m", mano, didascalia)      mano illustrata (picche.cuori.quadri.fiori)
#   ("p", [(posto, carta)], atout, didascalia)   una presa
#   ("l", [voci]) elenco         ("tab", [righe]) tabella
# ============================================================================
LEZIONI = [
    ("1. Il gioco in cinque minuti", [
        ("t", "Il bridge si gioca in quattro, due contro due. I compagni siedono di fronte: Nord con Sud, Est con Ovest. Si usano 52 carte, 13 a testa. In questo programma tu sei sempre Sud."),
        ("h", "Una smazzata ha due fasi"),
        ("l", ["La licita: a turno, in senso orario, si dichiara quante prese la propria linea pensa di fare e con quale atout. L'ultima dichiarazione diventa il contratto.",
               "Il gioco: si giocano 13 prese. Chi ha vinto il contratto prova a mantenerlo, gli altri due provano a batterlo."]),
        ("h", "Come si vince una presa"),
        ("t", "Ognuno gioca una carta. Bisogna rispondere al seme della prima carta, se lo si ha. Vince la carta più alta di quel seme, a meno che qualcuno abbia giocato una atout. L'ordine è Asso, Re, Dama, Fante, 10, fino al 2. Sulle carte trovi A, K, Q, J."),
        ("p", [(3, "♥6"), (0, "♥K"), (1, "♥3"), (2, "♥2")], SA, "A senza atout: Ovest attacca cuori, vince Nord con il Re."),
        ("p", [(3, "♥A"), (0, "♥4"), (1, "♥9"), (2, "♠2")], PICCHE, "Atout picche: Sud non ha cuori e taglia con il 2 di picche. Vince Sud."),
        ("t", "Chi vince la presa gioca la prima carta della presa seguente."),
    ]),
    ("2. Il contratto e il morto", [
        ("t", "Una dichiarazione è fatta di un numero da 1 a 7 e di un seme (o senza atout, SA). Il numero indica le prese oltre le prime sei: 1 significa 7 prese, 4 significa 10 prese, 7 significa tutte e 13."),
        ("tab", [("Dichiarazione", "Prese da fare"), ("1♣", "7"), ("2♥", "8"), ("3SA", "9"), ("4♠", "10"), ("6♦", "12 (piccolo slam)"), ("7SA", "13 (grande slam)")]),
        ("h", "L'ordine dei semi"),
        ("t", "Ogni dichiarazione deve superare la precedente. A parità di numero l'ordine è ♣, ♦, ♥, ♠, SA. Dopo 1♥ puoi dire 1♠, ma per le fiori devi salire a 2♣."),
        ("h", "Passo, contro, surcontro"),
        ("l", ["Passo: non aggiungi nulla. Tre passo di fila chiudono la licita.",
               "Contro: sul contratto di un avversario, aumenta premi e penalità. Spesso però è un messaggio al compagno.",
               "Surcontro: risponde al contro e aumenta ancora la posta."]),
        ("h", "Dichiarante e morto"),
        ("t", "Il dichiarante è chi, nella linea vincente, ha nominato per primo il seme del contratto. L'avversario alla sua sinistra gioca la prima carta, l'attacco. Poi il compagno del dichiarante scopre le sue carte sul tavolo: è il morto. Il dichiarante gioca le proprie carte e quelle del morto."),
        ("t", "Nel programma, quando il contratto è della tua linea giochi tu sia Sud sia Nord."),
    ]),
    ("3. Valutare la mano", [
        ("t", "Prima di dichiarare si conta la forza della mano in punti onori."),
        ("tab", [("Carta", "Punti"), ("Asso", "4"), ("Re", "3"), ("Dama", "2"), ("Fante", "1")]),
        ("t", "Nel mazzo ci sono 40 punti, quindi una mano media ne ha 10."),
        ("m", "AK52.QJ4.K73.J62", "4+3 a picche, 2+1 a cuori, 3 a quadri, 1 a fiori: 14 punti."),
        ("h", "La distribuzione"),
        ("t", "Conta anche la forma. Una mano è bilanciata se non ha vuoti né singoli e ha al massimo un doubleton: 4-3-3-3, 4-4-3-2 oppure 5-3-3-2. Le altre sono sbilanciate."),
        ("l", ["Vuoto: nessuna carta in un seme.", "Singolo: una sola carta.", "Doubleton: due carte."]),
        ("h", "Il fit e i punti di sostegno"),
        ("t", "Avete un fit quando tra te e il compagno ci sono almeno 8 carte nello stesso seme. Con il fit le mani corte valgono di più, perché puoi tagliare. Con 3 atout aggiungi 1 punto per un doubleton, 2 per un singolo, 3 per un vuoto. Con 4 o più atout aggiungi 1, 3 e 5."),
        ("h", "Quanti punti servono in due"),
        ("tab", [("Obiettivo", "Punti in linea"), ("Manche a 3SA, 4♥, 4♠", "circa 25"), ("Manche a 5♣, 5♦", "circa 28"), ("Piccolo slam", "circa 33"), ("Grande slam", "circa 37")]),
    ]),
    ("4. Aprire la licita", [
        ("t", "Apre chi fa la prima dichiarazione diversa da passo. Il sistema del programma è naturale con quinta nobile, uno dei più diffusi. I nobili sono cuori e picche, i minori fiori e quadri."),
        ("tab", [("Apertura", "Che cosa mostra"),
                 ("1♣ / 1♦", "12-21 punti, nessun nobile quinto, almeno 3 carte"),
                 ("1♥ / 1♠", "12-21 punti, almeno 5 carte nel seme"),
                 ("1SA", "15-17 punti, mano bilanciata"),
                 ("2♣", "22 o più punti, mano forte qualsiasi"),
                 ("2♦ / 2♥ / 2♠", "6-10 punti e 6 carte nel seme"),
                 ("2SA", "20-21 punti, mano bilanciata"),
                 ("3 a seme", "6-10 punti e almeno 7 carte")]),
        ("h", "Quale seme scegliere"),
        ("l", ["Il più lungo. Con due semi quinti o sesti uguali, il più alto.",
               "Senza semi quinti apri nel minore più lungo.",
               "Con 4 quadri e 4 fiori apri 1♦. Con 3 e 3 apri 1♣."]),
        ("m", "KQJ84.A5.K92.Q73", "15 punti e picche quinte: 1♠. Con un nobile quinto qui non si apre 1SA."),
        ("m", "KQ4.AJ52.K92.Q73", "15 punti, bilanciata, nessun nobile quinto: 1SA."),
        ("m", "AQ74.KJ62.83.K95", "13 punti, nobili solo quarti. Fiori 3, quadri 2: 1♣."),
        ("m", "4.KQJ962.J83.952", "7 punti e cuori seste: 2♥, sottoapertura."),
    ]),
    ("5. Rispondere al compagno", [
        ("t", "Il compagno ha aperto a livello di 1 a seme. Con 0-5 punti passi. Con 6 o più punti rispondi, perché l'apertore può averne fino a 21."),
        ("h", "Se ha aperto in un nobile e hai almeno 3 carte"),
        ("tab", [("Punti di sostegno", "Risposta a 1♥"), ("6-9", "2♥"), ("10-12", "3♥, invito"), ("13-15", "4♥, manche")]),
        ("m", "K72.Q95.A8743.62", "Su 1♥: 9 punti onori più 1 per il doubleton, 10 punti di sostegno: 3♥."),
        ("h", "Se non hai il fit"),
        ("l", ["Seme nuovo a livello di 1: almeno 4 carte e 6 o più punti. L'apertore deve parlare ancora.",
               "Seme nuovo a livello di 2: almeno 4 carte e 11 o più punti.",
               "1SA: 6-10 punti. 2SA: 11-12. 3SA: da 13."]),
        ("m", "KJ84.72.Q963.K85", "Su 1♥: 9 punti, due sole cuori e 4 picche: 1♠."),
        ("h", "Con due semi da mostrare"),
        ("t", "Mostra prima il più lungo. Con due quarte parti dalla più economica, con due quinte dalla più alta."),
    ]),
    ("6. Stayman e transfer", [
        ("t", "Quando il compagno apre 1SA conosci bene la sua mano: 15-17 punti, bilanciata. Decidi tu dove arrivare. Due dichiarazioni convenzionali aiutano a trovare il fit nobile."),
        ("h", "Stayman: 2♣"),
        ("t", "Con 8 o più punti e un nobile quarto rispondi 2♣. Non parla delle fiori: chiede se l'apertore ha un nobile quarto."),
        ("tab", [("Risposta dell'apertore", "Significato"), ("2♦", "nessun nobile quarto"), ("2♥", "4 cuori, forse anche 4 picche"), ("2♠", "4 picche, non 4 cuori")]),
        ("h", "Transfer: 2♦ e 2♥"),
        ("t", "Con almeno 5 carte in un nobile dichiari il seme sotto: 2♦ mostra le cuori, 2♥ mostra le picche. L'apertore completa. Così la mano forte resta coperta e puoi fermarti a 2 anche con zero punti."),
        ("m", "QJ8652.74.93.852", "Su 1SA: 3 punti e 6 picche. Rispondi 2♥ e passi sul 2♠ dell'apertore."),
        ("h", "Senza nobili"),
        ("l", ["0-7 punti: passo.", "8-9 punti: 2SA, invito.", "10-15 punti: 3SA."]),
    ]),
    ("7. Quando aprono gli avversari", [
        ("h", "L'intervento a seme"),
        ("t", "Con un buon seme almeno quinto puoi intervenire: 8-16 punti a livello di 1, almeno 11 a livello di 2. Bastano meno punti che per aprire a livello di 1, ma il seme deve essere solido."),
        ("m", "AQJ95.K4.852.973", "Su 1♦ avversario: 10 punti e belle picche: 1♠."),
        ("h", "Il contro informativo"),
        ("t", "Contro su un'apertura avversaria non vuole punire. Dice: ho un'apertura, poche carte nel loro seme e almeno 3 carte negli altri, scegli tu. Il compagno risponde anche con zero punti."),
        ("m", "KJ74.4.AQ83.KT62", "Su 1♥ avversario: 13 punti e singolo di cuori: contro."),
        ("h", "Intervento a 1SA"),
        ("t", "Mostra 15-18 punti, mano bilanciata e un fermo, cioè una carta che arresta il loro seme: l'Asso, il Re secondo, la Dama terza."),
        ("h", "Difendersi dagli sbarramenti"),
        ("t", "Un'apertura a 2 o a 3 serve a togliervi spazio. Contate i punti con calma: contro resta informativo, un seme dichiarato mostra una mano vera."),
    ]),
    ("8. Giocare da dichiarante", [
        ("t", "Appena scende il morto, fermati e fai un piano. A senza atout conta le vincenti, le prese che puoi fare subito. Ad atout conta le perdenti della mano lunga in atout."),
        ("h", "Quattro modi per creare prese"),
        ("l", ["Affrancamento di onori: con KQJ giochi il Re per far cadere l'Asso, poi Dama e Fante sono vincenti.",
               "Affrancamento di lunga: con 8 carte in linea, dopo qualche giro le piccole restano buone.",
               "Impasse: con AQ si gioca verso la forchetta e si mette la Dama, sperando che il Re sia prima.",
               "Taglio: si usa una atout della mano corta in atout su un seme in cui è finita."]),
        ("h", "Battere le atout"),
        ("t", "Di regola il dichiarante toglie subito le atout agli avversari, così non tagliano le sue vincenti. Si aspetta solo se le atout del morto servono prima per tagliare."),
        ("h", "I collegamenti"),
        ("t", "Per giocare dal lato giusto servono ingressi. Incassa prima gli onori della mano corta: con K2 di fronte ad AQJ5 si gioca prima il Re."),
        ("h", "Lasciare passare"),
        ("t", "A senza, se hai un solo fermo nel seme d'attacco, spesso conviene non prendere al primo giro. Chi ha la corta resta senza carte del seme e non può più tornare lì."),
    ]),
    ("9. Giocare in difesa", [
        ("h", "L'attacco a senza atout"),
        ("t", "Attacca nel seme più lungo. Con una sequenza di onori parti dalla testa: da KQJ5 si gioca il Re. Altrimenti gioca la quarta carta dall'alto: da K9742 si gioca il 4."),
        ("h", "L'attacco ad atout"),
        ("l", ["La testa di una sequenza: ottimo e sicuro.", "Un singolo, per tagliare dopo.", "Il seme dichiarato dal compagno.",
               "Mai una piccola sotto Asso: si rischia di non fare più quella presa."]),
        ("h", "Tre regole da ricordare"),
        ("l", ["Secondo di mano gioca piccolo.", "Terzo di mano gioca alto, ma con carte equivalenti usa la più bassa.", "Copri un onore con un onore, se può promuovere una carta a te o al compagno."]),
        ("p", [(3, "♠4"), (0, "♠7"), (1, "♠Q"), (2, "♠A")], SA, "Est, terzo di mano, mette la Dama e costringe Sud a spendere l'Asso."),
        ("h", "Pensa al contratto"),
        ("t", "Conta le prese che servono per battere il contratto. Contro 4♠ ne servono quattro: cerca da dove possono arrivare."),
    ]),
    ("10. Segnare i punti", [
        ("t", "Si contano solo le prese oltre la sesta."),
        ("tab", [("Contratto", "Ogni presa"), ("♣ e ♦", "20"), ("♥ e ♠", "30"), ("Senza atout", "40 la prima, 30 le altre")]),
        ("t", "Se le prese dichiarate valgono almeno 100 punti il contratto è una manche. Per questo si cercano 3SA, 4♥, 4♠, 5♣ e 5♦."),
        ("h", "I premi"),
        ("tab", [("Premio", "In prima", "In zona"), ("Parziale", "50", "50"), ("Manche", "300", "500"), ("Piccolo slam, oltre alla manche", "500", "750"), ("Grande slam, oltre alla manche", "1000", "1500")]),
        ("t", "Zona e prima indicano la vulnerabilità, che cambia a ogni smazzata. In zona premi e penalità sono più alti."),
        ("h", "Se il contratto cade"),
        ("t", "Ogni presa mancante vale 50 punti per gli avversari in prima e 100 in zona. Con il contro le penalità crescono: in prima 100, 300, 500; in zona 200, 500, 800."),
        ("h", "Due esempi"),
        ("l", ["4♠ in prima con 10 prese: 4 x 30 = 120, più 300 di manche: 420.", "2♥ con 9 prese: 60, più 50 di parziale, più 30 per la presa in più: 140."]),
    ]),
]

GLOSSARIO = [
    ("Affrancare", "Rendere vincenti delle carte facendo cadere quelle più alte degli avversari."),
    ("Apertura", "La prima dichiarazione diversa da passo."),
    ("Atout", "Il seme del contratto. Una atout batte qualsiasi carta degli altri semi."),
    ("Attacco", "La prima carta della smazzata, giocata dall'avversario a sinistra del dichiarante."),
    ("Bilanciata", "Mano senza vuoti né singoli e con al massimo un doubleton."),
    ("Contratto", "L'impegno finale della licita: numero di prese e atout."),
    ("Contro", "Dichiarazione che aumenta la posta. Sulle aperture avversarie è di solito informativo."),
    ("Dichiarante", "Chi gioca il contratto muovendo le proprie carte e quelle del morto."),
    ("Doubleton", "Due sole carte in un seme."),
    ("Fermo", "Carta che impedisce agli avversari di incassare tutto un seme: Asso, Re secondo, Dama terza, Fante quarto."),
    ("Fit", "Almeno otto carte in linea nello stesso seme."),
    ("Forchetta", "Due onori non consecutivi, come Asso e Dama."),
    ("Forzante", "Dichiarazione su cui il compagno non può passare."),
    ("Impasse", "Giocare verso una forchetta sperando che l'onore mancante sia piazzato bene."),
    ("Invito", "Dichiarazione che chiede al compagno di andare a manche se ha il massimo."),
    ("Licita", "La fase delle dichiarazioni."),
    ("Linea", "La coppia: Nord-Sud oppure Est-Ovest."),
    ("Manche", "Contratto le cui prese dichiarate valgono almeno 100 punti: 3SA, 4♥, 4♠, 5♣, 5♦."),
    ("Mazziere", "Chi parla per primo nella licita. Cambia a ogni smazzata."),
    ("Minori e nobili", "I minori sono fiori e quadri, i nobili cuori e picche."),
    ("Morto", "Il compagno del dichiarante, che scopre le carte sul tavolo."),
    ("Onori", "Asso, Re, Dama, Fante e 10."),
    ("Parziale", "Contratto sotto la manche."),
    ("Prima e zona", "Non vulnerabile e vulnerabile. In zona premi e penalità sono più alti."),
    ("Quinta nobile", "Sistema in cui l'apertura di 1♥ o 1♠ promette almeno cinque carte."),
    ("Rispondere", "Giocare una carta del seme di uscita. È obbligatorio, se la si ha."),
    ("Sbarramento", "Dichiarazione alta con molte carte e pochi punti, per togliere spazio agli avversari."),
    ("Scarto", "Carta di un altro seme, non atout, giocata quando non si può rispondere."),
    ("Singolo", "Una sola carta in un seme."),
    ("Slam", "Piccolo slam: 12 prese. Grande slam: tutte e 13."),
    ("Stayman", "2♣ su 1SA: chiede all'apertore se ha un nobile quarto."),
    ("Taglio", "Giocare una atout quando non si hanno carte del seme di uscita."),
    ("Transfer", "2♦ o 2♥ su 1SA: mostra cinque carte nel seme superiore."),
    ("Vuoto", "Nessuna carta in un seme."),
]

# ============================================================================
#  6. ESEMPI GUIDATI
#  gioco: mani di poche carte, giocate passo per passo con commento.
#  licita: due mani intere e la licita commentata.
# ============================================================================


def _m(t):
    return mano_da_testo(t)


ESEMPI = [
    {"titolo": "L'impasse alla Dama", "tipo": "gioco", "atout": SA, "turno": SUD,
     "mani": ["AQ5...", "J87...", "642...", "KT9..."],
     "intro": "Al morto hai Asso e Dama di picche, manca il Re. Se il Re è a Ovest, la Dama può fare presa. Si gioca verso la forchetta partendo da Sud.",
     "mosse": [("♠2", "Sud parte piccolo verso il morto. Ovest deve giocare prima di Nord: è il punto dell'impasse."),
               ("♠9", "Ovest ha il Re ma gioca piccolo. Se mettesse il Re, Nord lo prenderebbe con l'Asso e la Dama diventerebbe buona."),
               ("♠Q", "Nord mette la Dama. L'impasse riesce se il Re è a Ovest, circa una volta su due."),
               ("♠7", "Est non ha il Re: la Dama fa presa. Le prese a picche sono due invece di una."),
               ("♠A", "Nord incassa l'Asso."), ("♠8", "Est risponde."), ("♠4", "Sud risponde."), ("♠10", "Ovest conserva il Re."),
               ("♠5", "L'ultima picche del morto."), ("♠J", "Est gioca il Fante."), ("♠6", "Sud risponde."),
               ("♠K", "Il Re vince solo l'ultima presa. Due prese a voi, una alla difesa.")]},
    {"titolo": "Affrancare un seme", "tipo": "gioco", "atout": SA, "turno": SUD,
     "mani": ["43..2.2", "A5..J.J", "KQJ..A.", "87..K.K"],
     "intro": "Sud ha Re, Dama e Fante di picche ma manca l'Asso. Bisogna farlo uscire subito, finché l'Asso di quadri permette di rientrare in mano.",
     "mosse": [("♠K", "Sud gioca il Re per far cadere l'Asso. Con carte equivalenti l'effetto è lo stesso."),
               ("♠7", "Ovest risponde."), ("♠3", "Nord risponde."),
               ("♠A", "Est prende. Ora Dama e Fante sono le picche più alte: il seme è affrancato."),
               ("♦J", "Est torna a quadri."), ("♦A", "Sud prende con l'Asso di quadri: era l'ingresso che serviva."), ("♦K", "Ovest risponde."), ("♦2", "Nord risponde."),
               ("♠Q", "Sud incassa la Dama."), ("♠8", "Ovest risponde."), ("♠4", "Nord risponde."), ("♠5", "Est risponde."),
               ("♠J", "Anche il Fante è vincente."), ("♣K", "Ovest scarta."), ("♣2", "Nord scarta."), ("♣J", "Est scarta. Tre prese a voi, una alla difesa.")]},
    {"titolo": "Tagliare al morto", "tipo": "gioco", "atout": PICCHE, "turno": SUD,
     "mani": ["32.4..5", ".KQ.A.K", "A.A32..", ".JT9.4."],
     "intro": "L'atout è picche. In mano hai due cuori perdenti, il morto ne ha una sola. Si usano le atout del morto per tagliarle, prima di battere l'Asso di atout.",
     "mosse": [("♥A", "Sud incassa l'Asso di cuori. Dopo questa presa il morto è vuoto a cuori."),
               ("♥9", "Ovest risponde."), ("♥4", "Il morto finisce le cuori."), ("♥Q", "Est risponde."),
               ("♥2", "Sud gioca una cuori perdente."), ("♥10", "Ovest gioca il 10."),
               ("♠2", "Il morto non ha cuori e taglia. Una perdente è diventata una presa."), ("♥K", "Est vede sparire il suo Re."),
               ("♣5", "Nord gioca fiori per tornare in mano a Sud."), ("♣K", "Est gioca il Re."), ("♠A", "Sud non ha fiori e taglia."), ("♦4", "Ovest scarta."),
               ("♥3", "L'ultima cuori perdente."), ("♥J", "Ovest risponde."), ("♠3", "Secondo taglio al morto."), ("♦A", "Est scarta. Quattro prese su quattro.")]},
    {"titolo": "Battere le atout", "tipo": "gioco", "atout": CUORI, "turno": SUD,
     "mani": ["A.K2..2", ".84.A7.", "K.AQ3..", "76.5..A"],
     "intro": "Atout cuori. Avete Asso e Re di picche, ma Est non ha picche e potrebbe tagliarli. Prima si tolgono le atout agli avversari.",
     "mosse": [("♥3", "Sud gioca atout verso il Re del morto."), ("♥5", "Ovest risponde con la sua unica atout."), ("♥K", "Nord vince."), ("♥4", "Est risponde: gli resta l'8."),
               ("♥2", "Secondo giro di atout."), ("♥8", "Est risponde con l'ultima."), ("♥Q", "Sud vince. Gli avversari non hanno più atout."), ("♠6", "Ovest scarta."),
               ("♠K", "Ora le picche sono al sicuro."), ("♠7", "Ovest risponde."), ("♠A", "Nord deve rispondere con l'Asso."), ("♦7", "Est non ha picche ma nemmeno atout: scarta."),
               ("♣2", "Dal morto l'ultima carta."), ("♦A", "Est scarta."), ("♥A", "Sud taglia con l'ultima atout."), ("♣A", "Anche l'Asso di fiori perde. Quattro prese su quattro.")]},
    {"titolo": "Lasciare passare", "tipo": "gioco", "atout": SA, "turno": 3,
     "mani": ["32..K2.2", "J8..A3.J", "A54..Q7.", "KQT96..."],
     "intro": "Si gioca a senza. Ovest attacca nella sua lunga di picche e il tuo unico fermo è l'Asso. Se prendi subito, Est potrà tornare a picche. Se aspetti, no.",
     "mosse": [("♠K", "Ovest attacca con il Re, testa di sequenza."), ("♠2", "Il morto gioca piccolo."), ("♠8", "Est risponde."), ("♠4", "Sud lascia passare: tiene l'Asso."),
               ("♠Q", "Ovest insiste."), ("♠3", "Il morto risponde."), ("♠J", "Est gioca l'ultima picche."), ("♠5", "Sud lascia passare ancora. Est ora è senza picche."),
               ("♠10", "Ovest continua."), ("♣2", "Il morto scarta."), ("♣J", "Est non ha più picche e scarta."), ("♠A", "Adesso Sud prende."),
               ("♦Q", "Sud affranca le quadri."), ("♠6", "Ovest scarta."), ("♦2", "Il morto tiene il Re."), ("♦A", "Est prende, ma non ha più picche da rigiocare."),
               ("♦3", "Est può solo tornare a quadri."), ("♦7", "Sud risponde."), ("♠9", "La picche vincente di Ovest cade senza fare presa: nessuno ha potuto giocare quel seme."), ("♦K", "Il Re del morto prende. Prendendo l'Asso al primo giro, Est avrebbe avuto ancora il Fante di picche per tornare da Ovest.")]},
    {"titolo": "Trovare la manche con il fit", "tipo": "licita", "mazziere": 0,
     "nord": "AKJ84.K5.Q92.K73", "sud": "Q72.A863.KJ864.5",
     "intro": "Nord e Sud parlano, gli avversari passano sempre. Conta i punti di Sud e guarda come cambia il valore della mano dopo l'apertura.",
     "mosse": [
    ("1♠", "Nord ha 16 punti e 5 picche: apre 1♠."), ("P", "Est passa."),
    ("3♠", "Sud ha 10 punti onori e 3 picche: 8 carte in linea, il fit c'è. Aggiunge 2 punti per il singolo di fiori: 12 punti di sostegno, invito a manche."), ("P", "Ovest passa."),
    ("4♠", "Nord sa che Sud ha 10-12 punti. Con i suoi 16 il totale è almeno 26: accetta l'invito."), ("P", ""), ("P", ""), ("P", "Tre passo: il contratto è 4♠, gioca Nord.")]},
    {"titolo": "La Stayman in azione", "tipo": "licita", "mazziere": 0,
     "nord": "KQ74.A83.KJ5.A92", "sud": "AJ65.72.Q964.KT3",
     "intro": "Sud ha un nobile quarto di fronte a 1SA e cerca il fit 4-4.",
     "mosse": [("1SA", "Nord: 17 punti, bilanciata, nessun nobile quinto."), ("P", ""),
               ("2♣", "Stayman. Sud ha 10 punti e 4 picche. Le fiori non c'entrano."), ("P", ""),
               ("2♠", "Nord mostra 4 picche e nega 4 cuori."), ("P", ""),
               ("4♠", "Fit 4-4 e 27 punti in linea: manche a picche. Il doubleton di cuori si può tagliare, a senza sarebbe un punto debole."), ("P", ""), ("P", ""), ("P", "")]},
    {"titolo": "Il transfer con mano debole", "tipo": "licita", "mazziere": 0,
     "nord": "K74.AQ3.KJ52.A92", "sud": "QJ8652.74.93.853",
     "intro": "Sud ha solo 3 punti, ma 1SA sarebbe un contratto difficile. Con 6 picche conviene giocare a 2♠.",
     "mosse": [("1SA", "Nord: 17 punti, bilanciata."), ("P", ""),
               ("2♥", "Transfer: Sud mostra almeno 5 picche. Il numero di punti è ancora sconosciuto."), ("P", ""),
               ("2♠", "Nord completa il transfer, è obbligato."), ("P", ""),
               ("P", "Sud passa: contratto parziale con 9 atout in linea. Gioca Nord, con la mano forte coperta."), ("P", "")]},
    {"titolo": "Il contro informativo", "tipo": "licita", "mazziere": 1,
     "nord": "KJ74.4.AQ83.KT62", "sud": "AQ653.9752.K4.J5",
     "intro": "Apre l'avversario a destra di Sud. Nord non ha un seme quinto, ma vuole entrare in licita.",
     "mosse": [("1♥", "Est apre 1♥."), ("P", "Sud ha 10 punti e 5 picche. Il sistema gli suggerirebbe già 1♠: qui passa per mostrarti che cosa succede dopo."),
               ("P", "Ovest passa."),
               ("X", "Nord: 13 punti, una sola cuori e almeno 4 carte negli altri semi. Contro chiede al compagno di scegliere."),
               ("P", ""),
               ("2♠", "Con 0-8 punti Sud direbbe 1♠. Ne ha 10 e 5 picche: risponde a salto, 9-11 punti."), ("P", ""),
               ("4♠", "Nord ha 13 punti onori e 4 picche. Il singolo di cuori vale 3 punti: 16 di sostegno, più i 9-11 di Sud bastano per la manche."), ("P", ""), ("P", ""), ("P", "")]},
]
# ============================================================================
#  7. QUIZ
#  Domanda = dict(testo, opzioni, giusta (indice), spiega, mano?, presa?, atout?, asta?)
# ============================================================================
CATEGORIE = [
    ("prese", "Chi vince la presa", "Rispondere, tagliare, scartare"),
    ("punti", "Contare la mano", "Punti onori e distribuzione"),
    ("aperture", "Aprire", "Che cosa dichiari per primo?"),
    ("risposte", "Rispondere", "Il compagno ha aperto, tocca a te"),
    ("interventi", "Intervenire", "Ha aperto l'avversario"),
    ("gioco", "Gioco e difesa", "Impasse, attacchi, piani di gioco"),
    ("teoria", "Regole e lessico", "Il funzionamento del bridge"),
    ("segna", "Segnare i punti", "Quanto vale il contratto?"),
]

BANCA_GIOCO = [
    ("Contro 3SA attacchi da ♠ K Q J 5 3. Quale carta giochi?", ["Il Re", "Il 5", "Il 3", "Il Fante"], "Con una sequenza di onori si attacca con la testa, il Re. Dice al compagno che hai anche la Dama."),
    ("Contro 3SA attacchi da ♥ K 9 7 4 2. Quale carta giochi?", ["Il 4", "Il 2", "Il Re", "Il 9"], "Senza sequenza si gioca la quarta carta dall'alto: K, 9, 7, 4."),
    ("Contro 4♠ hai ♦ A 8 5 2. Quale attacco a quadri è da evitare?", ["Il 2", "L'Asso", "Nessuno dei due"], "Sotto Asso, ad atout, rischi che il dichiarante vinca con il Re secco e tagli poi il tuo Asso."),
    ("Il dichiarante gioca una piccola dal morto e tu giochi subito dopo. Di regola che cosa fai?", ["Gioco una carta bassa", "Gioco la carta più alta", "Scarto un altro seme"], "Secondo di mano gioca piccolo: dopo di te c'è ancora il compagno, che può coprire."),
    ("Il compagno attacca con una piccola a senza e il morto gioca piccolo. Hai ♣ Q J 6. Che cosa giochi?", ["Il Fante", "La Dama", "Il 6"], "Terzo di mano gioca alto, ma tra carte equivalenti usa la più bassa: il Fante."),
    ("Hai ♠ A Q al morto e ♠ 4 3 in mano. Come provi a fare due prese?", ["Gioco il 3 verso la Dama", "Incasso l'Asso, poi la Dama", "Gioco la Dama dal morto"], "È l'impasse: riesce se il Re è a Ovest, che gioca prima del morto."),
    ("In linea avete 8 atout e gli avversari ne hanno 5. Qual è la divisione più probabile?", ["3-2", "4-1", "5-0"], "Cinque carte mancanti si dividono 3-2 circa 68 volte su 100."),
    ("In linea avete 9 atout: ne mancano 4. Qual è la divisione più probabile?", ["3-1", "2-2", "4-0"], "3-1 capita circa la metà delle volte, 2-2 circa il 40%. Un numero pari di carte tende a dividersi in modo dispari."),
    ("Giochi 4♥ e non hai tagli da fare al morto. Dopo aver preso, che cosa fai di solito?", ["Batto le atout", "Incasso subito gli Assi degli altri semi", "Gioco il seme più lungo degli avversari"], "Togliendo le atout agli avversari impedisci che taglino le tue vincenti."),
    ("Quando conviene rimandare la battuta delle atout?", ["Quando il morto deve prima tagliare delle perdenti", "Quando ho l'Asso di atout", "Quando gioco una manche"], "Se le atout del morto servono per tagliare, battendole subito le sprecheresti."),
    ("Hai ♦ K 2 in mano e ♦ A Q J 5 al morto. Da quale carta cominci?", ["Dal Re", "Dall'Asso", "Dal 2 verso la Dama"], "Prima gli onori della parte corta. Altrimenti il Re blocca il seme."),
    ("Giochi 3SA. Che cosa conti per prima cosa quando vedi il morto?", ["Le vincenti", "Le atout degli avversari", "I punti di Ovest"], "A senza atout si parte dalle vincenti immediate, poi si cerca dove creare le altre fino a 9."),
    ("Giochi 4♠. Quante perdenti puoi permetterti?", ["Tre", "Quattro", "Due"], "4♠ richiede 10 prese su 13, quindi ne puoi perdere tre."),
    ("A 3SA hai un solo fermo, l'Asso terzo, nel seme d'attacco. Che cosa provi di solito?", ["Lascio passare un paio di giri", "Prendo subito", "Scarto l'Asso"], "Lasciando passare tagli i collegamenti: uno dei difensori resta senza carte di quel seme."),
    ("Contro 4♥ hai un singolo di fiori e due piccole atout. Perché è un attacco interessante?", ["Perché posso tagliare al giro successivo", "Perché mostra una sequenza", "Perché affranca il mio seme"], "Se il compagno prende e torna fiori, tagli. Contro i senza atout invece non serve."),
    ("Hai ♥ K Q 10 in mano e ♥ 4 3 2 al morto. Come muovi il seme?", ["Dal morto verso la mano", "Il Re dalla mano", "Il 10 dalla mano"], "Giocando verso gli onori fai due prese ogni volta che l'Asso è a Est, che gioca prima di te."),
]

BANCA_TEORIA = [
    ("Quante prese servono per mantenere 3SA?", ["9", "3", "10", "12"], "Il numero si somma a 6: 6 + 3 = 9."),
    ("Quale dichiarazione è più alta?", ["1SA", "1♠", "1♥", "1♦"], "L'ordine è ♣, ♦, ♥, ♠, SA."),
    ("Dopo 1♠ vuoi dichiarare le cuori. Qual è la dichiarazione minima?", ["2♥", "1♥", "3♥"], "Le cuori sono sotto le picche, quindi bisogna salire a livello di 2."),
    ("Chi è il dichiarante?", ["Chi nella linea vincente ha nominato per primo il seme del contratto", "Chi ha fatto l'ultima dichiarazione", "Chi ha aperto la licita", "Chi ha più punti"], "Se Nord dice 1♠ e Sud chiude a 4♠, il dichiarante è Nord."),
    ("Chi gioca la prima carta della smazzata?", ["L'avversario a sinistra del dichiarante", "Il dichiarante", "Il morto", "Il mazziere"], "L'attacco si fa prima che il morto scopra le carte."),
    ("Come finisce la licita?", ["Con tre passo consecutivi dopo una dichiarazione", "Con due passo consecutivi", "Quando qualcuno arriva a manche"], "Tre passo di fila chiudono. Se passano tutti e quattro al primo giro, si ridistribuisce."),
    ("Quanti punti onori ci sono nel mazzo?", ["40", "52", "30", "37"], "10 per seme: 4 + 3 + 2 + 1."),
    ("Quante carte in linea servono per parlare di fit?", ["8", "7", "6", "10"], "Con 8 atout in due ne restano 5 agli avversari: un buon vantaggio."),
    ("Quali sono i semi nobili?", ["Cuori e picche", "Fiori e quadri", "Quadri e cuori"], "I nobili valgono 30 punti a presa, i minori 20."),
    ("Quale di queste mani è bilanciata?", ["4-4-3-2", "5-4-2-2", "6-3-2-2", "4-4-4-1"], "Bilanciata significa niente singoli né vuoti e al massimo un doubleton."),
    ("Quanti punti in linea servono, circa, per 3SA o una manche a nobile?", ["25", "20", "30", "33"], "Con circa 25 punti la manche si fa più spesso di quanto cada."),
    ("Che cos'è una sottoapertura di 2♠?", ["6 carte di picche e 6-10 punti", "Una mano fortissima", "5 carte di picche e 12-14 punti"], "Serve a togliere spazio agli avversari. La mano forte si apre 2♣."),
    ("Il compagno apre 1SA e tu dici 2♦. Che cosa mostri?", ["Almeno 5 cuori", "Almeno 5 quadri", "Un nobile quarto"], "È un transfer: il compagno dichiarerà 2♥."),
    ("Il compagno apre 1SA e tu dici 2♣. Che cosa chiedi?", ["Se ha un nobile quarto", "Se ha le fiori", "Quanti Assi ha"], "È la Stayman."),
    ("Che cosa fa il morto durante il gioco?", ["Le sue carte sono scoperte e le gioca il dichiarante", "Sceglie le carte da giocare", "Difende con gli avversari"], "Il morto non prende decisioni."),
    ("Quali contratti sono una manche?", ["3SA, 4♥, 5♦", "3♠, 4♥, 5♣", "2SA, 4♠, 5♦", "3SA, 4♦, 4♠"], "Servono 100 punti di prese: 3SA vale 100, 4♥ vale 120, 5♦ vale 100."),
    ("Non hai carte del seme di uscita. Sei obbligato a tagliare?", ["No, posso anche scartare", "Sì, sempre", "Sì, se ho una atout"], "Bisogna rispondere al seme, ma chi non può farlo è libero di scegliere."),
]


def _opz(giusta, altre, rng, n=4):
    v = []
    for a in altre:
        if a != giusta and a not in v:
            v.append(a)
    v = [giusta] + v[:n - 1]
    rng.shuffle(v)
    return v, v.index(giusta)


def _q_banca(banca, rng, usate):
    lib = [i for i in range(len(banca)) if (id(banca), i) not in usate] or list(range(len(banca)))
    i = rng.choice(lib)
    usate.add((id(banca), i))
    t, op, sp = banca[i]
    v, g = _opz(op[0], op[1:], rng)
    return {"testo": t, "opzioni": v, "giusta": g, "spiega": sp}


def _q_prese(rng, usate):
    while True:
        mani = distribuisci(rng)
        at = rng.choice([SA, 0, 1, 2, 3, 0, 1, 2, 3])
        ini = rng.randrange(4)
        presa = []
        for k in range(4):
            p = (ini + k) % 4
            m = mani[p]
            if k and rng.random() < .35:       # qualche mano corta in piu'
                m = [c for c in m if c // 13 != presa[0][1] // 13] or m
            presa.append((p, rng.choice(carte_legali(m, presa))))
        fuori = [c for _, c in presa if c // 13 != presa[0][1] // 13]
        if fuori or rng.random() < .25:
            break
    v = vincitore(presa, at)
    vc = dict(presa)[v]
    s = presa[0][1] // 13
    tagli = [c for _, c in presa if c // 13 == at]
    if vc // 13 == at and s != at:
        sp = "Il seme di uscita è %s. %s ha tagliato con %s%s." % (NOMI_SEMI[s], POSTI[v], nome_carta(vc), ", la atout più alta" if len(tagli) > 1 else " e nessuno ha giocato altre atout")
    elif any(c // 13 != s for _, c in presa):
        sp = "Si è usciti a %s. Vince %s con %s: le carte degli altri semi sono scarti%s." % (
            NOMI_SEMI[s], POSTI[v], nome_carta(vc), "" if at == SA or s == at else " e nessuno ha tagliato")
    else:
        sp = "Tutti hanno risposto a %s: vince la più alta, %s di %s." % (NOMI_SEMI[s], nome_carta(vc), POSTI[v])
    return {"testo": "%s gioca per primo. %s. Chi vince la presa?" % (POSTI[ini], "Si gioca a senza atout" if at == SA else "L'atout è " + NOMI_SEMI[at]),
            "opzioni": list(POSTI), "giusta": v, "spiega": sp, "presa": presa, "atout": at}


def _q_punti(rng, usate):
    m = distribuisci(rng)[0]
    pt, n = punti(m), lunghezze(m)
    k = rng.random()
    if k < .6:
        v, g = _opz(str(pt), [str(x) for x in rng.sample([x for x in range(max(0, pt - 3), pt + 4) if x != pt], 3)], rng)
        o = sorted(v, key=int)
        det = ["%s %d" % (SIMB[s], sum(max(0, c % 13 - 8) for c in m if c // 13 == s)) for s in (3, 2, 1, 0)]
        return {"testo": "Quanti punti onori ha questa mano?", "opzioni": o, "giusta": o.index(str(pt)), "mano": m,
                "spiega": "Asso 4, Re 3, Dama 2, Fante 1. Seme per seme: %s. Totale %d." % (", ".join(det), pt)}
    if k < .8:
        b = bilanciata(n)
        forma = "-".join(map(str, sorted(n, reverse=True)))
        return {"testo": "Questa mano è bilanciata?", "opzioni": ["Sì", "No"], "giusta": 0 if b else 1, "mano": m,
                "spiega": "La distribuzione è %s. Sono bilanciate solo 4-3-3-3, 4-4-3-2 e 5-3-3-2." % forma}
    cand = [s for s in range(4) if n[s] >= 3 and any(n[x] <= 2 for x in range(4) if x != s)]
    if not cand:
        return _q_punti(rng, usate)
    s = max(cand, key=lambda x: (x >= 2, n[x]))
    ps = punti_sostegno(m, s)
    v, _ = _opz(str(ps), [str(pt), str(ps + 1), str(ps - 1), str(ps + 2)], rng)
    o = sorted(v, key=int)
    corti = ["%s %s" % ({0: "vuoto a", 1: "singolo a", 2: "doubleton a"}[n[x]], NOMI_SEMI[x]) for x in range(4) if x != s and n[x] <= 2]
    return {"testo": "Il compagno ha aperto 1%s e hai almeno 3 carte nel suo seme. Quanti punti di sostegno hai?" % SIMB[s] if s >= 2 else
            "Avete trovato il fit a %s. Quanti punti di sostegno hai?" % NOMI_SEMI[s],
            "opzioni": o, "giusta": o.index(str(ps)), "mano": m,
            "spiega": "%d punti onori più %d per la distribuzione (%s, con %d atout): %d." % (pt, ps - pt, ", ".join(corti), n[s], ps)}


def _q_licita(asta, mani_ok, distr, testo, rng):
    for _ in range(4000):
        m = distribuisci(rng)[0]
        d, sp = scegli_dichiarazione(asta, m)
        if not mani_ok(d, m, rng):
            continue
        alt = [x for x in dict.fromkeys(distr) if x != d and asta.legale(x)]
        rng.shuffle(alt)
        scelte = sorted([d] + alt[:3], key=lambda x: x if x >= 0 else x - 10)
        return {"testo": testo, "opzioni": [nome_dich(x) for x in scelte], "giusta": scelte.index(d), "mano": m,
                "spiega": "Hai %s. %s" % (descrivi_mano(m), sp), "asta": asta}
    raise RuntimeError("nessuna mano adatta")


def _q_aperture(rng, usate):
    voluta = rng.choice(["P", "1♣", "1♦", "1♥", "1♠", "1SA", "1♥", "1♠", "1♣", "1♦", "1SA", "2x", "2SA", "2♣", "3x"])
    if voluta == "2x":
        voluta = rng.choice(["2♦", "2♥", "2♠"])
    if voluta == "3x":
        voluta = rng.choice(["3♣", "3♦", "3♥", "3♠"])
    vd = dich(voluta)

    def ok(d, m, r):
        return d == vd and (d != PASSO or 9 <= punti(m) <= 11)
    vic = [PASSO] + [liv(1, s) for s in range(5)]
    if vd > liv(1, SA):
        vic += [vd, liv(2, SA), liv(2, FIORI)] + ([liv(1, vd % 5), liv(3, vd % 5)] if vd % 5 < 4 else [liv(3, SA)])
    # le mani rare (2SA, 2♣, 3x) si trovano comunque in poche migliaia di tentativi
    for _ in range(3):
        try:
            return _q_licita(Asta(SUD), ok, vic, "Sei il primo a parlare. Che cosa dichiari?", rng)
        except RuntimeError:
            pass
    return _q_aperture(rng, usate)


def _q_risposte(rng, usate):
    ap = dich(rng.choice(["1♣", "1♦", "1♥", "1♠", "1SA", "1♥", "1♠", "1SA", "2♥", "2♠"]))
    a = Asta(0, [ap, PASSO])
    s = ap % 5
    if ap == liv(1, SA):
        distr = [PASSO, liv(2, 0), liv(2, 1), liv(2, 2), liv(2, 4), liv(3, 4)]
    elif ap >= liv(2, 0):
        distr = [PASSO, liv(3, s), liv(4, s), liv(3, SA), liv(2, SA)]
    else:
        distr = [PASSO, liv(1, SA), liv(2, s), liv(3, s), liv(2, SA), liv(3, SA)] + [liv(1, x) for x in range(s + 1, 4)] + [liv(2, x) for x in range(s)]
        if s >= CUORI:
            distr.append(liv(4, s))

    def ok(d, m, r):
        if d == PASSO:
            return r.random() < .12
        return d < liv(4, SA) and r.random() < .5
    return _q_licita(a, ok, distr, "Il compagno apre %s, Est passa. Che cosa rispondi?" % nome_dich(ap), rng)


def _q_interventi(rng, usate):
    ap = dich(rng.choice(["1♣", "1♦", "1♥", "1♠"]))
    a = Asta(1, [ap])
    s = ap % 5
    distr = [PASSO, CONTRO, liv(1, SA)] + [liv(1, x) for x in range(s + 1, 4)] + [liv(2, x) for x in range(s)]

    def ok(d, m, r):
        if d == PASSO:
            return punti(m) >= 7 and r.random() < .1
        if d == CONTRO:
            return True
        return r.random() < .5
    return _q_licita(a, ok, distr, "Est, alla tua destra, apre %s. Che cosa dichiari?" % nome_dich(ap), rng)


def _q_segna(rng, usate):
    seme = rng.randrange(5)
    liv_ = rng.choice([1, 2, 2, 3, 3, 4, 4, 4, 5, 6])
    zona = rng.random() < .5
    ris = rng.choice([0, 0, 0, 1, 2, -1, -2, -3])
    ris = min(ris, 13 - liv_ - 6)
    pr = liv_ + 6 + ris
    tot, det = punteggio(liv_, seme, 1, zona, pr)
    k = {"livello": liv_, "seme": seme, "molt": 1}
    if ris >= 0:
        esito = "con %d prese" % pr
        alt = [punteggio(liv_, seme, 1, not zona, pr)[0], tot - 50, tot + 50, tot + 200, tot - 20, tot + 30, tot + 100]
        alt = [x for x in alt if x > 0]
        rng.shuffle(alt)
        alt = [punteggio(liv_, seme, 1, not zona, pr)[0]] + alt
        testo = "Hai giocato %s %s e l'hai mantenuto %s. Quanti punti segni?" % (nome_contratto(k), "in zona" if zona else "in prima", esito)
        v, _ = _opz(str(tot), [str(x) for x in alt], rng)
    else:
        testo = "Hai giocato %s %s e hai fatto %d prese. Quanti punti prendono gli avversari?" % (nome_contratto(k), "in zona" if zona else "in prima", pr)
        tot = -tot
        det = [("%d prese in meno a %d punti" % (-ris, 100 if zona else 50) if ris < -1 else "1 presa in meno", tot)]
        v, _ = _opz(str(tot), [str(tot * 2 if not zona else tot // 2), str(tot + 50), str(tot + 100), str(tot + 150)], rng)
    v.sort(key=int)
    return {"testo": testo, "opzioni": v, "giusta": v.index(str(tot)),
            "spiega": "; ".join("%s: %d" % x for x in det) + (". Totale %d." % tot if len(det) > 1 else ".")}


def crea_domanda(cat, rng=random, usate=None):
    usate = usate if usate is not None else set()
    if cat == "misto":
        cat = rng.choice([c[0] for c in CATEGORIE])
    f = {"prese": _q_prese, "punti": _q_punti, "aperture": _q_aperture, "risposte": _q_risposte,
         "interventi": _q_interventi, "segna": _q_segna,
         "gioco": lambda r, u: _q_banca(BANCA_GIOCO, r, u), "teoria": lambda r, u: _q_banca(BANCA_TEORIA, r, u)}[cat]
    q = f(rng, usate)
    q["cat"] = cat
    return q


# ============================================================================
#  8. INTERFACCIA
# ============================================================================
try:
    import tkinter as tk
    from tkinter import messagebox
except ImportError:
    tk = None

FILE_PROGRESSI = os.path.join(os.path.expanduser("~"), ".scuola_di_bridge.json")

C = dict(lato="#12332b", lato_su="#1d4a3f", lato_testo="#cfe0d9", fondo="#edf2ef", carta="#ffffff",
         testo="#17241f", tenue="#5b6b65", bordo="#cdd8d3", tavolo="#1f6650", tavolo2="#185341",
         accento="#e2a72e", accento_su="#f0bb4d", verde="#1f7a4d", verde_ch="#dcf0e4", rosso="#b3362b",
         rosso_ch="#f8e2df", dorso="#2b4c7e", dorso2="#5d7fb2")
COL_SEMI = ["#1c7a3c", "#d06a00", "#c8222b", "#16202b", "#17241f"]

_scala = 1.0


def z(n):
    return int(round(n * _scala))


def F(dim, peso="normal", serif=False):
    if sys.platform == "win32":
        fam = "Georgia" if serif else "Segoe UI"
    elif sys.platform == "darwin":
        fam = "Georgia" if serif else "Helvetica Neue"
    else:
        fam = "DejaVu Serif" if serif else "DejaVu Sans"
        dim = dim * .92
    return (fam, -max(8, z(dim)), peso)


class Progressi:
    def __init__(self):
        self.d = {"lezioni": [], "esempi": [], "quiz": {}, "partite": {"giocate": 0, "contratti": 0, "mantenuti": 0, "punti": 0}}
        try:
            with open(FILE_PROGRESSI, encoding="utf-8") as f:
                letto = json.load(f)
            if isinstance(letto, dict):
                for k, v in self.d.items():
                    if isinstance(letto.get(k), type(v)):
                        if isinstance(v, dict):
                            v.update(letto[k])
                        else:
                            self.d[k] = letto[k]
        except (OSError, ValueError):
            pass

    def salva(self):
        try:
            with open(FILE_PROGRESSI, "w", encoding="utf-8") as f:
                json.dump(self.d, f, ensure_ascii=False, indent=1)
        except OSError:
            pass

    def segna(self, lista, i):
        if i not in self.d[lista]:
            self.d[lista].append(i)
            self.salva()

    def quiz(self, cat, giusta):
        q = self.d["quiz"].setdefault(cat, {"fatte": 0, "giuste": 0})
        q["fatte"] += 1
        q["giuste"] += int(giusta)
        self.salva()


# --- elementi grafici -------------------------------------------------------
class Bottone(tk.Label if tk else object):
    """Bottone piatto uguale su tutti i sistemi, usabile anche da tastiera."""

    def __init__(self, padre, testo, comando, stile="normale", dim=13, **k):
        self.stili = {
            "normale": (C["carta"], C["testo"], "#e3ebe7"),
            "primo": (C["accento"], "#2a1c00", C["accento_su"]),
            "lato": (C["lato"], C["lato_testo"], C["lato_su"]),
        }
        self.bg0, fg, self.bg1 = self.stili[stile]
        k.setdefault("padx", z(12))
        k.setdefault("pady", z(7))
        super().__init__(padre, text=testo, bg=self.bg0, fg=fg, font=F(dim, "bold" if stile == "primo" else "normal"),
                         cursor="hand2", takefocus=1, highlightthickness=1,
                         highlightbackground=self.bg0 if stile != "normale" else C["bordo"], highlightcolor=C["accento"], **k)
        self.fg0, self.comando, self.attivo = fg, comando, True
        self.bind("<Enter>", lambda e: self.attivo and self.config(bg=self.bg1))
        self.bind("<Leave>", lambda e: self.attivo and self.config(bg=self.bg0))
        self.bind("<Button-1>", self._via)
        self.bind("<Return>", self._via)
        self.bind("<space>", self._via)

    def _via(self, e=None):
        if self.attivo:
            self.comando()
        return "break"

    def abilita(self, si):
        self.attivo = si
        self.config(fg=self.fg0 if si else ("#8a6a24" if self.bg0 == C["accento"] else "#9fb0a9"), cursor="hand2" if si else "arrow", bg=self.bg0)

    def colore(self, bg, fg):
        self.config(bg=bg, fg=fg)


class TestoRicco(tk.Text if tk else object):
    """Testo di sola lettura che colora i simboli dei semi."""

    def __init__(self, padre, dim=14, **k):
        k.setdefault("bg", C["carta"])
        super().__init__(padre, wrap="word", bd=0, highlightthickness=0, font=F(dim), fg=C["testo"],
                         cursor="arrow", spacing3=z(4), state="disabled", takefocus=0, **k)
        for i, s in enumerate(SIMB[:4]):
            self.tag_configure("s%d" % i, foreground=COL_SEMI[i])

    def aggiungi(self, testo, *tag):
        self.config(state="normal")
        pezzo = ""
        for ch in testo:
            if ch in "♣♦♥♠":
                if pezzo:
                    self.insert("end", pezzo, tag)
                self.insert("end", ch, tag + ("s%d" % SIMB.index(ch),))
                pezzo = ""
            else:
                pezzo += ch
        if pezzo:
            self.insert("end", pezzo, tag)
        self.config(state="disabled")

    def svuota(self):
        self.config(state="normal")
        self.delete("1.0", "end")
        self.config(state="disabled")

    def widget(self, w, **k):
        self.config(state="normal")
        self.window_create("end", window=w, **k)
        self.insert("end", "\n")
        self.config(state="disabled")

    def altezza_auto(self, minimo=1, massimo=30):
        """Adatta l'altezza al contenuto."""
        self.update_idletasks()
        n = self.count("1.0", "end-1c", "displaylines")
        n = (n[0] if isinstance(n, tuple) else n) or 0
        self.config(height=max(minimo, min(massimo, n + 1)))


def rett(cv, x, y, w, h, r, **k):
    p = [x + r, y, x + w - r, y, x + w, y, x + w, y + r, x + w, y + h - r, x + w, y + h, x + w - r, y + h,
         x + r, y + h, x, y + h, x, y + h - r, x, y + r, x, y]
    return cv.create_polygon(p, smooth=True, **k)


CW, CH = 66, 94


def disegna_carta(cv, c, x, y, s=1.0, tag="", evid=False, spenta=False, stretta=False):
    """Disegna una carta (None = dorso) con l'angolo in alto a sinistra in x, y."""
    w, h, r = z(CW * s), z(CH * s), z(7 * s)
    t = (tag,) if tag else ()
    if c is None:
        rett(cv, x, y, w, h, r, fill=C["dorso"], outline="#ffffff", width=max(1, z(1.5)), tags=t)
        m = z(6 * s)
        rett(cv, x + m, y + m, w - 2 * m, h - 2 * m, r, fill="", outline=C["dorso2"], width=1, tags=t)
        return
    col = COL_SEMI[c // 13]
    rett(cv, x, y, w, h, r, fill="#ffffff" if not spenta else "#d3dcd7", outline=C["accento"] if evid else "#8b9a94",
         width=z(3) if evid else 1, tags=t)
    cv.create_text(x + z(13 * s), y + z(14 * s), text=RANGHI[c % 13], fill=col, font=F(19 * s, "bold"), tags=t)
    cv.create_text(x + z(13 * s), y + z(33 * s), text=SIMB[c // 13], fill=col, font=F(18 * s), tags=t)
    cv.create_text(x + (z(24 * s) if stretta else w - z(24 * s)), y + h - z(28 * s), text=SIMB[c // 13], fill=col, font=F(36 * s), tags=t)


def ordine(mano, atout=None):
    """Ordina per la visualizzazione: colori alternati, atout a sinistra."""
    semi = [3, 2, 0, 1]
    if atout is not None and atout < 4:
        semi = {3: [3, 2, 0, 1], 2: [2, 3, 1, 0], 1: [1, 3, 2, 0], 0: [0, 2, 3, 1]}[atout]
    return sorted(mano, key=lambda c: (semi.index(c // 13), -(c % 13)))


def disegna_ventaglio(cv, mano, cx, y, largh, s=1.0, tag=None, spente=(), evid=None):
    """Mano a ventaglio centrata in cx. tag(c) -> tag del canvas."""
    n = len(mano)
    if not n:
        return
    w = z(CW * s)
    passo = min(z(46 * s), (largh - w) // max(1, n - 1)) if n > 1 else 0
    x = cx - (passo * (n - 1) + w) // 2
    for c in mano:
        su = z(10) if evid is not None and c == evid else 0
        disegna_carta(cv, c, x, y - su, s, tag(c) if tag and c is not None else "", evid == c and c is not None, c in spente,
                       passo and passo < w)
        x += passo


def mini_mano(padre, mano, bg=None, s=.8):
    larg = z(46 * s) * (len(mano) - 1) + z(CW * s) + 4
    cv = tk.Canvas(padre, width=larg, height=z(CH * s) + 4, bg=bg or C["carta"], highlightthickness=0)
    disegna_ventaglio(cv, ordine(mano), larg // 2, 2, larg, s)
    return cv


def disegna_presa(cv, presa, cx, cy, s=1.0, vince=None, nomi=True):
    w, h = z(CW * s), z(CH * s)
    dx, dy = z(72 * s), z(52 * s)
    pos = {0: (0, -dy), 1: (dx, 0), 2: (0, dy), 3: (-dx, 0)}
    for p, c in presa:
        ox, oy = pos[p]
        disegna_carta(cv, c, cx + ox - w // 2, cy + oy - h // 2, s, evid=(p == vince))
    if nomi:
        off = {0: (0, -dy - h // 2 - z(12)), 1: (dx + w // 2 + z(8), 0), 2: (0, dy + h // 2 + z(12)), 3: (-dx - w // 2 - z(8), 0)}
        anc = {0: "center", 1: "w", 2: "center", 3: "e"}
        for p in range(4):
            cv.create_text(cx + off[p][0], cy + off[p][1], text=POSTI[p], fill="#ffffff", font=F(13, "bold"), anchor=anc[p])


class Pagina(tk.Frame if tk else object):
    def __init__(self, app):
        super().__init__(app.corpo, bg=C["fondo"])
        self.app = app

    def mostra(self):
        pass

    def nascondi(self):
        pass

    def tasto(self, e):
        pass

    def testata(self, titolo, sotto=""):
        f = tk.Frame(self, bg=C["fondo"])
        f.pack(fill="x", padx=z(26), pady=(z(18), z(8)))
        tk.Label(f, text=titolo, bg=C["fondo"], fg=C["testo"], font=F(25, "bold", True)).pack(anchor="w")
        if sotto:
            tk.Label(f, text=sotto, bg=C["fondo"], fg=C["tenue"], font=F(14)).pack(anchor="w")
        return f


# --- pagina: gioca ----------------------------------------------------------
class PaginaGioca(Pagina):
    def __init__(self, app):
        super().__init__(app)
        self.g = None
        self.gen = 0
        self.storia = []
        self.numero = random.randrange(16)
        self.tot = [0, 0]
        self.pausa = False
        self.mostra_tutte = False
        self.consiglio = None
        self.coda = queue.Queue()
        self.regole_ora = []
        self.pensa = False
        self.contata = False

        destra = tk.Frame(self, bg=C["fondo"], width=z(300))
        destra.pack(side="right", fill="y")
        destra.pack_propagate(False)
        self.cv = tk.Canvas(self, bg=C["tavolo"], highlightthickness=0)
        self.cv.pack(side="left", fill="both", expand=True)
        self.cv.bind("<Configure>", lambda e: self.disegna())
        self.cv.bind("<Button-1>", self._clic_tavolo)

        self.lb_info = tk.Label(destra, bg=C["fondo"], fg=C["testo"], font=F(14, "bold"), anchor="w", justify="left")
        self.lb_info.pack(fill="x", padx=z(14), pady=(z(14), z(2)))
        self.lb_prese = tk.Label(destra, bg=C["fondo"], fg=C["tenue"], font=F(13), anchor="w", justify="left")
        self.lb_prese.pack(fill="x", padx=z(14))

        tk.Label(destra, text="Licita (clicca per il significato)", bg=C["fondo"], fg=C["tenue"], font=F(12), anchor="w").pack(fill="x", padx=z(14), pady=(z(8), z(2)))
        self.tx_lic = TestoRicco(destra, 13, height=7, padx=z(8), pady=z(6), tabs=tuple(z(66 * i) for i in range(1, 5)))
        self.tx_lic.pack(fill="x", padx=z(14))
        self.tx_lic.tag_configure("testa", foreground=C["tenue"], font=F(12, "bold"))

        bt = tk.Frame(destra, bg=C["fondo"])
        bt.pack(side="bottom", fill="x", padx=z(14), pady=z(12))
        bt.columnconfigure(0, weight=1, uniform="a")
        bt.columnconfigure(1, weight=1, uniform="a")
        self.b_cons = Bottone(bt, "Dammi un consiglio", self.chiedi_consiglio, "primo")
        self.b_cons.grid(row=0, column=0, columnspan=2, sticky="ew", pady=z(3))
        self.b_ann = Bottone(bt, "Annulla mossa", self.annulla, dim=12, padx=z(4))
        self.b_ann.grid(row=1, column=0, sticky="ew", padx=(0, z(3)), pady=z(3))
        self.b_ult = Bottone(bt, "Ultima presa", self.ultima, dim=12, padx=z(4))
        self.b_ult.grid(row=1, column=1, sticky="ew", padx=(z(3), 0), pady=z(3))
        self.b_tutte = Bottone(bt, "Scopri le carte", self.scopri, dim=12, padx=z(4))
        self.b_tutte.grid(row=2, column=0, sticky="ew", padx=(0, z(3)), pady=z(3))
        self.b_fine = Bottone(bt, "Gioca per me", self.completa, dim=12, padx=z(4))
        self.b_fine.grid(row=2, column=1, sticky="ew", padx=(z(3), 0), pady=z(3))
        Bottone(bt, "Rigioca", self.rigioca, dim=12, padx=z(4)).grid(row=3, column=0, sticky="ew", padx=(0, z(3)), pady=z(3))
        Bottone(bt, "Nuova smazzata", self.nuova, dim=12, padx=z(4)).grid(row=3, column=1, sticky="ew", padx=(z(3), 0), pady=z(3))

        tk.Label(destra, text="Maestro", bg=C["fondo"], fg=C["tenue"], font=F(12), anchor="w").pack(fill="x", padx=z(14), pady=(z(10), z(2)))
        self.tx = TestoRicco(destra, 13, height=4, padx=z(10), pady=z(8))
        self.tx.pack(fill="both", expand=True, padx=z(14))
        self.tx.tag_configure("chi", font=F(13, "bold"))
        self.tx.tag_configure("oro", background="#fbf0d6")
        self.auto = False

    # -- ciclo di gioco
    def mostra(self):
        if self.g is None:
            self.nuova()
        else:
            self.avanti()

    def nascondi(self):
        self.gen += 1              # ferma timer e calcoli in corso
        self.pensa = False

    def nuova(self):
        self.numero += 1
        maz, ns, eo = zona_board(self.numero)
        self._inizia(Mano(distribuisci(), maz, ns, eo, self.numero))

    def rigioca(self):
        v = self.g
        self._inizia(Mano(v.originali, v.asta.mazziere, v.zona[0], v.zona[1], v.numero), True)

    def _inizia(self, g, ripetuta=False):
        self.gen += 1
        self.g, self.storia, self.pausa, self.pensa = g, [], False, False
        self.mostra_tutte, self.consiglio, self.auto = False, None, False
        self.contata = ripetuta
        self.tx.svuota()
        self.nota("Smazzata %d%s. Mazziere %s. %s." % (g.numero, ", di nuovo" if ripetuta else "", POSTI[g.asta.mazziere], self._zona_testo()))
        self.nota("Hai " + descrivi_mano(g.mani[SUD]) + ".")
        self.avanti()

    def _zona_testo(self):
        a, b = self.g.zona
        return "Tutti in zona" if a and b else "Nessuno in zona" if not (a or b) else "Siete in zona voi" if a else "In zona gli avversari"

    def nota(self, testo, chi=None, tag=()):
        if chi:
            self.tx.aggiungi(chi + " ", "chi", *tag)
        self.tx.aggiungi(testo + "\n", *tag)
        self.tx.see("end")

    def _dopo(self, ms, f):
        gen = self.gen
        self.after(ms, lambda: gen == self.gen and f())

    def avanti(self):
        """Fa procedere la partita finche' non tocca all'umano."""
        g = self.g
        self.pausa = False
        self.regole_ora = []
        if g.fase == "licita" and g.umano(g.turno) and not self.auto:
            self.regole_ora = regole(g.asta)
        self.disegna()
        self.aggiorna_lato()
        if g.fase == "fine":
            self.concludi()
            return
        if g.umano(g.turno) and not self.auto:
            return
        if g.fase == "licita":
            self._dopo(120 if self.auto else 650, self._licita_computer)
        else:
            self._pensa_carta()

    def _licita_computer(self):
        g = self.g
        p = g.turno
        d, _ = scegli_dichiarazione(g.asta, g.mani[p])
        self._dichiara(d)

    def _dichiara(self, d):
        g = self.g
        p = g.turno
        prima = g.fase
        sp = []
        analizza(g.asta.piu(d), sp)
        if p != SUD or self.auto:
            self.nota(sp[-1] if d != PASSO else "Passo.", POSTI[p] + ":")
        g.dichiara(d)
        self.consiglio = None
        if prima == "licita" and g.fase == "gioco":
            k = g.contratto
            self.nota("Contratto %s, dichiarante %s. Servono %d prese. Attacca %s." % (
                nome_contratto(k), POSTI[k["dichiarante"]], k["livello"] + 6, POSTI[g.turno]), tag=("oro",))
            if k["dichiarante"] % 2 == 0:
                self.nota("Il contratto è vostro: giochi le carte di Sud e di Nord.")
            else:
                n = 14 - (k["livello"] + 6)
                self.nota("Sei in difesa: per battere il contratto %s." % ("vi basta 1 presa" if n == 1 else "vi servono %d prese" % n))
        self.avanti()

    def _pensa_carta(self, per_consiglio=False):
        if self.pensa:
            return
        self.pensa = True
        g = copy.deepcopy(self.g)
        gen = self.gen
        t = .12 if self.auto else .5

        def lavora():
            try:
                self.coda.put((gen, per_consiglio, scegli_carta(g, t)))
            except Exception:
                self.coda.put((gen, per_consiglio, (g.legali()[-1], "Carta scelta senza analisi.")))
        threading.Thread(target=lavora, daemon=True).start()
        self._attesa(time.time())

    def _attesa(self, inizio):
        gen = self.gen
        try:
            while True:
                r = self.coda.get_nowait()
                if r[0] != gen:
                    continue
                self.pensa = False
                if r[1]:
                    self.consiglio = r[2][0]
                    self.nota(r[2][1], "Consiglio:", ("oro",))
                    self.disegna()
                    return
                manca = (0.05 if self.auto else 0.55) - (time.time() - inizio)
                self._dopo(max(1, int(manca * 1000)), lambda: self._gioca(r[2][0]))
                return
        except queue.Empty:
            pass
        self.after(30, lambda: gen == self.gen and self._attesa(inizio))

    def _gioca(self, c):
        g = self.g
        self.consiglio = None
        completa = g.gioca(c)
        if completa:
            self.pausa = True
            self.disegna()
            self.aggiorna_lato()
            if g.fase == "fine":
                self.concludi()
            self._dopo(260 if self.auto else 1500, self.avanti)
        else:
            self.avanti()

    # -- azioni dell'umano
    def _mio_turno(self):
        g = self.g
        return g and g.fase != "fine" and not self.pausa and not self.auto and not self.pensa and g.umano(g.turno)

    def clic_dich(self, d):
        if not (self._mio_turno() and self.g.fase == "licita" and self.g.asta.legale(d)):
            return
        g = self.g
        self.storia.append(copy.deepcopy(g))
        cd, ct = scegli_dichiarazione(g.asta, g.mani[SUD])
        if cd == d:
            self.nota("%s. È la dichiarazione del sistema." % nome_dich(d), "Tu:")
        else:
            self.nota("%s. Il sistema avrebbe scelto %s. %s" % (nome_dich(d), nome_dich(cd), ct), "Tu:")
        self._dichiara(d)

    def clic_carta(self, c):
        if not (self._mio_turno() and self.g.fase == "gioco"):
            return
        g = self.g
        if c not in g.mani[g.turno]:
            return
        if c not in g.legali():
            self.nota("Devi rispondere a %s: hai ancora carte di quel seme." % NOMI_SEMI[g.presa[0][1] // 13], "Attenzione:", ("oro",))
            return
        self.storia.append(copy.deepcopy(g))
        self._gioca(c)

    def _clic_tavolo(self, e):
        if self.pausa and not self.auto:
            self.gen += 1
            self.avanti()

    def chiedi_consiglio(self):
        if not self._mio_turno():
            return
        g = self.g
        if g.fase == "licita":
            d, t = scegli_dichiarazione(g.asta, g.mani[SUD])
            self.consiglio = ("d", d)
            self.nota(t, "Consiglio:", ("oro",))
            self.disegna()
        else:
            self._pensa_carta(True)

    def annulla(self):
        if not self.storia:
            return
        self.gen += 1
        self.pensa = self.auto = False
        self.g = self.storia.pop()
        self.consiglio = None
        self.nota("Mossa annullata.")
        self.avanti()

    def ultima(self):
        g = self.g
        if g and g.prese:
            v, t = g.prese[-1]
            self.nota(", ".join("%s %s" % (POSTI[p], nome_carta(c)) for p, c in t) + ". Vince %s." % POSTI[v], "Ultima presa:")

    def scopri(self):
        self.mostra_tutte = not self.mostra_tutte
        self.b_tutte.config(text="Copri le carte" if self.mostra_tutte else "Scopri le carte")
        self.disegna()

    def completa(self):
        g = self.g
        if not g or g.fase == "fine" or self.auto:
            return
        self.auto = True
        self.nota("Il computer completa la smazzata anche per te.")
        if not self.pausa and not self.pensa and g.umano(g.turno):
            self.avanti()

    def concludi(self):
        g = self.g
        if self.contata:
            return
        self.contata = True
        ns, det, pr = g.risultato()
        self.tot[0 if ns > 0 else 1] += abs(ns)
        p = self.app.prog.d["partite"]
        p["giocate"] += 1
        p["punti"] += ns
        if g.contratto and g.dichiarante % 2 == 0:
            p["contratti"] += 1
            p["mantenuti"] += int(pr >= g.contratto["livello"] + 6)
        self.app.prog.salva()
        self.aggiorna_lato()

    # -- disegno
    def aggiorna_lato(self):
        g = self.g
        k = g.contratto
        if g.fase == "licita":
            self.lb_info.config(text="Smazzata %d, licita" % g.numero)
        else:
            self.lb_info.config(text=nome_contratto(k) + (", " + POSTI[k["dichiarante"]] if k else ""))
        self.lb_prese.config(text="Prese: voi %d, loro %d\nPunti: voi %d, loro %d\n%s" % (g.vinte[0], g.vinte[1], self.tot[0], self.tot[1], self._zona_testo()))
        sp = []
        analizza(g.asta, sp)
        t = self.tx_lic
        t.svuota()
        t.aggiungi("Nord\tEst\tSud\tOvest\n", "testa")
        t.aggiungi("\t" * g.asta.mazziere)
        for i, d in enumerate(g.asta.chiamate):
            tag = "d%d" % i
            t.aggiungi(nome_dich(d), tag)
            t.tag_bind(tag, "<Button-1>", lambda e, i=i, x=sp[i]: self.nota(x, POSTI[g.asta.di_turno(i)] + ":"))
            t.aggiungi("\n" if g.asta.di_turno(i) == 3 else "\t")
        if g.fase == "licita":
            t.aggiungi("?")
        t.see("end")
        self.b_cons.abilita(g.fase != "fine")
        self.b_ann.abilita(bool(self.storia))
        self.b_ult.abilita(bool(g.prese))
        self.b_fine.abilita(g.fase != "fine")

    def _pannello(self, p, x, y, mano):
        """Mano scoperta a righe per Est e Ovest."""
        cv = self.cv
        w, h = z(148), z(118)
        rett(cv, x, y, w, h, z(8), fill="#ffffff", outline="")
        for i, s in enumerate((3, 2, 1, 0)):
            yy = y + z(17) + i * z(28)
            cv.create_text(x + z(15), yy, text=SIMB[s], fill=COL_SEMI[s], font=F(18))
            r = [RANGHI[c % 13] for c in sorted(mano, reverse=True) if c // 13 == s]
            cv.create_text(x + z(29), yy, text=" ".join(r) or "-", fill=C["testo"], font=F(15 if len(r) < 7 else 12, "bold"), anchor="w")

    def _etichetta(self, p, x, y, anchor="center"):
        g = self.g
        attivo = g.fase != "fine" and g.turno == p and not self.pausa
        ruolo = ""
        if g.contratto and g.fase != "licita":
            ruolo = " (dichiarante)" if p == g.dichiarante else " (morto)" if p == g.morto else ""
        self.cv.create_text(x, y, text=("► " if attivo else "") + POSTI[p] + ruolo, fill=C["accento_su"] if attivo else "#d5e6df",
                            font=F(14, "bold"), anchor=anchor)

    def disegna(self):
        cv, g = self.cv, self.g
        cv.delete("all")
        if not g:
            return
        W, H = cv.winfo_width(), cv.winfo_height()
        if W < 50:
            return
        fine = g.fase == "fine" and not self.pausa
        mani = g.originali if fine else g.mani
        at = g.atout if g.contratto else None
        mio = self._mio_turno()
        legali = g.legali() if g.fase == "gioco" else []
        cons = self.consiglio if isinstance(self.consiglio, int) else None
        ch = z(CH)
        # Sud
        ys = H - ch - z(12)
        att = mio and g.fase == "gioco" and g.turno == SUD
        disegna_ventaglio(cv, ordine(mani[SUD], at), W // 2, ys, W - z(30), 1.0, lambda c: "c%d" % c,
                          [c for c in mani[SUD] if att and c not in legali], cons)
        self._etichetta(SUD, W // 2, ys - z(24))
        # Nord
        vis_n = fine or self.mostra_tutte or (g.contratto and (g.dichiarante % 2 == 0 and g.morto_visibile()))
        if g.fase == "gioco" and g.dichiarante == 0:
            vis_n = True                  # Nord dichiarante: lo giochi tu
        yn = z(12)
        if vis_n:
            att = mio and g.fase == "gioco" and g.turno == 0
            disegna_ventaglio(cv, ordine(mani[0], at), W // 2, yn, W - z(30), 1.0, lambda c: "c%d" % c,
                              [c for c in mani[0] if att and c not in legali], cons)
            self._etichetta(0, W // 2, yn + ch + z(16))
        else:
            disegna_ventaglio(cv, [None] * len(mani[0]), W // 2, yn, z(330), .72)
            self._etichetta(0, W // 2, yn + z(CH * .72) + z(16))
        # Est e Ovest
        cy = (yn + ch + ys) // 2
        for p in (3, 1):
            vis = fine or self.mostra_tutte or (g.morto_visibile() and p == g.morto)
            if vis:
                x = z(10) if p == 3 else W - z(158)
                self._pannello(p, x, cy - z(59), mani[p])
                self._etichetta(p, x + z(74), cy - z(76))
            else:
                n = len(mani[p])
                s = .55
                passo = z(11)
                x = z(16) if p == 3 else W - z(16) - z(CW * s)
                y = cy - (passo * (n - 1) + z(CH * s)) // 2
                self._etichetta(p, x + (0 if p == 3 else z(CW * s)), y - z(16), "w" if p == 3 else "e")
                for i in range(n):
                    disegna_carta(cv, None, x, y + i * passo, s)
        # centro
        if fine:
            self._riquadro_fine(W // 2, cy)
        elif g.fase == "licita":
            self._bidding(W // 2, cy, mio)
        else:
            if self.pausa and g.prese:
                v, t = g.prese[-1]
                disegna_presa(cv, t, W // 2, cy, .92, v, False)
            else:
                disegna_presa(cv, g.presa, W // 2, cy, .92, None, False)
                if not g.presa and mio:
                    cv.create_text(W // 2, cy, text="Tocca a te: gioca da %s" % POSTI[g.turno], fill="#ffffff", font=F(15))
        if mio and g.fase == "gioco":
            for c in g.mani[g.turno]:
                t = "c%d" % c
                cv.tag_bind(t, "<Button-1>", lambda e, c=c: self.clic_carta(c))
                cv.tag_bind(t, "<Enter>", lambda e: cv.config(cursor="hand2"))
                cv.tag_bind(t, "<Leave>", lambda e: cv.config(cursor=""))
        else:
            cv.config(cursor="")

    def _bidding(self, cx, cy, mio):
        cv, g = self.cv, self.g
        bw, bh, sp = z(56), z(30), z(4)
        x0 = cx - (5 * bw + 4 * sp) // 2
        tot = 8 * bh + 7 * sp + z(44)
        y0 = cy - tot // 2 + z(4)
        if not mio:
            cv.create_text(cx, cy, text="%s sta pensando..." % POSTI[g.turno], fill="#ffffff", font=F(15))
            return
        rett(cv, x0 - z(12), y0 - z(10), 5 * bw + 4 * sp + z(24), tot + z(16), z(10), fill=C["tavolo2"], outline="")
        cons = self.consiglio[1] if isinstance(self.consiglio, tuple) else None
        lab = cv.create_text(cx, y0 + tot - z(20), text="Passa il mouse su una dichiarazione\nper vederne il significato",
                             fill="#d5e6df", font=F(12), width=5 * bw + 4 * sp, justify="center")

        def tasto(d, x, y, w):
            ok = g.asta.legale(d)
            tag = "b%d" % (d + 5)
            r = rett(cv, x, y, w, bh, z(5), fill=C["accento"] if d == cons else "#ffffff" if ok else "#2c6f5a", outline="", tags=(tag,))
            col = C["testo"] if d < 0 else COL_SEMI[d % 5]
            if d >= 0 and d % 5 < 4:
                cv.create_text(x + w // 2 - z(7), y + bh // 2, text=str(d // 5 + 1), fill=C["testo"] if ok else "#5f9a87", font=F(15, "bold"), tags=(tag,))
                cv.create_text(x + w // 2 + z(8), y + bh // 2, text=SIMB[d % 5], fill=col if ok else "#5f9a87", font=F(16), tags=(tag,))
            else:
                cv.create_text(x + w // 2, y + bh // 2, text=nome_dich(d), fill=col if ok else "#5f9a87", font=F(14, "bold"), tags=(tag,))
            if not ok:
                return
            reg = significato(self.regole_ora, d)
            testo = reg.testo if reg else "%s non fa parte del sistema in questa situazione." % nome_dich(d)

            def entra(e):
                cv.itemconfig(lab, text=testo, fill="#ffffff")
                cv.itemconfig(r, fill=C["accento_su"])
                cv.config(cursor="hand2")

            def esce(e):
                cv.itemconfig(r, fill=C["accento"] if d == cons else "#ffffff")
                cv.config(cursor="")
            cv.tag_bind(tag, "<Enter>", entra)
            cv.tag_bind(tag, "<Leave>", esce)
            cv.tag_bind(tag, "<Button-1>", lambda e: self.clic_dich(d))
        for l in range(7):
            for s in range(5):
                tasto(l * 5 + s, x0 + s * (bw + sp), y0 + l * (bh + sp), bw)
        w3 = (5 * bw + 4 * sp - 2 * sp) // 3
        for i, d in enumerate((PASSO, CONTRO, SURCONTRO)):
            tasto(d, x0 + i * (w3 + sp), y0 + 7 * (bh + sp), w3)

    def _riquadro_fine(self, cx, cy):
        cv, g = self.cv, self.g
        ns, det, pr = g.risultato()
        k = g.contratto
        righe = []
        if k:
            serve = k["livello"] + 6
            diff = pr - serve
            esito = "mantenuto" if diff == 0 else ("mantenuto con %d in più" % diff if diff > 0 else "caduto di %d" % -diff)
            tit = "%s di %s: %s" % (nome_contratto(k), POSTI[k["dichiarante"]], esito)
            righe = ["%s: %d" % x for x in det]
            sotto = "%d punti per %s" % (abs(ns), "voi" if ns > 0 else "gli avversari")
        else:
            tit, sotto = "Tutti passano", "Nessun punto: si ridistribuisce"
        w, h = z(330), z(104) + z(20) * len(righe)
        x, y = cx - w // 2, cy - h // 2
        rett(cv, x, y, w, h, z(10), fill="#ffffff", outline="")
        cv.create_text(cx, y + z(22), text=tit, font=F(15, "bold"), fill=C["testo"], width=w - z(16))
        for i, r in enumerate(righe):
            cv.create_text(cx, y + z(46) + i * z(20), text=r, font=F(13), fill=C["tenue"])
        cv.create_text(cx, y + h - z(54), text=sotto, font=F(14, "bold"), fill=C["verde"] if ns > 0 else C["rosso"] if ns < 0 else C["tenue"])
        rett(cv, cx - z(75), y + h - z(39), z(150), z(30), z(6), fill=C["accento"], outline="", tags=("nuova",))
        cv.create_text(cx, y + h - z(24), text="Nuova smazzata", font=F(13, "bold"), fill="#2a1c00", tags=("nuova",))
        cv.tag_bind("nuova", "<Button-1>", lambda e: self._dopo(1, self.nuova))
        cv.tag_bind("nuova", "<Enter>", lambda e: cv.config(cursor="hand2"))
        cv.tag_bind("nuova", "<Leave>", lambda e: cv.config(cursor=""))


# --- pagina con elenco a sinistra ------------------------------------------
class PaginaElenco(Pagina):
    chiave = ""

    def costruisci(self, titoli, larg=230):
        self.i = 0
        c = tk.Frame(self, bg=C["fondo"])
        c.pack(fill="both", expand=True, padx=z(26), pady=(0, z(18)))
        self.el = tk.Frame(c, bg=C["fondo"], width=z(larg))
        self.el.pack(side="left", fill="y", padx=(0, z(14)))
        self.el.pack_propagate(False)
        self.voci = []
        for i, t in enumerate(titoli):
            b = Bottone(self.el, t, lambda i=i: self.apri(i), dim=13, anchor="w", justify="left", wraplength=z(larg - 30), pady=z(6))
            b.pack(fill="x", pady=z(2))
            self.voci.append(b)
        self.area = tk.Frame(c, bg=C["carta"])
        self.area.pack(side="left", fill="both", expand=True)
        self.titoli = titoli

    def evidenzia(self):
        fatti = self.app.prog.d[self.chiave]
        for i, b in enumerate(self.voci):
            b.bg0 = "#d5e8df" if i == self.i else C["carta"]
            b.config(bg=b.bg0, text=self.titoli[i] + ("  ✓" if i in fatti else ""))

    def mostra(self):
        self.apri(self.i)


class PaginaLezioni(PaginaElenco):
    chiave = "lezioni"

    def __init__(self, app):
        super().__init__(app)
        self.testata("Lezioni", "Dieci lezioni brevi, dalle regole al punteggio. Conviene seguirle in ordine.")
        self.costruisci([t for t, _ in LEZIONI])
        f = tk.Frame(self.area, bg=C["carta"])
        f.pack(side="bottom", fill="x", padx=z(20), pady=z(10))
        self.b_pre = Bottone(f, "Precedente", lambda: self.apri(self.i - 1))
        self.b_pre.pack(side="left")
        self.b_suc = Bottone(f, "Lezione letta, avanti", self.successiva, "primo")
        self.b_suc.pack(side="right")
        sb = tk.Scrollbar(self.area)
        sb.pack(side="right", fill="y")
        self.tx = TestoRicco(self.area, 15, padx=z(26), pady=z(16), yscrollcommand=sb.set)
        self.tx.pack(fill="both", expand=True)
        sb.config(command=self.tx.yview)
        t = self.tx
        t.tag_configure("tit", font=F(23, "bold", True), spacing3=z(12))
        t.tag_configure("h", font=F(17, "bold", True), spacing1=z(14), spacing3=z(6))
        t.tag_configure("p", spacing3=z(8), spacing2=z(3))
        t.tag_configure("l", lmargin1=z(10), lmargin2=z(26), spacing3=z(5), spacing2=z(3))
        t.tag_configure("did", foreground=C["tenue"], font=F(14), spacing3=z(12))
        t.tag_configure("tab", tabs=(z(230), z(330)), lmargin1=z(10), spacing1=z(3), spacing3=z(3), background="#f1f5f3")
        t.tag_configure("tabt", tabs=(z(230), z(330)), lmargin1=z(10), spacing1=z(4), spacing3=z(4), font=F(14, "bold"), background="#dbe7e1")

    def successiva(self):
        self.app.prog.segna("lezioni", self.i)
        if self.i + 1 < len(LEZIONI):
            self.apri(self.i + 1)
        else:
            self.app.vai("quiz")

    def apri(self, i):
        if not 0 <= i < len(LEZIONI):
            return
        self.i = i
        self.evidenzia()
        t = self.tx
        t.svuota()
        titolo, blocchi = LEZIONI[i]
        t.aggiungi(titolo + "\n", "tit")
        for b in blocchi:
            if b[0] == "t":
                t.aggiungi(b[1] + "\n", "p")
            elif b[0] == "h":
                t.aggiungi(b[1] + "\n", "h")
            elif b[0] == "l":
                for v in b[1]:
                    t.aggiungi("•  " + v + "\n", "l")
            elif b[0] == "tab":
                for j, r in enumerate(b[1]):
                    t.aggiungi("\t".join(r) + "\n", "tabt" if j == 0 else "tab")
                t.aggiungi("\n", "did")
            elif b[0] == "m":
                t.widget(mini_mano(t, mano_da_testo(b[1])), pady=z(4))
                t.aggiungi(b[2] + "\n", "did")
            elif b[0] == "p":
                pr = [(p, carta(c)) for p, c in b[1]]
                cv = tk.Canvas(t, width=z(400), height=z(212), bg=C["tavolo"], highlightthickness=0)
                disegna_presa(cv, pr, z(200), z(106), .78, vincitore(pr, b[2]))
                t.widget(cv, pady=z(4))
                t.aggiungi(b[3] + "\n", "did")
        t.yview_moveto(0)
        self.b_pre.abilita(i > 0)
        self.b_suc.config(text="Lezione letta, avanti" if i + 1 < len(LEZIONI) else "Finito, vai ai quiz")

    def tasto(self, e):
        if e.keysym in ("Next", "Down"):
            self.tx.yview_scroll(3, "units")
        elif e.keysym in ("Prior", "Up"):
            self.tx.yview_scroll(-3, "units")


class PaginaEsempi(PaginaElenco):
    chiave = "esempi"

    def __init__(self, app):
        super().__init__(app)
        self.testata("Esempi guidati", "Guarda una mano passo per passo, con il motivo di ogni mossa.")
        self.passo = 0
        self.costruisci([e["titolo"] for e in ESEMPI])
        f = tk.Frame(self.area, bg=C["carta"])
        f.pack(side="bottom", fill="x", padx=z(16), pady=z(10))
        self.b_ind = Bottone(f, "Indietro", lambda: self.muovi(-1))
        self.b_ind.pack(side="left")
        Bottone(f, "Dall'inizio", lambda: self.apri(self.i)).pack(side="left", padx=z(8))
        self.b_av = Bottone(f, "Avanti", lambda: self.muovi(1), "primo")
        self.b_av.pack(side="right")
        self.lb = tk.Label(f, bg=C["carta"], fg=C["tenue"], font=F(13))
        self.lb.pack(side="right", padx=z(12))
        self.tx = TestoRicco(self.area, 15, height=4, padx=z(18), pady=z(10))
        self.tx.pack(side="bottom", fill="x")
        self.tx.tag_configure("b", font=F(15, "bold"))
        self.cv = tk.Canvas(self.area, bg=C["tavolo"], highlightthickness=0)
        self.cv.pack(fill="both", expand=True)
        self.cv.bind("<Configure>", lambda e: self.disegna())

    def apri(self, i):
        self.i, self.passo = i, 0
        self.evidenzia()
        self.disegna()

    def muovi(self, d):
        e = ESEMPI[self.i]
        n = self.passo + d
        if n > len(e["mosse"]):
            if self.i + 1 < len(ESEMPI):
                self.apri(self.i + 1)
            return
        self.passo = max(0, n)
        if self.passo == len(e["mosse"]):
            self.app.prog.segna("esempi", self.i)
            self.evidenzia()
        self.disegna()

    def tasto(self, e):
        if e.keysym in ("Right", "Return", "space"):
            self.muovi(1)
        elif e.keysym == "Left":
            self.muovi(-1)

    def disegna(self):
        e, cv = ESEMPI[self.i], self.cv
        cv.delete("all")
        W, H = cv.winfo_width(), cv.winfo_height()
        n = len(e["mosse"])
        self.lb.config(text="Passo %d di %d" % (self.passo, n))
        self.b_ind.abilita(self.passo > 0)
        self.b_av.config(text="Avanti" if self.passo < n else "Esempio seguente")
        self.b_av.abilita(self.passo < n or self.i + 1 < len(ESEMPI))
        t = self.tx
        t.svuota()
        if W < 50:
            return
        if e["tipo"] == "gioco":
            mani = [mano_da_testo(m) for m in e["mani"]]
            turno, presa, vince, chi = e["turno"], [], None, None
            v = [0, 0]
            for c, _ in e["mosse"][:self.passo]:
                if len(presa) == 4:
                    presa = []
                c = carta(c)
                mani[turno].remove(c)
                presa.append((turno, c))
                chi, vince = turno, None
                turno = (turno + 1) % 4
                if len(presa) == 4:
                    vince = turno = vincitore(presa, e["atout"])
                    v[vince % 2] += 1
            s = .86
            ch = z(CH * s)
            cy = H // 2
            at = e["atout"]
            disegna_ventaglio(cv, ordine(mani[0], at), W // 2, z(8), z(320), s)
            disegna_ventaglio(cv, ordine(mani[2], at), W // 2, H - ch - z(8), z(320), s)
            disegna_ventaglio(cv, ordine(mani[3], at), z(100), cy - ch // 2, z(180), s)
            disegna_ventaglio(cv, ordine(mani[1], at), W - z(100), cy - ch // 2, z(180), s)
            for p, x, y in ((0, W // 2 - z(170), z(28)), (2, W // 2 - z(170), H - z(28)), (3, z(100), cy - ch // 2 - z(16)), (1, W - z(100), cy - ch // 2 - z(16))):
                att = p == turno and self.passo < n
                cv.create_text(x, y, text=("► " if att else "") + POSTI[p], fill=C["accento_su"] if att else "#d5e6df", font=F(14, "bold"))
            disegna_presa(cv, presa, W // 2, cy, min(.8, (H - 2 * ch - z(30)) / float(z(CH * 2.15))), vince, False)
            cv.create_text(z(14), z(12), anchor="nw", fill="#ffffff", font=F(13),
                           text="%s\nPrese: voi %d, difesa %d" % ("Senza atout" if at == SA else "Atout " + NOMI_SEMI[at], v[0], v[1]))
        else:
            mN, mS = mano_da_testo(e["nord"]), mano_da_testo(e["sud"])
            s = .86
            ch = z(CH * s)
            disegna_ventaglio(cv, ordine(mN), W // 2, z(30), W - z(30), s)
            disegna_ventaglio(cv, ordine(mS), W // 2, H - ch - z(8), W - z(30), s)
            cv.create_text(W // 2, z(16), text="Nord: " + descrivi_mano(mN), fill="#ffffff", font=F(13))
            cv.create_text(W // 2, H - ch - z(22), text="Sud: " + descrivi_mano(mS), fill="#ffffff", font=F(13))
            y0 = z(30) + ch + z(14)
            y1 = H - ch - z(36)
            w = z(340)
            x0 = W // 2 - w // 2
            rett(cv, x0, y0, w, y1 - y0, z(8), fill="#ffffff", outline="")
            for p in range(4):
                cv.create_text(x0 + w * (2 * p + 1) // 8, y0 + z(16), text=POSTI[p], font=F(13, "bold"), fill=C["tenue"])
            chi = None
            for i, (d, _) in enumerate(e["mosse"][:self.passo]):
                k = e["mazziere"] + i
                chi = k % 4
                q = dich(d)
                cv.create_text(x0 + w * (2 * chi + 1) // 8, y0 + z(40) + (k // 4) * z(24), text=nome_dich(q), font=F(16, "bold" if q != PASSO else "normal"),
                               fill=COL_SEMI[q % 5] if q >= 0 else C["testo"])
        if self.passo == 0:
            t.aggiungi(e["intro"])
        else:
            mossa, testo = e["mosse"][self.passo - 1]
            nome = nome_carta(carta(mossa)) if e["tipo"] == "gioco" else nome_dich(dich(mossa))
            t.aggiungi("%s, %s. " % (POSTI[chi], nome), "b")
            t.aggiungi(testo)


# --- pagina: quiz -----------------------------------------------------------
class PaginaQuiz(Pagina):
    N = 10

    def __init__(self, app):
        super().__init__(app)
        self.dentro = None
        self.stato = "menu"

    def mostra(self):
        if self.stato == "menu":
            self.menu()

    def pulisci(self):
        if self.dentro:
            self.dentro.destroy()
        for w in self.winfo_children():
            w.destroy()
        self.dentro = tk.Frame(self, bg=C["fondo"])

    def menu(self):
        self.stato = "menu"
        self.pulisci()
        self.testata("Quiz", "Dieci domande per volta, con la spiegazione dopo ogni risposta. Le mani sono sempre nuove.")
        self.dentro.pack(fill="both", expand=True, padx=z(26))
        for i in range(2):
            self.dentro.columnconfigure(i, weight=1, uniform="q")
        for i, (k, nome, desc) in enumerate(CATEGORIE):
            q = self.app.prog.d["quiz"].get(k)
            f = tk.Frame(self.dentro, bg=C["carta"], cursor="hand2", takefocus=1, highlightthickness=1,
                         highlightbackground=C["bordo"], highlightcolor=C["accento"])
            f.grid(row=i // 2, column=i % 2, sticky="ew", padx=z(5), pady=z(5))
            a = tk.Label(f, text=nome, bg=C["carta"], fg=C["testo"], font=F(16, "bold"), anchor="w")
            a.pack(fill="x", padx=z(16), pady=(z(10), 0))
            b = tk.Label(f, text=desc, bg=C["carta"], fg=C["tenue"], font=F(13), anchor="w")
            b.pack(fill="x", padx=z(16))
            c = tk.Label(f, text="Risposte esatte: %d su %d" % (q["giuste"], q["fatte"]) if q else "Ancora da provare",
                         bg=C["carta"], fg=C["verde"] if q else C["tenue"], font=F(12), anchor="w")
            c.pack(fill="x", padx=z(16), pady=(z(2), z(10)))
            for w in (f, a, b, c):
                w.bind("<Button-1>", lambda e, k=k: self.inizia(k))
                w.bind("<Enter>", lambda e, x=(f, a, b, c): [y.config(bg="#e3ebe7") for y in x])
                w.bind("<Leave>", lambda e, x=(f, a, b, c): [y.config(bg=C["carta"]) for y in x])
            f.bind("<Return>", lambda e, k=k: self.inizia(k))
        Bottone(self.dentro, "Quiz misto, da tutte le categorie", lambda: self.inizia("misto"), "primo", 15, pady=z(10)).grid(
            row=5, column=0, columnspan=2, sticky="ew", padx=z(5), pady=z(12))

    def inizia(self, cat):
        self.cat, self.num, self.giuste, self.usate, self.errori = cat, 0, 0, set(), []
        self.stato = "domanda"
        self.prossima()

    def prossima(self):
        if self.num >= self.N:
            self.fine()
            return
        self.num += 1
        self.q = q = crea_domanda(self.cat, random, self.usate)
        self.risposto = False
        self.pulisci()
        nome = dict((k, n) for k, n, _ in CATEGORIE)[q["cat"]]
        self.dentro.pack(fill="both", expand=True, padx=z(40), pady=z(16))
        d = self.dentro
        su = tk.Frame(d, bg=C["fondo"])
        su.pack(fill="x")
        tk.Label(su, text="%s, domanda %d di %d" % (nome, self.num, self.N), bg=C["fondo"], fg=C["tenue"], font=F(14)).pack(side="left")
        Bottone(su, "Esci dal quiz", self.menu, dim=12, pady=z(4)).pack(side="right")
        tk.Label(su, text="Esatte: %d" % self.giuste, bg=C["fondo"], fg=C["verde"], font=F(14, "bold")).pack(side="right", padx=z(14))
        t = TestoRicco(d, 19, height=2, bg=C["fondo"], pady=z(8))
        t.pack(fill="x", pady=(z(6), 0))
        t.aggiungi(q["testo"])
        t.altezza_auto(1, 4)
        if "presa" in q:
            cv = tk.Canvas(d, width=z(460), height=z(262), bg=C["tavolo"], highlightthickness=0)
            disegna_presa(cv, q["presa"], z(230), z(131), .95)
            cv.pack(anchor="w", pady=z(8))
        elif "mano" in q:
            f = tk.Frame(d, bg=C["tavolo"])
            f.pack(anchor="w", pady=z(8))
            mini_mano(f, q["mano"], C["tavolo"], .95).pack(padx=z(14), pady=z(12))
        self.bott = []
        corte = all(len(o) <= 7 for o in q["opzioni"])
        fo = tk.Frame(d, bg=C["fondo"])
        fo.pack(fill="x", pady=z(6))
        for i, o in enumerate(q["opzioni"]):
            b = Bottone(fo, "%d.  %s" % (i + 1, o), lambda i=i: self.rispondi(i), dim=16, anchor="w", pady=z(8), padx=z(16))
            if corte:
                b.pack(side="left", padx=(0, z(10)))
                b.config(width=9)
            else:
                b.pack(fill="x", pady=z(3))
            self.bott.append(b)
        self.f_sp = tk.Frame(d, bg=C["fondo"])
        self.f_sp.pack(fill="x", pady=z(8))
        tk.Label(self.f_sp, text="Puoi rispondere anche con i tasti 1-%d." % len(q["opzioni"]), bg=C["fondo"], fg=C["tenue"], font=F(12)).pack(anchor="w")

    def rispondi(self, i):
        if self.risposto or i >= len(self.q["opzioni"]):
            return
        self.risposto = True
        q = self.q
        ok = i == q["giusta"]
        self.giuste += ok
        self.app.prog.quiz(q["cat"], ok)
        if not ok:
            self.errori.append((q["testo"], q["opzioni"][i], q["opzioni"][q["giusta"]]))
        for j, b in enumerate(self.bott):
            b.abilita(False)
            if j == q["giusta"]:
                b.colore(C["verde_ch"], C["verde"])
                b.config(text=b.cget("text") + "  ✓")
            elif j == i:
                b.colore(C["rosso_ch"], C["rosso"])
                b.config(text=b.cget("text") + "  ✗")
        for w in self.f_sp.winfo_children():
            w.destroy()
        t = TestoRicco(self.f_sp, 15, height=3, padx=z(16), pady=z(12), bg=C["verde_ch"] if ok else C["rosso_ch"])
        t.tag_configure("b", font=F(15, "bold"))
        t.pack(fill="x")
        t.aggiungi("Esatto. " if ok else "No. Risposta esatta: %s. " % q["opzioni"][q["giusta"]], "b")
        t.aggiungi(q["spiega"])
        t.altezza_auto(2, 7)
        Bottone(self.f_sp, "Avanti" if self.num < self.N else "Vedi il risultato", self.prossima, "primo", 14).pack(anchor="e", pady=z(10))

    def fine(self):
        self.stato = "menu"
        self.pulisci()
        n = self.giuste
        self.testata("%d risposte esatte su %d" % (n, self.N),
                     "Ottimo, puoi passare a un argomento nuovo." if n >= 9 else "Buon risultato. Rivedi gli errori qui sotto." if n >= 6 else
                     "Rileggi la lezione su questo argomento e riprova.")
        self.dentro.pack(fill="both", expand=True, padx=z(26), pady=z(6))
        f = tk.Frame(self.dentro, bg=C["fondo"])
        f.pack(side="bottom", fill="x", pady=z(14))
        Bottone(f, "Altre dieci domande", lambda: self.inizia(self.cat), "primo", 14).pack(side="left")
        Bottone(f, "Torna ai quiz", self.menu, dim=14).pack(side="left", padx=z(10))
        Bottone(f, "Vai alle lezioni", lambda: self.app.vai("lezioni"), dim=14).pack(side="left")
        if self.errori:
            t = TestoRicco(self.dentro, 15, padx=z(20), pady=z(14))
            t.pack(fill="both", expand=True)
            t.tag_configure("b", font=F(15, "bold"))
            for d, r, g in self.errori:
                t.aggiungi(d + "\n", "b")
                t.aggiungi("Hai risposto %s, la risposta esatta era %s.\n\n" % (r, g))

    def tasto(self, e):
        if self.stato != "domanda":
            return
        if e.char and e.char in "1234":
            self.rispondi(int(e.char) - 1)
        elif e.keysym in ("Return", "space", "Right") and self.risposto:
            self.prossima()


# --- pagine: glossario e progressi -----------------------------------------
class PaginaGlossario(Pagina):
    def __init__(self, app):
        super().__init__(app)
        self.testata("Glossario", "Le parole del bridge, spiegate in una riga.")
        f = tk.Frame(self, bg=C["fondo"])
        f.pack(fill="x", padx=z(26), pady=(0, z(8)))
        tk.Label(f, text="Cerca", bg=C["fondo"], fg=C["tenue"], font=F(14)).pack(side="left")
        self.v = tk.StringVar()
        self.en = tk.Entry(f, textvariable=self.v, font=F(15), bd=0, highlightthickness=1, highlightbackground=C["bordo"],
                           highlightcolor=C["accento"], bg=C["carta"], fg=C["testo"], insertbackground=C["testo"])
        self.en.pack(side="left", padx=z(10), ipady=z(5), ipadx=z(6))
        self.v.trace_add("write", lambda *a: self.riempi())
        a = tk.Frame(self, bg=C["carta"])
        a.pack(fill="both", expand=True, padx=z(26), pady=(0, z(18)))
        sb = tk.Scrollbar(a)
        sb.pack(side="right", fill="y")
        self.tx = TestoRicco(a, 15, padx=z(22), pady=z(14), yscrollcommand=sb.set)
        self.tx.pack(fill="both", expand=True)
        sb.config(command=self.tx.yview)
        self.tx.tag_configure("b", font=F(15, "bold"))
        self.tx.tag_configure("d", spacing3=z(9))
        self.riempi()

    def riempi(self):
        k = self.v.get().strip().lower()
        self.tx.svuota()
        n = 0
        for p, d in GLOSSARIO:
            if k in p.lower() or k in d.lower():
                self.tx.aggiungi(p + ". ", "b")
                self.tx.aggiungi(d + "\n", "d")
                n += 1
        if not n:
            self.tx.aggiungi("Nessuna voce contiene questa parola.")


class PaginaProgressi(Pagina):
    def __init__(self, app):
        super().__init__(app)
        self.dentro = None

    def mostra(self):
        for w in self.winfo_children():
            w.destroy()
        p = self.app.prog.d
        self.testata("I tuoi progressi", "Salvati su questo computer.")
        f = tk.Frame(self, bg=C["carta"])
        f.pack(fill="x", padx=z(26), pady=z(4))
        g = p["partite"]
        righe = [("Lezioni lette", "%d su %d" % (len(p["lezioni"]), len(LEZIONI))),
                 ("Esempi completati", "%d su %d" % (len(p["esempi"]), len(ESEMPI))),
                 ("Smazzate giocate", str(g["giocate"])),
                 ("Contratti mantenuti", "%d su %d" % (g["mantenuti"], g["contratti"])),
                 ("Saldo punti contro il computer", "%+d" % g["punti"] if g["punti"] else "0")]
        for i, (a, b) in enumerate(righe):
            tk.Label(f, text=a, bg=C["carta"], fg=C["testo"], font=F(15), anchor="w").grid(row=i, column=0, sticky="w", padx=z(20), pady=z(5))
            tk.Label(f, text=b, bg=C["carta"], fg=C["testo"], font=F(15, "bold"), anchor="w").grid(row=i, column=1, sticky="w", padx=z(20))
        tk.Label(self, text="Quiz", bg=C["fondo"], fg=C["testo"], font=F(18, "bold", True)).pack(anchor="w", padx=z(26), pady=(z(16), z(4)))
        f = tk.Frame(self, bg=C["carta"])
        f.pack(fill="x", padx=z(26))
        for i, (k, nome, _) in enumerate(CATEGORIE):
            q = p["quiz"].get(k, {"fatte": 0, "giuste": 0})
            tk.Label(f, text=nome, bg=C["carta"], fg=C["testo"], font=F(14), anchor="w").grid(row=i, column=0, sticky="w", padx=z(20), pady=z(4))
            cv = tk.Canvas(f, width=z(260), height=z(12), bg="#e3ebe7", highlightthickness=0)
            cv.grid(row=i, column=1)
            if q["fatte"]:
                cv.create_rectangle(0, 0, z(260) * q["giuste"] // q["fatte"], z(12), fill=C["verde"], outline="")
            tk.Label(f, text="%d su %d (%d%%)" % (q["giuste"], q["fatte"], round(100 * q["giuste"] / q["fatte"])) if q["fatte"] else "da provare",
                     bg=C["carta"], fg=C["tenue"], font=F(13)).grid(row=i, column=2, sticky="w", padx=z(14))
        Bottone(self, "Azzera i progressi", self.azzera, dim=13).pack(anchor="w", padx=z(26), pady=z(14))

    def azzera(self):
        if messagebox.askyesno("Azzera i progressi", "Cancellare lezioni lette, risultati dei quiz e partite? Non si può annullare."):
            try:
                os.remove(FILE_PROGRESSI)
            except OSError:
                pass
            self.app.prog = Progressi()
            self.mostra()


# --- applicazione -----------------------------------------------------------
class App:
    MENU = [("lezioni", "Lezioni", PaginaLezioni), ("esempi", "Esempi guidati", PaginaEsempi), ("quiz", "Quiz", PaginaQuiz),
            ("gioca", "Gioca", PaginaGioca), ("glossario", "Glossario", PaginaGlossario), ("progressi", "Progressi", PaginaProgressi)]

    def __init__(self, scala=None):
        global _scala
        if sys.platform == "win32":
            try:
                import ctypes
                ctypes.windll.shcore.SetProcessDpiAwareness(1)
            except Exception:
                pass
        self.root = r = tk.Tk()
        r.withdraw()
        sw, sh = r.winfo_screenwidth(), r.winfo_screenheight()
        dpi = r.winfo_fpixels("1i") / 96.0 if sys.platform == "win32" else 1.0
        _scala = scala or max(.8, min(max(1.0, dpi), sw / 1200.0, (sh - 70) / 740.0))
        r.title("Scuola di Bridge")
        L, A = min(z(1180), sw), min(z(740), sh - 60)
        r.geometry("%dx%d+%d+%d" % (L, A, max(0, (sw - L) // 2), max(0, (sh - A) // 2 - 20)))
        r.minsize(min(z(1040), sw), min(z(660), sh - 60))
        r.configure(bg=C["fondo"])
        r.report_callback_exception = self.errore
        self.prog = Progressi()
        lato = tk.Frame(r, bg=C["lato"], width=z(168))
        lato.pack(side="left", fill="y")
        lato.pack_propagate(False)
        tk.Label(lato, text="Scuola\ndi Bridge", bg=C["lato"], fg="#ffffff", font=F(23, "bold", True), justify="left", anchor="w").pack(
            fill="x", padx=z(16), pady=(z(20), z(4)))
        tk.Label(lato, text="♠ ♥ ♦ ♣", bg=C["lato"], fg=C["accento"], font=F(18), anchor="w").pack(fill="x", padx=z(16), pady=(0, z(16)))
        self.corpo = tk.Frame(r, bg=C["fondo"])
        self.corpo.pack(side="left", fill="both", expand=True)
        self.bm, self.pagine, self.classi = {}, {}, {}
        for k, nome, cl in self.MENU:
            b = Bottone(lato, nome, lambda k=k: self.vai(k), "lato", 15, anchor="w", padx=z(16), pady=z(9))
            b.pack(fill="x")
            self.bm[k], self.classi[k] = b, cl
        self.ora = None
        r.bind("<Key>", self._tasto)
        r.deiconify()
        self.vai("lezioni" if not self.prog.d["lezioni"] else "gioca")

    def errore(self, tipo, val, tb):
        import traceback
        testo = "".join(traceback.format_exception(tipo, val, tb))
        try:
            sys.stderr.write(testo)
        except Exception:
            pass
        messagebox.showerror("Errore", "Qualcosa non ha funzionato:\n%s\n\nPremi «Nuova smazzata» o cambia pagina per continuare." % val)

    def _tasto(self, e):
        if self.ora and not isinstance(e.widget, tk.Entry):
            self.pagine[self.ora].tasto(e)

    def vai(self, k):
        if self.ora:
            self.pagine[self.ora].nascondi()
            self.pagine[self.ora].pack_forget()
            b = self.bm[self.ora]
            b.bg0 = C["lato"]
            b.colore(C["lato"], C["lato_testo"])
        if k not in self.pagine:
            self.pagine[k] = self.classi[k](self)
        self.ora = k
        b = self.bm[k]
        b.bg0 = C["lato_su"]
        b.colore(C["lato_su"], "#ffffff")
        self.pagine[k].pack(fill="both", expand=True)
        self.root.update_idletasks()
        self.pagine[k].mostra()


def main():
    if tk is None:
        print("Manca tkinter. Su Ubuntu/Debian installalo con: sudo apt install python3-tk")
        return 1
    App().root.mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
