/* Scuola di Bridge - interfaccia. */
'use strict';
(() => {
  const B = Bridge, { POSTI, SUD, PASSO, CONTRO, SURCONTRO, SA, SIMB, NOMI_SEMI } = B;
  const $ = (q, e = document) => e.querySelector(q);
  const pag = $('#pagina'), foglio = $('#foglio');

  /* ------------------------------------------------------------ dati salvati */
  const vuoto = () => ({ lezioni: [], esempi: [], quiz: {}, partite: { giocate: 0, contratti: 0, mantenuti: 0, punti: 0 } });
  function leggi(k) { try { return JSON.parse(localStorage.getItem('bridge.' + k)); } catch (e) { return null; } }
  function scrivi(k, v) { try { localStorage.setItem('bridge.' + k, JSON.stringify(v)); } catch (e) { /* navigazione privata */ } }
  let prog = { ...vuoto(), ...leggi('progressi') };
  const salva = () => scrivi('progressi', prog);
  function segna(lista, i) { if (!prog[lista].includes(i)) { prog[lista].push(i); salva(); } }

  /* --------------------------------------------------------------- disegno */
  const seme = s => `<svg class="s s${s}" role="img" aria-label="${NOMI_SEMI[s]}"><use href="#s${s}"/></svg>`;
  const f = t => String(t).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/\(♠-♥-♦-♣\)/g, '<span class="nw">$&</span>').replace(/[♣♦♥♠]/g, x => seme(SIMB.indexOf(x)));
  const faccia = (c, cl = '') => {
    const s = B.semeDi(c), u = `<svg class="s"><use href="#s${s}"/></svg>`;
    return `f c${s} ${cl}" aria-label="${B.nomeCartaEstesa(c)}"><i>${B.RANGHI[c % 13]}</i>${u}${u}`;
  };
  const ORD = { 4: [3, 2, 0, 1], 3: [3, 2, 0, 1], 2: [2, 3, 1, 0], 1: [1, 3, 2, 0], 0: [0, 2, 3, 1] };
  const ordina = (m, at = SA) => [...m].sort((a, b) => ORD[at].indexOf(B.semeDi(a)) - ORD[at].indexOf(B.semeDi(b)) || b - a);

  function mano(carte, o = {}) {          // o: at, gioco, legali, su, sx, dueRighe
    let righe = [ordina(carte, o.at)];
    if (o.dueRighe && carte.length > 7) { // divide fra due semi, nel punto piu' equilibrato
      const v = righe[0];
      let best = 7, diff = 99;
      for (let i = 1; i < v.length; i++) if (B.semeDi(v[i]) !== B.semeDi(v[i - 1]) && Math.abs(2 * i - v.length) < diff) { diff = Math.abs(2 * i - v.length); best = i; }
      if (diff > 5) best = Math.ceil(v.length / 2);
      righe = [v.slice(0, best), v.slice(best)];
    }
    return righe.map(v => `<div class="mano${o.sx ? ' sx' : ''}">` + v.map(c => {
      const no = o.legali && !o.legali.includes(c), cl = 'k' + (no ? ' no' : '') + (o.su === c ? ' su' : '');
      return `<div class="${cl}">` + (o.gioco ? `<button data-carta="${c}" class="${faccia(c)}</button>` : `<div role="img" class="${faccia(c)}</div>`) + '</div>';
    }).join('') + '</div>').join('');
  }
  const presa = (t, vince) => '<div class="presa">' + t.map(([p, c]) => `<div class="p${p}"><div role="img" class="${faccia(c, p === vince ? 'vince' : '')}</div></div>`).join('') + '</div>';
  const quadroPresa = (t, v) => `<div class="quadro tr"><div class="ns">Nord</div><div class="o">Ovest</div>${presa(t, v)}<div class="e">Est</div><div class="ns">Sud</div></div>`;
  const pannello = m => '<div class="pan">' + [3, 2, 1, 0].map(s => {
    const v = m.filter(c => B.semeDi(c) === s).sort((a, b) => b - a).map(c => B.RANGHI[c % 13]);
    return `<div${v.length > 5 ? ' class="lungo"' : ''}>${seme(s)}${v.join(' ') || '-'}</div>`;
  }).join('') + '</div>';

  function apri(html, azioni = {}) {      // finestra dal basso
    foglio.innerHTML = html + '<button class="b" data-chiudi>Chiudi</button>';
    foglio.onclick = e => {
      const a = e.target.closest('[data-a]');
      if (a) { foglio.close(); azioni[a.dataset.a](); } else if (e.target === foglio || e.target.closest('[data-chiudi]')) foglio.close();
    };
    if (!foglio.open) foglio.showModal();
    foglio.scrollTop = 0;
  }

  /* --------------------------------------------------------------- lezioni */
  function lezioni() {
    pag.innerHTML = `<div class="foglio"><h1>Lezioni</h1><p class="sotto">Dieci lezioni brevi, dalle regole al punteggio. Conviene seguirle in ordine.</p><div class="voci">` +
      LEZIONI.map(([t], i) => `<a class="voce" href="#lezioni/${i + 1}"><b>${f(t)}</b>${prog.lezioni.includes(i) ? '<span class="fatto" aria-label="letta">✓</span>' : ''}</a>`).join('') + '</div></div>';
  }
  function lezione(i) {
    const [titolo, blocchi] = LEZIONI[i];
    const corpo = blocchi.map(b => {
      switch (b[0]) {
        case 't': return `<p>${f(b[1])}</p>`;
        case 'h': return `<h2>${f(b[1])}</h2>`;
        case 'l': return '<ul>' + b[1].map(x => `<li>${f(x)}</li>`).join('') + '</ul>';
        case 'tab': return '<table>' + b[1].map((r, j) => '<tr>' + r.map(x => (j ? `<td>${f(x)}</td>` : `<th scope="col">${f(x)}</th>`)).join('') + '</tr>').join('') + '</table>';
        case 'm': return mano(B.manoDaTesto(b[1]), { sx: true }) + `<p class="did">${f(b[2])}</p>`;
        default: { const t = b[1].map(([p, c]) => [p, B.carta(c)]); return quadroPresa(t, B.vincitore(t, b[2])) + `<p class="did">${f(b[3])}</p>`; }
      }
    }).join('');
    const ult = i + 1 === LEZIONI.length;
    pag.innerHTML = `<article class="foglio lez"><div class="testa"><a class="b" href="#lezioni">Tutte le lezioni</a></div><h1 style="margin:16px 0 12px">${f(titolo)}</h1>${corpo}
      <div class="fila">${i ? `<a class="b" href="#lezioni/${i}">Precedente</a>` : ''}<span class="sp"></span><button class="b primo" id="av">${ult ? 'Finito, vai ai quiz' : 'Lezione letta, avanti'}</button></div></article>`;
    $('#av').onclick = () => { segna('lezioni', i); location.hash = ult ? 'quiz' : `lezioni/${i + 2}`; };
  }

  /* --------------------------------------------------------------- esempi */
  function esempi() {
    pag.innerHTML = `<div class="foglio"><h1>Esempi guidati</h1><p class="sotto">Una mano passo per passo, con il motivo di ogni mossa.</p><div class="voci">` +
      ESEMPI.map((e, i) => `<a class="voce" href="#esempi/${i + 1}"><span><b>${f(e.titolo)}</b><small>${e.tipo === 'gioco' ? 'Gioco della carta' : 'Licita'}</small></span>${prog.esempi.includes(i) ? '<span class="fatto" aria-label="completato">✓</span>' : ''}</a>`).join('') + '</div></div>';
  }
  let tastoPagina = null;
  function esempio(i) {
    const e = ESEMPI[i], n = e.mosse.length;
    let passo = 0;
    const et = (p, ora) => `<div class="et${p === ora ? ' ora' : ''}">${POSTI[p]}</div>`;
    function disegna() {
      let tavolo, chi = null;
      if (e.tipo === 'gioco') {
        const mani = e.mani.map(B.manoDaTesto), v = [0, 0];
        let turno = e.turno, pr = [], vince = null;
        for (const [c] of e.mosse.slice(0, passo)) {
          if (pr.length === 4) pr = [];
          const k = B.carta(c);
          mani[turno] = mani[turno].filter(x => x !== k);
          pr.push([turno, k]);
          chi = turno;
          vince = null;
          turno = (turno + 1) % 4;
          if (pr.length === 4) { vince = turno = B.vincitore(pr, e.atout); v[vince % 2]++; }
        }
        const ora = passo < n ? turno : null, m = p => mano(mani[p], { at: e.atout }) || '';
        tavolo = `<div class="info2"><span>${e.atout === SA ? 'Senza atout' : 'Atout ' + NOMI_SEMI[e.atout]}</span><span>Prese: voi ${v[0]}, difesa ${v[1]}</span></div>
          ${et(0, ora)}<div style="min-height:var(--ch)">${m(0)}</div><div class="riga"><div>${et(3, ora)}${m(3)}</div>${presa(pr, vince)}<div>${et(1, ora)}${m(1)}</div></div><div style="min-height:var(--ch)">${m(2)}</div>${et(2, ora)}`;
      } else {
        const N = B.manoDaTesto(e.nord), S = B.manoDaTesto(e.sud);
        if (passo) chi = (e.mazziere + passo - 1) % 4;
        tavolo = `<div class="et">Nord, ${B.punti(N)} punti</div>${mano(N)}<div class="asta">${POSTI.map(p => `<span>${p}</span>`).join('')}${'<i></i>'.repeat(e.mazziere)}${e.mosse.slice(0, passo).map(x => `<b>${f(B.nomeDich(B.dich(x[0])))}</b>`).join('')}</div>${mano(S)}<div class="et">Sud, ${B.punti(S)} punti</div>`;
      }
      let com = f(e.intro);
      if (passo) {
        const [mossa, testo] = e.mosse[passo - 1];
        com = `<b>${POSTI[chi]}, ${f(e.tipo === 'gioco' ? B.nomeCarta(B.carta(mossa)) : B.nomeDich(B.dich(mossa)))}.</b> ${f(testo)}`;
      }
      const fine = passo === n;
      pag.innerHTML = `<div class="foglio es"><div class="testa"><a class="b" href="#esempi">Tutti gli esempi</a><span>Passo ${passo} di ${n}</span></div><h1 style="font-size:22px">${f(e.titolo)}</h1>
        <div class="quadro">${tavolo}</div><div class="com" aria-live="polite">${com}</div>
        <div class="fila" style="margin-top:4px"><button class="b" id="ind"${passo ? '' : ' disabled'}>Indietro</button><span class="sp"></span><button class="b primo" id="av">${fine ? (i + 1 < ESEMPI.length ? 'Esempio seguente' : 'Torna agli esempi') : 'Avanti'}</button></div></div>`;
      $('#ind').onclick = () => muovi(-1);
      $('#av').onclick = () => muovi(1);
    }
    function muovi(d) {
      if (passo + d > n) { location.hash = i + 1 < ESEMPI.length ? `esempi/${i + 2}` : 'esempi'; return; }
      passo = Math.max(0, passo + d);
      if (passo === n) segna('esempi', i);
      const y = pag.scrollTop;
      disegna();
      pag.scrollTop = y;
    }
    tastoPagina = k => { if (k === 'ArrowRight') muovi(1); if (k === 'ArrowLeft') muovi(-1); };
    disegna();
  }

  /* ---------------------------------------------------------------- quiz */
  function quizMenu() {
    pag.innerHTML = `<div class="foglio"><h1>Quiz</h1><p class="sotto">Dieci domande per volta, con la spiegazione dopo ogni risposta.</p><div class="voci due-col">` +
      CATEGORIE.map(([k, nome, desc]) => {
        const q = prog.quiz[k];
        return `<a class="voce" href="#quiz/${k}"><span><b>${nome}</b><small>${desc}</small><small${q ? ' class="su-verde"' : ''}>${q ? `Risposte esatte: ${q.giuste} su ${q.fatte}` : 'Ancora da provare'}</small></span></a>`;
      }).join('') + '</div><div class="fila"><a class="b primo" style="flex:1" href="#quiz/misto">Quiz misto, da tutte le categorie</a></div></div>';
  }
  function quiz(cat) {
    const N = 10, usate = new Set(), errori = [];
    let num = 0, giuste = 0, q, risposto;
    function prossima() {
      if (num === N) return fine();
      num++;
      risposto = false;
      q = Quiz.crea(cat, usate);
      const nome = CATEGORIE.find(c => c[0] === q.cat)[1], corte = q.opzioni.every(o => o.length <= 7);
      pag.innerHTML = `<div class="foglio"><div class="testa"><span>${nome}, ${num} di ${N}</span><span><b class="su-verde">Esatte: ${giuste}</b> &nbsp; <a class="b" href="#quiz">Esci</a></span></div>
        <p class="dom">${f(q.testo)}</p>${q.presa ? quadroPresa(q.presa) : q.mano ? `<div class="quadro">${mano(q.mano)}</div>` : ''}
        <div class="opz${corte ? ' corte' : ''}">${q.opzioni.map((o, i) => `<button class="b" data-i="${i}">${f(o)}</button>`).join('')}</div><div id="sp" aria-live="polite"></div></div>`;
      $('.opz').onclick = e => { const b = e.target.closest('button'); if (b) rispondi(+b.dataset.i); };
      pag.scrollTop = 0;
    }
    function rispondi(i) {
      if (risposto || !q.opzioni[i]) return;
      risposto = true;
      const ok = i === q.giusta, g = q.opzioni[q.giusta], st = prog.quiz[q.cat] || (prog.quiz[q.cat] = { fatte: 0, giuste: 0 });
      giuste += ok; st.fatte++; st.giuste += ok;
      salva();
      if (!ok) errori.push([q.testo, q.opzioni[i], g]);
      pag.querySelectorAll('.opz button').forEach((b, j) => { b.disabled = true; if (j === q.giusta) { b.classList.add('ok'); b.append(' ✓'); } else if (j === i) { b.classList.add('ko'); b.append(' ✗'); } });
      $('#sp').innerHTML = `<div class="sp-b${ok ? '' : ' ko'}"><b>${ok ? 'Esatto.' : `No. Risposta esatta: ${f(g)}.`}</b> ${f(q.spiega)}</div><div class="fila" style="margin-top:12px"><span class="sp"></span><button class="b primo" id="av">${num < N ? 'Avanti' : 'Vedi il risultato'}</button></div>`;
      $('#av').onclick = prossima;
      $('#av').scrollIntoView({ block: 'nearest' });
    }
    function fine() {
      tastoPagina = null;
      pag.innerHTML = `<div class="foglio"><h1>${giuste} risposte esatte su ${N}</h1><p class="sotto">${giuste >= 9 ? 'Ottimo, puoi passare a un argomento nuovo.' : giuste >= 6 ? 'Buon risultato. Rivedi gli errori qui sotto.' : 'Rileggi la lezione su questo argomento e riprova.'}</p>
        ${errori.length ? '<dl>' + errori.map(([d, r, g]) => `<dt>${f(d)}</dt><dd>Hai risposto ${f(r)}, la risposta esatta era ${f(g)}.</dd>`).join('') + '</dl>' : ''}
        <div class="fila"><button class="b primo" id="ri">Altre dieci domande</button><a class="b" href="#quiz">Torna ai quiz</a><a class="b" href="#lezioni">Vai alle lezioni</a></div></div>`;
      $('#ri').onclick = () => quiz(cat);
      pag.scrollTop = 0;
    }
    tastoPagina = k => { if (k >= '1' && k <= '4') rispondi(+k - 1); else if (k === 'ArrowRight' && risposto) prossima(); };
    prossima();
  }

  /* ---------------------------------------------------------------- altro */
  const installata = matchMedia('(display-mode: standalone)').matches || navigator.standalone;
  function altro() {
    const p = prog.partite;
    const riga = (a, b) => `<div class="due"><span>${a}</span><b>${b}</b></div>`;
    pag.innerHTML = `<div class="foglio"><h1>Altro</h1>
      ${installata ? '' : `<h2>Metti l'app sulla schermata Home</h2><ul><li><b>iPhone e iPad:</b> apri questa pagina in Safari, tocca Condividi, poi "Aggiungi alla schermata Home".</li><li><b>Android:</b> apri il menu di Chrome e scegli "Aggiungi a schermata Home" o "Installa app".</li></ul><p class="sotto">Si apre a tutto schermo e, dopo la prima visita, funziona anche senza rete.</p>`}
      <h2>I tuoi progressi</h2><p class="sotto">Salvati solo su questo dispositivo.</p>
      ${riga('Lezioni lette', `${prog.lezioni.length} su ${LEZIONI.length}`)}${riga('Esempi completati', `${prog.esempi.length} su ${ESEMPI.length}`)}${riga('Smazzate giocate', p.giocate)}${riga('Contratti mantenuti', `${p.mantenuti} su ${p.contratti}`)}${riga('Saldo punti contro il computer', (p.punti > 0 ? '+' : '') + p.punti)}
      ${CATEGORIE.filter(c => prog.quiz[c[0]]).map(([k, nome]) => { const q = prog.quiz[k], pc = Math.round(100 * q.giuste / q.fatte); return `<div style="margin-top:12px">Quiz, ${nome}: ${q.giuste} su ${q.fatte} (${pc}%)<div class="barra"><i style="width:${pc}%"></i></div></div>`; }).join('')}
      <div class="fila"><button class="b" id="az">Azzera i progressi</button></div>
      <h2 style="margin-top:34px">Glossario</h2><input id="ce" type="search" placeholder="Cerca una parola" aria-label="Cerca nel glossario"><dl id="gl"></dl></div>`;
    const riempi = () => {
      const k = $('#ce').value.trim().toLowerCase(), v = GLOSSARIO.filter(([a, b]) => (a + b).toLowerCase().includes(k));
      $('#gl').innerHTML = v.map(([a, b]) => `<dt>${f(a)}</dt><dd>${f(b)}</dd>`).join('') || '<dt>Nessuna voce contiene questa parola.</dt>';
    };
    $('#ce').oninput = riempi;
    riempi();
    $('#az').onclick = () => apri('<h2>Azzerare i progressi?</h2><p>Si cancellano lezioni lette, risultati dei quiz e partite. Non si può annullare.</p><div class="voci"><button class="b primo" data-a="si">Azzera</button></div>',
      { si() { prog = vuoto(); salva(); altro(); } });
  }

  /* ---------------------------------------------------------------- gioca */
  const G = (() => {
    let g = null, gen = 0, storia = [], numero = 0, tot = [0, 0], pausa = false, tutte = false, cons = null, auto = false, pensa = false, contata = false;
    let log = [], livello = null, scelta = null, attiva = false;
    let worker = null, idW = 0;
    const attese = new Map();
    try {
      worker = new Worker('worker.js');
      worker.onmessage = e => { const k = attese.get(e.data.id); attese.delete(e.data.id); if (k) k(e.data.r); };
      worker.onerror = () => { worker = null; for (const [id, k] of attese) { attese.delete(id); k(B.scegliCarta(g, 200)); } };
    } catch (e) { worker = null; }
    const calcola = tempo => new Promise(ok => {
      if (worker) { attese.set(++idW, ok); worker.postMessage({ id: idW, g: JSON.parse(JSON.stringify(g)), tempo }); } else setTimeout(() => ok(B.scegliCarta(g, tempo)), 20);
    });
    const dopo = (ms, k) => { const x = gen; setTimeout(() => x === gen && k(), ms); };
    const copia = () => B.Smazzata.da(g);

    function conserva() { scrivi('partita', { g, numero, tot, contata, log: log.slice(-40) }); }
    function nota(testo, chi, oro) { log.push([testo, chi || '', !!oro]); }
    const zonaTesto = () => { const [a, b] = g.zona; return a && b ? 'Tutti in zona' : a ? 'Voi in zona' : b ? 'Loro in zona' : 'Nessuno in zona'; };

    function inizia(x, ripetuta) {
      gen++;
      g = x; storia = []; pausa = pensa = tutte = auto = false; cons = null; contata = !!ripetuta; log = [];
      nota(`Smazzata ${g.numero}${ripetuta ? ', di nuovo' : ''}. Mazziere ${POSTI[g.asta.mazziere]}. ${zonaTesto()}. Hai ${B.descriviMano(g.mani[SUD])}.`);
      avanti();
    }
    function nuova() { numero++; inizia(new B.Smazzata(B.distribuisci(), ...B.zonaBoard(numero), numero)); }
    const rigioca = () => inizia(new B.Smazzata(g.originali, g.asta.mazziere, ...g.zona, g.numero), true);

    function entra() {
      attiva = true;
      if (!g) {
        const s = leggi('partita');
        if (s && s.g) { try { g = B.Smazzata.da(s.g); numero = s.numero; tot = s.tot; contata = s.contata; log = s.log; } catch (e) { g = null; } }
        if (!g) { numero = Math.floor(Math.random() * 16); nuova(); return; }
      }
      avanti();
    }
    function esci() { attiva = false; gen++; pensa = false; }
    const mio = () => g.fase !== 'fine' && !pausa && !auto && !pensa && g.umano(g.turno);

    function avanti() {                   // procede finche' non tocca all'umano
      pausa = false; livello = scelta = null;
      conserva();
      if (g.fase === 'fine') concludi();
      disegna();
      if (g.fase === 'fine' || (g.umano(g.turno) && !auto)) return;
      if (g.fase === 'licita') dopo(auto ? 120 : 700, () => dichiara(B.scegliDichiarazione(g.asta, g.mani[g.turno])[0]));
      else pensaCarta();
    }
    function dichiara(d) {
      const p = g.turno, sp = [];
      B.analizza(g.asta.piu(d), sp);
      if (p !== SUD || auto) nota(d === PASSO ? 'Passo.' : sp[sp.length - 1], POSTI[p]);
      g.dichiara(d);
      cons = null;
      if (g.fase === 'gioco') {
        const k = g.contratto, serve = k.livello + 6, n = 14 - serve;
        nota(`Contratto ${B.nomeContratto(k)}, dichiarante ${POSTI[k.dichiarante]}, servono ${serve} prese. ` + (k.dichiarante % 2 === 0 ? 'È vostro: giochi le carte di Sud e di Nord.' : `Sei in difesa: per batterlo ${n === 1 ? 'basta 1 presa' : `servono ${n} prese`}.`), '', true);
      }
      avanti();
    }
    async function pensaCarta() {
      if (pensa) return;
      pensa = true;
      const x = gen, t0 = Date.now(), [c] = await calcola(auto ? 80 : 350);
      if (x !== gen) return;
      dopo(Math.max(1, (auto ? 40 : 600) - (Date.now() - t0)), () => { pensa = false; gioca(c); });
    }
    function gioca(c) {
      cons = null;
      if (g.gioca(c)) {
        pausa = true;
        if (g.fase === 'fine') concludi();
        conserva();
        disegna();
        dopo(auto ? 240 : 1500, avanti);
      } else avanti();
    }
    function concludi() {
      if (contata) return;
      contata = true;
      const [ns, det, pr] = g.risultato(), p = prog.partite;
      if (g.contratto) nota(det.map(x => `${x[0]}: ${x[1]}`).join('. ') + '.', 'Punteggio', true);
      tot[ns > 0 ? 0 : 1] += Math.abs(ns);
      p.giocate++; p.punti += ns;
      if (g.contratto && g.dichiarante % 2 === 0) { p.contratti++; if (pr >= g.contratto.livello + 6) p.mantenuti++; }
      salva();
    }

    /* azioni dell'umano */
    function conferma() {
      if (!mio() || g.fase !== 'licita' || scelta === null || !g.asta.legale(scelta)) return;
      const d = scelta, [cd, ct] = B.scegliDichiarazione(g.asta, g.mani[SUD]);
      storia.push([copia(), log.length]);
      nota(cd === d ? `${B.nomeDich(d)}. È la dichiarazione del sistema.` : `${B.nomeDich(d)}. Il sistema avrebbe scelto ${B.nomeDich(cd)}. ${ct}`, 'Tu');
      dichiara(d);
    }
    function toccaCarta(c) {
      if (!mio() || g.fase !== 'gioco' || !g.mani[g.turno].includes(c)) return;
      if (!g.legali().includes(c)) { nota(`Devi rispondere a ${NOMI_SEMI[B.semeDi(g.presa[0][1])]}: hai ancora carte di quel seme.`, 'Attenzione', true); disegna(); return; }
      storia.push([copia(), log.length]);
      gioca(c);
    }
    async function consiglio() {
      if (!mio()) return;
      if (g.fase === 'licita') {
        const [d, t] = B.scegliDichiarazione(g.asta, g.mani[SUD]);
        scelta = d;
        if (d >= 0) livello = B.livDi(d);
        nota(t, 'Consiglio', true);
        disegna();
        return;
      }
      pensa = true;
      const x = gen, [c, t] = await calcola(500);
      if (x !== gen) return;
      pensa = false; cons = c;
      nota(t, 'Consiglio', true);
      disegna();
    }
    function annulla() {
      if (!storia.length) return;
      gen++; pensa = auto = false; cons = null;
      const [v, n] = storia.pop();
      g = v; log.length = Math.min(log.length, n);
      nota('Mossa annullata.');
      avanti();
    }
    function completa() {
      if (g.fase === 'fine' || auto) return;
      const fermo = mio();
      auto = true;
      nota('Il computer completa la smazzata anche per te.');
      if (fermo) avanti(); else disegna();
    }
    const logHtml = v => v.map(([t, chi, oro]) => `<p${oro ? ' class="oro"' : ''}>${chi ? `<b>${chi}:</b> ` : ''}${f(t)}</p>`).join('');
    function astaHtml() {
      return '<div class="asta">' + POSTI.map(p => `<span>${p}</span>`).join('') + '<i></i>'.repeat(g.asta.mazziere) +
        g.asta.chiamate.map((d, i) => `<button data-d="${i}">${f(B.nomeDich(d))}</button>`).join('') + (g.fase === 'licita' ? '<b>?</b>' : '') + '</div>';
    }
    function spiegaDich(i) {
      const sp = [];
      B.analizza(g.asta, sp);
      apri(`<h2>${POSTI[g.asta.diTurno(i)]}: ${f(B.nomeDich(g.asta.chiamate[i]))}</h2><p>${f(sp[i])}</p>`);
    }
    function diario() {
      const sp = [];
      B.analizza(g.asta, sp);
      apri(`<h2>Licita e note</h2>${astaHtml()}<div class="log">${g.asta.chiamate.map((d, i) => (d === PASSO ? '' : `<p><b>${POSTI[g.asta.diTurno(i)]}, ${f(B.nomeDich(d))}.</b> ${f(sp[i])}</p>`)).join('')}</div><h2 style="margin-top:18px">Note del maestro</h2><div class="log">${logHtml([...log].reverse())}</div>`);
    }
    function menu() {
      const v = [];
      if (g.prese.length) v.push(['ult', 'Ultima presa']);
      if (g.fase !== 'fine') v.push(['tutte', tutte ? 'Copri le carte' : 'Scopri tutte le carte'], ['auto', 'Gioca per me fino alla fine']);
      v.push(['rig', 'Rigioca questa smazzata'], ['nuova', 'Nuova smazzata']);
      apri(`<h2>Smazzata ${g.numero}</h2><p>Punti di oggi: voi ${tot[0]}, loro ${tot[1]}. ${zonaTesto()}.</p><div class="voci">${v.map(([k, t]) => `<button class="voce" data-a="${k}">${t}</button>`).join('')}</div>`,
        { tutte() { tutte = !tutte; disegna(); }, auto: completa, rig: rigioca, nuova, ult() {
          const [w, t] = g.prese[g.prese.length - 1];
          apri(`<h2>Ultima presa, vince ${POSTI[w]}</h2><div style="margin-bottom:14px">${quadroPresa(t, w)}</div>`);
        } });
    }

    /* disegno del tavolo */
    function boxLicita() {
      const a = g.asta, [ult] = a.ultima(), rr = B.regole(a), min = ult === null ? 1 : B.livDi(ult + 1);
      if (livello === null) livello = Math.min(7, min);
      const bott = (d, t) => `<button data-s="${d}"${a.legale(d) ? '' : ' disabled'} aria-pressed="${scelta === d}">${t}</button>`;
      let msg = null;
      if (scelta !== null) { const r = B.significato(rr, scelta); msg = r ? r.testo : `${B.nomeDich(scelta)} non fa parte del sistema in questa situazione.`; }
      return [`<div class="box">${astaHtml()}
        <div class="ag l" role="group" aria-label="Livello">${[1, 2, 3, 4, 5, 6, 7].map(l => `<button data-l="${l}"${a.legale(B.liv(l, SA)) ? '' : ' disabled'} aria-pressed="${livello === l}">${l}</button>`).join('')}</div>
        <div class="ag d" role="group" aria-label="Seme">${[0, 1, 2, 3, 4].map(s => bott(B.liv(livello, s), s < 4 ? seme(s) : 'SA')).join('')}</div>
        <div class="ag t">${bott(PASSO, 'Passo')}${bott(CONTRO, 'Contro')}${bott(SURCONTRO, 'Surcontro')}</div>
        <button class="b primo" id="conf"${scelta === null ? ' disabled' : ''}>${scelta === null ? 'Scegli una dichiarazione' : `Conferma ${f(B.nomeDich(scelta))}`}</button></div>`, msg];
    }
    function boxFine() {
      const [ns, det, pr] = g.risultato(), k = g.contratto;
      if (!k) return '<div class="fine"><b>Tutti passano</b><br>Nessun punto, si ridistribuisce.</div>';
      const diff = pr - k.livello - 6, es = diff === 0 ? 'mantenuto' : diff > 0 ? `mantenuto con ${diff} in più` : `caduto di ${-diff}`;
      return `<div class="fine"><b>${f(B.nomeContratto(k))} di ${POSTI[k.dichiarante]}: ${es}</b><br><span class="det">${det.map(x => `${x[0]}: ${x[1]}`).join('<br>')}<br></span><b class="${ns > 0 ? 'su-verde' : 'su-rosso'}">${Math.abs(ns)} punti per ${ns > 0 ? 'voi' : 'gli avversari'}</b></div>`;
    }
    function disegna() {
      if (!attiva) return;
      const fine = g.fase === 'fine' && !pausa, mani = fine ? g.originali : g.mani, k = g.contratto, at = g.atout, m = mio(), gioco = g.fase !== 'licita' && k;
      const larg = pag.clientWidth, cw = parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--cw')), lato = innerWidth >= 900 && innerHeight > 480 ? 300 : innerHeight <= 480 && innerWidth >= 500 ? 250 : 0;
      const due = (larg - lato - 28 - cw) / 12 < 34;
      const et = p => `<div class="et${g.fase !== 'fine' && !pausa && g.turno === p ? ' ora' : ''}">${POSTI[p]}${gioco ? (p === g.dichiarante ? (larg < 600 && p % 2 ? '<br>dich.' : ' (dichiarante)') : p === g.morto ? ' (morto)' : '') : ''}</div>`;
      const attiva_ = p => m && g.fase === 'gioco' && g.turno === p;
      const vedi = p => { const a = attiva_(p); return `<div class="righe">${mano(mani[p], { at, gioco: a, legali: a ? g.legali() : null, su: a ? cons : null, dueRighe: due })}</div>`; };
      const visN = fine || tutte || (gioco && (g.dichiarante === 0 || (g.dichiarante === 2 && g.mortoVisibile())));
      const lat = p => (fine || tutte || (g.mortoVisibile() && p === g.morto)
        ? et(p) + pannello(mani[p]) : et(p) + '<div class="pila">' + '<div class="f dorso"></div>'.repeat(mani[p].length) + '</div>');
      let centro, msg = null;
      if (fine) centro = boxFine();
      else if (g.fase === 'licita') { if (m) [centro, msg] = boxLicita(); else centro = `<div class="box">${astaHtml()}</div><p class="msg" style="margin:10px 0 0">${POSTI[g.turno]} sta pensando</p>`; }
      else if (pausa) { const [v, t] = g.prese[g.prese.length - 1]; centro = presa(t, v); }
      else centro = g.presa.length || !m ? presa(g.presa) : `<p class="msg">Tocca a te: gioca da ${POSTI[g.turno]}</p>`;
      const u = log[log.length - 1], voce = msg ? [msg, '', false] : u;
      const licitaStretta = g.fase === 'licita' && larg < 600;
      pag.innerHTML = `<div class="gio"><div class="info scuro"><b>${k ? f(B.nomeContratto(k)) + ' ' + POSTI[k.dichiarante] : g.fase === 'fine' ? 'Tutti passano' : 'Licita'}</b><span>Prese: voi ${g.vinte[0]}, loro ${g.vinte[1]}</span><span>${zonaTesto()}</span></div>
        <div class="tav">
          <div>${visN ? vedi(0) + et(0) : et(0)}</div>
          <div class="mezzo">${licitaStretta ? '<div></div>' : `<div class="lat">${lat(3)}</div>`}<div class="centro">${centro}</div>${licitaStretta ? '<div></div>' : `<div class="lat">${lat(1)}</div>`}</div>
          <div>${et(SUD)}${vedi(SUD)}</div></div>
        <button class="voce-m${voce && voce[2] ? ' oro' : ''}" id="dia"><span>${voce ? (voce[1] ? `<b>${voce[1]}:</b> ` : '') + f(voce[0]) : ''}</span></button>
        <div class="diario log">${gioco ? astaHtml() + '<br>' : ''}${logHtml(log)}${msg && !(u && u[0] === msg) ? `<p><b>Significato:</b> ${f(msg)}</p>` : ''}</div>
        <div class="azioni">${fine ? '<button class="b primo" data-nuova>Nuova smazzata</button>' : `<button class="b primo" id="co"${m ? '' : ' disabled'}>Consiglio</button>`}<button class="b" id="an"${storia.length ? '' : ' disabled'}>Annulla</button><button class="b" id="li">Licita</button><button class="b" id="me">Altro</button></div></div>`;
      const c = $('.centro'), t = $('.centro .presa');
      if (t) {                            // carte della presa grandi quanto lo spazio permette
        const w = Math.max(30, Math.min(66, c.clientHeight / 2.98, (c.clientWidth - 12) / 3.1));
        t.style.setProperty('--cw', w + 'px');
        t.style.setProperty('--ch', w * 1.42 + 'px');
      }
      const di = $('.diario');
      di.scrollTop = di.scrollHeight;
      const as = $('.box .asta');
      if (as) as.scrollTop = as.scrollHeight;
    }
    function clic(e) {
      const q = s => e.target.closest(s);
      let b;
      if ((b = q('[data-carta]'))) toccaCarta(+b.dataset.carta);
      else if ((b = q('[data-l]'))) { livello = +b.dataset.l; if (scelta >= 0 && scelta !== null) { const d = B.liv(livello, scelta % 5); scelta = g.asta.legale(d) ? d : null; } disegna(); }
      else if ((b = q('[data-s]'))) { scelta = +b.dataset.s; disegna(); }
      else if ((b = q('[data-d]'))) spiegaDich(+b.dataset.d);
      else if (q('#conf')) conferma();
      else if (q('[data-nuova]')) nuova();
      else if (q('#co')) consiglio();
      else if (q('#an')) annulla();
      else if (q('#li') || q('#dia')) diario();
      else if (q('#me')) menu();
      else if (pausa && !auto && q('.tav')) { gen++; avanti(); }
    }
    return { entra, esci, clic, disegna: () => attiva && g && disegna(), prova: { get g() { return g; }, mio, conferma, scegli(d) { scelta = d; conferma(); }, toccaCarta, completa, nuova } };
  })();
  pag.addEventListener('click', e => { if (pag.classList.contains('gioca')) G.clic(e); });
  let tr;
  addEventListener('resize', () => { clearTimeout(tr); tr = setTimeout(G.disegna, 120); });

  /* ----------------------------------------------------------- navigazione */
  const ICONE = {
    lezioni: '<path d="M12 6C9.500 4.300 6.500 4 3 4.500V19c3.500-.5 6.500-.2 9 1.500 2.500-1.700 5.500-2 9-1.500V4.500C17.500 4 14.500 4.300 12 6zM12 6v14.500"/>',
    esempi: '<circle cx="12" cy="12" r="9"/><path d="M10 8.500l5.500 3.500-5.500 3.500z"/>',
    quiz: '<circle cx="12" cy="12" r="9"/><path d="M9.300 9.300a2.800 2.800 0 1 1 3.900 2.600c-.8.400-1.200 1-1.200 1.900M12 16.800v.1"/>',
    gioca: '<rect x="8.500" y="3.500" width="11.500" height="16" rx="2"/><path d="M5.500 6.500l-2 .5 3 13.500 5-1M14.200 8c1.500 2 3 3 3 4.500a1.500 1.500 0 0 1-3 .5 1.500 1.500 0 0 1-3-.5c0-1.500 1.500-2.500 3-4.500z"/>',
    altro: '<path d="M5 7h14M5 12h14M5 17h14"/>',
  };
  const VOCI = [['lezioni', 'Lezioni'], ['esempi', 'Esempi'], ['quiz', 'Quiz'], ['gioca', 'Gioca'], ['altro', 'Altro']];
  $('#menu').innerHTML = '<div class="marchio">Scuola di Bridge</div>' + VOCI.map(([k, n]) => `<a href="#${k}" data-k="${k}"><svg viewBox="0 0 24 24" aria-hidden="true">${ICONE[k]}</svg>${n}</a>`).join('');

  function vai() {
    const [k0, arg] = location.hash.slice(1).split('/'), k = VOCI.some(v => v[0] === k0) ? k0 : prog.lezioni.length ? 'gioca' : 'lezioni', n = +arg - 1;
    G.esci();
    tastoPagina = null;
    if (foglio.open) foglio.close();
    document.querySelectorAll('#menu a').forEach(a => (a.dataset.k === k ? a.setAttribute('aria-current', 'page') : a.removeAttribute('aria-current')));
    pag.classList.toggle('gioca', k === 'gioca');
    if (k === 'lezioni') { if (LEZIONI[n]) lezione(n); else lezioni(); }
    else if (k === 'esempi') { if (ESEMPI[n]) esempio(n); else esempi(); }
    else if (k === 'quiz') { if (arg === 'misto' || CATEGORIE.some(c => c[0] === arg)) quiz(arg); else quizMenu(); }
    else if (k === 'gioca') G.entra();
    else altro();
    pag.scrollTop = 0;
  }
  addEventListener('hashchange', vai);
  addEventListener('keydown', e => { if (tastoPagina && !foglio.open && !e.metaKey && !e.ctrlKey) tastoPagina(e.key); });
  if (location.search === '?prova') window.prova = G.prova;   // usato dai test automatici
  vai();

  if ('serviceWorker' in navigator && isSecureContext) navigator.serviceWorker.register('sw.js').catch(() => {});
})();
