/* Scuola di Bridge - motore di gioco.
   Carte, licita (quinta nobile), punteggio e gioco del computer. Nessuna dipendenza.
   Carta = intero 0..51: seme*13 + rango (0 = Due ... 12 = Asso).
   Semi: 0 fiori, 1 quadri, 2 cuori, 3 picche, 4 senza atout.
   Posti in senso orario: 0 Nord, 1 Est, 2 Sud, 3 Ovest.
   Dichiarazione = (livello-1)*5 + seme; -1 passo, -2 contro, -3 surcontro. */
'use strict';
const Bridge = (() => {
  const SIMB = ['♣', '♦', '♥', '♠', 'SA'];
  const NOMI_SEMI = ['fiori', 'quadri', 'cuori', 'picche', 'senza atout'];
  const RANGHI = ['2', '3', '4', '5', '6', '7', '8', '9', '10', 'J', 'Q', 'K', 'A'];
  const NOMI_RANGHI = ['Due', 'Tre', 'Quattro', 'Cinque', 'Sei', 'Sette', 'Otto', 'Nove', 'Dieci', 'Fante', 'Dama', 'Re', 'Asso'];
  const POSTI = ['Nord', 'Est', 'Sud', 'Ovest'];
  const SUD = 2, PASSO = -1, CONTRO = -2, SURCONTRO = -3;
  const FIORI = 0, QUADRI = 1, CUORI = 2, PICCHE = 3, SA = 4;

  const semeDi = c => Math.floor(c / 13);
  const liv = (l, s) => (l - 1) * 5 + s;
  const livDi = d => Math.floor(d / 5) + 1;
  const opposti = (a, b) => Math.abs(a - b) % 2 === 1;
  const serie = (a, b) => { const v = []; for (let i = a; i < b; i++) v.push(i); return v; };

  const nomeCarta = c => RANGHI[c % 13] + SIMB[semeDi(c)];
  const nomeCartaEstesa = c => `${NOMI_RANGHI[c % 13]} di ${NOMI_SEMI[semeDi(c)]}`;
  const carta = t => ({ '♣': 0, '♦': 1, '♥': 2, '♠': 3 })[t[0]] * 13 + RANGHI.indexOf(t.slice(1));

  function manoDaTesto(testo) {          // 'AK52.QJ4.K73.J62' = picche.cuori.quadri.fiori
    const out = [];
    testo.split('.').forEach((blocco, i) => {
      for (const ch of blocco) out.push((3 - i) * 13 + RANGHI.indexOf(ch === 'T' ? '10' : ch));
    });
    return out;
  }

  function nomeDich(d) {
    if (d === PASSO) return 'Passo';
    if (d === CONTRO) return 'Contro';
    if (d === SURCONTRO) return 'Surcontro';
    return livDi(d) + SIMB[d % 5];
  }

  function dich(t) {
    if (t === 'P') return PASSO;
    if (t === 'X') return CONTRO;
    return liv(+t[0], SIMB.indexOf(t.slice(1)));
  }

  function lunghezze(mano) {
    const n = [0, 0, 0, 0];
    for (const c of mano) n[semeDi(c)]++;
    return n;
  }
  const punti = mano => mano.reduce((t, c) => t + Math.max(0, c % 13 - 8), 0);

  function puntiSostegno(mano, seme) {   // punti onori + punti di corto, con il fit
    const n = lunghezze(mano);
    if (n[seme] < 3) return punti(mano);
    const tab = n[seme] >= 4 ? [5, 3, 1] : [3, 2, 1];
    let t = punti(mano);
    for (let s = 0; s < 4; s++) if (s !== seme) t += tab[n[s]] || 0;
    return t;
  }

  function bilanciata(n) {
    const m = [...n].sort((a, b) => a - b);
    return (m[0] >= 2 && m[1] >= 3) || m.join() === '2,3,3,5';
  }

  function fermo(mano, seme) {           // Asso, Re secondo, Dama terza, Fante quarto
    const r = mano.filter(c => semeDi(c) === seme).map(c => c % 13), n = r.length;
    return r.includes(12) || (r.includes(11) && n >= 2) || (r.includes(10) && n >= 3) || (r.includes(9) && n >= 4);
  }

  function descriviMano(mano) {
    const n = lunghezze(mano);
    return `${punti(mano)} punti onori, distribuzione ${n[3]}-${n[2]}-${n[1]}-${n[0]} (♠-♥-♦-♣), ${bilanciata(n) ? 'bilanciata' : 'sbilanciata'}`;
  }

  function mescola(v) {
    for (let i = v.length - 1; i > 0; i--) {
      const j = Math.floor(Math.random() * (i + 1));
      [v[i], v[j]] = [v[j], v[i]];
    }
    return v;
  }
  const decr = (a, b) => b - a;
  function distribuisci() {
    const m = mescola(serie(0, 52));
    return [0, 1, 2, 3].map(i => m.slice(i * 13, i * 13 + 13).sort(decr));
  }

  /* ---------------------------------------------------------------- licita */
  class Asta {
    constructor(mazziere, chiamate = []) { this.mazziere = mazziere; this.chiamate = [...chiamate]; }
    turno() { return (this.mazziere + this.chiamate.length) % 4; }
    diTurno(i) { return (this.mazziere + i) % 4; }
    ultima() {                           // [dichiarazione, posto, moltiplicatore]
      let m = 1;
      for (let i = this.chiamate.length - 1; i >= 0; i--) {
        const c = this.chiamate[i];
        if (c >= 0) return [c, this.diTurno(i), m];
        if (c === CONTRO) m = Math.max(m, 2);
        else if (c === SURCONTRO) m = 4;
      }
      return [null, null, 1];
    }
    finita() {
      const c = this.chiamate;
      return c.length >= 4 && c.slice(-3).every(x => x === PASSO);
    }
    legale(d) {
      const [ult, chi, m] = this.ultima();
      if (d === PASSO) return true;
      if (d >= 0) return d < 35 && (ult === null || d > ult);
      if (ult === null) return false;
      const avv = opposti(chi, this.turno());
      return d === CONTRO ? avv && m === 1 : !avv && m === 2;
    }
    contratto() {
      const [ult, chi, molt] = this.ultima();
      if (ult === null) return null;
      const seme = ult % 5;
      for (let i = 0; i < this.chiamate.length; i++) {
        const c = this.chiamate[i], p = this.diTurno(i);
        if (c >= 0 && c % 5 === seme && !opposti(p, chi)) return { livello: livDi(ult), seme, dichiarante: p, molt };
      }
      return null;
    }
    piu(d) { return new Asta(this.mazziere, [...this.chiamate, d]); }
  }

  const nuovaInfo = () => ({ lo: 0, hi: 37, minimo: [0, 0, 0, 0], massimo: [13, 13, 13, 13], bil: false, forzante: false, sistema: null });

  function stima(i) {                    // punti probabili del compagno
    if (i.hi - i.lo <= 4) return (i.lo + i.hi) / 2;
    if (i.lo === 0 && i.hi <= 9) return 4;
    if (i.hi <= 17 && i.lo >= 8) return i.lo + 2;
    return i.lo + (i.hi - i.lo <= 7 ? 1 : 0);
  }

  /* Una regola dice quando si fa una dichiarazione e che cosa promette.
     Le stesse regole servono al computer, ai consigli e alle spiegazioni. */
  function R(d, lo, hi, testo, o = {}) {
    return { d, lo, hi, testo, lung: o.lung || {}, maxl: o.maxl || {}, bil: !!o.bil, forz: !!o.forz,
      sost: o.sost === undefined ? null : o.sost, extra: o.extra || null, sis: o.sis || null, gen: false };
  }
  function vale(r, mano, n, pt) {
    const p = r.sost !== null ? puntiSostegno(mano, r.sost) : pt;
    if (p < r.lo || p > r.hi) return false;
    for (const s in r.lung) if (n[s] < r.lung[s]) return false;
    for (const s in r.maxl) if (n[s] > r.maxl[s]) return false;
    if (r.bil && !bilanciata(n)) return false;
    return !r.extra || r.extra(mano, n);
  }

  function semeApertura(n) {
    const m = Math.max(...n);
    if (m >= 5) return n.lastIndexOf(m);
    if (n[QUADRI] === 4) return QUADRI;
    if (n[FIORI] === 4) return FIORI;
    return n[QUADRI] > n[FIORI] ? QUADRI : FIORI;
  }
  const S = s => SIMB[s], N = s => NOMI_SEMI[s];

  function rApertura(quarto) {
    const noNobQuinto = (m, n) => n[2] < 5 && n[3] < 5;
    const out = [
      R(liv(2, FIORI), 22, 37, "2♣ è l'apertura forte: 22 o più punti, qualsiasi distribuzione. Il compagno non può passare.", { forz: true, sis: '2f' }),
      R(liv(2, SA), 20, 21, '2SA: mano bilanciata di 20-21 punti.', { bil: true, sis: '2sa', extra: noNobQuinto }),
      R(liv(1, SA), 15, 17, '1SA: mano bilanciata di 15-17 punti senza un nobile quinto.', { bil: true, sis: '1sa', extra: noNobQuinto }),
    ];
    for (const s of [PICCHE, CUORI])
      out.push(R(liv(1, s), 12, 21, `1${S(s)}: 12-21 punti e almeno 5 carte di ${N(s)} (quinta nobile).`, { lung: { [s]: 5 }, extra: (m, n) => semeApertura(n) === s }));
    out.push(R(liv(1, QUADRI), 12, 21, '1♦: 12-21 punti, nessun nobile quinto, quadri almeno terze (di solito 4 o più).', { lung: { 1: 3 }, extra: (m, n) => semeApertura(n) === QUADRI }));
    out.push(R(liv(1, FIORI), 12, 21, '1♣: 12-21 punti, nessun nobile quinto, fiori almeno terze.', { lung: { 0: 3 }, extra: (m, n) => semeApertura(n) === FIORI }));
    for (const s of [PICCHE, CUORI, QUADRI, FIORI])
      out.push(R(liv(3, s), 6, 10, `3${S(s)}: apertura di sbarramento, 6-10 punti e almeno 7 carte di ${N(s)}. Toglie spazio agli avversari.`, { lung: { [s]: 7 } }));
    if (!quarto) for (const s of [PICCHE, CUORI, QUADRI])
      out.push(R(liv(2, s), 6, 10, `2${S(s)}: sottoapertura, 6-10 punti e un seme sesto di ${N(s)}.`, { lung: { [s]: 6 }, maxl: { [s]: 6 } }));
    out.push(R(PASSO, 0, 11, 'Passo: meno di 12 punti e nessuna mano adatta a uno sbarramento.'));
    return out;
  }

  function rIntervento(ult, semiAvv) {
    const out = [], lv = livDi(ult), sm = ult % 5;
    if (sm === SA) {
      out.push(R(CONTRO, lv === 1 ? 16 : 19, 37, 'Contro su senza atout: mano forte, per punire.'));
      if (lv === 1) for (const s of [PICCHE, CUORI, QUADRI, FIORI]) {
        const d = liv(2, s);
        out.push(R(d, 10, 15, `Intervento a ${nomeDich(d)}: buon seme almeno sesto e 10-15 punti.`, { lung: { [s]: 6 } }));
      }
      out.push(R(PASSO, 0, 37, "Passo: non c'è una mano adatta per intervenire."));
      return out;
    }
    const ferm = m => semiAvv.every(s => fermo(m, s));
    if (lv === 1) out.push(R(liv(1, SA), 15, 18, 'Intervento a 1SA: 15-18 punti, mano bilanciata e fermo nel seme avversario.', { bil: true, extra: ferm }));
    const altri = [0, 1, 2, 3].filter(s => !semiAvv.includes(s));
    if (lv <= 3) {
      for (const s of [...altri].reverse()) {
        let d = s + (lv - 1) * 5;
        if (d <= ult) d += 5;
        const l2 = livDi(d);
        if (l2 <= 3) {
          const minp = l2 === 1 ? 8 : l2 === 2 ? 11 : 13, lu = l2 < 3 ? 5 : 6;
          out.push(R(d, minp, 16, `Intervento a ${nomeDich(d)}: ${minp}-16 punti e almeno ${lu} carte di ${N(s)}.`,
            { lung: { [s]: lu }, extra: (m, n) => n[s] === Math.max(...altri.map(x => n[x])) }));
        }
        if (d + 5 < liv(4, 0) && l2 <= 2 && lv === 1) {
          const lu = l2 === 1 ? 6 : 7;
          out.push(R(d + 5, 5, 10, `Intervento a salto: sbarramento con ${lu} carte di ${N(s)} e pochi punti.`, { lung: { [s]: lu } }));
        }
      }
      const lung = {}, maxl = {};
      altri.forEach(s => { lung[s] = 3; });
      semiAvv.forEach(s => { maxl[s] = 2; });
      out.push(R(CONTRO, 12 + Math.max(0, lv - 1), 37, 'Contro informativo: apertura con almeno 3 carte in ogni seme non dichiarato. Chiede al compagno di scegliere il seme.', { lung, maxl, forz: true, sis: 'info' }));
      out.push(R(CONTRO, 17, 37, 'Contro informativo con mano forte (17 o più punti).', { forz: true, sis: 'info' }));
    }
    out.push(R(PASSO, 0, 37, 'Passo: mancano i punti, la lunghezza o la distribuzione per intervenire.'));
    return out;
  }

  function rRispostaSa(lv) {
    const k = lv === 1 ? 8 : 4, sub = lv + 1;
    const out = [
      R(liv(sub, QUADRI), 0, 37, `${sub}♦ è transfer: promette almeno 5 carte di cuori. L'apertore dichiara cuori.`, { lung: { 2: 5 }, extra: (m, n) => n[2] >= n[3], forz: true, sis: 'tr2' }),
      R(liv(sub, CUORI), 0, 37, `${sub}♥ è transfer: promette almeno 5 carte di picche. L'apertore dichiara picche.`, { lung: { 3: 5 }, forz: true, sis: 'tr3' }),
      R(liv(sub, FIORI), k, 37, `${sub}♣ è la Stayman: chiede all'apertore se ha un nobile quarto. Promette ${k} o più punti e un nobile quarto.`, { extra: (m, n) => n[2] === 4 || n[3] === 4, forz: true, sis: 'stay' }),
    ];
    if (lv === 1) out.push(
      R(liv(2, SA), 8, 9, '2SA: invito a manche, 8-9 punti senza nobili quarti.'),
      R(liv(3, SA), 10, 15, '3SA: 10-15 punti. Insieme ne avete almeno 25: manche.'),
      R(liv(4, SA), 16, 17, "4SA: invito a slam (non chiede gli Assi quando segue un'apertura a senza atout)."),
      R(liv(6, SA), 18, 21, '6SA: almeno 33 punti in linea, piccolo slam.'),
      R(liv(7, SA), 22, 37, '7SA: almeno 37 punti in linea, grande slam.'),
      R(PASSO, 0, 7, 'Passo: con 0-7 punti la manche è lontana.'));
    else out.push(
      R(liv(3, SA), 4, 10, '3SA: con 4-10 punti la linea ne ha almeno 24, manche.'),
      R(liv(4, SA), 11, 12, '4SA: invito a slam.'),
      R(liv(6, SA), 13, 16, '6SA: almeno 33 punti in linea, piccolo slam.'),
      R(liv(7, SA), 17, 37, '7SA: almeno 37 punti in linea.'),
      R(PASSO, 0, 3, 'Passo: troppo pochi punti per la manche.'));
    return out;
  }

  function rRispostaSeme(s, avv) {       // avv = intervento dell'avversario o null
    const out = [], libero = avv === null;
    const fmn = !libero && avv % 5 !== SA ? m => fermo(m, avv % 5) : null;
    if (s >= CUORI) out.push(
      R(liv(2, s), 6, 9, `2${S(s)}: appoggio semplice, almeno 3 carte e 6-9 punti di sostegno.`, { lung: { [s]: 3 }, sost: s }),
      R(liv(3, s), 10, 12, `3${S(s)}: appoggio invitante, almeno 3 carte e 10-12 punti di sostegno.`, { lung: { [s]: 3 }, sost: s }),
      R(liv(4, s), 13, 15, `4${S(s)}: fit e 13-15 punti di sostegno, si chiude a manche.`, { lung: { [s]: 3 }, sost: s }));
    // con piu' semi si mostra il piu' lungo; con due quinte il piu' alto, con due quarte il piu' economico
    const cerca = (n, x) => {
      const cand = serie(s + 1, 4).filter(y => n[y] >= 4);
      if (!cand.length) return false;
      const mx = Math.max(...cand.map(y => n[y])), best = cand.filter(y => n[y] === mx);
      return x === (mx >= 5 ? Math.max(...best) : Math.min(...best));
    };
    for (let x = s + 1; x < 4; x++)
      out.push(R(liv(1, x), 6, 37, `1${S(x)}: almeno 4 carte di ${N(x)} e 6 o più punti. Forzante: l'apertore deve parlare.`,
        { lung: { [x]: 4 }, forz: true, extra: (m, n) => cerca(n, x) && !(punti(m) >= 11 && serie(0, s).some(y => n[y] > n[x] && n[y] >= 5)) }));
    for (let x = s - 1; x >= 0; x--) {
      const serve = x === CUORI ? 5 : 4;
      out.push(R(liv(2, x), 11, 37, `2${S(x)}: seme nuovo a livello di 2, almeno ${serve} carte e 11 o più punti. Forzante.`,
        { lung: { [x]: serve }, forz: true, extra: (m, n) => n[x] === Math.max(...n.slice(0, s)) && (s < CUORI || n[s] < 3 || puntiSostegno(m, s) >= 16) }));
    }
    if (!libero && avv % 5 !== SA && avv < liv(3, 0)) {
      const nob = [CUORI, PICCHE].filter(x => x !== s && x !== avv % 5);
      if (nob.length) {
        const lung = {};
        nob.forEach(x => { lung[x] = 4; });
        out.push(R(CONTRO, 8, 37, `Contro sputnik: promette ${nob.map(N).join(' e ')} quarte e almeno 8 punti.`, { lung, forz: true, sis: 'info' }));
      }
    }
    if (s < CUORI) {
      const q = s === FIORI ? 5 : 4;
      out.push(R(liv(2, s), 6, 9, `2${S(s)}: appoggio al minore, almeno ${q} carte e 6-9 punti.`, { lung: { [s]: q }, sost: s }),
        R(liv(3, s), 10, 12, `3${S(s)}: appoggio invitante, almeno ${q} carte e 10-12 punti.`, { lung: { [s]: q }, sost: s }));
    }
    out.push(R(liv(3, SA), 13, 17, '3SA: 13-17 punti senza fit, manche.', { extra: fmn }),
      R(liv(2, SA), 11, 12, '2SA: 11-12 punti senza fit, invito a manche.', { extra: fmn }),
      R(liv(1, SA), 6, 10, '1SA: 6-10 punti, senza fit e senza un seme da mostrare a livello di 1.', { extra: fmn }),
      R(liv(6, SA), 18, 37, "6SA: mano fortissima di fronte a un'apertura.", { extra: fmn }),
      R(PASSO, 0, libero ? 5 : 10, libero ? 'Passo: con 0-5 punti non si risponde.' : "Passo: non c'è una dichiarazione adatta dopo l'intervento."));
    return out;
  }

  function rRidichiarazione(s, y, lvr) { // apertore: 1s - cambio di seme y a livello lvr - ?
    const out = [], ap = lvr === 1 || y !== CUORI ? 4 : 3;
    if (lvr === 1) {
      out.push(R(liv(4, y), 19, 37, `4${S(y)}: fit quarto e 19 o più punti di sostegno, manche.`, { lung: { [y]: 4 }, sost: y }),
        R(liv(3, y), 16, 18, `3${S(y)}: fit quarto e 16-18 punti di sostegno, invito.`, { lung: { [y]: 4 }, sost: y }),
        R(liv(2, y), 12, 15, `2${S(y)}: fit quarto e mano minima (12-15 punti di sostegno).`, { lung: { [y]: 4 }, sost: y }));
      if (y === CUORI) out.push(R(liv(1, PICCHE), 12, 18, '1♠: secondo seme, almeno 4 carte di picche.', { lung: { 3: 4 } }));
      if (y === QUADRI) out.push(R(liv(1, CUORI), 12, 18, '1♥: secondo seme, almeno 4 carte di cuori.', { lung: { 2: 4 } }),
        R(liv(1, PICCHE), 12, 18, '1♠: secondo seme, almeno 4 carte di picche.', { lung: { 3: 4 } }));
      out.push(R(liv(2, SA), 18, 19, '2SA: mano bilanciata di 18-19 punti.', { bil: true }),
        R(liv(1, SA), 12, 14, '1SA: mano bilanciata minima, 12-14 punti.', { bil: true }));
      for (let x = 0; x < s; x++) if (x !== y) {
        out.push(R(liv(3, x), 19, 37, `3${S(x)}: secondo seme a salto, 19 o più punti. Forzante a manche.`, { lung: { [x]: 4 }, forz: true }),
          R(liv(2, x), 12, 18, `2${S(x)}: secondo seme, almeno 4 carte di ${N(x)}.`, { lung: { [x]: 4, [s]: s < CUORI ? 4 : 5 } }));
      }
      for (let x = s + 1; x < 4; x++) if (x !== y && x < y)
        out.push(R(liv(2, x), 16, 37, `2${S(x)}: rovescio, 16 o più punti con il primo seme più lungo del secondo.`, { lung: { [x]: 4, [s]: 5 }, forz: true }));
      if (s >= CUORI) out.push(R(liv(4, s), 19, 37, `4${S(s)}: seme sesto e 19 o più punti, manche.`, { lung: { [s]: 6 } }));
      out.push(R(liv(3, s), 16, 37, `3${S(s)}: seme sesto e 16-18 punti, invito.`, { lung: { [s]: 6 } }),
        R(liv(2, s), 12, 17, `2${S(s)}: ripetizione del seme, mano minima e di solito 6 carte.`, { lung: { [s]: 5 } }),
        R(liv(3, SA), 18, 37, '3SA: mano forte senza altre descrizioni.'),
        R(liv(1, SA), 12, 17, '1SA: nessun seme da ripetere, mano minima.'));
    } else {
      if (y === CUORI) out.push(R(liv(4, y), 15, 37, `4${S(y)}: fit e mano non minima, manche.`, { lung: { [y]: ap }, sost: y }));
      if (s >= CUORI) out.push(R(liv(4, s), 17, 37, `4${S(s)}: seme sesto e mano forte.`, { lung: { [s]: 6 } }),
        R(liv(2, s), 12, 16, `2${S(s)}: seme sesto, mano minima.`, { lung: { [s]: 6 } }));
      out.push(R(liv(3, SA), 18, 19, '3SA: mano bilanciata di 18-19 punti.', { bil: true }),
        R(liv(2, SA), 12, 14, '2SA: mano bilanciata minima, 12-14 punti.', { bil: true }));
      for (let x = y + 1; x < s; x++) out.push(R(liv(2, x), 12, 21, `2${S(x)}: secondo seme, almeno 4 carte.`, { lung: { [x]: 4 }, forz: true }));
      out.push(R(liv(3, y), 12, 21, `3${S(y)}: fit nel seme del compagno, almeno ${ap} carte.`, { lung: { [y]: ap }, forz: true }),
        R(liv(2, s), 12, 21, `2${S(s)}: ripetizione del primo seme.`, { lung: { [s]: 5 }, forz: true }),
        R(liv(2, SA), 12, 17, '2SA: mano senza altre descrizioni.'),
        R(liv(3, SA), 18, 37, '3SA: mano forte, manche.'));
    }
    return out;
  }

  /* Seguito della licita: ragiona su punti combinati e fit. */
  function rGenerale(asta, io, comp, ult, chi, semiAvv, compForz, compSa) {
    const nostro = chi !== null && !opposti(chi, asta.turno());
    const e = stima(comp), out = [];
    const lo = x => Math.max(0, Math.ceil(x - e));
    const econ = s => { if (ult === null) return s; const d = Math.floor(ult / 5) * 5 + s; return d > ult ? d : d + 5; };
    const fit = [0, 1, 2, 3].filter(s => comp.minimo[s] >= 2 && !semiAvv.includes(s)).map(s => [s, Math.max(0, 8 - comp.minimo[s])]);
    const ferm = m => compSa || semiAvv.every(s => fermo(m, s));
    const livello = ult === null ? 0 : livDi(ult);
    const manche = nostro && (ult >= liv(4, CUORI) || ult === liv(3, SA));
    const nob = fit.filter(f => f[0] >= CUORI), minr = fit.filter(f => f[0] < CUORI);

    if (nostro && livello >= 6) return [R(PASSO, 0, 37, 'Passo: lo slam è dichiarato.')];
    // slam: i punti di corto valgono meno, servono punti onori veri
    for (const [s, k] of [...nob, ...minr]) out.push(
      R(liv(7, s), lo(39), 37, `Grande slam: insieme avete circa 37 punti e il fit a ${N(s)}.`, { lung: { [s]: k }, sost: s, extra: m => punti(m) >= lo(36) }),
      R(liv(6, s), lo(34), 37, `Piccolo slam: insieme avete circa 33 punti e il fit a ${N(s)}.`, { lung: { [s]: k }, sost: s, extra: m => punti(m) >= lo(32) }));
    out.push(R(liv(7, SA), lo(37.5), 37, 'Grande slam a senza: circa 37 punti in linea.', { extra: ferm }),
      R(liv(6, SA), lo(33), 37, 'Piccolo slam a senza: circa 33 punti in linea.', { extra: ferm }));
    if (manche) {
      if (ult === liv(3, SA)) for (const [s, k] of nob)
        out.push(R(liv(4, s), 0, 37, `4${S(s)}: con otto carte in linea nel nobile si preferisce l'atout ai senza.`, { lung: { [s]: k }, sost: s, extra: (m, n) => !bilanciata(n) || Math.min(...n) < 3 }));
      out.push(R(PASSO, 0, 37, 'Passo: la manche è raggiunta e non ci sono i punti per lo slam.'));
      return out;
    }
    for (const [s, k] of nob) out.push(R(liv(4, s), lo(25), 37, `4${S(s)}: fit nobile e almeno 25 punti in linea, manche.`, { lung: { [s]: k }, sost: s }));
    for (const s of [PICCHE, CUORI]) {   // nobile non ancora mostrato
      const d = econ(s);
      if (!semiAvv.includes(s) && io.minimo[s] < 4 && comp.massimo[s] >= 3 && d <= liv(3, PICCHE) && io.lo > 0 && (livDi(d) <= 2 || compForz || io.lo >= 11))
        out.push(R(d, Math.max(lo(25), io.lo), 37, `${nomeDich(d)}: seme nuovo naturale, per cercare il fit nobile. Forzante.`, { lung: { [s]: 5 }, forz: true }));
    }
    out.push(R(liv(3, SA), lo(25), 37, '3SA: almeno 25 punti in linea e nessun fit nobile, manche.', { extra: ferm }));
    for (const [s, k] of minr) out.push(R(liv(5, s), lo(28), 37, `5${S(s)}: fit nel minore e circa 28 punti in linea.`, { lung: { [s]: k }, sost: s }));
    // inviti
    const inv = Math.max(lo(23), lo(25) - 1);
    for (const [s, k] of nob) {
      const d = liv(3, s);
      if (econ(s) < d || (econ(s) === d && nostro && ult % 5 === s)) out.push(R(d, lo(23), inv, `3${S(s)}: invito a manche con il fit.`, { lung: { [s]: k }, sost: s }));
    }
    if (econ(SA) <= liv(2, SA) && nostro && ult % 5 !== SA) out.push(R(liv(2, SA), lo(23), inv, '2SA: invito a manche.', { extra: ferm }));
    if (ult === liv(1, SA) && nostro) out.push(R(liv(2, SA), lo(23), inv, '2SA: invito a manche.'));
    if (!nostro && ult !== null && (livello >= 4 || ult === liv(3, SA)) && ult % 5 !== SA)
      out.push(R(CONTRO, Math.max(10, lo(22)), 37, 'Contro punitivo: avete la maggioranza dei punti e buone atout.', { lung: { [ult % 5]: 4 } }));
    // parziali
    for (const [s, k] of [...nob, ...minr]) {
      const d = econ(s), l2 = livDi(d);
      if (nostro && ult % 5 === s) continue;
      if (nostro && l2 <= 3 && !(ult % 5 === SA && s < CUORI && !compForz)) {
        if (l2 <= 2 || compForz) out.push(R(d, 0, 37, `${nomeDich(d)}: si torna nel fit trovato, contratto parziale.`, { lung: { [s]: k }, sost: s }));
      } else if (!nostro) {
        if (l2 === 2) out.push(R(d, lo(17), 37, `${nomeDich(d)}: otto atout in linea, si compete a livello di 2.`, { lung: { [s]: k }, sost: s }));
        else if (l2 === 3) out.push(R(d, lo(19), 37, `${nomeDich(d)}: nove atout in linea, si compete a livello di 3.`, { lung: { [s]: k + 1 }, sost: s }));
      }
    }
    if (!compForz && nostro) {
      const u = ult % 5;
      if (u < 4) for (let s = 0; s < 4; s++) {   // preferenza fra i due semi del compagno
        const d = econ(s);
        if (s !== u && comp.minimo[s] >= 4 && livDi(d) <= 2)
          out.push(R(d, 0, 37, `${nomeDich(d)}: preferenza per il primo seme del compagno.`, { lung: { [s]: 2 }, extra: (m, n) => n[s] + comp.minimo[s] > n[u] + comp.minimo[u] }));
      }
      for (let s = 0; s < 4; s++) {
        const d = econ(s);
        if (livDi(d) <= 2 && !semiAvv.includes(s) && u !== s && comp.minimo[u < 4 ? u : 0] < 6)
          out.push(R(d, 0, 37, `${nomeDich(d)}: seme almeno sesto, contratto parziale.`, { lung: { [s]: 6 }, extra: (m, n) => u === SA || n[u] + comp.minimo[u] < 8 }));
      }
      if (econ(SA) === liv(1, SA)) out.push(R(liv(1, SA), 6, 10, '1SA: nessun fit, mano minima e bilanciata.', { bil: true, maxl: { [u]: 3 }, extra: ferm }));
      out.push(R(PASSO, 0, 37, 'Passo: il contratto va bene e mancano i punti per salire.'));
      return out;
    }
    if (!compForz) {
      for (let s = 0; s < 4; s++) {
        const d = econ(s);
        if (!semiAvv.includes(s) && livDi(d) <= 2 && io.lo >= 12) out.push(R(d, 14, 37, `${nomeDich(d)}: seme sesto e qualche punto in più, si compete.`, { lung: { [s]: 6 } }));
      }
      out.push(R(PASSO, 0, 37, 'Passo: non conviene competere oltre.'));
      return out;
    }
    // obbligati a parlare
    const cand = [0, 1, 2, 3].filter(s => !semiAvv.includes(s)).map(s => [econ(s), s]).sort((a, b) => a[0] - b[0]);
    for (const [d, s] of cand) if (comp.minimo[s] >= 5) out.push(R(d, 0, 37, `${nomeDich(d)}: preferenza per il seme del compagno.`, { lung: { [s]: 3 } }));
    for (const [d, s] of cand) if (d < liv(4, 0)) out.push(R(d, 0, 37, `${nomeDich(d)}: il compagno ha forzato, si mostra il seme più lungo.`, { lung: { [s]: io.minimo[s] < 5 ? 5 : 6 } }));
    out.push(R(econ(SA), 0, 37, `${nomeDich(econ(SA))}: il compagno ha forzato, mano senza altro da mostrare.`, { extra: ferm }));
    for (const [d, s] of cand) out.push(R(d, 0, 37, `${nomeDich(d)}: il compagno ha forzato, si dichiara il seme quarto più economico.`, { lung: { [s]: 4 } }));
    if (cand.length) out.push(R(cand[0][0], 0, 37, `${nomeDich(cand[0][0])}: dichiarazione obbligata dalla forzante del compagno.`));
    out.push(R(PASSO, 0, 37, 'Passo.'));
    return out;
  }

  function rRispostaContro(semiAvv, ult) {
    const out = [];
    const econ = s => { const d = Math.floor(ult / 5) * 5 + s; return d > ult ? d : d + 5; };
    const altri = [0, 1, 2, 3].filter(s => !semiAvv.includes(s));
    const migliore = (n, s) => altri.every(x => n[x] < n[s] || (n[x] === n[s] && x <= s));
    const ferm = m => semiAvv.every(s => fermo(m, s));
    for (const s of [PICCHE, CUORI]) if (altri.includes(s))
      out.push(R(liv(4, s), 12, 37, `4${S(s)}: il compagno ha un'apertura, con 12 punti e un nobile si va a manche.`, { lung: { [s]: 4 }, extra: (m, n) => migliore(n, s) || n[s] >= 5 }));
    out.push(R(liv(3, SA), 13, 37, '3SA: 13 o più punti e fermo nel seme avversario.', { extra: ferm }));
    const giu = [...altri].reverse();
    for (const s of giu) {
      const d = econ(s) + 5;
      if (livDi(d) <= 3) out.push(R(d, 9, 12, `${nomeDich(d)}: risposta a salto, 9-11 punti e almeno 4 carte.`, { lung: { [s]: 4 }, extra: (m, n) => migliore(n, s) }));
    }
    if (ult < liv(1, SA)) {
      const maxl = {};
      altri.filter(s => s >= CUORI).forEach(s => { maxl[s] = 3; });
      out.push(R(liv(1, SA), 6, 10, '1SA: 6-10 punti con il fermo e senza nobile quarto.', { maxl, extra: ferm }));
    }
    if (ult < liv(2, SA)) out.push(R(liv(2, SA), 11, 12, '2SA: 11-12 punti con il fermo.', { extra: ferm }));
    for (const s of giu) {
      const d = econ(s);
      out.push(R(d, 0, d + 5 < liv(4, 0) ? 8 : 11, `${nomeDich(d)}: risposta obbligata al contro del compagno nel seme più lungo, anche con zero punti.`, { lung: { [s]: 3 }, extra: (m, n) => migliore(n, s) }));
    }
    const d = Math.min(...altri.map(econ));
    out.push(R(d, 0, 37, `${nomeDich(d)}: risposta obbligata al contro del compagno.`));
    return out;
  }

  /* Elenco ordinato di regole legali per chi e' di turno. */
  function regole(asta, infos) {
    infos = infos || analizza(asta);
    const me = asta.turno(), comp = (me + 2) % 4, ch = asta.chiamate, nn = ch.length;
    const [ult, chi] = asta.ultima();
    const nostre = [], loro = [];
    ch.forEach((c, i) => { if (c !== PASSO) (opposti(asta.diTurno(i), me) ? loro : nostre).push([i, c]); });
    const semiAvv = [...new Set(loro.filter(x => x[1] >= 0 && x[1] % 5 !== SA).map(x => x[1] % 5))].sort((a, b) => a - b);
    const mie = nostre.filter(x => asta.diTurno(x[0]) === me).map(x => x[1]);
    const sue = nostre.filter(x => asta.diTurno(x[0]) === comp).map(x => x[1]);
    const interf = loro.length > 0, pc = infos[comp], io = infos[me];
    const dxPassa = nn > 0 && ch[nn - 1] === PASSO;
    const compForz = pc.forzante && nn >= 2 && dxPassa && ch[nn - 2] === (sue.length ? sue[sue.length - 1] : null);
    const gen = () => {
      const g = rGenerale(asta, io, pc, ult, chi, semiAvv, compForz, sue.some(c => c >= 0 && c % 5 === SA));
      g.forEach(x => { x.gen = true; });
      return g;
    };
    const seme1 = d => d >= 0 && d < liv(1, SA);
    let out;
    if (ult === null) out = rApertura(nn === 3);
    else if (!nostre.length) {
      out = livDi(ult) <= 4 ? rIntervento(ult, semiAvv) : [R(PASSO, 0, 37, 'Passo: gli avversari sono già troppo in alto.')];
    } else if (sue.length === 1 && !mie.length) {
      const a = sue[0], sis = pc.sistema;
      if (sis === '1sa' && !interf) out = [...rRispostaSa(1), ...gen()];
      else if (sis === '2sa' && !interf) out = [...rRispostaSa(2), ...gen()];
      else if (sis === '2f' && !interf) out = [
        R(liv(2, PICCHE), 8, 37, "2♠: almeno 5 carte e 8 o più punti di fronte all'apertura forte.", { lung: { 3: 5 }, forz: true }),
        R(liv(2, CUORI), 8, 37, "2♥: almeno 5 carte e 8 o più punti di fronte all'apertura forte.", { lung: { 2: 5 }, forz: true }),
        R(liv(2, SA), 8, 37, '2SA: 8 o più punti senza un nobile quinto.', { forz: true }),
        R(liv(2, QUADRI), 0, 7, '2♦: risposta di attesa, 0-7 punti. Il 2♣ non si può passare.', { forz: true, sis: 'attesa' })];
      else if (a === CONTRO && sis === 'info' && dxPassa) out = rRispostaContro(semiAvv, ult);
      else if (seme1(a) && pc.lo >= 12 && sis === null) {
        const ul = interf ? loro[loro.length - 1][1] : -1;
        out = rRispostaSeme(a, ul >= 0 ? ul : null);
        if (interf) out.push(...gen());
        else out.push(R(liv(2, SA), 6, 37, '2SA: mano di ripiego.'));
      } else if (a >= 0 && pc.hi <= 10 && pc.lo <= 6) {   // sbarramento del compagno
        const s = a % 5, l = livDi(a);
        out = [];
        if (s >= CUORI) {
          out.push(R(liv(4, s), 15, 37, `4${S(s)}: fit e apertura forte di fronte allo sbarramento, manche.`, { lung: { [s]: 2 } }),
            R(liv(4, s), 6, 14, `4${S(s)}: con 4 atout si alza lo sbarramento.`, { lung: { [s]: 4 } }));
          if (l === 2) out.push(R(liv(3, s), 6, 14, `3${S(s)}: fit terzo, si prolunga lo sbarramento (non è un invito).`, { lung: { [s]: 3 } }));
        } else if (l === 2) out.push(R(liv(3, s), 6, 14, `3${S(s)}: fit, si prolunga lo sbarramento.`, { lung: { [s]: 3 } }));
        out.push(R(liv(3, SA), 17, 37, '3SA: 17 o più punti di fronte allo sbarramento.', { bil: true, extra: m => [0, 1, 2, 3].every(x => x === s || fermo(m, x)) }),
          R(PASSO, 0, 37, "Passo: il compagno ha una mano debole, non c'è manche."));
      } else out = gen();
    } else if (!interf && mie.length === 1 && sue.length === 1 && mie[0] >= 0 && sue[0] >= 0 && asta.diTurno(nostre[0][0]) === me) {
      const a = mie[0], r = sue[0], sis = pc.sistema;
      if (sis === 'stay') {
        const L = livDi(r);
        out = [R(liv(L, CUORI), 0, 37, `${L}♥: ho 4 carte di cuori.`, { lung: { 2: 4 }, sis: 'risp' }),
          R(liv(L, PICCHE), 0, 37, `${L}♠: ho 4 carte di picche, non di cuori.`, { lung: { 3: 4 }, sis: 'risp' }),
          R(liv(L, QUADRI), 0, 37, `${L}♦: nessun nobile quarto.`, { maxl: { 2: 3, 3: 3 }, sis: 'risp' })];
      } else if (sis === 'tr2' || sis === 'tr3') {
        const t = +sis[2], L = livDi(r);
        out = [R(liv(L, t), 0, 37, `${L}${S(t)}: si completa il transfer, obbligatorio.`, { sis: 'trok' })];
      } else if (io.sistema === '2f') {
        if (r === liv(2, QUADRI)) {
          out = [R(liv(2, SA), 22, 24, '2SA dopo 2♣: mano bilanciata di 22-24 punti.', { bil: true, sis: '2sa' })];
          for (const s of [PICCHE, CUORI]) out.push(R(liv(2, s), 22, 37, `2${S(s)}: seme almeno quinto, mano forte.`, { lung: { [s]: 5 }, forz: true, extra: (m, n) => n[s] === Math.max(...n) }));
          for (const s of [QUADRI, FIORI]) out.push(R(liv(3, s), 22, 37, `3${S(s)}: seme naturale, mano forte.`, { lung: { [s]: 5 }, forz: true }));
          out.push(R(liv(3, SA), 25, 37, '3SA: mano bilanciata di 25 o più punti.'), R(liv(2, SA), 22, 37, '2SA: mano forte senza un seme quinto.', { sis: '2sa' }));
        } else out = gen();
      } else if ((io.sistema === '1sa' || io.sistema === '2sa') && (r === liv(2, SA) || r === liv(4, SA))) {
        if (r === liv(2, SA)) out = [R(liv(3, SA), 16, 37, "3SA: con 16-17 punti si accetta l'invito."), R(PASSO, 0, 15, "Passo: con il minimo (15) si rifiuta l'invito.")];
        else {
          const mx = io.sistema === '1sa' ? 17 : 21;
          out = [R(liv(6, SA), mx, 37, "6SA: con il massimo si accetta l'invito a slam."), R(PASSO, 0, mx - 1, "Passo: senza il massimo si rifiuta l'invito.")];
        }
      } else if (seme1(a) && r % 5 !== a && r % 5 !== SA && pc.forzante) out = [...rRidichiarazione(a, r % 5, livDi(r)), ...gen()];
      else out = gen();
    } else if (interf && dxPassa && compForz && mie.length === 1 && sue.length === 1 && seme1(mie[0]) && io.lo >= 12 && sue[0] >= 0 && sue[0] % 5 !== SA && sue[0] % 5 !== mie[0]) {
      out = rRidichiarazione(mie[0], sue[0] % 5, livDi(sue[0])).filter(x => !semiAvv.includes(x.d % 5));
      out.forEach(x => { if (x.d % 5 === SA) x.extra = m => semiAvv.every(s => fermo(m, s)); });
      out.push(...gen());
    } else if (!interf && mie.length === 1 && sue.length === 2 && (pc.sistema === 'risp' || pc.sistema === 'trok') && mie[0] >= 0) {
      const L = livDi(mie[0]), sfx = L === 2 ? 10 : 4, s = sue[1] % 5;
      if (pc.sistema === 'risp') {
        out = [];
        if (s === CUORI || s === PICCHE) {
          out.push(R(liv(6, s), 18, 37, `6${S(s)}: fit e punti da slam.`, { lung: { [s]: 4 }, sost: s }), R(liv(4, s), sfx, 37, `4${S(s)}: trovato il fit 4-4, manche.`, { lung: { [s]: 4 }, sost: s }));
          if (L === 2) out.push(R(liv(3, s), 0, 9, `3${S(s)}: trovato il fit, invito con 8-9 punti.`, { lung: { [s]: 4 }, sost: s }));
        }
        out.push(R(liv(6, SA), 18, 37, '6SA: niente fit, ma punti da slam.'), R(liv(3, SA), sfx, 17, '3SA: niente fit nobile, manche a senza.'),
          R(liv(2, SA), 0, 9, '2SA: niente fit nobile, invito con 8-9 punti.'), R(PASSO, 0, 37, 'Passo.'));
      } else {
        out = [R(liv(6, s), 17, 37, `6${S(s)}: seme sesto e punti da slam.`, { lung: { [s]: 6 } }), R(liv(6, SA), 18, 37, '6SA: punti da slam.'),
          R(liv(4, s), L === 2 ? 9 : 3, 17, `4${S(s)}: seme sesto, manche.`, { lung: { [s]: 6 } }),
          R(liv(3, SA), sfx, 17, `3SA: 5 carte nel nobile, l'apertore corregge a 4${S(s)} con 3 carte.`, { lung: { [s]: 5 }, sis: 'scelta' })];
        if (L === 2) out.push(R(liv(3, s), 7, 8, `3${S(s)}: seme sesto, invito.`, { lung: { [s]: 6 } }), R(liv(2, SA), 8, 9, '2SA: 5 carte nel nobile e 8-9 punti, invito.', { lung: { [s]: 5 } }));
        out.push(R(PASSO, 0, 37, 'Passo: mano debole, il transfer ha trovato il contratto migliore.'));
      }
    } else if (!interf && pc.sistema === 'scelta') {
      const s = pc.minimo[3] > pc.minimo[2] ? 3 : 2;
      out = [R(liv(4, s), 0, 37, `4${S(s)}: con 3 carte nel seme del transfer il fit è 5-3.`, { lung: { [s]: 3 } }), R(PASSO, 0, 37, 'Passo: solo 2 carte nel seme del compagno, si gioca 3SA.')];
    } else out = gen();
    return out.filter(r => asta.legale(r.d));
  }

  /* Quel che promette la dichiarazione d: la regola di sistema, se esiste,
     altrimenti l'unione delle regole generali con lo stesso nome. */
  function significato(rr, d) {
    const v = rr.filter(r => r.d === d);
    if (!v.length) return null;
    if (!v[0].gen || v.length === 1) return v[0];
    const u = { ...v[0], lung: {}, maxl: {} };
    u.lo = Math.min(...v.map(r => r.lo));
    u.hi = Math.max(...v.map(r => r.hi));
    for (let s = 0; s < 4; s++) {
      u.lung[s] = Math.min(...v.map(r => r.lung[s] || 0));
      u.maxl[s] = Math.max(...v.map(r => (r.maxl[s] === undefined ? 13 : r.maxl[s])));
    }
    u.bil = v.every(r => r.bil);
    u.forz = v.some(r => r.forz);
    if (u.lo !== v[0].lo) u.testo = v[v.length - 1].testo;
    return u;
  }

  function aggiorna(info, r, d) {
    const x = { ...info, minimo: [...info.minimo], massimo: [...info.massimo], forzante: false };
    if (!r) {                            // fuori sistema: significato naturale minimo
      if (d >= 0 && d % 5 < 4) {
        x.minimo[d % 5] = Math.max(x.minimo[d % 5], 4);
        if (x.hi > 10) x.lo = Math.max(x.lo, Math.min(6 + 2 * (livDi(d) - 1), 14));
      }
      x.hi = Math.max(x.hi, x.lo);
      return x;
    }
    const lo = Math.max(x.lo, r.lo), hi = Math.min(x.hi, r.hi);
    if (lo <= hi) { x.lo = lo; x.hi = hi; } else { x.lo = r.lo; x.hi = Math.max(r.lo, r.hi); }
    for (const s in r.lung) x.minimo[s] = Math.max(x.minimo[s], r.lung[s]);
    for (const s in r.maxl) x.massimo[s] = Math.min(x.massimo[s], r.maxl[s]);
    if (r.bil) { x.bil = true; x.minimo = x.minimo.map(m => Math.max(2, m)); }
    x.forzante = r.forz;
    if (r.sis || d !== PASSO) x.sistema = r.sis;
    return x;
  }

  const cache = new Map();
  /* Ripercorre la licita e ricava le informazioni su ogni giocatore. */
  function analizza(asta, spiegazioni) {
    const chiave = asta.mazziere + ':' + asta.chiamate.join();
    if (!spiegazioni && cache.has(chiave)) return cache.get(chiave);
    let infos = [0, 1, 2, 3].map(nuovaInfo), parz = new Asta(asta.mazziere);
    for (const d of asta.chiamate) {
      const r = significato(regole(parz, infos), d), t = parz.turno();
      if (spiegazioni) spiegazioni.push(r ? r.testo : `${nomeDich(d)}: dichiarazione fuori dal sistema; di solito mostra lunghezza nel seme.`);
      infos = [...infos];
      infos[t] = aggiorna(infos[t], r, d);
      parz = parz.piu(d);
    }
    if (cache.size > 400) cache.clear();
    cache.set(chiave, infos);
    return infos;
  }

  function scegliDichiarazione(asta, mano) {
    const n = lunghezze(mano), pt = punti(mano);
    const r = regole(asta).find(x => vale(x, mano, n, pt));
    return r ? [r.d, r.testo] : [PASSO, 'Passo: nessuna dichiarazione adatta.'];
  }

  /* ------------------------------------------------------------- punteggio */
  function punteggio(livello, seme, molt, zona, prese) {
    const serve = livello + 6, det = [];
    if (prese >= serve) {
      const base = ((seme < 2 ? 20 : 30) * livello + (seme === SA ? 10 : 0)) * molt;
      let tot = base;
      const agg = (t, b) => { det.push([t, b]); tot += b; };
      det.push(['Prese dichiarate', base]);
      if (base >= 100) agg('Premio di manche' + (zona ? ' in zona' : ' in prima'), zona ? 500 : 300);
      else agg('Premio di parziale', 50);
      if (livello === 6) agg('Premio di piccolo slam', zona ? 750 : 500);
      if (livello === 7) agg('Premio di grande slam', zona ? 1500 : 1000);
      if (molt > 1) agg('Premio per contratto contrato', molt === 2 ? 50 : 100);
      const extra = prese - serve;
      if (extra) agg(`Prese in più (${extra})`, molt === 1 ? extra * (seme < 2 ? 20 : 30) : extra * (molt === 2 ? 100 : 200) * (zona ? 2 : 1));
      return [tot, det];
    }
    const sotto = serve - prese;
    let t = 0;
    if (molt === 1) t = sotto * (zona ? 100 : 50);
    else {
      for (let i = 1; i <= sotto; i++) t += zona ? (i === 1 ? 200 : 300) : (i === 1 ? 100 : i <= 3 ? 200 : 300);
      t *= molt / 2;
    }
    return [-t, [[`Prese in meno (${sotto})`, -t]]];
  }

  function zonaBoard(num) {              // [mazziere, NS in zona, EO in zona]
    const v = ['00', '10', '01', '11', '10', '01', '11', '00', '01', '11', '00', '10', '11', '00', '10', '01'][(num - 1) % 16];
    return [(num - 1) % 4, v[0] === '1', v[1] === '1'];
  }

  /* ------------------------------------------------------- gioco della carta */
  function vincitore(presa, atout) {
    let [vp, vc] = presa[0];
    for (let i = 1; i < presa.length; i++) {
      const [p, c] = presa[i], s = semeDi(c), vs = semeDi(vc);
      if (s === vs) { if (c > vc) { vp = p; vc = c; } } else if (s === atout) { vp = p; vc = c; }
    }
    return vp;
  }
  function carteLegali(mano, presa) {
    if (presa.length) {
      const s = semeDi(presa[0][1]), ok = mano.filter(c => semeDi(c) === s);
      if (ok.length) return ok;
    }
    return [...mano];
  }

  class Smazzata {
    constructor(mani, mazziere = 0, zonaNS = false, zonaEO = false, numero = 1) {
      this.originali = mani.map(m => [...m].sort(decr));
      this.mani = this.originali.map(m => [...m]);
      this.numero = numero;
      this.zona = [zonaNS, zonaEO];
      this.asta = new Asta(mazziere);
      this.fase = 'licita';              // licita, gioco, fine
      this.contratto = null;
      this.presa = [];                   // [[posto, carta], ...]
      this.prese = [];                   // [[vincitore, presa], ...]
      this.vinte = [0, 0];               // NS, EO
      this.turno = mazziere;
      this.vuoti = [[], [], [], []];
    }
    static da(o) {                       // ricostruisce da un oggetto semplice (salvataggi, worker)
      const g = Object.assign(Object.create(Smazzata.prototype), JSON.parse(JSON.stringify(o)));
      g.asta = new Asta(g.asta.mazziere, g.asta.chiamate);
      return g;
    }
    dichiara(d) {
      if (this.fase !== 'licita' || !this.asta.legale(d)) throw new Error('dichiarazione non valida');
      this.asta.chiamate.push(d);
      this.turno = this.asta.turno();
      if (this.asta.finita()) {
        this.contratto = this.asta.contratto();
        if (!this.contratto) this.fase = 'fine';
        else { this.fase = 'gioco'; this.turno = (this.contratto.dichiarante + 1) % 4; }
      }
    }
    get atout() { return this.contratto ? this.contratto.seme : SA; }
    get dichiarante() { return this.contratto.dichiarante; }
    get morto() { return (this.contratto.dichiarante + 2) % 4; }
    mortoVisibile() { return this.fase !== 'licita' && !!this.contratto && (this.prese.length > 0 || this.presa.length > 0); }
    controllore(p) { return this.fase === 'gioco' && p === this.morto ? this.dichiarante : p; }
    umano(p) {                           // l'umano gioca Sud e, col contratto, anche Nord
      if (this.fase === 'licita' || this.dichiarante % 2 === 1) return p === SUD;
      return p % 2 === 0;
    }
    legali() { return carteLegali(this.mani[this.turno], this.presa); }
    gioca(c) {                           // true se la presa e' completa
      const p = this.turno;
      if (this.fase !== 'gioco' || !this.legali().includes(c)) throw new Error('carta non valida');
      if (this.presa.length) {
        const s = semeDi(this.presa[0][1]);
        if (semeDi(c) !== s && !this.vuoti[p].includes(s)) this.vuoti[p].push(s);
      }
      this.mani[p].splice(this.mani[p].indexOf(c), 1);
      this.presa.push([p, c]);
      if (this.presa.length < 4) { this.turno = (p + 1) % 4; return false; }
      const v = vincitore(this.presa, this.atout);
      this.prese.push([v, this.presa]);
      this.vinte[v % 2]++;
      this.presa = [];
      this.turno = v;
      if (this.prese.length === 13) this.fase = 'fine';
      return true;
    }
    risultato() {                        // [punti NS, dettaglio, prese del dichiarante]
      if (!this.contratto) return [0, [], 0];
      const k = this.contratto, pr = this.vinte[k.dichiarante % 2];
      const [tot, det] = punteggio(k.livello, k.seme, k.molt, this.zona[k.dichiarante % 2], pr);
      return [k.dichiarante % 2 === 0 ? tot : -tot, det, pr];
    }
    giocate() {
      const s = new Set();
      for (const [, t] of this.prese) for (const [, c] of t) s.add(c);
      for (const [, c] of this.presa) s.add(c);
      return s;
    }
  }

  const nomeContratto = k => (k ? k.livello + SIMB[k.seme] + ({ 1: '', 2: ' contrato', 4: ' surcontrato' })[k.molt] : 'Tutti passano');

  /* Carta d'attacco secondo le regole insegnate ai principianti. */
  function attaccoStandard(mano, atout, semiComp, semiAvv) {
    const per = [0, 1, 2, 3].map(s => mano.filter(c => semeDi(c) === s).sort(decr));
    const controSa = atout === SA;
    const daSeme = v => {
      const r = v.map(c => c % 13);
      if (v.length >= 3 && r[0] >= 9 && r[0] - r[1] === 1 && (r[1] - r[2] <= 2 || !controSa)) return [v[0], 'testa di sequenza: si attacca con la più alta di onori in fila'];
      if (v.length === 2) return [v[0], 'doubleton: si attacca con la carta più alta'];
      if (v.length === 1) return [v[0], 'singolo: si spera di tagliare al giro successivo'];
      if (r[0] === 12 && !controSa) return [v[0], "l'Asso: contro un contratto ad atout non si attacca sotto Asso"];
      if (v.length >= 4) return [v[3], 'la quarta migliore del seme lungo'];
      return r[0] >= 9 ? [v[2], 'la più bassa da tre carte con un onore'] : [v[0], 'la più alta da tre scartine'];
    };
    for (const s of semiComp) if (s !== atout && per[s].length) {
      const [c, t] = daSeme(per[s]);
      return [c, `Attacco nel seme dichiarato dal compagno, ${t}.`];
    }
    let best = null;
    for (let s = 0; s < 4; s++) {
      const v = per[s];
      if (s === atout || !v.length) continue;
      const r = v.map(c => c % 13), seq = v.length >= 3 && r[0] >= 9 && r[0] - r[1] === 1;
      let voto;
      if (controSa) voto = v.length * 2 + r.reduce((t, x) => t + Math.max(0, x - 8), 0) * 0.5 + (seq ? 3 : 0);
      else {
        voto = (seq ? 6 : 0) + (seq && r[0] - r[2] === 2 ? 5 : 0);
        if (r[0] === 12 && r[1] === 11) voto = 12;
        else if (v.length === 1) voto = r[0] < 10 && per[atout].length ? 7 : 1;
        else if (!seq) voto = 2 + (r[0] < 9 ? 2 : 0) + v.length * 0.4 - (r[0] === 12 ? 4 : 0) - (r[0] === 11 ? 2 : 0);
      }
      if (semiAvv.includes(s)) voto -= 4;
      if (!best || voto > best[0]) best = [voto, s];
    }
    if (!best) return [Math.min(...mano), 'Hai solo atout: si attacca con una piccola.'];
    const [c, t] = daSeme(per[best[1]]);
    return [c, `Attacco a ${NOMI_SEMI[best[1]]}, ${t}.`];
  }

  /* Scelta rapida usata nelle simulazioni su distribuzioni campionate. */
  function euristica(mani, p, presa, atout, latoDich) {
    const mano = mani[p];
    if (presa.length) {
      const s = semeDi(presa[0][1]), ok = mano.filter(c => semeDi(c) === s);
      if (ok.length === 1) return ok[0];
      const vp = vincitore(presa, atout), vc = presa.find(x => x[0] === vp)[1];
      const compVince = !opposti(vp, p), pos = presa.length;
      if (ok.length) {
        const basso = Math.min(...ok);
        if (semeDi(vc) !== s) return basso;
        const sopra = ok.filter(c => c > vc);
        if (!sopra.length) return basso;
        if (pos === 3) return compVince ? basso : Math.min(...sopra);
        const alto = Math.max(...ok);
        let resto = 0;
        for (let q = p + 1; q < p + 4 - pos; q++) for (const c of mani[q % 4]) if (semeDi(c) === s && c > resto) resto = c;
        if (compVince && (vc > resto || alto < resto || alto - vc <= 1)) return basso;
        const vinc = sopra.filter(c => c > resto);
        if (vinc.length) {
          if (pos === 1 && vinc.length === 1 && ok.length > 2 && vinc[0] % 13 === 12 && mano.length % 2) return basso;
          return Math.min(...vinc);
        }
        return pos === 2 ? Math.max(...sopra) : basso;
      }
      if (atout < 4) {
        const at = mano.filter(c => semeDi(c) === atout);
        if (at.length && !(compVince && (pos === 3 || vc % 13 >= 10 || semeDi(vc) === atout))) {
          if (semeDi(vc) === atout) {
            const sup = at.filter(c => c > vc);
            if (sup.length) return Math.min(...sup);
          } else return Math.min(...at);
        }
      }
      let cand = mano.filter(c => semeDi(c) !== atout);
      if (!cand.length) cand = mano;
      const n = lunghezze(cand);
      return minimoPer(cand, c => (c % 13) * 2 - n[semeDi(c)]);
    }
    if (mano.length === 1) return mano[0];
    const comp = mani[(p + 2) % 4], avvMax = [-1, -1, -1, -1], avvN = [0, 0, 0, 0], compMax = [-1, -1, -1, -1];
    for (const q of [(p + 1) % 4, (p + 3) % 4]) for (const c of mani[q]) {
      const s = semeDi(c);
      avvN[s]++;
      if (c > avvMax[s]) avvMax[s] = c;
    }
    let compAt = 0;
    for (const c of comp) {
      const s = semeDi(c);
      if (s === atout) compAt++;
      if (c > compMax[s]) compMax[s] = c;
    }
    const per = [[], [], [], []];
    for (const c of mano) per[semeDi(c)].push(c);
    if (atout < 4 && avvN[atout] && p % 2 === latoDich) {
      const at = per[atout];
      if (at.length && at.length + compAt > avvN[atout]) {
        const m = Math.max(...at);
        if (m > avvMax[atout]) return m;
        if (compMax[atout] > avvMax[atout]) return Math.min(...at);
        return m % 13 >= 9 ? m : Math.min(...at);
      }
    }
    let best = null, bv = -99;
    for (let s = 0; s < 4; s++) {
      const v = per[s];
      if (!v.length) continue;
      const mx = Math.max(...v), mn = Math.min(...v);
      let val, c = mn;
      if (s === atout) val = -1;
      else if (mx > avvMax[s]) {
        val = 6 + v.length * 0.3 - (atout < 4 && avvN[s] < 3 && avvN[atout] ? 3 : 0);
        c = mx;
      } else if (compMax[s] > avvMax[s]) val = 5;
      else {
        val = (v.length + (compMax[s] >= 0 && compMax[s] % 13 >= 10 ? 1.5 : 0) - (mx % 13 >= 11 ? 1.5 : 0)) * 0.5;
        if (v.length >= 3 && mx % 13 >= 9 && v.includes(mx - 1)) { c = mx; val += 1; }
      }
      if (val > bv) { best = c; bv = val; }
    }
    return best;
  }
  function minimoPer(v, f) {
    let b = v[0], bv = f(b);
    for (const x of v) { const k = f(x); if (k < bv) { b = x; bv = k; } }
    return b;
  }

  function simula(mani, turno, presa, atout, latoDich) {   // prese NS fino alla fine
    mani = mani.map(m => [...m]);
    presa = [...presa];
    let ns = 0;
    for (;;) {
      while (presa.length < 4) {
        const m = mani[turno];
        if (!m.length) return ns;
        const c = euristica(mani, turno, presa, atout, latoDich);
        m.splice(m.indexOf(c), 1);
        presa.push([turno, c]);
        turno = (turno + 1) % 4;
      }
      turno = vincitore(presa, atout);
      if (turno % 2 === 0) ns++;
      presa = [];
    }
  }

  function risolvi(mani, turno, presa, atout, memo) {      // finali corti: soluzione esatta
    let chiave;
    if (!presa.length) {
      if (!mani[turno].length) return 0;
      chiave = turno + '|' + mani.map(m => m.join()).join('|');
      if (memo.has(chiave)) return memo.get(chiave);
    }
    const m = mani[turno], maxi = turno % 2 === 0;
    let best = maxi ? -1 : 99, prec = null;
    for (const c of carteLegali(m, presa).sort(decr)) {
      if (prec !== null && prec - c === 1 && semeDi(prec) === semeDi(c)) { prec = c; continue; }
      prec = c;
      const nm = [...mani];
      nm[turno] = m.filter(x => x !== c);
      const np = [...presa, [turno, c]];
      let r;
      if (np.length === 4) {
        const w = vincitore(np, atout);
        r = (w % 2 === 0 ? 1 : 0) + risolvi(nm, w, [], atout, memo);
      } else r = risolvi(nm, (turno + 1) % 4, np, atout, memo);
      best = maxi ? Math.max(best, r) : Math.min(best, r);
    }
    if (!presa.length) memo.set(chiave, best);
    return best;
  }

  /* Una distribuzione delle carte coperte compatibile con cio' che si sa. */
  function campione(g, vede, infos, giocate) {
    const ignoti = [0, 1, 2, 3].filter(q => !vede.has(q)), note = new Set(giocate);
    for (const q of vede) g.mani[q].forEach(c => note.add(c));
    const resto = serie(0, 52).filter(c => !note.has(c));
    const giocateDa = [[], [], [], []];
    for (const t of [...g.prese.map(x => x[1]), g.presa]) for (const [q, c] of t) giocateDa[q].push(c);
    const ammessi = c => ignoti.filter(q => !g.vuoti[q].includes(semeDi(c)));
    let migliore = null, voto = Infinity;
    for (let k = 0; k < 10; k++) {
      mescola(resto);
      const ass = [[], [], [], []];
      let ok = true;
      for (const c of [...resto].sort((a, b) => ammessi(a).length - ammessi(b).length)) {
        const cand = ammessi(c).filter(q => ass[q].length < g.mani[q].length);
        if (!cand.length) { ok = false; break; }
        const pesi = cand.map(q => g.mani[q].length - ass[q].length);
        let x = Math.random() * pesi.reduce((a, b) => a + b, 0), i = 0;
        while (i < cand.length - 1 && (x -= pesi[i]) >= 0) i++;
        ass[cand[i]].push(c);
      }
      if (!ok) continue;
      let pen = 0;
      for (const q of ignoti) {
        const tot = [...ass[q], ...giocateDa[q]], i = infos[q], pt = punti(tot), n = lunghezze(tot);
        pen += Math.max(0, i.lo - pt) + Math.max(0, pt - i.hi);
        for (let s = 0; s < 4; s++) pen += 2 * Math.max(0, i.minimo[s] - n[s]) + Math.max(0, n[s] - i.massimo[s]);
      }
      if (pen < voto) { migliore = ass; voto = pen; if (!pen) break; }
    }
    if (!migliore) {
      mescola(resto);
      migliore = [[], [], [], []];
      let i = 0;
      for (const q of ignoti) { migliore[q] = resto.slice(i, i + g.mani[q].length); i += g.mani[q].length; }
    }
    return [0, 1, 2, 3].map(q => (vede.has(q) ? [...g.mani[q]] : migliore[q]));
  }

  /* [carta, spiegazione]. Usa solo le carte che il giocatore puo' vedere. */
  function scegliCarta(g, tempo = 350) {
    const p = g.turno, legali = g.legali();
    const infos = analizza(g.asta);
    if (!g.prese.length && !g.presa.length) {
      const a = infos[(p + 1) % 4], b = infos[(p + 3) % 4];
      return attaccoStandard(g.mani[p], g.atout, [3, 2, 1, 0].filter(s => infos[(p + 2) % 4].minimo[s] >= 5),
        [0, 1, 2, 3].filter(s => Math.max(a.minimo[s], b.minimo[s]) >= 4));
    }
    if (legali.length === 1) return [legali[0], "È l'unica carta che puoi giocare."];
    const vede = new Set([g.controllore(p)]);
    if (g.mortoVisibile()) vede.add(g.morto);
    const giocate = g.giocate();
    const cand = [];                     // fra carte equivalenti ne basta una
    let prec = null;
    for (const c of [...legali].sort(decr)) {
      if (prec !== null && semeDi(c) === semeDi(prec) && serie(c + 1, prec).every(x => giocate.has(x) || g.mani[p].includes(x))) cand[cand.length - 1] = c;
      else cand.push(c);
      prec = c;
    }
    if (cand.length === 1) return [cand[0], motivo(g, cand[0])];
    const tot = new Map(cand.map(c => [c, 0])), seg = p % 2 === 0 ? 1 : -1;
    const fine = Date.now() + tempo, esatto = g.mani[p].length <= 4;
    let giri = 0;
    while (giri < 160 && (giri < 4 || Date.now() < fine)) {
      const w = campione(g, vede, infos, giocate), memo = new Map();
      for (const c of cand) {
        const m2 = w.map(x => [...x]);
        m2[p].splice(m2[p].indexOf(c), 1);
        let pr = [...g.presa, [p, c]], base = 0, t = (p + 1) % 4;
        if (pr.length === 4) { t = vincitore(pr, g.atout); base = t % 2 === 0 ? 1 : 0; pr = []; }
        const r = esatto ? risolvi(m2.map(x => x.sort((a, b) => a - b)), t, pr, g.atout, memo) : simula(m2, t, pr, g.atout, g.dichiarante % 2);
        tot.set(c, tot.get(c) + seg * (base + r));
      }
      giri++;
    }
    const dec = esatto ? 100 : 10, val = c => Math.round(tot.get(c) / giri * dec) / dec;
    let best = cand[0];
    for (const c of cand) if (val(c) > val(best) || (val(c) === val(best) && c % 13 < best % 13)) best = c;
    return [best, motivo(g, best)];
  }

  function motivo(g, c) {                // spiegazione didattica della carta consigliata
    const p = g.turno, pr = g.presa, at = g.atout, s = semeDi(c), nome = nomeCartaEstesa(c);
    const nostra = p % 2 === g.dichiarante % 2;
    if (!pr.length) {
      const giocate = g.giocate();
      const alte = serie(c + 1, (s + 1) * 13).filter(x => !giocate.has(x) && !g.mani[p].includes(x));
      const altra = g.mortoVisibile() && g.controllore(p) === g.dichiarante ? g.mani[(p + 2) % 4] : [];
      const alteAvv = alte.filter(x => !altra.includes(x));
      if (s === at && nostra) return `${nome}: si battono le atout per toglierle agli avversari.`;
      if (!alte.length) return `${nome}: è una vincente, la più alta rimasta nel seme.`;
      if (!alteAvv.length) return `${nome}: si gioca verso la carta vincente che hai dall'altra parte.`;
      return nostra ? `${nome}: si muove questo seme per affrancare prese o giocare verso un onore.` : `${nome}: ritorno più promettente per la difesa.`;
    }
    const seme = semeDi(pr[0][1]), vince = vincitore([...pr, [p, c]], at) === p, comp = !opposti(vincitore(pr, at), p);
    if (s !== seme) {
      if (s === at) return vince ? `${nome}: non hai ${NOMI_SEMI[seme]} e tagli.` : `${nome}: carta bassa di atout.`;
      return `${nome}: scarto di una carta che non serve${comp ? ', la presa è già del compagno' : ''}.`;
    }
    if (pr.length === 3) {
      if (vince) return `${nome}: ultimo di mano, vinci con la carta più bassa che basta.`;
      return `${nome}: ${comp ? 'la presa è già della tua linea, risparmia le alte.' : 'non puoi vincere, gioca la più piccola.'}`;
    }
    if (pr.length === 1) return `${nome}: ${vince && c % 13 >= 10 ? 'conviene prendere subito.' : 'secondo di mano, di solito si gioca piccola.'}`;
    return `${nome}: ${vince ? 'terzo di mano, si gioca alto per vincere o forzare un onore.' : 'la presa è già del compagno o non si può superare: carta bassa.'}`;
  }

  return { SIMB, NOMI_SEMI, RANGHI, NOMI_RANGHI, POSTI, SUD, PASSO, CONTRO, SURCONTRO, SA, CUORI, liv, livDi, semeDi, nomeCarta, nomeCartaEstesa, carta,
    manoDaTesto, nomeDich, dich, lunghezze, punti, puntiSostegno, bilanciata, descriviMano, mescola, distribuisci, Asta, regole, significato, analizza,
    scegliDichiarazione, punteggio, zonaBoard, vincitore, carteLegali, Smazzata, nomeContratto, scegliCarta, simula };
})();
if (typeof module !== 'undefined') module.exports = Bridge;
