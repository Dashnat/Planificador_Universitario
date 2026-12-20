# Seguridad de la cuenta UniTrack: recomendación técnica (sin cambios de código)

Estado a 20 dic 2026. **No se implementó nada de esto**: es un análisis para decidir. La recuperación de contraseña ya funciona y no se tocó.

## 1. Qué es cada cosa (no son lo mismo)

| Mecanismo | Qué resuelve | Quién lo hace | Costo / requisito en Firebase |
|---|---|---|---|
| **Recuperación de contraseña** (correo con enlace para restablecer) | «Olvidé mi contraseña» | Ya funciona: `sendPasswordResetEmail` en `js/unitrack/auth-service.js` | Incluido, plan gratuito (Spark) |
| **Verificación de correo** (`sendEmailVerification`) | Confirmar que el correo es de la persona (evita cuentas con correos ajenos o mal escritos) | Firebase Auth | Incluido, plan gratuito |
| **Autenticación multifactor (MFA)** con SMS | Segundo factor al iniciar sesión | Identity Platform | Requiere **actualizar a Firebase Authentication con Identity Platform** (plan Blaze, con facturación y SMS de pago) |
| **MFA con aplicación TOTP** (Google Authenticator, etc.) | Segundo factor sin SMS | Identity Platform | También requiere la actualización a Identity Platform / Blaze |
| **Códigos de verificación propios** (por correo o SMS) | Un código de un solo uso para operaciones sensibles | Habría que construirlo | Enviar correos o SMS requiere un servicio (Cloud Functions/Blaze o un tercero): fuera de las restricciones actuales |
| **Reautenticación antes de acciones sensibles** (cambiar correo/contraseña, eliminar cuenta) | Reducir el daño de una sesión abierta robada | Firebase Auth (`reauthenticateWithCredential`); **ya existe** en `js/unitrack/auth-service.js` | Incluido |

*Nota sobre la fuente:* lo que se verificó en el código está dicho arriba (`sendPasswordResetEmail`, `reauthenticateWithCredential`, lectura de `emailVerified`). Los requisitos de plan de MFA (Identity Platform/Blaze) salen de mi conocimiento de la documentación pública de Firebase Authentication: **no se consultó la documentación en línea ni se probó nada en una consola real**, así que deben confirmarse en la consola del proyecto antes de decidir.

## 2. Compatibilidad con la configuración actual

- UniTrack usa Firebase Auth con correo y contraseña y Firestore (plan gratuito); no usa Storage, Functions ni Blaze, y esa es una restricción vigente. Con ella, **ningún segundo factor de pago es viable** (SMS ni TOTP).
- La verificación de correo **sí** es compatible: no cambia reglas ni configuración, y no obliga a nadie. Hoy la app **ya lee** `emailVerified` al armar el usuario (`auth-service.js`), pero **no envía** el correo de verificación (no hay `sendEmailVerification` en el código).
- No hay cambios en `firestore.rules`: hoy las reglas exigen sesión iniciada y dueño del dato; exigir `email_verified` sería un cambio de producción **que podría bloquear a cuentas existentes**, por lo que no se propone.

## 3. Recomendación razonada (por orden)

1. **Ahora, sin riesgo:** mantener la recuperación de contraseña tal como está.
2. **Siguiente paso recomendado: verificación de correo "suave".** Enviar el correo de verificación al crear la cuenta y mostrar en «Mi cuenta» un aviso discreto («Tu correo aún no está verificado · Reenviar») sin bloquear nada. Las cuentas existentes siguen funcionando exactamente igual; quien verifique lo ve reflejado. Es reversible y no toca reglas. Condición previa: probar con una cuenta de prueba que el correo llega (los correos de Firebase suelen caer en spam) y revisar la plantilla en la consola.
3. **Reautenticación**: ya existe en `auth-service.js` (se usa con la contraseña actual). Falta solo comprobar que todas las acciones sensibles la piden; no se auditó en esta revisión.
4. **MFA solo si el proyecto pasa a Identity Platform/Blaze por otras razones**: entonces TOTP (sin costo de SMS) y siempre **opcional**, nunca obligatorio para cuentas existentes.
5. **No** construir códigos de verificación propios: sin Functions/Blaze exigirían un tercero para enviar correos/SMS y más superficie de ataque que beneficio.

## 4. Riesgos a evitar

- **Bloquear a usuarios existentes:** no exigir `email_verified` ni MFA en las reglas ni en el inicio de sesión sin un periodo de transición.
- **Perder el acceso al segundo factor** (teléfono perdido) sin un camino de recuperación: es el riesgo principal de MFA y la razón para hacerlo opcional.
- **Correos que no llegan:** la verificación debe poder reenviarse y no debe ser requisito para usar la app.
- **Datos sensibles en pruebas:** probar solo con cuentas de prueba o el emulador de Firebase Auth.

## 5. Qué hace falta para decidir

Confirmar en la consola de Firebase: plan actual del proyecto, plantilla de correos y dominio de envío, y si el propietario quiere activar la verificación suave. Con su «sí», el cambio es pequeño (un envío al registrar y un aviso en «Mi cuenta») y se acompaña de pruebas en el emulador.
