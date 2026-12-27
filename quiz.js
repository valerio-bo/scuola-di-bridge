/* Scuola di Bridge - generatore delle domande dei quiz. */
'use strict';
const Quiz = (() => {
  const B = Bridge, { SIMB, NOMI_SEMI, POSTI, SA, CUORI, PASSO, CONTRO, liv } = B;
  const caso = n => Math.floor(Math.random() * n), scegli = v => v[caso(v.length)], p = () => Math.random();
  const numeri = (a, b) => a - b;

  function opz(giusta, altre) {
    const v = [giusta, ...[...new Set(altre)].filter(a => a !== giusta).slice(0, 3)];
    return B.mescola(v);
  }
  function domandaFissa(banca, usate) {
    let lib = banca.filter(q => !usate.has(q[0]));
    if (!lib.length) lib = banca;
    const [testo, op, spiega] = scegli(lib);
    usate.add(testo);
    const opzioni = opz(op[0], op.slice(1));
    return { testo, opzioni, giusta: opzioni.indexOf(op[0]), spiega };
  }

  function prese() {
    let at, ini, presa;
    do {
      const mani = B.distribuisci();
      at = scegli([SA, 0, 1, 2, 3, 0, 1, 2, 3]);
      ini = caso(4);
      presa = [];
      for (let k = 0; k < 4; k++) {
        const q = (ini + k) % 4;
        let m = mani[q];
        if (k && p() < 0.35) {            // qualche mano corta in piu'
          const senza = m.filter(c => B.semeDi(c) !== B.semeDi(presa[0][1]));
          if (senza.length) m = senza;
        }
        presa.push([q, scegli(B.carteLegali(m, presa))]);
      }
    } while (presa.every(x => B.semeDi(x[1]) === B.semeDi(presa[0][1])) && p() >= 0.25);
    const v = B.vincitore(presa, at), vc = presa.find(x => x[0] === v)[1], s = B.semeDi(presa[0][1]);
    const tagli = presa.filter(x => B.semeDi(x[1]) === at).length;
    let spiega;
    if (B.semeDi(vc) === at && s !== at) spiega = `Il seme di uscita è ${NOMI_SEMI[s]}. ${POSTI[v]} ha tagliato con ${B.nomeCarta(vc)}${tagli > 1 ? ', la atout più alta' : ' e nessuno ha giocato altre atout'}.`;
    else if (presa.some(x => B.semeDi(x[1]) !== s)) spiega = `Si è usciti a ${NOMI_SEMI[s]}. Vince ${POSTI[v]} con ${B.nomeCarta(vc)}: le carte degli altri semi sono scarti${at === SA || s === at ? '' : ' e nessuno ha tagliato'}.`;
    else spiega = `Tutti hanno risposto a ${NOMI_SEMI[s]}: vince la più alta, ${B.nomeCarta(vc)} di ${POSTI[v]}.`;
    return { testo: `${POSTI[ini]} gioca per primo. ${at === SA ? 'Si gioca a senza atout' : "L'atout è " + NOMI_SEMI[at]}. Chi vince la presa?`, opzioni: [...POSTI], giusta: v, spiega, presa };
  }

  function contare() {
    const m = B.distribuisci()[0], pt = B.punti(m), n = B.lunghezze(m), k = p();
    if (k < 0.6) {
      const vicini = B.mescola([-3, -2, -1, 1, 2, 3].map(x => pt + x).filter(x => x >= 0));
      const o = opz(pt, vicini).sort(numeri);
      const det = [3, 2, 1, 0].map(s => `${SIMB[s]} ${B.punti(m.filter(c => B.semeDi(c) === s))}`).join(', ');
      return { testo: 'Quanti punti onori ha questa mano?', opzioni: o.map(String), giusta: o.indexOf(pt), mano: m, spiega: `Asso 4, Re 3, Dama 2, Fante 1. Seme per seme: ${det}. Totale ${pt}.` };
    }
    if (k < 0.8) return { testo: 'Questa mano è bilanciata?', opzioni: ['Sì', 'No'], giusta: B.bilanciata(n) ? 0 : 1, mano: m,
      spiega: `La distribuzione è ${[...n].sort((a, b) => b - a).join('-')}. Sono bilanciate solo 4-3-3-3, 4-4-3-2 e 5-3-3-2.` };
    const cand = [0, 1, 2, 3].filter(s => n[s] >= 3 && n.some((x, i) => i !== s && x <= 2));
    if (!cand.length) return contare();
    const s = cand.reduce((a, b) => { const va = (a >= 2 ? 20 : 0) + n[a], vb = (b >= 2 ? 20 : 0) + n[b]; return vb > va ? b : a; });
    const ps = B.puntiSostegno(m, s), o = opz(ps, [pt, ps + 1, ps - 1, ps + 2].filter(x => x >= 0)).sort(numeri);
    const corti = [0, 1, 2, 3].filter(x => x !== s && n[x] <= 2).map(x => `${['vuoto', 'singolo', 'doubleton'][n[x]]} a ${NOMI_SEMI[x]}`).join(', ');
    return { testo: s >= 2 ? `Il compagno ha aperto 1${SIMB[s]} e hai almeno 3 carte nel suo seme. Quanti punti di sostegno hai?` : `Avete trovato il fit a ${NOMI_SEMI[s]}. Quanti punti di sostegno hai?`,
      opzioni: o.map(String), giusta: o.indexOf(ps), mano: m, spiega: `${pt} punti onori più ${ps - pt} per la distribuzione (${corti}, con ${n[s]} atout): ${ps}.` };
  }

  function licita(asta, vaBene, vicine, testo) {
    for (let i = 0; i < 20000; i++) {
      const m = B.distribuisci()[0], [d, sp] = B.scegliDichiarazione(asta, m);
      if (!vaBene(d, m)) continue;
      const alt = B.mescola([...new Set(vicine)].filter(x => x !== d && asta.legale(x))).slice(0, 3);
      const o = [d, ...alt].sort((a, b) => (a < 0 ? a - 10 : a) - (b < 0 ? b - 10 : b));
      return { testo, opzioni: o.map(B.nomeDich), giusta: o.indexOf(d), mano: m, spiega: `Hai ${B.descriviMano(m)}. ${sp}` };
    }
    return null;
  }
  const serie = (a, b) => { const v = []; for (let i = a; i < b; i++) v.push(i); return v; };

  function aperture() {
    let t = scegli(['P', '1♣', '1♦', '1♥', '1♠', '1SA', '1♥', '1♠', '1♣', '1♦', '1SA', '2x', '2SA', '2♣', '3x']);
    if (t === '2x') t = scegli(['2♦', '2♥', '2♠']);
    if (t === '3x') t = scegli(['3♣', '3♦', '3♥', '3♠']);
    const vd = B.dich(t), vic = [PASSO, ...serie(0, 5)];
    if (vd > liv(1, SA)) vic.push(vd, liv(2, SA), liv(2, 0), ...(vd % 5 < 4 ? [liv(1, vd % 5), liv(3, vd % 5)] : [liv(3, SA)]));
    return licita(new B.Asta(2), (d, m) => d === vd && (d !== PASSO || (B.punti(m) >= 9 && B.punti(m) <= 11)), vic, 'Sei il primo a parlare. Che cosa dichiari?') || aperture();
  }
  function risposte() {
    const ap = B.dich(scegli(['1♣', '1♦', '1♥', '1♠', '1SA', '1♥', '1♠', '1SA', '2♥', '2♠'])), s = ap % 5;
    let vic;
    if (ap === liv(1, SA)) vic = [PASSO, liv(2, 0), liv(2, 1), liv(2, 2), liv(2, SA), liv(3, SA)];
    else if (ap >= liv(2, 0)) vic = [PASSO, liv(3, s), liv(4, s), liv(3, SA), liv(2, SA)];
    else {
      vic = [PASSO, liv(1, SA), liv(2, s), liv(3, s), liv(2, SA), liv(3, SA), ...serie(s + 1, 4), ...serie(0, s).map(x => liv(2, x))];
      if (s >= CUORI) vic.push(liv(4, s));
    }
    return licita(new B.Asta(0, [ap, PASSO]), d => (d === PASSO ? p() < 0.12 : d < liv(4, SA) && p() < 0.5), vic, `Il compagno apre ${B.nomeDich(ap)}, Est passa. Che cosa rispondi?`) || risposte();
  }
  function interventi() {
    const s = caso(4);
    return licita(new B.Asta(1, [s]), (d, m) => (d === PASSO ? B.punti(m) >= 7 && p() < 0.1 : d === CONTRO || p() < 0.5),
      [PASSO, CONTRO, liv(1, SA), ...serie(s + 1, 4), ...serie(0, s).map(x => liv(2, x))], `Est, alla tua destra, apre ${B.nomeDich(s)}. Che cosa dichiari?`) || interventi();
  }

  function segna() {
    const seme = caso(5), l = scegli([1, 2, 2, 3, 3, 4, 4, 4, 5, 6]), zona = p() < 0.5;
    const ris = Math.min(scegli([0, 0, 0, 1, 2, -1, -2, -3]), 7 - l), pr = l + 6 + ris;
    let [tot, det] = B.punteggio(l, seme, 1, zona, pr);
    const k = `${l}${SIMB[seme]} ${zona ? 'in zona' : 'in prima'}`;
    let testo, alt;
    if (ris >= 0) {
      testo = `Hai giocato ${k} e l'hai mantenuto con ${pr} prese. Quanti punti segni?`;
      alt = [B.punteggio(l, seme, 1, !zona, pr)[0], ...B.mescola([tot - 50, tot + 50, tot + 200, tot - 20, tot + 30, tot + 100].filter(x => x > 0))];
    } else {
      testo = `Hai giocato ${k} e hai fatto ${pr} prese. Quanti punti prendono gli avversari?`;
      tot = -tot;
      det = [[ris < -1 ? `${-ris} prese in meno a ${zona ? 100 : 50} punti` : '1 presa in meno', tot]];
      alt = [zona ? tot / 2 : tot * 2, tot + 50, tot + 100, tot + 150];
    }
    const o = opz(tot, alt).sort(numeri);
    return { testo, opzioni: o.map(String), giusta: o.indexOf(tot), spiega: det.map(x => `${x[0]}: ${x[1]}`).join('; ') + (det.length > 1 ? `. Totale ${tot}.` : '.') };
  }

  const TIPI = { prese, punti: contare, aperture, risposte, interventi, segna, gioco: u => domandaFissa(BANCA_GIOCO, u), teoria: u => domandaFissa(BANCA_TEORIA, u) };
  return { crea(cat, usate) {
    if (cat === 'misto') cat = scegli(Object.keys(TIPI));
    return { ...TIPI[cat](usate), cat };
  } };
})();
if (typeof module !== 'undefined') module.exports = Quiz;
