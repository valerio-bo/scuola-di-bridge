/* Calcola la carta del computer senza bloccare lo schermo. */
importScripts('motore.js');
onmessage = e => {
  const { id, g, tempo } = e.data;
  postMessage({ id, r: Bridge.scegliCarta(Bridge.Smazzata.da(g), tempo) });
};
