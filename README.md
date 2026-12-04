# Bot de Telegram de NEXAR · Fundación Astur

Bot que ayuda a encontrar talleres, cursos y actividades para personas mayores en Montevideo, con los mismos datos que la web de NEXAR, y que responde las preguntas frecuentes.

## Qué hace

- **🔎 Buscar actividades** por tipo, por día de la semana, por costo (gratis / con costo / a consultar) o escribiendo una palabra (*yoga*, *inglés*, *tecnología*, *Cordón*…).
- **Ficha de cada actividad**: lugar, horario, costo, institución y descripción cuando la hay, con botón para ir a NEXAR.
- **🏛 Instituciones**: lista de instituciones y sus actividades.
- **❓ Preguntas frecuentes**: las mismas de la web.
- **💬 Contacto y ayuda**.

Comandos: `/start` (menú), `/preguntas`, `/contacto`, `/ayuda`.

## 1. Crear el bot en Telegram (5 minutos)

1. En Telegram, buscá **@BotFather** (el que tiene el tilde azul) y abrí el chat.
2. Mandale `/newbot`.
3. Te pide un **nombre** visible, por ejemplo: `NEXAR · Fundación Astur`.
4. Te pide un **usuario**, que tiene que terminar en `bot`, por ejemplo: `nexar_astur_bot`.
5. Te devuelve un **token** (algo como `123456789:AAH...`). **Es la contraseña del bot: no la subas a GitHub ni la compartas.**

Opcional, en el mismo chat con BotFather:
- `/setdescription` → texto que se ve antes de tocar "Iniciar".
- `/setuserpic` → foto de perfil (el logo de NEXAR).
- `/setcommands` → pegá esto:
  ```
  start - Menú principal
  preguntas - Preguntas frecuentes
  contacto - Contacto y ayuda
  ayuda - Cómo usar el bot
  ```

## 2. Probarlo en tu compu

Necesitás Python 3.10 o más nuevo.

```bash
git clone https://github.com/PiliMachado/telegramastur
cd telegramastur
pip install -r requirements.txt
cp .env.example .env     # en Windows: copy .env.example .env
```

Abrí `.env`, pegá tu token en `TELEGRAM_TOKEN=` y guardá. Después:

```bash
python bot.py
```

Cuando diga `Bot de NEXAR andando…`, abrí tu bot en Telegram (t.me/tu_usuario_bot) y tocá **Iniciar**. El bot responde solo mientras esa ventana esté abierta; para frenarlo, `Ctrl+C`.

## 3. Cambiar los datos

Todo el contenido está en la carpeta `data/`:

- `data/actividades.json`: las actividades (nombre, categoría, lugar, horario, costo, institución, descripción).
- `data/preguntas.json`: preguntas frecuentes.

Podés editarlos a mano, o regenerarlos desde la web de NEXAR para que queden iguales. Para eso tené el repo `NEXAR2.0` clonado **al lado** de este (en la misma carpeta) y corré:

```bash
node --experimental-strip-types scripts/actualizar_datos.mts
```

(Necesita Node 22 o más nuevo.) Después reiniciá el bot.

El link a la web y el mail de contacto se cambian en `.env` (`SITE_URL` y `EMAIL_CONTACTO`).

## 4. Dejarlo prendido 24/7 en Render (gratis)

El bot se sube a [Render](https://render.com) con el plan gratis. Ahí corre en modo *webhook*: Telegram le avisa al servidor cada vez que alguien escribe. El plan gratis se duerme si pasan 15 minutos sin mensajes, y el primer mensaje después de eso lo despierta: **esa primera respuesta puede tardar alrededor de un minuto**; las siguientes son inmediatas. (Si eso molesta, el plan pago de Render no se duerme.)

1. Entrá a [render.com](https://render.com) y creá una cuenta con **Sign in with GitHub**.
2. Arriba a la derecha: **New → Blueprint**.
3. Conectá tu GitHub si te lo pide y elegí el repo **telegramastur**. Render lee el archivo `render.yaml` y arma todo solo.
4. Te va a pedir **TELEGRAM_TOKEN**: pegá el token de BotFather. Tocá **Deploy Blueprint** (o **Apply**).
5. Esperá a que el servicio diga **Live** (unos minutos). En **Logs** tiene que aparecer `Bot de NEXAR en modo webhook con 56 actividades`.
6. Abrí el bot en Telegram y escribile. Listo.

**Importante:** cuando el bot ya está en Render, **no lo corras también en tu compu**. Al prenderlo en la compu, Telegram deja de mandarle los mensajes a Render. Si te pasa, en Render tocá **Manual Deploy → Restart service** y vuelve a quedar bien.

**Para actualizar el bot** (cambiar actividades, textos, etc.): hacé el cambio, subilo a GitHub (`git push`) y Render lo vuelve a publicar solo.

El link a la web y el mail se cambian en Render, en **Environment** (`SITE_URL` y `EMAIL_CONTACTO`).
