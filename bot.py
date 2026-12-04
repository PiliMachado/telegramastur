"""Bot de Telegram de NEXAR (Fundación Astur).

Ayuda a encontrar actividades para personas mayores en Montevideo
y responde preguntas frecuentes. Los datos están en la carpeta data/.
"""

import hashlib
import html
import json
import logging
import os
import re
import unicodedata
from pathlib import Path

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.constants import ParseMode
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

logging.basicConfig(format="%(asctime)s %(levelname)s %(message)s", level=logging.INFO)
logging.getLogger("httpx").setLevel(logging.WARNING)
log = logging.getLogger("nexar-bot")

DATA = Path(__file__).parent / "data"
ACTIVIDADES = json.loads((DATA / "actividades.json").read_text(encoding="utf-8"))
PREGUNTAS = json.loads((DATA / "preguntas.json").read_text(encoding="utf-8"))
POR_ID = {a["id"]: a for a in ACTIVIDADES}

SITE_URL = os.environ.get("SITE_URL", "https://snow-say-06066295.figma.site")
EMAIL_CONTACTO = os.environ.get("EMAIL_CONTACTO", "contacto@astur.org.uy")
POR_PAGINA = 6

CATEGORIAS = sorted({a["categoria"] for a in ACTIVIDADES})
INSTITUCIONES = sorted({a["institucion"] for a in ACTIVIDADES})
COSTOS = {
    "g": "🆓 Gratis",
    "p": "💲 Con costo",
    "c": "📞 A consultar",
}
DIAS = [
    ("Lunes", r"\blun(es)?\b"),
    ("Martes", r"\bmar(tes)?\b"),
    ("Miércoles", r"\bmie(rcoles)?\b"),
    ("Jueves", r"\bjue(ves)?\b"),
    ("Viernes", r"\bvie(rnes)?\b"),
    ("Sábados", r"\bsab(ados?)?\b"),
    ("Domingos", r"\bdom(ingos?)?\b"),
]


# ---------- utilidades ----------

def sin_tildes(texto: str) -> str:
    texto = unicodedata.normalize("NFD", texto.lower())
    return "".join(c for c in texto if unicodedata.category(c) != "Mn")


def tipo_costo(actividad: dict) -> str:
    costo = actividad["costo"].lower()
    if "gratis" in costo:
        return "g"
    if "consultar" in costo:
        return "c"
    return "p"


def filtrar(clave: str, context: ContextTypes.DEFAULT_TYPE) -> tuple[str, list[dict]]:
    """Devuelve (título, actividades) según la clave de la lista.

    Claves: c<n> categoría · i<n> institución · k<g|p|c> costo · d<n> día · s búsqueda.
    """
    tipo, valor = clave[0], clave[1:]
    if tipo == "c":
        categoria = CATEGORIAS[int(valor)]
        return categoria, [a for a in ACTIVIDADES if a["categoria"] == categoria]
    if tipo == "i":
        institucion = INSTITUCIONES[int(valor)]
        return institucion, [a for a in ACTIVIDADES if a["institucion"] == institucion]
    if tipo == "k":
        return COSTOS[valor], [a for a in ACTIVIDADES if tipo_costo(a) == valor]
    if tipo == "d":
        nombre, patron = DIAS[int(valor)]
        return f"Los {nombre.lower()}", [
            a for a in ACTIVIDADES if re.search(patron, sin_tildes(a["horario"]))
        ]
    if tipo == "s":
        texto = context.user_data.get("busqueda", "")
        return f"«{texto}»", buscar(texto)
    return "Actividades", []


def buscar(texto: str) -> list[dict]:
    palabras = [
        p for p in re.findall(r"\w+", sin_tildes(texto))
        if len(p) > 2 and p not in PALABRAS_IGNORADAS
    ]
    if not palabras:
        return []
    # Raíz aproximada para que "tecnología" encuentre "Tecnológicas"
    palabras = [p[: max(4, len(p) - 3)] for p in palabras]
    puntajes = []
    for a in ACTIVIDADES:
        campos = sin_tildes(
            " ".join([a["nombre"], a["categoria"], a["lugar"], a["institucion"], a["horario"]])
        )
        puntaje = sum(p in campos for p in palabras)
        if puntaje:
            puntajes.append((puntaje, a))
    puntajes.sort(key=lambda x: -x[0])
    return [a for _, a in puntajes]


PALABRAS_IGNORADAS = {
    "clase", "clases", "curso", "cursos", "taller", "talleres", "actividad", "actividades",
    "quiero", "busco", "hay", "algo", "para", "los", "las", "una", "uno", "con", "del",
    "que", "donde", "aprender", "hacer", "zona", "barrio", "cerca",
}


def ficha(a: dict) -> str:
    e = html.escape
    lineas = [
        f"<b>{e(a['nombre'])}</b>",
        f"<i>{e(a['categoria'])}</i>",
        "",
        f"📍 {e(a['lugar'])}",
        f"🗓 {e(a['horario'])}",
        f"💲 {e(a['costo'])}",
        f"🏛 {e(a['institucion'])}" + (" ✅ Verificada" if a["verificada"] else ""),
    ]
    if a["descripcion"]:
        lineas += ["", e(a["descripcion"])]
    lineas += ["", "Para anotarte o confirmar vacantes, contactá a la institución desde la web de NEXAR."]
    return "\n".join(lineas)


# ---------- teclados ----------

def boton_menu() -> list[InlineKeyboardButton]:
    return [InlineKeyboardButton("🏠 Menú principal", callback_data="m")]


def teclado_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🔎 Buscar actividades", callback_data="b")],
        [InlineKeyboardButton("🏛 Instituciones", callback_data="ins")],
        [InlineKeyboardButton("❓ Preguntas frecuentes", callback_data="faq")],
        [InlineKeyboardButton("💬 Contacto y ayuda", callback_data="con")],
        [InlineKeyboardButton("🌐 Ir a la web de NEXAR", url=SITE_URL)],
    ])


def teclado_buscar() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("📚 Por tipo de actividad", callback_data="bc")],
        [InlineKeyboardButton("🗓 Por día de la semana", callback_data="bd")],
        [InlineKeyboardButton("💲 Por costo", callback_data="bk")],
        [InlineKeyboardButton("✍️ Escribir lo que busco", callback_data="bt")],
        boton_menu(),
    ])


def teclado_lista(clave: str, actividades: list[dict], pagina: int) -> InlineKeyboardMarkup:
    inicio = pagina * POR_PAGINA
    filas = [
        [InlineKeyboardButton(a["nombre"], callback_data=f"a:{a['id']}:{clave}:{pagina}")]
        for a in actividades[inicio:inicio + POR_PAGINA]
    ]
    nav = []
    if pagina > 0:
        nav.append(InlineKeyboardButton("⬅️ Anteriores", callback_data=f"l:{clave}:{pagina - 1}"))
    if inicio + POR_PAGINA < len(actividades):
        nav.append(InlineKeyboardButton("Más ➡️", callback_data=f"l:{clave}:{pagina + 1}"))
    if nav:
        filas.append(nav)
    filas.append([InlineKeyboardButton("🔎 Nueva búsqueda", callback_data="b")])
    filas.append(boton_menu())
    return InlineKeyboardMarkup(filas)


# ---------- pantallas ----------

BIENVENIDA = (
    "¡Hola! 👋 Soy el asistente de <b>NEXAR</b>, de Fundación Astur.\n\n"
    "Te ayudo a encontrar talleres, cursos y actividades en Montevideo "
    "para aprender, moverte y conocer gente.\n\n"
    "Elegí una opción o escribime directamente lo que buscás "
    "(por ejemplo: <i>yoga</i>, <i>idiomas</i> o <i>tango</i>)."
)


async def editar(update: Update, texto: str, teclado: InlineKeyboardMarkup) -> None:
    await update.callback_query.edit_message_text(
        texto, parse_mode=ParseMode.HTML, reply_markup=teclado, disable_web_page_preview=True
    )


async def mostrar_lista(update: Update, context: ContextTypes.DEFAULT_TYPE, clave: str, pagina: int, editar_msj: bool = True) -> None:
    titulo, actividades = filtrar(clave, context)
    if not actividades:
        texto = f"No encontré actividades para {html.escape(titulo)} 😕\nProbá con otra búsqueda."
        teclado = InlineKeyboardMarkup([[InlineKeyboardButton("🔎 Buscar de otra forma", callback_data="b")], boton_menu()])
    else:
        total_paginas = (len(actividades) - 1) // POR_PAGINA + 1
        texto = f"<b>{html.escape(titulo)}</b>\nEncontré {len(actividades)} actividad{'es' if len(actividades) != 1 else ''}."
        if total_paginas > 1:
            texto += f" (página {pagina + 1} de {total_paginas})"
        texto += "\nTocá una para ver los detalles:"
        teclado = teclado_lista(clave, actividades, pagina)
    if editar_msj:
        await editar(update, texto, teclado)
    else:
        await update.message.reply_text(texto, parse_mode=ParseMode.HTML, reply_markup=teclado)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    context.user_data.pop("esperando_texto", None)
    await update.message.reply_text(BIENVENIDA, parse_mode=ParseMode.HTML, reply_markup=teclado_menu())


async def ayuda(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        "Podés usar los botones del menú o escribirme una palabra, "
        "como <i>pintura</i>, <i>gratis</i> o <i>Pocitos</i>.\n\n"
        "Comandos: /start (menú) · /preguntas · /contacto",
        parse_mode=ParseMode.HTML,
    )


async def preguntas_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text("❓ <b>Preguntas frecuentes</b>", parse_mode=ParseMode.HTML, reply_markup=teclado_faq())


async def contacto_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(texto_contacto(), parse_mode=ParseMode.HTML, reply_markup=InlineKeyboardMarkup([boton_menu()]))


def teclado_faq() -> InlineKeyboardMarkup:
    filas = [[InlineKeyboardButton(p["pregunta"], callback_data=f"f:{i}")] for i, p in enumerate(PREGUNTAS)]
    filas.append(boton_menu())
    return InlineKeyboardMarkup(filas)


def texto_contacto() -> str:
    return (
        "💬 <b>Contacto y ayuda</b>\n\n"
        f"Escribinos a {html.escape(EMAIL_CONTACTO)} y te respondemos a la brevedad.\n\n"
        "📍 Fundación Astur · Montevideo, Uruguay\n\n"
        "¿Tu organización ofrece actividades? Podés sumarla al directorio desde la web."
    )


async def botones(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    data = query.data
    context.user_data.pop("esperando_texto", None)

    if data == "m":
        await editar(update, BIENVENIDA, teclado_menu())
    elif data == "b":
        await editar(update, "🔎 <b>¿Cómo querés buscar?</b>", teclado_buscar())
    elif data == "bc":
        filas = [[InlineKeyboardButton(c, callback_data=f"l:c{i}:0")] for i, c in enumerate(CATEGORIAS)]
        await editar(update, "📚 <b>Elegí un tipo de actividad</b>", InlineKeyboardMarkup(filas + [boton_menu()]))
    elif data == "bd":
        filas = [
            [InlineKeyboardButton(d, callback_data=f"l:d{i}:0")]
            for i, (d, patron) in enumerate(DIAS)
            if any(re.search(patron, sin_tildes(a["horario"])) for a in ACTIVIDADES)
        ]
        await editar(update, "🗓 <b>¿Qué día te queda bien?</b>", InlineKeyboardMarkup(filas + [boton_menu()]))
    elif data == "bk":
        filas = [[InlineKeyboardButton(t, callback_data=f"l:k{k}:0")] for k, t in COSTOS.items()]
        await editar(update, "💲 <b>Elegí el costo</b>", InlineKeyboardMarkup(filas + [boton_menu()]))
    elif data == "bt":
        context.user_data["esperando_texto"] = True
        await editar(
            update,
            "✍️ Escribime lo que buscás: una actividad, un barrio o un tema.\n"
            "Por ejemplo: <i>tejido</i>, <i>inglés</i> o <i>Cordón</i>.",
            InlineKeyboardMarkup([boton_menu()]),
        )
    elif data == "ins":
        filas = [[InlineKeyboardButton(n, callback_data=f"l:i{i}:0")] for i, n in enumerate(INSTITUCIONES)]
        await editar(update, "🏛 <b>Instituciones en NEXAR</b>\nElegí una para ver sus actividades:", InlineKeyboardMarkup(filas + [boton_menu()]))
    elif data == "faq":
        await editar(update, "❓ <b>Preguntas frecuentes</b>", teclado_faq())
    elif data.startswith("f:"):
        p = PREGUNTAS[int(data[2:])]
        await editar(
            update,
            f"<b>{html.escape(p['pregunta'])}</b>\n\n{html.escape(p['respuesta'])}",
            InlineKeyboardMarkup([[InlineKeyboardButton("⬅️ Otras preguntas", callback_data="faq")], boton_menu()]),
        )
    elif data == "con":
        await editar(update, texto_contacto(), InlineKeyboardMarkup([[InlineKeyboardButton("🌐 Ir a la web", url=SITE_URL)], boton_menu()]))
    elif data.startswith("l:"):
        _, clave, pagina = data.split(":")
        await mostrar_lista(update, context, clave, int(pagina))
    elif data.startswith("a:"):
        _, act_id, clave, pagina = data.split(":")
        actividad = POR_ID.get(act_id)
        if not actividad:
            await editar(update, "Esa actividad ya no está disponible.", InlineKeyboardMarkup([boton_menu()]))
            return
        await editar(
            update,
            ficha(actividad),
            InlineKeyboardMarkup([
                [InlineKeyboardButton("🌐 Ver en NEXAR", url=SITE_URL)],
                [InlineKeyboardButton("⬅️ Volver a la lista", callback_data=f"l:{clave}:{pagina}")],
                boton_menu(),
            ]),
        )


async def texto_libre(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    texto = update.message.text.strip()
    saludos = {"hola", "buenas", "buen dia", "buenos dias", "buenas tardes", "buenas noches", "menu"}
    if sin_tildes(texto).strip("!¡?¿. ") in saludos:
        await start(update, context)
        return
    if "gratis" in sin_tildes(texto):
        await mostrar_lista(update, context, "kg", 0, editar_msj=False)
        return
    context.user_data.pop("esperando_texto", None)
    context.user_data["busqueda"] = texto[:40]
    await mostrar_lista(update, context, "s", 0, editar_msj=False)


async def error(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    log.error("Error manejando un mensaje", exc_info=context.error)


def main() -> None:
    token = os.environ.get("TELEGRAM_TOKEN")
    if not token:
        raise SystemExit("Falta TELEGRAM_TOKEN. Copiá .env.example a .env y pegá el token de BotFather.")
    builder = Application.builder().token(token)
    if os.environ.get("TELEGRAM_API_URL"):  # solo para pruebas
        builder = builder.base_url(os.environ["TELEGRAM_API_URL"])
    app = builder.build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("ayuda", ayuda))
    app.add_handler(CommandHandler("help", ayuda))
    app.add_handler(CommandHandler("preguntas", preguntas_cmd))
    app.add_handler(CommandHandler("contacto", contacto_cmd))
    app.add_handler(CallbackQueryHandler(botones))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, texto_libre))
    app.add_error_handler(error)
    # En Render se usa webhook: Telegram le avisa al servidor cada vez que llega un mensaje
    # (así el plan gratis, que se duerme sin tráfico, se despierta solo).
    # En la compu, sin URL pública, se usa polling.
    url_publica = os.environ.get("WEBHOOK_URL") or os.environ.get("RENDER_EXTERNAL_URL")
    if url_publica:
        ruta = "telegram"
        log.info("Bot de NEXAR en modo webhook con %d actividades.", len(ACTIVIDADES))
        app.run_webhook(
            listen="0.0.0.0",
            port=int(os.environ.get("PORT", "10000")),
            url_path=ruta,
            webhook_url=f"{url_publica.rstrip('/')}/{ruta}",
            # Clave para verificar que los avisos vienen de Telegram (derivada del token)
            secret_token=hashlib.sha256(token.encode()).hexdigest()[:48],
            allowed_updates=Update.ALL_TYPES,
        )
    else:
        log.info("Bot de NEXAR andando con %d actividades. Ctrl+C para frenar.", len(ACTIVIDADES))
        app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    try:
        from dotenv import load_dotenv
        load_dotenv()
    except ImportError:
        pass
    main()
