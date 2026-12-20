/* UniTrack · pensum personal (módulo puro: sin DOM, sin red, sin almacenamiento).
 *
 * El pensum INSTITUCIONAL de cada carrera vive en LIB_DATA (index.html) y nunca se modifica. Lo que cada estudiante cambia en SU plan se guarda
 * aparte, como una lista de cambios («mod») respecto a ese pensum original:
 *
 *   mod = { v:1, at, add:[materia…], rem:[código…], mv:{código:período}, base?:[materia…] }
 *
 *   add  materias que NO son del pensum original: «extra» (elegidas del catálogo UNPHU, de otra carrera) o «custom» (creadas por la persona)
 *   rem  códigos del pensum original que la persona quitó de su plan
 *   mv   materias del pensum original que cambió de período (código → período nuevo)
 *   base copia del plan original; solo existe cuando el pensum NO viene de la biblioteca (PDF subido por la persona)
 *
 * El plan visible (S.pensum.subjects) siempre se DERIVA de «original + cambios»: restaurar es olvidar los cambios. Quitar una materia del plan NO
 * toca el avance ni el historial: aprobadas, planificadas, notas y asistencia son de la persona y se conservan aunque la materia ya no esté en el plan.
 *
 * Este archivo es a la vez un script del navegador (define window.PensumPersonal) y un módulo CommonJS para las pruebas de Node.
 */
(function (raiz, fabrica) {
  if (typeof module === 'object' && module.exports) module.exports = fabrica();
  else raiz.PensumPersonal = fabrica();
})(typeof self !== 'undefined' ? self : this, function () {
  'use strict';

  const VERSION = 1;
  const LIM = Object.freeze({ nombre: 120, codigo: 20, creditos: 30, horas: 60, periodo: 40, agregadas: 80, quitadas: 400, movidas: 400, codigos: 40 });

  const esObj = v => v !== null && typeof v === 'object' && !Array.isArray(v);
  const copia = v => (v === undefined ? undefined : JSON.parse(JSON.stringify(v)));
  const sinTildes = t => String(t == null ? '' : t).normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/\s+/g, ' ').trim();
  const baseCode = c => String(c).replace(/-[A-Z]$/, ''); // «ARQ-700-L» (laboratorio) cuenta como «ARQ-700», igual que en la app
  const codigoLimpio = c => String(c == null ? '' : c).trim().toUpperCase();
  const entero = (v, min, max, def) => { v = Math.round(+v); return Number.isFinite(v) && v >= min && v <= max ? v : def; };
  const textos = (a, max) => (Array.isArray(a) ? a.filter(c => typeof c === 'string' && c && c.length <= LIM.codigo * 2).slice(0, max || LIM.codigos) : []);

  /* ---------- una materia del plan ---------- */
  function materia(x) {
    if (!esObj(x) || typeof x.code !== 'string' || typeof x.name !== 'string' || !x.code || !x.name) return null;
    return {
      code: x.code,
      name: x.name,
      cr: Math.max(0, +x.cr || 0),
      ht: Math.max(0, +x.ht || 0),
      hp: Math.max(0, +x.hp || 0),
      pre: textos(x.pre),
      co: textos(x.co),
      minCr: Math.max(0, +x.minCr || 0),
      period: entero(x.period, 1, LIM.periodo, 1),
      ...(x.alt ? { alt: true } : {}),
      ...(x.syn ? { syn: true } : {}),
      ...(x.custom ? { custom: true } : {}),
      ...(x.extra ? { extra: true } : {}),
    };
  }

  /* ---------- los cambios ---------- */
  const vacio = () => ({ v: VERSION, at: 0, add: [], rem: [], mv: {} });
  const esVacio = m => !m || (!(m.add && m.add.length) && !(m.rem && m.rem.length) && !(m.mv && Object.keys(m.mv).length));

  /* Deja los cambios con forma válida (acotados). `base`, si se da, sirve para descartar lo que ya no tiene sentido: quitar o mover una materia
   * que no existe en el original, o agregar una cuyo código ya está en el original. Devuelve null si no queda ningún cambio. */
  function limpiar(mod, base) {
    if (!esObj(mod)) return null;
    const codB = Array.isArray(base) ? new Set(base.map(x => x && x.code)) : null;
    const vistos = new Set();
    const add = (Array.isArray(mod.add) ? mod.add : []).map(materia).filter(x => {
      if (!x || vistos.has(x.code) || (codB && codB.has(x.code))) return false;
      vistos.add(x.code);
      return true;
    }).slice(0, LIM.agregadas).map(x => (x.custom || x.extra ? x : { ...x, extra: true }));
    const rem = [...new Set(textos(mod.rem, LIM.quitadas))].filter(c => !codB || codB.has(c));
    const mv = {};
    if (esObj(mod.mv)) {
      Object.keys(mod.mv).slice(0, LIM.movidas).forEach(k => {
        const n = entero(mod.mv[k], 1, LIM.periodo, 0);
        if (n && typeof k === 'string' && k && (!codB || codB.has(k)) && !rem.includes(k)) mv[k] = n;
      });
    }
    const out = { v: VERSION, at: Math.max(0, +mod.at || 0), add, rem, mv };
    if (Array.isArray(mod.base) && mod.base.length) out.base = mod.base.map(materia).filter(Boolean);
    return esVacio(out) ? null : out;
  }

  /* ---------- original + cambios = plan ---------- */
  function derivar(base, mod) {
    const b = (Array.isArray(base) ? base : []).map(materia).filter(Boolean);
    if (!mod) return b;
    const rem = new Set(mod.rem || []), mv = mod.mv || {}, out = [], codigos = new Set();
    b.forEach(s => {
      if (rem.has(s.code)) return;
      if (mv[s.code]) s.period = mv[s.code];
      out.push(s);
      codigos.add(s.code);
    });
    (mod.add || []).forEach(a => {
      const s = materia(a);
      if (!s || codigos.has(s.code)) return;
      out.push(s);
      codigos.add(s.code);
    });
    return out;
  }

  /* El original de un pensum: el de la biblioteca (por su id) o, si no viene de ella, la copia guardada en los cambios. */
  function baseDe(P, subjectsDeBiblioteca) {
    if (P && P.lib && typeof subjectsDeBiblioteca === 'function') {
      let b = null;
      try { b = subjectsDeBiblioteca(P.lib.p); } catch (e) { b = null; }
      if (Array.isArray(b) && b.length) return b.map(materia).filter(Boolean);
    }
    if (P && P.mod && Array.isArray(P.mod.base) && P.mod.base.length) return P.mod.base.map(materia).filter(Boolean);
    return null;
  }

  /* Pone P.subjects al día: original + cambios. Si el pensum no tiene original conocido (PDF sin cambios) no toca nada.
   * Devuelve true si el plan cambió (por ejemplo, porque la biblioteca se actualizó). Los cambios inválidos se limpian. */
  function reconciliar(P, subjectsDeBiblioteca) {
    if (!esObj(P) || !Array.isArray(P.subjects)) return false;
    const base = baseDe(P, subjectsDeBiblioteca);
    if (!base) return false;
    const lim = limpiar(P.mod, base);
    if (lim) P.mod = lim; else delete P.mod; // sin cambios no queda ni la clave
    if (P.mod && !P.lib) P.mod.base = base.map(copia);
    const nuevo = derivar(base, P.mod);
    const igual = JSON.stringify(nuevo) === JSON.stringify(P.subjects);
    if (!igual) P.subjects = nuevo;
    return !igual;
  }

  /* ---------- resultados ---------- */
  const fallo = (error, mensaje, extra) => ({ ok: false, error, mensaje, ...(extra || {}) });
  const bien = (mod, base, extra) => {
    const m = limpiar(mod, base);
    return { ok: true, mod: m, subjects: derivar(base, m), ...(extra || {}) };
  };
  const clon = mod => (mod ? copia(mod) : vacio());
  const marca = (m, ahora) => { m.at = +ahora || Date.now(); return m; };

  function buscar(plan, code) { return plan.find(s => s.code === code) || null; }
  function duplicada(plan, code, name) {
    const c = codigoLimpio(code), n = sinTildes(name);
    return plan.find(s => codigoLimpio(s.code) === c || sinTildes(s.name) === n) || null;
  }
  function msgDuplicada(s) {
    return 'Ya tienes «' + s.name + '»' + (s.syn ? '' : ' (' + s.code + ')') + ' en el período ' + s.period + '. Si quieres, cámbiala de período en lugar de agregarla otra vez.';
  }
  function periodoValido(p) {
    const n = entero(p, 1, LIM.periodo, 0);
    return n || null;
  }

  /* Prerrequisitos y correquisitos de una materia que se agrega: solo los que existen en el plan resultante. */
  function filtrarRefs(lista, plan, propio) {
    const existen = new Set(plan.map(s => baseCode(s.code)));
    const ok = [], ignoradas = [];
    textos(lista).forEach(c => {
      const b = baseCode(c.split(/[ *]/)[0]);
      if (b === baseCode(propio)) return;
      (existen.has(b) ? ok : ignoradas).push(c);
    });
    return { ok: [...new Set(ok)], ignoradas: [...new Set(ignoradas)] };
  }

  /* Agrega una materia del catálogo UNPHU (de cualquier carrera). Si es una materia del pensum original que la persona había quitado, solo se
   * vuelve a poner. `fuente`: {code, name, cr, ht, hp, pre, co, minCr}. */
  function agregarOficial(base, mod, fuente, periodo, ahora) {
    const plan = derivar(base, mod);
    const src = materia(fuente && { ...fuente, period: 1 });
    if (!src) return fallo('datos', 'No se pudo leer esa materia.');
    const per = periodoValido(periodo);
    if (!per) return fallo('periodo', 'Elige un período entre 1 y ' + LIM.periodo + '.');
    const m = clon(mod);
    const enBase = (Array.isArray(base) ? base : []).find(s => s && s.code === src.code);
    if (enBase && m.rem.includes(src.code)) {
      // recuperar una materia del pensum original que se había quitado (solo si es la misma materia: no se mezclan dos materias con un código)
      if (sinTildes(enBase.name) !== sinTildes(src.name)) {
        return fallo('codigo', 'El código ' + src.code + ' pertenece a «' + enBase.name + '», una materia de tu pensum original que quitaste. Recupérala desde «Consultar modificaciones».', { existente: src.code });
      }
      m.rem = m.rem.filter(c => c !== src.code);
      const orig = entero(enBase.period, 1, LIM.periodo, 1);
      if (per !== orig) m.mv[src.code] = per; else delete m.mv[src.code];
      return bien(marca(m, ahora), base, { recuperada: true, materia: src.code });
    }
    const dup = duplicada(plan, src.code, src.name);
    if (dup) return fallo('duplicada', msgDuplicada(dup), { existente: dup.code, periodo: dup.period });
    if (m.add.length >= LIM.agregadas) return fallo('limite', 'Llegaste al máximo de ' + LIM.agregadas + ' materias agregadas.');
    const nueva = { ...src, period: per, extra: true };
    delete nueva.custom;
    const plan2 = plan.concat([nueva]);
    const pre = filtrarRefs(src.pre, plan2, src.code), co = filtrarRefs(src.co, plan2, src.code);
    nueva.pre = pre.ok;
    nueva.co = co.ok;
    m.add.push(nueva);
    return bien(marca(m, ahora), base, { materia: nueva.code, ignoradas: pre.ignoradas.concat(co.ignoradas) });
  }

  /* Valida los datos de una materia propia sin agregarla. datos: {nombre, codigo, creditos, periodo, pre:[códigos], co:[códigos]}. */
  function validarPropia(base, mod, datos) {
    const errores = {};
    const d = esObj(datos) ? datos : {};
    const nombre = String(d.nombre == null ? '' : d.nombre).replace(/\s+/g, ' ').trim();
    const codigo = codigoLimpio(d.codigo);
    const plan = derivar(base, mod);
    if (!nombre) errores.nombre = 'Escribe el nombre de la materia.';
    else if (nombre.length > LIM.nombre) errores.nombre = 'El nombre es demasiado largo (máximo ' + LIM.nombre + ' letras).';
    if (codigo && !/^[A-Z0-9][A-Z0-9 ._-]{0,19}$/.test(codigo)) errores.codigo = 'El código solo puede llevar letras, números y guiones (máximo ' + LIM.codigo + ' caracteres).';
    const cr = d.creditos === '' || d.creditos == null ? NaN : Number(d.creditos);
    if (!Number.isFinite(cr)) errores.creditos = 'Escribe los créditos (puede ser 0).';
    else if (cr < 0) errores.creditos = 'Los créditos no pueden ser negativos.';
    else if (!Number.isInteger(cr)) errores.creditos = 'Los créditos deben ser un número entero.';
    else if (cr > LIM.creditos) errores.creditos = 'Los créditos no pueden pasar de ' + LIM.creditos + '.';
    const per = periodoValido(d.periodo);
    if (!per) errores.periodo = 'Elige el período donde va.';
    if (!errores.nombre) {
      const nn = sinTildes(nombre), dn = plan.find(s => sinTildes(s.name) === nn);
      if (dn) errores.nombre = msgDuplicada(dn);
    }
    if (!errores.codigo && codigo) {
      const dc = plan.find(s => codigoLimpio(s.code) === codigo);
      if (dc) errores.codigo = 'Ese código ya lo usa «' + dc.name + '» (período ' + dc.period + ').';
      else {
        const quitada = (Array.isArray(base) ? base : []).find(s => s && codigoLimpio(s.code) === codigo);
        if (quitada) errores.codigo = 'Ese código es de «' + quitada.name + '», una materia de tu pensum original que quitaste. Recupérala desde «Consultar modificaciones» o usa otro código.';
      }
    }
    const plano = lista => (Array.isArray(lista) ? lista : String(lista == null ? '' : lista).split(/[,;\n]+/)).map(codigoLimpio).filter(Boolean);
    const refs = (lista, clave, etiqueta) => {
      const out = [], malos = [];
      plano(lista).forEach(c => {
        const s = plan.find(x => codigoLimpio(x.code) === c);
        if (!s) malos.push(c); else if (!out.includes(s.code)) out.push(s.code);
      });
      if (malos.length) errores[clave] = etiqueta + ' no está en tu plan: ' + malos.join(', ') + '.';
      return out;
    };
    const pre = refs(d.pre, 'pre', 'Este prerrequisito');
    const co = refs(d.co, 'co', 'Este correquisito');
    if (!errores.pre && !errores.co) {
      const cruce = pre.filter(c => co.includes(c));
      if (cruce.length) errores.co = 'No puede ser prerrequisito y correquisito a la vez: ' + cruce.join(', ') + '.';
    }
    return { ok: !Object.keys(errores).length, errores, valores: { nombre, codigo, creditos: cr, periodo: per, pre, co } };
  }

  /* Código interno (oculto) de una materia propia sin código. Es ÚNICO por creación (6 caracteres al azar), no un contador: si dos dispositivos crean
   * una materia propia a la vez NO deben llamarla igual, porque al sincronizar se tomarían por la misma materia con datos distintos (conflicto falso).
   * Los códigos «PERS-001…» que creó la versión anterior siguen siendo válidos. */
  function codigoPropioLibre(plan) {
    const usados = new Set(plan.map(s => codigoLimpio(s.code)));
    const alfabeto = '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ';
    for (let intento = 0; intento < 50; intento++) {
      let sufijo = '';
      const c = typeof globalThis !== 'undefined' ? globalThis.crypto : null;
      if (c && typeof c.getRandomValues === 'function') { const b = new Uint8Array(6); c.getRandomValues(b); sufijo = [...b].map(x => alfabeto[x % 36]).join(''); }
      else for (let i = 0; i < 6; i++) sufijo += alfabeto[Math.floor(Math.random() * 36)];
      const cod = 'PERS-' + sufijo;
      if (!usados.has(cod)) return cod;
    }
    return 'PERS-' + Date.now().toString(36).toUpperCase().slice(-8);
  }

  /* Crea una materia propia (se marca «custom»: nunca se presenta como oficial de la UNPHU). */
  function agregarPropia(base, mod, datos, ahora) {
    const v = validarPropia(base, mod, datos);
    if (!v.ok) return fallo('invalida', Object.values(v.errores)[0], { errores: v.errores });
    const plan = derivar(base, mod), m = clon(mod);
    if (m.add.length >= LIM.agregadas) return fallo('limite', 'Llegaste al máximo de ' + LIM.agregadas + ' materias agregadas.');
    const x = v.valores;
    const s = { code: x.codigo || codigoPropioLibre(plan), name: x.nombre, cr: x.creditos, ht: 0, hp: 0, pre: x.pre, co: x.co, minCr: 0, period: x.periodo, custom: true };
    if (!x.codigo) s.syn = true; // sin código propio: el código interno no se muestra
    m.add.push(s);
    return bien(marca(m, ahora), base, { materia: s.code });
  }

  /* Quita una materia del plan. Del avance no se borra nada: solo deja de formar parte del plan. */
  function quitar(base, mod, code, ahora) {
    const plan = derivar(base, mod);
    if (!buscar(plan, code)) return fallo('no-esta', 'Esa materia no está en tu plan.');
    const m = clon(mod);
    const i = m.add.findIndex(s => s.code === code);
    if (i >= 0) {
      m.add.splice(i, 1);
      // las materias agregadas por la persona que la citaban como requisito dejan de citarla (no quedarían bloqueadas para siempre)
      const b0 = baseCode(code);
      m.add.forEach(s => {
        s.pre = (s.pre || []).filter(c => baseCode(String(c).split(/[ *]/)[0]) !== b0);
        s.co = (s.co || []).filter(c => baseCode(String(c).split(/[ *]/)[0]) !== b0);
      });
    } else { if (!m.rem.includes(code)) m.rem.push(code); delete m.mv[code]; }
    return bien(marca(m, ahora), base, { materia: code });
  }

  /* Cambia de período una materia del plan (del pensum original o agregada). */
  function mover(base, mod, code, periodo, ahora) {
    const plan = derivar(base, mod), s = buscar(plan, code);
    if (!s) return fallo('no-esta', 'Esa materia no está en tu plan.');
    const per = periodoValido(periodo);
    if (!per) return fallo('periodo', 'Elige un período entre 1 y ' + LIM.periodo + '.');
    if (per === s.period) return fallo('mismo', 'Ya está en el período ' + per + '.');
    const m = clon(mod), i = m.add.findIndex(x => x.code === code);
    if (i >= 0) m.add[i].period = per;
    else {
      const orig = (base || []).find(x => x.code === code);
      if (orig && entero(orig.period, 1, LIM.periodo, 1) === per) delete m.mv[code]; else m.mv[code] = per;
    }
    return bien(marca(m, ahora), base, { materia: code });
  }

  /* Deja el plan como el pensum original (la persona decide cuándo; el avance no se toca). */
  const restaurar = base => ({ ok: true, mod: null, subjects: derivar(base, null) });

  /* ---------- consultas ---------- */

  /* Cuántas asignaturas y créditos tiene cada período, y el total. Se calcula SIEMPRE a partir de la lista de materias. */
  function resumen(subjects) {
    const mapa = new Map();
    let materias = 0, creditos = 0;
    (Array.isArray(subjects) ? subjects : []).forEach(s => {
      const n = +s.period || 1, c = Math.max(0, +s.cr || 0);
      if (!mapa.has(n)) mapa.set(n, { period: n, materias: 0, creditos: 0 });
      const e = mapa.get(n);
      e.materias++;
      e.creditos += c;
      materias++;
      creditos += c;
    });
    return { materias, creditos, periodos: [...mapa.values()].sort((a, b) => a.period - b.period) };
  }
  const plural = (n, uno, varios) => n + ' ' + (n === 1 ? uno : varios);
  /* «7 asignaturas · 21 créditos» (si el pensum no trae créditos, solo las asignaturas). */
  function etiqueta(materias, creditos, conCreditos) {
    return plural(materias, 'asignatura', 'asignaturas') + (conCreditos === false ? '' : ' · ' + plural(creditos, 'crédito', 'créditos'));
  }

  /* Materias que dependen de `code` (prerrequisito o correquisito): directas e indirectas (por cadena de prerrequisitos). */
  function dependientes(subjects, code) {
    const lista = Array.isArray(subjects) ? subjects : [];
    const b0 = baseCode(code);
    const directas = lista.filter(s => s.code !== code && baseCode(s.code) !== b0 && (s.pre || []).concat(s.co || []).some(c => baseCode(String(c).split(/[ *]/)[0]) === b0));
    const vistos = new Set(directas.map(s => s.code)), cola = directas.slice();
    const indirectas = [];
    while (cola.length) {
      const x = cola.pop(), bx = baseCode(x.code);
      lista.forEach(s => {
        if (vistos.has(s.code) || s.code === code || baseCode(s.code) === b0) return;
        if ((s.pre || []).some(c => baseCode(String(c).split(/[ *]/)[0]) === bx)) { vistos.add(s.code); indirectas.push(s); cola.push(s); }
      });
    }
    return { directas, indirectas };
  }

  /* Qué cambió la persona respecto al pensum original (para «Consultar modificaciones» y para confirmar la restauración). */
  function cambios(base, mod) {
    const b = Array.isArray(base) ? base : [];
    const m = mod || vacio();
    const porCodigo = new Map(b.map(s => [s.code, s]));
    return {
      agregadas: (m.add || []).map(s => ({ code: s.code, name: s.name, cr: s.cr, period: s.period, tipo: s.custom ? 'propia' : 'unphu', syn: !!s.syn })),
      quitadas: (m.rem || []).filter(c => porCodigo.has(c)).map(c => { const s = porCodigo.get(c); return { code: c, name: s.name, cr: s.cr, period: s.period }; }),
      movidas: Object.keys(m.mv || {}).filter(c => porCodigo.has(c)).map(c => { const s = porCodigo.get(c); return { code: c, name: s.name, cr: s.cr, de: s.period, a: m.mv[c] }; }),
    };
  }
  const totalCambios = c => c.agregadas.length + c.quitadas.length + c.movidas.length;

  /* ---------- catálogo UNPHU (todas las materias de todos los pensums de la biblioteca) ---------- */
  /* `pensums`: [{careerId, career, label, subjects:[…]}]. Se quitan los repetidos (mismo código y nombre) y las de la carrera propia van primero. */
  function catalogo(pensums, carreraPropia) {
    const vistos = new Map();
    const orden = (Array.isArray(pensums) ? pensums : []).slice().sort((a, b) => (b.careerId === carreraPropia) - (a.careerId === carreraPropia));
    orden.forEach(p => (p.subjects || []).forEach(raw => {
      const s = materia({ ...raw, period: 1 });
      if (!s || s.syn) return;
      const k = codigoLimpio(s.code) + '|' + sinTildes(s.name);
      if (!vistos.has(k)) vistos.set(k, { ...s, careers: [p.career || ''] });
      else { const e = vistos.get(k); if (p.career && !e.careers.includes(p.career)) e.careers.push(p.career); }
    }));
    return [...vistos.values()];
  }

  /* Busca por nombre o código (sin tildes ni mayúsculas). Devuelve hasta `limite` resultados con el período en que ya están, si es el caso. */
  function buscarCatalogo(cat, plan, consulta, limite) {
    const q = sinTildes(consulta);
    if (q.replace(/[\s-]/g, '').length < 2) return [];
    const T = q.split(' '), qc = q.replace(/[\s-]/g, '');
    const puntaje = s => {
      const n = sinTildes(s.name), c = sinTildes(s.code).replace(/[\s-]/g, '');
      if (c === qc) return 0;
      if (c.startsWith(qc)) return 1;
      if (n.startsWith(q)) return 2;
      if (T.every(t => n.includes(t))) return 3;
      if (c.includes(qc)) return 4;
      return 9;
    };
    const enPlan = new Map();
    (plan || []).forEach(s => { enPlan.set(codigoLimpio(s.code), s.period); enPlan.set('n:' + sinTildes(s.name), s.period); });
    return (cat || []).map(s => ({ s, k: puntaje(s) })).filter(x => x.k < 9)
      .sort((a, b) => a.k - b.k || a.s.name.localeCompare(b.s.name))
      .slice(0, limite || 30)
      .map(x => ({ ...x.s, enPlan: enPlan.get(codigoLimpio(x.s.code)) || enPlan.get('n:' + sinTildes(x.s.name)) || 0 }));
  }

  return Object.freeze({
    VERSION, LIM, materia, vacio, esVacio, limpiar, derivar, baseDe, reconciliar,
    agregarOficial, validarPropia, agregarPropia, quitar, mover, restaurar,
    resumen, etiqueta, dependientes, cambios, totalCambios, catalogo, buscarCatalogo, sinTildes, baseCode,
  });
});
