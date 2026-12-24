/* UniTrack · notificaciones y recordatorios.
 *
 * Tres capas, para que el mismo motor sirva en la web, la PWA, Android (Capacitor) y Windows (Tauri):
 *
 *   1. MOTOR PURO   normalizarPrefs · calcular · enNoMolestar · textoSeguro   (sin DOM, sin red, sin almacenamiento; se prueba con Node)
 *      «calcular» decide QUÉ avisos existen y CUÁNDO les toca, a partir del estado actual (horario, asistencia y los recordatorios que la persona
 *      puso en cada actividad) y de las preferencias. No guarda nada: si una actividad se borra, se completa o cambia de fecha, el aviso viejo simplemente deja de salir
 *      (cada aviso lleva un identificador que incluye la fecha y la hora, así que un cambio produce un aviso nuevo y el anterior desaparece).
 *   2. GESTOR       crearGestor({…}): revisa lo que ya venció, lo guarda en el centro de notificaciones, evita duplicados, respeta «no molestar»
 *      y decide si además se muestra como notificación del sistema. También reprograma los avisos futuros en las plataformas que lo permiten.
 *   3. ADAPTADORES  plataformaWeb · plataformaCapacitor · plataformaTauri: lo único que cambia entre plataformas (permiso, mostrar, programar).
 *
 * Lo que NO hace (y la documentación lo dice): enviar notificaciones con la app cerrada en la web sin un servidor (Web Push necesita uno y no
 * hay ninguno); ni funcionar en Android o Windows hasta que se empaquete y se pruebe en esos dispositivos. Ver docs/NOTIFICACIONES.md.
 *
 * Zona horaria: todo se calcula con la hora LOCAL del dispositivo (Date local). Una clase «10:00» sale a las 10:00 del lugar donde estés.
 */
(function (raiz, fabrica) {
  const M = fabrica();
  if (typeof module === 'object' && module.exports) module.exports = M;
  else raiz.UniTrackNotif = M;
})(typeof self !== 'undefined' ? self : this, function () {
  'use strict';

  const MIN = 60000;
  const DIA = 86400000;
  const ATRASO_MAX = 12 * 60 * MIN;     // un aviso que venció hace más de esto se guarda en el centro, pero no se vuelve a mostrar
  const RECIENTE = 30 * MIN;            // solo se muestra como notificación del sistema si venció hace menos de esto
  const MAX_EMERGENTES = 3;             // tope de ventanas del sistema por revisión (el resto queda en el centro)
  const MAX_ITEMS = 200;
  const CONSERVAR_ENTREGADAS = 45 * DIA;

  /* Dos clases de avisos:
       AUTOMÁTICOS    (clases, asistencia, resumen del horario): salen de tu horario y tienen ajustes generales.
                      También las fechas de la UNPHU (prefs.unphu, apagado por defecto): como mucho un aviso al día, el día antes.
       PERSONALIZADOS (tareas y entregas, exámenes y exposiciones, calendario, otros): NO hay anticipación general; cada actividad lleva sus propios
                      recordatorios (fecha y hora que eligió la persona al crear o editar la actividad). Aquí solo se decide si se muestran. */
  const CATEGORIAS = [
    { id: 'clases', nombre: 'Clases', desc: 'Aviso antes de que empiece cada clase de tu horario.', ruta: '#horario', grupo: 'auto' },
    { id: 'asistencia', nombre: 'Asistencia', desc: 'Recordatorio para registrar tu asistencia después de clase.', ruta: '#asistencia', grupo: 'auto' },
    { id: 'horario', nombre: 'Resumen del horario', desc: 'Resumen diario de tus clases de hoy.', ruta: '#horario', grupo: 'auto' },
    { id: 'tareas', nombre: 'Tareas y entregas', desc: 'Entregas de proyecto y prácticas.', ruta: '#actividades', grupo: 'personal' },
    { id: 'evaluaciones', nombre: 'Exámenes y exposiciones', desc: 'Exámenes parciales y finales, y exposiciones.', ruta: '#actividades', grupo: 'personal' },
    { id: 'calendario', nombre: 'Actividades del calendario', desc: 'Reuniones, vacaciones y días feriados.', ruta: '#calendario', grupo: 'personal' },
    { id: 'otros', nombre: 'Otros recordatorios', desc: 'Tus actividades personales.', ruta: '#actividades', grupo: 'personal' },
    { id: 'sistema', nombre: 'Cuenta y sincronización', desc: 'Avisos importantes de tu cuenta, la sincronización y la seguridad.', ruta: '#cuenta', grupo: 'sistema' },
  ];
  const IDS_CAT = CATEGORIAS.map(c => c.id);
  const NOMBRE_CAT = Object.fromEntries(CATEGORIAS.map(c => [c.id, c.nombre]));
  const RUTA_CAT = Object.fromEntries(CATEGORIAS.map(c => [c.id, c.ruta]));

  /* A qué categoría pertenece cada tipo de actividad del usuario (las categorías de «Nueva actividad»). */
  const CAT_ACTIVIDAD = { parcial: 'evaluaciones', final: 'evaluaciones', exposicion: 'evaluaciones', entrega: 'tareas', practica: 'tareas', reunion: 'calendario', vacaciones: 'calendario', feriado: 'calendario', personal: 'otros' };
  const ROTULO_ACT = { parcial: 'Examen parcial', final: 'Examen final', exposicion: 'Exposición', practica: 'Práctica', entrega: 'Entrega', reunion: 'Reunión', vacaciones: 'Vacaciones', feriado: 'Día feriado', personal: 'Actividad' };
  const MAX_RECORDATORIOS = 5;

  const ANTICIPACIONES = { clases: [5, 10, 15, 30], asistencia: [0, 5, 10, 15] };

  /* ---------- utilidades de fecha (siempre hora local) ---------- */
  const pad = n => String(n).padStart(2, '0');
  function fecha(s) { const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(s || '')); return m ? new Date(+m[1], +m[2] - 1, +m[3]) : null; }
  function aFecha(d) { d = d instanceof Date ? d : new Date(d); return d.getFullYear() + '-' + pad(d.getMonth() + 1) + '-' + pad(d.getDate()); }
  function enMin(f, min) { const d = fecha(f); return d ? new Date(d.getFullYear(), d.getMonth(), d.getDate(), 0, min).getTime() : NaN; }
  function sumarDias(f, n) { const d = fecha(f); d.setDate(d.getDate() + n); return aFecha(d); }
  function diaSemana(d) { return (d.getDay() + 6) % 7; } // 0 = lunes, como las sesiones del horario
  function hm(s) { const m = /^(\d{2}):(\d{2})$/.exec(String(s || '')); if (!m) return null; const h = +m[1], mi = +m[2]; return h < 24 && mi < 60 ? h * 60 + mi : null; }
  function rango(a, b) { const out = []; for (let f = a; f <= b; f = sumarDias(f, 1)) out.push(f); return out; }
  function fechaHoraLocal(s) { const m = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})$/.exec(String(s || '')); return m ? new Date(+m[1], +m[2] - 1, +m[3], +m[4], +m[5]).getTime() : NaN; }

  function etiquetaMin(min) {
    if (min <= 0) return 'este momento';
    if (min % 1440 === 0) { const d = min / 1440; return d + (d === 1 ? ' día' : ' días'); }
    if (min % 60 === 0) { const h = min / 60; return h + (h === 1 ? ' hora' : ' horas'); }
    return min + ' min';
  }

  /* Redacción de los avisos (solo presentación: no interviene en ids, momentos ni programación).
     Título «UniTrack · <tipo>»; cuerpo en dos líneas «<nombre>» / «<mensaje>», sin inventar datos (materia, hora o aula solo si existen). */
  const TITULO_CAT = { clases: 'Clase', asistencia: 'Asistencia', horario: 'Resumen de hoy', tareas: 'Tarea', evaluaciones: 'Evaluación', calendario: 'Recordatorio', otros: 'Recordatorio' };
  const TITULO_ACT = { parcial: 'Examen', final: 'Examen', exposicion: 'Exposición', practica: 'Práctica', entrega: 'Entrega', reunion: 'Reunión', vacaciones: 'Vacaciones', feriado: 'Día feriado', personal: 'Actividad' };
  /* Título «UniTrack · <tipo>» (Android lo muestra en negrita); cuerpo en dos líneas: 1.ª el nombre, 2.ª lo que ocurre. */
  const tituloDe = (cat, tipoAct) => 'UniTrack · ' + ((tipoAct && TITULO_ACT[tipoAct]) || TITULO_CAT[cat] || 'Recordatorio');
  const dosLineas = (nombre, mensaje) => nombre + '\n' + mensaje;
  function corto(t, n) { t = String(t == null ? '' : t).replace(/\s+/g, ' ').trim(); return t.length > n ? t.slice(0, n - 1).trimEnd() + '…' : t; }
  function lapso(min) {
    min = Math.max(1, Math.round(min));
    if (min < 60) return min === 1 ? '1 minuto' : min + ' minutos';
    if (min >= 1440) { const d = Math.floor(min / 1440), h = Math.floor((min % 1440) / 60); return d + (d === 1 ? ' día' : ' días') + (h ? ' y ' + h + ' h' : ''); }
    const h = Math.floor(min / 60), m = min % 60;
    return m ? h + ' h ' + m + ' min' : h + (h === 1 ? ' hora' : ' horas');
  }
  /* Mensaje de un recordatorio de actividad según su categoría y el tiempo que falta (solo si la actividad tiene hora). */
  function mensajeActividad(cat, a, tAviso, f) {
    const tieneHora = !(a.start == null || a.start === '');
    const rot = (ROTULO_ACT[a.cat] || 'Actividad').toLowerCase();
    const falta = tieneHora ? Math.round((enMin(a.date, +a.start) - tAviso) / MIN) : null;
    if (cat === 'tareas') {
      if (falta != null) return falta >= 1 ? `Vence en ${lapso(falta)}.` : 'Vence ahora.';
      return `Vence el ${f.getDate()}/${f.getMonth() + 1}. Recuerda completarla.`;
    }
    if (falta != null) return falta >= 1 ? `Tu ${rot} comienza en ${lapso(falta)}.` : `Tu ${rot} comienza ahora.`;
    return `Es el ${f.getDate()}/${f.getMonth() + 1}.`;
  }

  /* ---------- preferencias ---------- */
  function prefsDefecto() {
    return {
      v: 2, on: false, act: 0, sonido: true, ocultar: false,
      cat: { clases: true, asistencia: false, horario: false, tareas: true, evaluaciones: true, calendario: true, otros: true, sistema: true },
      noMolestar: { on: false, desde: '22:00', hasta: '07:00' },
      clases: { antes: 15 },
      asistencia: { despues: 10 },
      horario: { hora: '07:00' },
      unphu: { on: false },
    };
  }
  const esObj = x => x && typeof x === 'object' && !Array.isArray(x);
  const bool = (x, d) => (typeof x === 'boolean' ? x : d);
  const hora = (x, d) => (hm(x) !== null ? String(x) : d);
  const cercano = (x, lista, d) => { const n = Math.round(+x); if (x === '' || x === null || x === undefined || !Number.isFinite(n)) return d; return lista.reduce((b, c) => (Math.abs(c - n) < Math.abs(b - n) ? c : b), lista[0]); };

  /* Devuelve SIEMPRE un objeto completo y válido (lo desconocido o dañado vuelve al valor por defecto). Es lo que se guarda en S.settings.notif
     y viaja con los ajustes de la cuenta (userTools/settings) sin tocar el sistema de sincronización.
     MIGRACIÓN: las preferencias guardadas antes de esta versión (sin «v: 2») se convierten sin perder lo importante:
       · interruptor general, sonido, ocultar detalles y «no molestar» se conservan tal cual;
       · clases.antes y asistencia.despues se llevan al valor permitido más cercano (5/10/15/30 min y 0/5/10/15 min);
       · resumen del horario conserva su hora; los interruptores de categoría pasan a las nuevas (entregas y prácticas seguían a «evaluaciones»;
         las actividades personales seguían a «tareas»);
       · se descartan los ajustes que ya no existen (anticipaciones generales de tareas, evaluaciones y calendario, días permitidos,
         fechas del calendario académico y pensum): los recordatorios ahora se eligen en cada actividad. */
  function normalizarPrefs(raw) {
    const p = prefsDefecto(), r = esObj(raw) ? raw : {};
    p.on = bool(r.on, p.on); p.sonido = bool(r.sonido, p.sonido); p.ocultar = bool(r.ocultar, p.ocultar);
    { const a = Math.round(+r.act); p.act = Number.isFinite(a) && a > 0 ? a : 0; }
    const c = esObj(r.cat) ? r.cat : {};
    if (r.v >= 2) {
      IDS_CAT.forEach(id => { p.cat[id] = bool(c[id], p.cat[id]); });
    } else {
      p.cat.clases = bool(c.clases, p.cat.clases); p.cat.asistencia = bool(c.asistencia, p.cat.asistencia); p.cat.horario = bool(c.horario, p.cat.horario);
      p.cat.calendario = bool(c.calendario, p.cat.calendario); p.cat.sistema = bool(c.sistema, p.cat.sistema);
      p.cat.evaluaciones = bool(c.evaluaciones, p.cat.evaluaciones); p.cat.tareas = bool(c.evaluaciones, p.cat.tareas); p.cat.otros = bool(c.tareas, p.cat.otros);
    }
    { const n = esObj(r.noMolestar) ? r.noMolestar : {}; p.noMolestar = { on: bool(n.on, false), desde: hora(n.desde, '22:00'), hasta: hora(n.hasta, '07:00') }; }
    p.clases = { antes: cercano(esObj(r.clases) ? r.clases.antes : undefined, ANTICIPACIONES.clases, 15) };
    p.asistencia = { despues: cercano(esObj(r.asistencia) ? r.asistencia.despues : undefined, ANTICIPACIONES.asistencia, 10) };
    p.horario = { hora: hora(esObj(r.horario) ? r.horario.hora : undefined, '07:00') };
    p.unphu = { on: bool(esObj(r.unphu) ? r.unphu.on : undefined, false) };
    return p;
  }

  /* Recordatorios propios de una actividad, como instantes (ms). Admite lo nuevo (a.rems: lista de «AAAA-MM-DDTHH:MM» absolutos que eligió la
     persona) y lo anterior (a.remindAt absoluto y a.reminder = minutos antes del inicio). Sin ninguno, la actividad no avisa: nada se inventa. */
  function recordatoriosDe(a) {
    const out = [], base = enMin(a.date, horaDeActividad(a));
    (Array.isArray(a.rems) ? a.rems : []).slice(0, MAX_RECORDATORIOS).forEach(s => { const t = fechaHoraLocal(s); if (Number.isFinite(t)) out.push({ t, k: 'c' + s, abs: true }); });
    if (a.remindAt) { const t = fechaHoraLocal(a.remindAt); if (Number.isFinite(t)) out.push({ t, k: 'c' + a.remindAt, abs: true }); }
    else if (a.reminder != null && a.reminder !== '' && Number.isFinite(+a.reminder) && +a.reminder >= 0) out.push({ t: base - +a.reminder * MIN, k: String(+a.reminder), abs: false, antes: +a.reminder });
    return out;
  }

  /* ¿El instante cae dentro del horario de «no molestar»? (puede cruzar la medianoche: 22:00 → 07:00) */
  function enNoMolestar(ms, nm) {
    if (!nm || !nm.on) return false;
    const d = hm(nm.desde), h = hm(nm.hasta);
    if (d === null || h === null || d === h) return false;
    const t = new Date(ms), m = t.getHours() * 60 + t.getMinutes();
    return d < h ? m >= d && m < h : m >= d || m < h;
  }

  /* ---------- el motor: qué avisos existen y cuándo les toca ---------- */
  function categoriaDeActividad(cat) { return CAT_ACTIVIDAD[cat] || 'otros'; }

  function horaDeActividad(a) { return a.start == null || a.start === '' ? 480 : +a.start; } // las de «todo el día» cuentan desde las 8:00, igual que el aviso dentro de la app

  /* Aviso de las fechas institucionales de un día: uno solo aunque haya varias. El identificador depende de qué fechas son: si la UNPHU las cambia, el aviso viejo deja de existir. */
  const HORA_UNPHU = 9 * 60;
  function avisoUnphu(dia, fs) {
    const que = x => (x.tipo ? x.tipo + ': ' : '') + corto(x.titulo, 60);
    const clave = fs.map(x => x.id + x.tipo).sort().join().split('').reduce((h, c) => (h * 31 + c.charCodeAt(0)) >>> 0, 7).toString(36);
    return { id: `un|${dia}|${clave}`, cat: 'calendario', cuando: enMin(sumarDias(dia, -1), HORA_UNPHU), titulo: 'UniTrack · Calendario UNPHU',
      cuerpo: dosLineas(fs.length === 1 ? 'Mañana' : `Mañana: ${fs.length} fechas`, corto(fs.slice(0, 3).map(que).join(' · '), 180) + (fs.length > 3 ? ` · +${fs.length - 3}` : '')), ruta: '#unphu' };
  }

  /* est = { subjects, activities, periods, acad, unphu: [{ id, titulo, dia, tipo }], noClass(fechaISO) → boolean, fmt(minutos) → texto }
     Devuelve los avisos cuyo momento cae en [desde, hasta] (milisegundos), ordenados. Cada uno: { id, cat, cuando, titulo, cuerpo, ruta, ref, silenciada }. */
  function calcular(est, prefsRaw, desde, hasta) {
    const p = normalizarPrefs(prefsRaw), out = [];
    if (!p.on || !(hasta >= desde)) return out;
    est = est || {};
    const fmtH = typeof est.fmt === 'function' ? est.fmt : m => pad(Math.floor(m / 60) % 24) + ':' + pad(m % 60);
    const sinClases = typeof est.noClass === 'function' ? est.noClass : () => false;
    const periodos = new Map((est.periods || []).map(x => [x.id, x]));
    const vistos = new Set();
    const agregar = n => {
      if (!(n.cuando >= desde && n.cuando <= hasta) || vistos.has(n.id)) return;
      vistos.add(n.id);
      n.silenciada = enNoMolestar(n.cuando, p.noMolestar);
      if (!n.ruta) n.ruta = RUTA_CAT[n.cat];
      out.push(n);
    };
    const f0 = aFecha(desde - DIA), f1 = aFecha(hasta + 2 * DIA);
    const dias_ = rango(f0, f1);

    /* clases, asistencia y resumen del día */
    if (p.cat.clases || p.cat.asistencia || p.cat.horario) {
      for (const dia of dias_) {
        const wd = diaSemana(fecha(dia));
        if (sinClases(dia)) continue; // feriados, vacaciones y días sin clases: ni avisos de clase ni de asistencia
        const hoy = [];
        for (const s of est.subjects || []) {
          const per = periodos.get(s.periodId);
          if (!per || !per.start || !per.end || dia < per.start || dia > per.end) continue;
          for (const x of s.sessions || []) {
            if (x.day !== wd) continue;
            const reg = (s.att || {})[dia];
            if (reg === 'c') continue; // clase cancelada
            const sid = x.id || (x.day + '-' + x.start);
            const sala = corto(x.room || s.room, 16), aula = sala ? ` (${sala})` : '';
            hoy.push({ s, x });
            if (p.cat.clases) {
              const a = p.clases.antes;
              agregar({ id: `cl|${s.id}|${sid}|${dia}`, cat: 'clases', cuando: enMin(dia, x.start) - a * MIN, titulo: tituloDe('clases'), cuerpo: dosLineas(corto(s.name, 50), `${a ? `Tu clase comienza en ${lapso(a)}` : 'Tu clase comienza ahora'}${aula}.`), ref: s.id });
            }
            if (p.cat.asistencia && !reg) {
              agregar({ id: `as|${s.id}|${sid}|${dia}`, cat: 'asistencia', cuando: enMin(dia, x.end) + p.asistencia.despues * MIN, titulo: tituloDe('asistencia'), cuerpo: dosLineas(corto(s.name, 50), 'Registra tu asistencia de hoy.'), ref: s.id });
            }
          }
        }
        /* el resumen solo existe en días con clase (nunca en feriados, vacaciones ni días libres) */
        if (p.cat.horario && hoy.length) {
          hoy.sort((a, b) => a.x.start - b.x.start);
          const lista = hoy.slice(0, 3).map(c => `${fmtH(c.x.start)} ${c.s.name}`).join(' · ') + (hoy.length > 3 ? ` · +${hoy.length - 3}` : '');
          agregar({ id: `hr|${dia}`, cat: 'horario', cuando: enMin(dia, hm(p.horario.hora)), titulo: tituloDe('horario'), cuerpo: dosLineas(`Hoy tienes ${hoy.length} ${hoy.length === 1 ? 'clase' : 'clases'}`, corto(lista, 120)) });
        }
      }
    }

    /* fechas de la UNPHU: un aviso como mucho por día */
    if (p.unphu.on) {
      const porDia = new Map();
      for (const x of est.unphu || []) if (fecha(x.dia)) porDia.set(x.dia, (porDia.get(x.dia) || []).concat(x));
      porDia.forEach((fs, d) => agregar(avisoUnphu(d, fs)));
    }

    /* actividades del usuario: SOLO sus recordatorios propios (fecha y hora que eligió en cada actividad). No hay anticipación general. */
    for (const a of est.activities || []) {
      if (a.st === 'hecha' || !fecha(a.date)) continue; // una actividad completada no genera ningún aviso
      const cat = categoriaDeActividad(a.cat);
      if (!p.cat[cat]) continue;
      const f = fecha(a.date);
      const materia = a.subjectId ? ((est.subjects || []).find(s => s.id === a.subjectId) || {}).name : '';
      const nombre = corto(a.name, 50), pref = materia ? corto(materia, 24) + ' · ' : '';
      const marca = `${a.id}|${a.date}|${a.start == null ? '' : a.start}`;
      const minutos = new Set();
      for (const r of recordatoriosDe(a)) {
        const clave = Math.round(r.t / MIN);
        if (minutos.has(clave)) continue; // dos recordatorios del mismo elemento en el mismo minuto son uno solo
        minutos.add(clave);
        /* El identificador de un recordatorio con fecha propia NO incluye la fecha de la actividad: si la actividad se mueve, el aviso que ya salió no se repite. */
        const id = r.abs ? `ac|${a.id}|r|${r.k}` : `ac|${marca}|r|${r.k}`;
        agregar({ id, cat, cuando: r.t, titulo: tituloDe(cat, a.cat), cuerpo: dosLineas(nombre, pref + mensajeActividad(cat, a, r.t, f)), ref: a.id });
      }
    }
    return out.sort((x, y) => x.cuando - y.cuando || (x.id < y.id ? -1 : 1));
  }

  /* Lo que se muestra fuera de la app (pantalla bloqueada, centro de notificaciones del sistema). Nunca incluye notas ni asistencia.
     Con «ocultar detalles» solo dice de qué categoría es el aviso. */
  function textoSeguro(n, p) {
    if (p && p.ocultar) return { titulo: 'UniTrack', cuerpo: `Tienes un aviso de ${(NOMBRE_CAT[n.cat] || 'UniTrack').toLowerCase()}` };
    return { titulo: n.titulo, cuerpo: n.cuerpo };
  }

  /* ---------- el gestor ---------- */
  function vacio() { return { v: 1, items: [], entregadas: {} }; }
  function sanear(d) {
    const x = d && typeof d === 'object' ? d : vacio();
    const items = Array.isArray(x.items) ? x.items.filter(i => i && typeof i.id === 'string' && typeof i.titulo === 'string').map(i => ({
      id: i.id, cat: IDS_CAT.includes(i.cat) ? i.cat : 'sistema', titulo: String(i.titulo).slice(0, 160), cuerpo: String(i.cuerpo || '').slice(0, 400),
      cuando: +i.cuando || 0, ruta: typeof i.ruta === 'string' ? i.ruta : '', ref: typeof i.ref === 'string' ? i.ref : '', leida: !!i.leida, silenciada: !!i.silenciada, creada: +i.creada || +i.cuando || 0,
    })) : [];
    const ent = {}; if (x.entregadas && typeof x.entregadas === 'object') Object.keys(x.entregadas).forEach(k => { if (Number.isFinite(+x.entregadas[k])) ent[k] = +x.entregadas[k]; });
    return { v: 1, items, entregadas: ent };
  }

  /* o = { estado(), prefs(), ahora(), almacen:{leer(),escribir(x)}, plataforma, alCambiar(), alNotificar(item,{mostrada}) } */
  function crearGestor(o) {
    let datos = null;
    let colaProg = Promise.resolve();
    let firma = null; // nada programado todavía: la primera vez siempre se sincroniza (incluso con lista vacía, para cancelar lo anterior)
    const ahora = () => (o.ahora ? o.ahora() : Date.now());
    const prefs = () => normalizarPrefs(o.prefs ? o.prefs() : null);
    const cargar = () => { if (!datos) datos = sanear(o.almacen && o.almacen.leer ? o.almacen.leer() : null); return datos; };
    const guardar = () => {
      const d = cargar();
      const t = ahora();
      Object.keys(d.entregadas).forEach(k => { if (t - d.entregadas[k] > CONSERVAR_ENTREGADAS) delete d.entregadas[k]; });
      if (d.items.length > MAX_ITEMS) { d.items.sort((a, b) => (b.creada - a.creada)); const leidas = d.items.filter(i => i.leida), no = d.items.filter(i => !i.leida); d.items = no.concat(leidas).slice(0, MAX_ITEMS).sort((a, b) => b.creada - a.creada); }
      if (o.almacen && o.almacen.escribir) o.almacen.escribir(d);
      if (o.alCambiar) o.alCambiar();
    };
    const permitidoMostrar = async () => {
      if (!o.plataforma) return false;
      try { return (await o.plataforma.permiso()) === 'concedido'; } catch (e) { return false; }
    };

    async function entregar(nuevas) {
      const p = prefs(), mostrables = [];
      for (const n of nuevas) {
        const it = { id: n.id, cat: n.cat, titulo: n.titulo, cuerpo: n.cuerpo, cuando: n.cuando, ruta: n.ruta || RUTA_CAT[n.cat] || '', ref: n.ref || '', leida: false, silenciada: !!n.silenciada, creada: ahora() };
        cargar().items.unshift(it);
        const reciente = ahora() - n.cuando <= RECIENTE;
        if (!it.silenciada && reciente) mostrables.push(it);
      }
      guardar();
      const puede = mostrables.length && await permitidoMostrar();
      const aMostrar = mostrables.slice(-MAX_EMERGENTES);
      for (const it of nuevas.map(n => cargar().items.find(i => i.id === n.id)).filter(Boolean)) {
        let mostrada = false;
        if (puede && aMostrar.includes(it)) {
          try { const t = textoSeguro(it, p); await o.plataforma.mostrar({ id: it.id, titulo: t.titulo, cuerpo: t.cuerpo, ruta: it.ruta, cat: it.cat, cuando: it.cuando }, { sonido: p.sonido }); mostrada = true; } catch (e) { mostrada = false; }
        }
        if (o.alNotificar) { try { o.alNotificar(it, { mostrada }); } catch (e) { /* un fallo de la interfaz no frena los avisos */ } }
      }
    }

    const api = {
      /* Revisa lo que ya venció y todavía no se entregó. Devuelve una promesa con los avisos nuevos. */
      async revisar() {
        const p = prefs(), t = ahora(), d = cargar();
        if (!p.on) return { nuevas: [] };
        /* Nada que haya vencido ANTES de activar las notificaciones (o mientras estuvieron apagadas) se entrega después: sin avisos atrasados. */
        const cand = calcular(o.estado ? o.estado() : {}, p, Math.max(t - ATRASO_MAX, p.act || 0), t).filter(n => !d.entregadas[n.id]);
        cand.forEach(n => { d.entregadas[n.id] = t; });
        if (cand.length) await entregar(cand); else guardar();
        return { nuevas: cand };
      },
      /* Aviso del propio sistema (cuenta, sincronización, seguridad). Respeta el interruptor general y el de la categoría. clave evita repetirlo el mismo día. */
      async avisar({ clave, titulo, cuerpo, ruta }) {
        const p = prefs(), t = ahora();
        if (!p.on || !p.cat.sistema || !clave) return false;
        const id = `sy|${clave}|${aFecha(t)}`, d = cargar();
        if (d.entregadas[id]) return false;
        d.entregadas[id] = t;
        await entregar([{ id, cat: 'sistema', cuando: t, titulo, cuerpo: cuerpo || '', ruta: ruta || '#cuenta', silenciada: enNoMolestar(t, p.noMolestar) }]);
        return true;
      },
      /* Avisos futuros en plataformas que programan (Android): los próximos 14 días. Compara con lo ya programado para no repetir el trabajo. */
      /* Las llamadas se encadenan (una a la vez, y cada una lee el estado en el momento de ejecutarse): si dos cambios seguidos lanzaran dos
         sincronizaciones en paralelo, la más lenta podría dejar programada una lista vieja. */
      programar(dias = 14) {
        const run = async () => {
          const p = prefs(), pl = o.plataforma;
          if (!pl || !pl.capacidades || !pl.capacidades.programadas || !pl.programar) return { programados: 0, omitido: true };
          const t = ahora(), d = cargar();
          let lista = [];
          if (p.on) {
            const perm = await pl.permiso();
            /* Solo «denegado/pendiente» vacía lo programado. Si el sistema no pudo responder (error puntual del plugin) NO se toca nada: antes eso cancelaba todas las alarmas. */
            if (perm !== 'concedido' && perm !== 'denegado' && perm !== 'pendiente') return { programados: 0, omitido: true, permiso: perm };
            if (perm === 'concedido') {
              lista = calcular(o.estado ? o.estado() : {}, p, t, t + dias * DIA).filter(n => !n.silenciada && !d.entregadas[n.id]).map(n => {
                const s = textoSeguro(n, p);
                return { id: n.id, cat: n.cat, cuando: n.cuando, titulo: s.titulo, cuerpo: s.cuerpo, ruta: n.ruta, sonido: p.sonido };
              });
            }
          }
          const f = lista.map(n => n.id + '@' + n.cuando).join(',');
          if (f === firma) return { programados: lista.length, sinCambios: true };
          await pl.programar(lista);
          firma = f;
          return { programados: lista.length };
        };
        colaProg = colaProg.then(run, run);
        return colaProg;
      },
      /* Olvida lo último que se programó: la próxima llamada a programar() vuelve a sincronizar con la plataforma (p. ej. si cambió el permiso de alarmas exactas). */
      olvidarProgramacion() { firma = null; },
      lista() { return cargar().items.slice().sort((a, b) => b.cuando - a.cuando || b.creada - a.creada); },
      noLeidas() { return cargar().items.filter(i => !i.leida).length; },
      marcarLeida(id) { const i = cargar().items.find(x => x.id === id); if (i && !i.leida) { i.leida = true; guardar(); } },
      marcarTodas() { let c = false; cargar().items.forEach(i => { if (!i.leida) { i.leida = true; c = true; } }); if (c) guardar(); },
      eliminar(id) { const d = cargar(); const n = d.items.length; d.items = d.items.filter(i => i.id !== id); if (d.items.length !== n) guardar(); },
      eliminarLeidas() { const d = cargar(); const n = d.items.length; d.items = d.items.filter(i => !i.leida); if (d.items.length !== n) guardar(); },
      vaciarTodo() { datos = vacio(); firma = null; guardar(); },
      /* Si la persona registra la asistencia después de que llegó el aviso, el aviso pendiente deja de tener sentido. */
      resolverAsistencia(estado) {
        const d = cargar(); let c = false;
        d.items.forEach(i => {
          if (i.cat !== 'asistencia' || i.leida) return;
          const m = /^as\|([^|]+)\|[^|]+\|(\d{4}-\d{2}-\d{2})$/.exec(i.id); if (!m) return;
          const s = (estado.subjects || []).find(x => x.id === m[1]);
          if (!s || (s.att || {})[m[2]]) { i.leida = true; c = true; }
        });
        if (c) guardar();
      },
    };
    return api;
  }

  /* ---------- adaptadores de plataforma ---------- */
  const ESTADO_PERMISO = { granted: 'concedido', denied: 'denegado', default: 'pendiente', prompt: 'pendiente', 'prompt-with-rationale': 'pendiente' };
  const traducir = x => ESTADO_PERMISO[x] || 'pendiente';

  /* Web y PWA: Notification API + Service Worker. Los avisos del sistema llegan mientras el navegador o la PWA estén activos; con la app cerrada
     solo existe el intento «experimental» de sincronización periódica en segundo plano (Chrome en Android con la PWA instalada). */
  function plataformaWeb(w) {
    const N = w && w.Notification;
    const sw = () => (w.navigator && w.navigator.serviceWorker) || null;
    return {
      nombre: 'web',
      capacidades: { sistema: !!N, programadas: false, segundoPlano: 'limitado' },
      async permiso() { return N ? traducir(N.permission) : 'no-soportado'; },
      async pedirPermiso() { if (!N) return 'no-soportado'; try { return traducir(await N.requestPermission()); } catch (e) { return 'denegado'; } },
      async mostrar(n, o) {
        const opc = { body: n.cuerpo, tag: n.id, icon: 'icon-192.png', badge: 'icon-192.png', silent: !(o && o.sonido), lang: 'es', data: { ruta: n.ruta, id: n.id } };
        let reg = null; try { reg = sw() && (await sw().getRegistration()); } catch (e) { reg = null; }
        if (reg && reg.showNotification) await reg.showNotification(n.titulo, opc); else new N(n.titulo, opc);
      },
      /* Copia de la agenda para el Service Worker (sincronización periódica). */
      async compartirAgenda(lista) {
        try { const reg = sw() && (await sw().getRegistration()); if (reg && reg.active) { reg.active.postMessage({ tipo: 'unitrack-agenda', lista }); return true; } } catch (e) { /* sin SW: no pasa nada */ }
        return false;
      },
      async habilitarSegundoPlano() {
        try {
          const reg = sw() && (await sw().ready);
          if (!reg || !reg.periodicSync) return 'no-disponible';
          await reg.periodicSync.register('unitrack-recordatorios', { minInterval: 6 * 3600 * 1000 });
          return 'registrado';
        } catch (e) { return 'no-disponible'; }
      },
    };
  }

  /* Android con Capacitor (@capacitor/local-notifications). Los avisos futuros se entregan al sistema de alarmas de Android (AlarmManager), así que salen
     con UniTrack cerrado, y el plugin los vuelve a armar tras reiniciar el teléfono. Este adaptador se prueba aquí con un sustituto del plugin y, en
     el navegador, con una cápsula simulada; la entrega real con la app cerrada solo se puede comprobar en un teléfono o emulador (docs/ANDROID.md).
     - Identificador numérico estable por aviso (idNumerico): reprogramar nunca duplica.
     - programar() solo toca lo que cambió: cancela lo que ya no corresponde y programa lo nuevo o modificado.
     - Dos canales: con sonido y sin sonido (en Android el sonido pertenece al canal, no al aviso).
     - Alarmas inexactas por defecto: no se pide ningún permiso especial ni se abre ninguna pantalla de ajustes. Si la persona activa «avisos puntuales»
       (alarmas exactas) desde la pantalla de notificaciones, los avisos se programan exactos. */
  const CANAL_AVISOS = 'unitrack-avisos', CANAL_SILENCIO = 'unitrack-silencio';
  const MAX_PROGRAMADOS = 200;       // por debajo del tope de alarmas que Android permite por aplicación
  const YA_SALIO = 2 * MIN;          // un aviso que venció hace más que esto ya lo mostró su alarma programada (o quedó en el centro 🔔)
  function idNumerico(texto) { let h = 5381; for (let i = 0; i < texto.length; i++) h = ((h * 33) ^ texto.charCodeAt(i)) >>> 0; return h % 2147483647 || 1; }
  function plataformaCapacitor(LN) {
    const mapa = new Map();          // texto del aviso → identificador numérico (distinto aunque dos textos choquen)
    let canales = null;
    const idDe = texto => mapa.get(texto) || idNumerico(texto);
    const asegurarCanales = () => canales || (canales = (async () => {
      if (!LN.createChannel) return;
      try { await LN.createChannel({ id: CANAL_AVISOS, name: 'Recordatorios de UniTrack', description: 'Clases, tareas, evaluaciones y recordatorios', importance: 4, visibility: 0, vibration: true }); } catch (e) { /* el canal ya existe */ }
      try { await LN.createChannel({ id: CANAL_SILENCIO, name: 'Recordatorios sin sonido', description: 'Los mismos avisos, sin sonido', importance: 2, visibility: 0, vibration: false }); } catch (e) { /* el canal ya existe */ }
    })());
    /* Diario de diagnóstico (solo identificadores numéricos, horas y tipo de alarma: nunca títulos, textos ni datos académicos). Últimos 60 eventos en
       localStorage ('unitrack:diag-avisos'); se lee desde Notificaciones → Permisos → «Ver diagnóstico». */
    const DIAG_CLAVE = 'unitrack:diag-avisos', DIAG_MAX = 60;
    const reg = (tipo, datos) => {
      try {
        const ls = (typeof localStorage !== 'undefined') ? localStorage : null;
        if (!ls) return;
        let a = []; try { a = JSON.parse(ls.getItem(DIAG_CLAVE) || '[]'); } catch (e) { a = []; }
        a.push(Object.assign({ t: Date.now(), tipo }, datos || {}));
        ls.setItem(DIAG_CLAVE, JSON.stringify(a.slice(-DIAG_MAX)));
      } catch (e) { /* el diario nunca debe afectar a los avisos */ }
    };
    /* Cuerpo de dos líneas (nombre / mensaje). Android, con el aviso contraído, solo enseña la PRIMERA línea del texto (probado en emulador: «Yy…» y el mensaje
       quedaba oculto), así que el texto contraído va en una sola línea «nombre · mensaje» y el expandido (largeBody → BigText) conserva las dos líneas. */
    const textos = cuerpo => (typeof cuerpo === 'string' && cuerpo.includes('\n')) ? { body: cuerpo.replace(/\n/g, ' · '), largeBody: cuerpo } : { body: cuerpo };
    const exactasOk = async () => { try { return !!LN.checkExactNotificationSetting && (await LN.checkExactNotificationSetting()).exact_alarm === 'granted'; } catch (e) { return false; } };
    const pendientes = async () => { try { return ((await LN.getPending()) || {}).notifications || []; } catch (e) { return []; } };
    /* getPending() NO devuelve el canal, así que viaja también en extra.canal para poder compararlo. Además devuelve los avisos ya disparados (el plugin
       conserva su registro): solo cuentan como pendientes los que aún no vencen. */
    const futuro = p => !!p.schedule && new Date(p.schedule.at).getTime() > Date.now();
    const mismo = (p, d) => !!p && p.title === d.title && p.body === d.body && !!p.isExactNotification === !!d.isExactNotification
      && !!p.schedule && new Date(p.schedule.at).getTime() === d.schedule.at.getTime() && ((p.extra && p.extra.ruta) || '') === d.extra.ruta && ((p.extra && p.extra.canal) || '') === d.extra.canal;
    return {
      nombre: 'android',
      capacidades: { sistema: true, programadas: true, segundoPlano: 'alarmas-del-sistema', alarmasExactas: true },
      async iniciar() { await asegurarCanales(); },
      async permiso() { try { return traducir((await LN.checkPermissions()).display); } catch (e) { return 'no-soportado'; } },
      async pedirPermiso() { try { return traducir((await LN.requestPermissions()).display); } catch (e) { return 'denegado'; } },
      /* Alarmas exactas («avisos puntuales»): opcionales. 'concedido' | 'denegado' | 'no-soportado' */
      async exactas() { try { return (await LN.checkExactNotificationSetting()).exact_alarm === 'granted' ? 'concedido' : 'denegado'; } catch (e) { return 'no-soportado'; } },
      /* Abre la pantalla de Android «Alarmas y recordatorios» de UniTrack: solo la abre la persona, con un botón. */
      async pedirExactas() { try { return (await LN.changeExactNotificationSetting()).exact_alarm === 'granted' ? 'concedido' : 'denegado'; } catch (e) { return 'no-soportado'; } },
      /* Aviso inmediato (el que sale cuando la app está abierta, y la notificación de prueba). */
      async mostrar(n, o) {
        if (n.cuando && Date.now() - n.cuando > YA_SALIO) return;   // ya salió por su alarma programada
        await asegurarCanales();
        const id = idDe(n.id);
        const pend = (await pendientes()).filter(futuro);
        if (!pend.some(p => p.id === id)) {
          try { const ent = (await LN.getDeliveredNotifications()).notifications || []; if (ent.some(x => x.id === id)) return; } catch (e) { /* sin esa función: se muestra */ }
        }
        await LN.schedule({ notifications: [{ id, title: n.titulo, ...textos(n.cuerpo), channelId: o && o.sonido === false ? CANAL_SILENCIO : CANAL_AVISOS, schedule: { at: new Date(Date.now() + 400), allowWhileIdle: true }, extra: { ruta: n.ruta || '' }, isExactNotification: false }] });
      },
      /* Deja programado exactamente lo que dice la lista (avisos futuros): lo que sobra se cancela; lo nuevo o cambiado se programa; lo igual no se toca. */
      async programar(lista) {
        await asegurarCanales();
        const exacto = await exactasOk();
        const usados = new Set(), deseadas = new Map();
        mapa.clear();
        for (const n of lista.slice(0, MAX_PROGRAMADOS)) {
          let k = 0, id;
          do { id = idNumerico(k ? n.id + '#' + k : n.id); k++; } while (usados.has(id));
          usados.add(id); mapa.set(n.id, id);
          deseadas.set(id, { id, title: n.titulo, ...textos(n.cuerpo), channelId: n.sonido === false ? CANAL_SILENCIO : CANAL_AVISOS, schedule: { at: new Date(n.cuando), allowWhileIdle: true }, extra: { ruta: n.ruta || '', canal: n.sonido === false ? CANAL_SILENCIO : CANAL_AVISOS }, isExactNotification: exacto });
        }
        const pend = (await pendientes()).filter(futuro);
        const sobran = pend.filter(p => !deseadas.has(p.id));
        const vigentes = new Map(pend.filter(p => deseadas.has(p.id)).map(p => [p.id, p]));
        const nuevas = [...deseadas.values()].filter(d => !mismo(vigentes.get(d.id), d));
        try {
          if (sobran.length) await LN.cancel({ notifications: sobran.map(x => ({ id: x.id })) });
          if (nuevas.length) await LN.schedule({ notifications: nuevas });
          reg('programada', { deseadas: deseadas.size, canceladas: sobran.map(x => x.id).slice(0, 10), nuevas: nuevas.slice(0, 10).map(d => ({ id: d.id, at: d.schedule.at.getTime(), exacta: !!d.isExactNotification })), exacta: exacto });
        } catch (e) {
          reg('error-programar', { msg: String((e && e.message) || e).slice(0, 120) });
          throw e;
        }
      },
      /* Foto del estado nativo: tres etapas distintas. «programadas» = registradas en Android (plugin); «publicadas» = en la bandeja ahora;
         «vencidasSinBandeja» = ya debieron salir y no están en la bandeja (se publicaron y la persona las descartó, o NO llegaron). */
      async diagnostico() {
        const r = { plataforma: 'android', ahora: Date.now(), eventos: [] };
        try { r.permisoNotificaciones = traducir((await LN.checkPermissions()).display); } catch (e) { r.permisoNotificaciones = 'error'; }
        try { r.alarmasExactas = (await LN.checkExactNotificationSetting()).exact_alarm; } catch (e) { r.alarmasExactas = 'error'; }
        let todas = []; try { todas = await pendientes(); } catch (e) { todas = []; }
        let bandeja = []; try { bandeja = ((await LN.getDeliveredNotifications()).notifications || []).map(x => x.id); } catch (e) { bandeja = []; }
        const info = p => ({ id: p.id, at: p.schedule && new Date(p.schedule.at).getTime(), exacta: !!p.isExactNotification });
        r.programadas = todas.filter(futuro).map(info);
        r.publicadas = bandeja;
        r.vencidasSinBandeja = todas.filter(p => p.schedule && !futuro(p) && !bandeja.includes(p.id)).map(info).slice(-10);
        try { r.eventos = JSON.parse(localStorage.getItem(DIAG_CLAVE) || '[]'); } catch (e) { r.eventos = []; }
        return r;
      },
      registrar: reg,
    };
  }
  /* Windows con Tauri (@tauri-apps/plugin-notification). En escritorio el plugin NO programa: el aviso sale cuando UniTrack está en ejecución
     (ventana o bandeja). Sin probar en Windows. */
  function plataformaTauri(api) {
    return {
      nombre: 'windows',
      capacidades: { sistema: true, programadas: false, segundoPlano: 'solo-en-ejecucion' },
      async permiso() { try { return (await api.isPermissionGranted()) ? 'concedido' : 'pendiente'; } catch (e) { return 'no-soportado'; } },
      async pedirPermiso() { try { return traducir(await api.requestPermission()); } catch (e) { return 'denegado'; } },
      async mostrar(n) { await api.sendNotification({ title: n.titulo, body: n.cuerpo }); },
    };
  }

  function detectarPlataforma(w) {
    try {
      const cap = w && w.Capacitor;
      if (cap && typeof cap.isNativePlatform === 'function' && cap.isNativePlatform() && cap.Plugins && cap.Plugins.LocalNotifications) return plataformaCapacitor(cap.Plugins.LocalNotifications);
      if (w && w.__TAURI__ && w.__TAURI__.notification) return plataformaTauri(w.__TAURI__.notification);
    } catch (e) { /* cae a la web */ }
    return plataformaWeb(w || {});
  }

  return {
    CATEGORIAS, ANTICIPACIONES, NOMBRE_CAT, RUTA_CAT, ROTULO_ACT, MAX_RECORDATORIOS,
    prefsDefecto, normalizarPrefs, recordatoriosDe, enNoMolestar, categoriaDeActividad, calcular, textoSeguro, etiquetaMin, aFecha, idNumerico,
    crearGestor, plataformaWeb, plataformaCapacitor, plataformaTauri, detectarPlataforma,
    _interno: { ATRASO_MAX, RECIENTE, MAX_EMERGENTES, MAX_ITEMS },
  };
});
