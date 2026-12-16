# AlexAi

Asistente de voz para Windows 10 y 11 de 64 bits. Di **«Hola, Alex»** para activarlo y haz tu pregunta. AlexAi reconoce español en tu PC y puede controlar el televisor mediante Home Assistant.

## Instalar y probar

1. Instala **Python 3.12 de 64 bits** con el lanzador `py`. En la página de Python para Windows, busca el instalador de Windows de una versión 3.12 que tenga instalador, como 3.12.10. [Descargar Python para Windows](https://www.python.org/downloads/windows/)
2. Descarga este repositorio desde **Code → Download ZIP** y extrae la carpeta completa.
3. Haz doble clic en **Instalar.cmd**. Instala las dependencias en la carpeta del proyecto y descarga el modelo en español (38 MB). Esta parte requiere Internet.
4. Abre **Iniciar.cmd** y di «Hola, Alex, ¿qué hora es?». También puedes decir «Hola, Alex», esperar a que aparezca **Te escucho** y luego hacer tu pregunta. La respuesta aparece en pantalla y se lee en voz alta por defecto.

AlexAi escucha la frase de activación mientras la aplicación está abierta y el micrófono está activo. En **Pausar micrófono** puedes dejar de usar el micrófono y seguir escribiendo en la aplicación. Si falla el micrófono, busca **Micrófono** en la configuración de privacidad de Windows y permite el acceso a las aplicaciones de escritorio.

Si ya tienes AlexAi, cierra la ventana, copia los archivos nuevos a tu carpeta de AlexAi y vuelve a darle doble clic a **Iniciar.cmd**. Puedes conservar el entorno `.venv` y la carpeta `modelos` que ya instalaste.

## Conversación y voz natural

1. Crea una clave API en OpenAI y habilita la facturación en tu cuenta de la API. El uso de la API se factura por separado de ChatGPT. [Claves API](https://platform.openai.com/api-keys) · [Facturación](https://platform.openai.com/settings/organization/billing/overview)
2. Abre **Configurar IA** en AlexAi, pega la clave y pulsa **Guardar**. Marca **Guardar la clave en Windows** si quieres que AlexAi recuerde la clave al volver a abrirlo. Puedes borrar el campo y guardar para desactivar la función. Si ya configuraste la variable `OPENAI_API_KEY`, AlexAi la utiliza al iniciar.
3. Di «Hola, Alex, recomiéndame una película» para probar la conversación y la voz generada por IA. Las preguntas siguientes pueden continuar la conversación de esa sesión.

El reconocimiento de voz y la frase de activación se procesan en tu PC. Con la clave configurada, AlexAi envía a OpenAI el texto de las preguntas para conversar y el texto de las respuestas para generar la voz. Si la voz de OpenAI falla, AlexAi usa la voz de Windows. Puedes instalar una voz en español desde la configuración de idioma y voz de Windows.

## Conectar un televisor JVC

1. Ten **Home Assistant** funcionando en tu red. Puede estar en otra computadora, en un equipo dedicado o en una máquina virtual. Conecta la PC y el televisor a la misma red. [Instalación de Home Assistant](https://www.home-assistant.io/installation/)
2. Agrega el televisor a Home Assistant desde **Ajustes → Dispositivos y servicios → Añadir integración**. En un JVC con Google TV o Android TV, revisa Android TV Remote. En un JVC con Roku, revisa Roku. El modelo determina qué integración corresponde y qué acciones admite. [Android TV Remote](https://www.home-assistant.io/integrations/androidtv_remote/) · [Roku](https://www.home-assistant.io/integrations/roku/)
3. Prueba el volumen y el encendido desde Home Assistant. Copia el **ID de entidad** del televisor, como `media_player.tele_sala`. Si el encendido por red falla, revisa si el televisor puede mantener la conexión mientras está en espera.
4. En el perfil de usuario de Home Assistant, crea un **token de acceso de larga duración**. En AlexAi, abre **Configurar televisor**, escribe la dirección de Home Assistant, el ID de entidad y el token. Pulsa **Probar y guardar**. Si activas **Guardar el token en Windows**, AlexAi usa el Administrador de credenciales de Windows. [Tokens de Home Assistant](https://www.home-assistant.io/docs/authentication/#your-account-profile)
5. Di «Hola, Alex, sube el volumen» y confirma el resultado en la tele.

### Si la tele se controla por infrarrojos

Usa un emisor compatible, como el **BroadLink RM4 Mini**, y crea scripts de Home Assistant para los botones que quieras usar. Prueba cada script en Home Assistant. AlexAi puede usar esos scripts para encender, apagar y ajustar el volumen. [Integración BroadLink](https://www.home-assistant.io/integrations/broadlink/)

Agrega un objeto `scripts` a `%LOCALAPPDATA%\AlexAi\config.json` con los IDs **de tus scripts**. Puedes dejar el campo **ID del televisor** vacío en la aplicación si todas tus órdenes usan infrarrojo. Cierra AlexAi antes de editar el archivo y ábrelo de nuevo tras guardar. Ejemplo con las teclas que admite:

```json
{
  "url": "http://192.168.1.10:8123",
  "entity": "",
  "scripts": {
    "turn_on": "script.jvc_encender",
    "turn_off": "script.jvc_apagar",
    "volume_up": "script.jvc_subir",
    "volume_down": "script.jvc_bajar",
    "mute": "script.jvc_silenciar",
    "unmute": "script.jvc_activar_sonido"
  }
}
```

Si tu control tiene un único botón de encendido, el infrarrojo puede alternar el estado. En ese caso, asigna encendido y apagado solo si Home Assistant puede comprobar el estado real de la tele o tu control ofrece señales separadas.

## Órdenes

| Diga o escriba | Acción |
| --- | --- |
| «¿Qué hora es?» | Dice la hora de la PC |
| «Enciende la tele» / «Apaga la tele» | Envía la orden de encendido o apagado |
| «Sube el volumen» / «Baja el volumen» | Ajusta un paso de volumen |
| «Silencia la tele» / «Activa el sonido» | Activa o quita el silencio |
| «Apaga la tele en 30 minutos» | Programa el apagado |
| «Cancela el apagado» | Cancela el temporizador |
| «Ayuda» | Lee las órdenes disponibles |

Mantén AlexAi abierto y la PC despierta para que se cumpla el temporizador.

## Comprobar el código

```powershell
py -3.12 -m unittest discover -s tests
```
