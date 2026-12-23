/* UniTrack · servicio de autenticación (Firebase Authentication, correo y contraseña).
 *
 * Firebase Authentication es quien guarda y comprueba las contraseñas: UniTrack nunca las guarda (ni en Firestore ni en localStorage) ni
 * las incluye en mensajes. Todas las funciones reciben el objeto de getFirebase() (inyectable en pruebas) y lanzan CloudError en español.
 * No se piden ni se aceptan credenciales de UNPHUSIST ni de UNPHU Virtual.
 */
import { CloudError, aCloudError } from './auth-errors.js';
import { validarCambioClave, validarInicio, validarNombre, validarRecuperacion, validarRegistro } from './validators.js';

export function resumenDeUsuario(u, nombre) {
  if (!u) return null;
  return {
    uid: String(u.uid || ''),
    email: String(u.email || '').toLowerCase(),
    displayName: String((nombre != null ? nombre : u.displayName) || ''),
    emailVerified: !!u.emailVerified,
  };
}

function validar(v) {
  if (v.ok) return v.valores;
  const primero = Object.values(v.errores)[0];
  throw new CloudError('validacion', primero, v.errores);
}

async function persistenciaLocal(fb) {
  try {
    const A = fb.mods.auth;
    // La sesión se conserva al cerrar y volver a abrir el navegador (IndexedDB y, si no hay, localStorage); no se guarda ninguna contraseña.
    await A.setPersistence(fb.auth, A.browserLocalPersistence);
  } catch (e) { /* si el navegador no lo permite, Firebase usa su opción por defecto */ }
}

export async function registrar(fb, datos) {
  const v = validar(validarRegistro(datos));
  await persistenciaLocal(fb);
  try {
    const A = fb.mods.auth;
    const cred = await A.createUserWithEmailAndPassword(fb.auth, v.correo, v.clave);
    try { await A.updateProfile(cred.user, { displayName: v.nombre }); } catch (e) { /* el nombre también va al perfil de Firestore */ }
    // Fase 8 · verificación «suave»: se envía el correo al crear la cuenta, pero si falla (o se limita) la cuenta queda creada igual y se puede reenviar desde Mi cuenta
    let verificacionEnviada = false;
    try { if (typeof A.sendEmailVerification === 'function') { await A.sendEmailVerification(cred.user); verificacionEnviada = true; } } catch (e) { /* no bloquea el registro */ }
    return { ...resumenDeUsuario(cred.user, v.nombre), verificacionEnviada };
  } catch (e) {
    throw aCloudError(e);
  }
}

export async function iniciarSesion(fb, datos) {
  const v = validar(validarInicio(datos));
  await persistenciaLocal(fb);
  try {
    const cred = await fb.mods.auth.signInWithEmailAndPassword(fb.auth, v.correo, v.clave);
    return resumenDeUsuario(cred.user);
  } catch (e) {
    throw aCloudError(e);
  }
}

export async function cerrarSesion(fb) {
  try {
    await fb.mods.auth.signOut(fb.auth);
  } catch (e) {
    throw aCloudError(e);
  }
}

/* Siempre responde igual exista o no la cuenta (no se revela qué correos están registrados). */
export async function recuperarContrasena(fb, datos) {
  const v = validar(validarRecuperacion(datos));
  try {
    await fb.mods.auth.sendPasswordResetEmail(fb.auth, v.correo);
  } catch (e) {
    const c = e && e.code;
    if (c !== 'auth/user-not-found') throw aCloudError(e);
  }
  return { enviado: true };
}

const CLAVE_INCORRECTA = new Set(['auth/wrong-password', 'auth/invalid-credential', 'auth/invalid-login-credentials']);

function usuarioDeLaSesion(fb) {
  const u = fb && fb.auth && fb.auth.currentUser;
  if (!u) throw new CloudError('unauthenticated', 'Inicia sesión para hacer este cambio.');
  return u;
}

/* Cambia el nombre que Firebase Authentication guarda para la cuenta. Devuelve el resumen del usuario con el nombre ya cambiado. */
export async function actualizarNombre(fb, nombre) {
  const v = validar(validarNombre({ nombre }));
  const u = usuarioDeLaSesion(fb);
  try {
    await fb.mods.auth.updateProfile(u, { displayName: v.nombre });
  } catch (e) {
    throw aCloudError(e);
  }
  return resumenDeUsuario(fb.auth.currentUser || u, v.nombre);
}

/* Fase 8 · verificación de correo «suave»: nunca bloquea el acceso ni los datos (las reglas de Firestore no exigen correo verificado).
 * Envía el correo oficial de Firebase a la cuenta con sesión; el enlace lo abre la página de Firebase, que también avisa si está vencido o ya se usó. */
export async function enviarVerificacion(fb) {
  const u = usuarioDeLaSesion(fb);
  if (u.emailVerified) return { yaVerificado: true };
  try {
    await fb.mods.auth.sendEmailVerification(u);
  } catch (e) {
    throw aCloudError(e);
  }
  return { enviado: true, correo: String(u.email || '').toLowerCase() };
}

/* Vuelve a leer la cuenta del servidor (reload) para saber si la persona ya abrió el enlace. Devuelve el resumen actualizado. */
export async function comprobarVerificacion(fb) {
  const u = usuarioDeLaSesion(fb);
  try {
    const A = fb.mods.auth;
    if (typeof A.reload === 'function') await A.reload(u);
    else if (typeof u.reload === 'function') await u.reload();
  } catch (e) {
    throw aCloudError(e);
  }
  return resumenDeUsuario(fb.auth.currentUser || u);
}

/* Vuelve a comprobar la contraseña de la cuenta con el procedimiento oficial de Firebase (reautenticación). Es lo que Firebase exige para
 * cambiar la contraseña o eliminar la cuenta, y evita el error «requires-recent-login». La contraseña no se guarda ni se muestra. */
export async function reautenticar(fb, clave) {
  const u = usuarioDeLaSesion(fb);
  if (!String(clave == null ? '' : clave)) throw new CloudError('validacion', 'Escribe tu contraseña actual.', { clave: 'Escribe tu contraseña actual.' });
  try {
    const A = fb.mods.auth;
    await A.reauthenticateWithCredential(u, A.EmailAuthProvider.credential(u.email, String(clave)));
  } catch (e) {
    const c = e && e.code;
    if (CLAVE_INCORRECTA.has(c)) throw new CloudError('clave-incorrecta', 'La contraseña actual no es correcta.', e);
    throw aCloudError(e);
  }
}

/* Cambia la contraseña: pide la actual (reautenticación) y luego usa updatePassword de Firebase. Nunca la guarda UniTrack. */
export async function cambiarClave(fb, datos) {
  const v = validar(validarCambioClave(datos));
  await reautenticar(fb, v.actual);
  try {
    await fb.mods.auth.updatePassword(usuarioDeLaSesion(fb), v.nueva);
  } catch (e) {
    throw aCloudError(e);
  }
  return { cambiada: true };
}

/* Elimina la cuenta de acceso (Firebase Authentication). Quien llama debe haber borrado antes los datos de la nube y reautenticado. */
export async function eliminarUsuario(fb, uid) {
  try {
    const u = usuarioDeLaSesion(fb);
    // nunca se elimina una cuenta distinta de la que se estaba eliminando (p. ej. si la sesión cambió a mitad del proceso)
    if (uid && u.uid !== uid) throw new CloudError('sesion-cambiada', 'La sesión cambió mientras se eliminaba la cuenta: no se eliminó ninguna otra cuenta.');
    await fb.mods.auth.deleteUser(u);
  } catch (e) {
    throw aCloudError(e);
  }
  return { eliminada: true };
}

/* Escucha la sesión (detecta sesiones activas al abrir). Devuelve la función para dejar de escuchar. */
export function observarSesion(fb, alCambiar, alFallar) {
  return fb.mods.auth.onAuthStateChanged(
    fb.auth,
    u => alCambiar(resumenDeUsuario(u)),
    e => { if (alFallar) alFallar(aCloudError(e)); }
  );
}

export function usuarioActual(fb) {
  return resumenDeUsuario(fb.auth.currentUser);
}
