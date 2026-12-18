# Conectar dos cámaras Wi-Fi (con cable Ethernet de respaldo) a Vigía

Guía para dejar un local vigilado con **dos cámaras TP-Link Tapo C320WS**
conectadas a Vigía por RTSP. Las cámaras funcionan por Wi-Fi y, si la señal
resulta floja, se pasan a cable Ethernet sin reconfigurar nada en Vigía.

La configuración ya está escrita en [`config.comercio.yaml`](../config.comercio.yaml):
solo falta completar el archivo `.env` con el usuario, la clave y la IP de
cada cámara.

> **Estado de las pruebas (10/11/2026).** La conexión se probó de punta a punta
> con dos cámaras *simuladas* que hablan igual que una Tapo (RTSP en el puerto
> 554, `/stream1`, usuario y clave, H.264 de 2560×1440 a 15 fps). Con las
> cámaras reales todavía no se probó: los pasos de la app Tapo salen de la
> documentación de TP-Link. Detalle en la [sección 11](#11-cómo-se-probó).

## Índice

1. [Qué comprar](#1-qué-comprar)
2. [Dónde ponerlas](#2-dónde-ponerlas)
3. [Configurar cada cámara en la app Tapo](#3-configurar-cada-cámara-en-la-app-tapo)
4. [Crear la «Cuenta de cámara»](#4-crear-la-cuenta-de-cámara)
5. [Fijar la IP de cada cámara](#5-fijar-la-ip-de-cada-cámara)
6. [Probar la dirección RTSP](#6-probar-la-dirección-rtsp)
7. [Conectar las cámaras a Vigía](#7-conectar-las-cámaras-a-vigía)
8. [Ajustar Vigía al local](#8-ajustar-vigía-al-local)
9. [Pasar una cámara a cable Ethernet](#9-pasar-una-cámara-a-cable-ethernet)
10. [Si algo falla](#10-si-algo-falla)
11. [Cómo se probó](#11-cómo-se-probó)
12. [Otras marcas](#12-otras-marcas)

---

## 1. Qué comprar

| Cantidad | Qué | Para qué |
|---|---|---|
| 2 | **TP-Link Tapo C320WS** | Las cámaras |
| 2 | Tarjeta microSD de 64 o 128 GB, de las de «alta resistencia» | Grabación continua de respaldo dentro de cada cámara |
| 2 | Cable de red (Ethernet) Cat5e o Cat6, del largo de cada cámara al router | Respaldo si el Wi-Fi falla. Puedes comprarlos después |
| 0 o 1 | Switch de red común, si al router no le quedan bocas libres | Enchufar los cables |

Datos de la C320WS según TP-Link: Wi-Fi de 2,4 GHz **y** conexión por cable
Ethernet, 4 MP (2560×1440), 15 cuadros por segundo, video H.264, visión
nocturna infrarroja de hasta 30 m (y a color con sus focos), ranura microSD,
protección IP66 (sirve adentro y afuera) y adaptador de 9 V con cable de 3 m.

Por qué este modelo y no otro:

- **Tiene RTSP.** Es la forma en que Vigía lee el video. TP-Link la incluye en
  su lista de cámaras compatibles con RTSP/ONVIF.
- **Wi-Fi y cable.** Las Tapo de interior (C110, C200, C210) solo tienen
  Wi-Fi: si la señal es mala no hay plan B. La C320WS trae puerto Ethernet.
- **Lente fijo.** Las zonas se dibujan sobre la imagen. Una cámara que gira
  las deja corridas y dispara la alerta de «cámara movida».
- **Visión nocturna.** Con el local cerrado y a oscuras, sin infrarrojo la IA
  no ve a nadie.
- **Resolución de sobra.** Vigía reduce la imagen a 1280 px para analizarla,
  así que 4 MP alcanzan.

Dos aclaraciones para no llevarse sorpresas:

- **El cable Ethernet solo lleva datos.** No es PoE: cada cámara necesita su
  adaptador enchufado, con un tomacorriente a menos de 3 m.
- **Alternativa más barata:** la **Tapo C310** (3 MP). Tiene el mismo cuerpo,
  también Wi-Fi y Ethernet, y se conecta con los mismos pasos de esta guía.

No sirven para Vigía: las cámaras a batería (Tapo C410, C420, C425 y
similares), que no dan RTSP, ni las que solo funcionan con la nube del
fabricante (como Ring, Nest, Arlo, Blink o Xiaomi).

## 2. Dónde ponerlas

La configuración llama a las cámaras **Entrada y caja** (`entrada`) y **Salón
de ventas** (`salon`).

- **Altas y en una esquina**, a unos 2,5 m, inclinadas hacia abajo. Así
  abarcan más y nadie las tapa con la mano.
- **Entrada y caja:** que se vean la puerta y el mostrador. Evita apuntarla de
  frente a la vidriera: a contraluz las personas quedan como siluetas y se
  detectan peor. Mejor desde un costado o desde el fondo hacia la puerta.
- **Salón de ventas:** que se vean las estanterías y, si hay, la puerta del
  depósito.
- **Cerca del router**, o al menos sin muchas paredes en el medio. Antes de
  atornillar, prueba la señal con la cámara apoyada en el lugar.
- **Piensa por dónde pasaría el cable de red** si un día hace falta.

## 3. Configurar cada cámara en la app Tapo

Haz estos pasos con cada cámara, **siempre por Wi-Fi primero**, aunque después
pienses usar cable. Según TP-Link, una cámara configurada por Wi-Fi pasa a
cable con solo enchufarlo; en cambio, una configurada solo por cable tiene que
restablecerse de fábrica para volver al Wi-Fi.

1. Instala la app **Tapo** en el celular y crea tu cuenta de TP-Link.
2. Enchufa la cámara, toca **+** en la app, elige el modelo y sigue los pasos.
   Conéctala a la red Wi-Fi del local, que debe ser de **2,4 GHz** (la cámara
   no ve redes de 5 GHz) y con seguridad WPA o WPA2.
3. Ponle un nombre claro: «Entrada» y «Salón».
4. Si la app ofrece actualizar el firmware, acéptalo.
5. Coloca la microSD, formatéala desde la app y activa la **grabación
   continua**. Vigía solo guarda clips de las alertas; la tarjeta guarda todo
   el día, aunque la computadora esté apagada.
6. En la calidad de video elige **Mejor calidad**. En algunos modelos, la
   resolución que recibe Vigía depende de este ajuste.
7. Deja la visión nocturna en infrarrojo.

Tres cosas que **no** hay que activar:

- **Tapo Care** (ni su prueba gratis), si usas microSD. TP-Link avisa que de
  estas tres funciones solo andan dos a la vez: Tapo Care, grabación en
  microSD y RTSP. Con las dos primeras activas, el RTSP se apaga y Vigía se
  queda sin imagen.
- **Modo de privacidad.** Mientras está activo la cámara no transmite y Vigía
  la verá «sin señal».
- **Reenvío de puertos en el router** para ver la cámara desde afuera. El RTSP
  no está pensado para quedar expuesto a Internet.

## 4. Crear la «Cuenta de cámara»

Es un usuario y una clave propios de la cámara, distintos de tu cuenta de
TP-Link. Son los que usa Vigía para pedir el video.

1. En **Inicio**, toca la tarjeta de la cámara.
2. Toca el engranaje de arriba a la derecha: se abre **Configuración del
   dispositivo**.
3. Entra en **Configuración avanzada** y luego en **Cuenta de cámara**.
4. Lee el aviso, toca **Entender y aceptar el uso** y crea el usuario y la
   contraseña. Cada uno debe tener entre 6 y 32 caracteres.

Reglas para elegirlos:

- **El mismo usuario y la misma clave en las dos cámaras.** La configuración
  de Vigía usa un solo par para ambas.
- **Solo letras y números.** Sin `@ : / # ? %` ni espacios. Vigía pone la
  clave tal cual dentro de la dirección RTSP y esos símbolos la rompen. TP-Link
  también recomienda quitar los caracteres especiales cuando el video no abre.
- **Larga y distinta** de la clave de tu cuenta de TP-Link y de la del Wi-Fi.
  Por ejemplo, 16 caracteres al azar.

## 5. Fijar la IP de cada cámara

Vigía busca cada cámara por su dirección IP. Si el router le cambia la IP
(pasa después de un corte de luz), Vigía deja de encontrarla.

1. Averigua la IP y la MAC de cada cámara. Aparecen en la información del
   dispositivo dentro de la app Tapo, y también en la lista de equipos
   conectados del router.
2. Entra al router y busca la opción de **reserva de direcciones** (según la
   marca se llama «DHCP estático», «Address reservation» o «Asignación fija»).
3. Reserva una IP para cada cámara. Puedes dejar la que ya tiene.
4. Anota las dos IP. En los ejemplos de esta guía son `192.168.1.101`
   (entrada) y `192.168.1.102` (salón); las tuyas pueden empezar distinto.

## 6. Probar la dirección RTSP

Antes de tocar Vigía, comprueba que la cámara entrega video. La dirección
tiene esta forma:

```
rtsp://USUARIO:CLAVE@IP:554/stream1
```

Puedes abrirla de dos maneras:

- **VLC:** menú *Medio → Abrir ubicación de red*, pega la dirección y dale a
  *Reproducir*.
- **ffplay** (viene con FFmpeg):

```bash
ffplay -rtsp_transport tcp "rtsp://USUARIO:CLAVE@192.168.1.101:554/stream1"
```

Si ves la imagen de la cámara, está lista. Repite con la segunda. Si no abre,
cierra la vista en vivo de la app Tapo en los celulares y revisa la
[sección 10](#10-si-algo-falla).

Cada cámara ofrece dos transmisiones:

| Ruta | Imagen | Cuándo usarla |
|---|---|---|
| `/stream1` | Completa (2560×1440 en la C320WS) | La normal. Es la que usa `config.comercio.yaml` |
| `/stream2` | De baja resolución | Si la computadora va justa de procesador o el Wi-Fi es flojo |

## 7. Conectar las cámaras a Vigía

La computadora con Vigía debe estar **en la misma red** que las cámaras (no en
la red de invitados) y con el entorno de Python activado, como indica el
[README](../README.md#3-instalación).

**1. Crea el archivo `.env`** junto a `config.comercio.yaml`, a partir del
ejemplo:

```bash
copy .env.example .env
```

**2. Completa estas cuatro líneas** de `.env` con tus datos:

```
CAM_USUARIO=vigiacam
CAM_CLAVE=Qm7xT2pLw9RkD4vZ
CAM_ENTRADA_IP=192.168.1.101
CAM_SALON_IP=192.168.1.102
```

El archivo `.env` no se sube a Git. No pegues la clave en ningún otro archivo.

**3. Revisa la configuración:**

```bash
python -m vigia validar -c config.comercio.yaml
```

Debe mostrar las dos cámaras con tu usuario, la clave tapada y la IP:

```
Cámaras:
  • entrada «Entrada y caja»: rtsp://vigiacam:***@192.168.1.101:554/stream1
  • salon «Salón de ventas»: rtsp://vigiacam:***@192.168.1.102:554/stream1
```

Si aparece `rtsp://:@:554/stream1`, Vigía no encontró el `.env` o alguna
variable está mal escrita.

La advertencia sobre la zona `solo_personal` es normal: desaparece cuando la
dibujes (sección 8).

**4. Inicia Vigía:**

```bash
python -m vigia iniciar -c config.comercio.yaml --abrir
```

En unos segundos la consola debe decir:

```
Cámara Entrada y caja conectada (stream)
Cámara Salón de ventas conectada (stream)
```

y el panel (<http://localhost:8080>) debe mostrar las dos cámaras **en línea**
con su imagen.

## 8. Ajustar Vigía al local

### Modalidades y horario

`config.comercio.yaml` trae tres modalidades:

| Modalidad | Cuándo | Qué alerta |
|---|---|---|
| **Local abierto** (`abierto`) | En el horario de atención | Armas (crítica), caídas (alta), alguien que corre, peleas, local lleno (6 o más personas), bolsos olvidados y la zona `solo_personal` (media) |
| **Local cerrado** (`cerrado`) | El resto del tiempo | Cualquier persona a la vista (crítica), armas y sabotaje o pérdida de señal (crítica) |
| **Desarmado** (`desarmado`) | A mano, para trabajar adentro fuera de horario | Solo sabotaje de las cámaras |

El horario de ejemplo es **lunes a sábado de 08:45 a 20:15**. Cámbialo en
`modalidades.horario`, dentro de `config.comercio.yaml`:

- Empieza un rato antes de abrir y termina un rato después de cerrar. Si
  llegas con el local todavía «cerrado», tu propia entrada dispara la alerta.
- Si cierras al mediodía, usa los dos tramos que están comentados en el
  archivo.
- Si eliges **Desarmado** en el panel, queda fijo hasta que vuelvas a
  **Automático**.

### Zonas (panel → «Zonas y líneas»)

Se dibujan sobre la imagen real y se guardan solas en `config.comercio.yaml`.
Dibújalas sobre el piso: Vigía evalúa dónde están los pies de cada persona.

| Nombre de la zona | Dónde dibujarla | Para qué |
|---|---|---|
| `ignorar_vidriera` | Sobre el vidrio, si la cámara ve la vereda | Que la gente que pasa por afuera no dispare «Persona en el local cerrado» |
| `solo_personal` | Depósito, trastienda, detrás de una vitrina | Activa la alerta «Alguien en la zona de solo personal» con el local abierto |

Vigía no distingue al personal de los clientes: marca `solo_personal` solo
donde nadie debería pasar mientras atiendes. Cualquier zona cuyo nombre
empiece con `ignorar` descarta lo que se detecte adentro; sirve también para
tapar un maniquí o un afiche con personas.

### Avisos al celular

Con el local cerrado nadie escucha los pitidos de la computadora. Para recibir
la alerta con foto por **Telegram**:

1. Crea un bot con @BotFather y averigua tu `chat_id` con @userinfobot.
2. Escribe `TELEGRAM_TOKEN` y `TELEGRAM_CHAT_ID` en `.env`.
3. En `config.comercio.yaml`, cambia `telegram: activo: no` por `activo: si`.
4. Pruébalo:

```bash
python -m vigia probar-alerta -c config.comercio.yaml
```

### Bienvenida a los clientes

Con el local abierto, quien cruza la línea **«puerta»** hacia adentro escucha
una voz que dice «Bienvenido al Viejo Vizcacha» por los parlantes de la
computadora, y enseguida se abre la música de YouTube en **Brave**, en una
ventana aparte.

- Todo pasa en la computadora: la voz ya está grabada en
  `sonidos/bienvenida.wav` y Vigía solo la reproduce.
- **La línea se ajusta en el panel**, en «Zonas y líneas»: tiene que quedar
  sobre el umbral de la puerta, con la flecha apuntando hacia adentro. Quien
  sale no dispara la bienvenida.
- **Si alguien que sale recibe la bienvenida**, subí `margen` en la regla
  `bienvenida` (está en 0.05, o sea 5 % de la imagen). Pasa cuando la puerta
  queda pegada al borde: al salir, el recuadro de la persona se corta y vuelve
  un poco sobre la línea. Si al contrario alguien entra y no suena, bajalo.
- **Si entran varios juntos**, la voz suena una sola vez cada 20 segundos
  (`voz_cada_seg`).
- **La música no se duplica:** mientras su ventana siga abierta, no se abre
  otra. Si alguien la cierra, la próxima persona que entre la vuelve a abrir.
- **Volumen:** la voz suena al volumen de Windows; la música, al de
  `volumen_musica` (de 0 a 100, está en 25), que es el volumen del reproductor
  de YouTube en esa ventana. Así se puede tener la voz fuerte y la música baja.
- **Con el local cerrado no hay bienvenida:** la regla está solo en la
  modalidad «Local abierto». Fuera de horario, quien entra dispara la alerta.
- Cada bienvenida queda en el panel como alerta «baja» ya reconocida: sirve
  para contar visitas sin sumar pendientes.
- También la dispara el personal cuando entra desde la calle.

Se configura en `notificaciones.bienvenida` de `config.comercio.yaml`: el
audio (solo `.wav`), la dirección de la música y el navegador. Para apagarla,
pon `activo: no`.

### Dejarlo funcionando

- La computadora debe quedar **encendida y sin suspenderse**: desactiva la
  suspensión automática en la configuración de energía de Windows.
- Vigía todavía no arranca solo: después de un corte de luz hay que volver a
  iniciarlo con el comando de la sección 7.
- Para ver el panel desde el celular dentro del local, pon `web.host: 0.0.0.0`
  y define `web.usuario` y `web.clave`.

## 9. Pasar una cámara a cable Ethernet

Conviene hacerlo si la cámara se corta seguido (alertas de «Cámara sin señal»)
o la imagen llega a los saltos.

1. Conecta un cable de red entre el puerto Ethernet de la cámara y una boca
   libre del router o del switch. **Deja el adaptador de corriente enchufado.**
2. Espera un minuto. Si la cámara se configuró por Wi-Fi (sección 3), TP-Link
   indica que no hace falta nada más. Si no cambia sola, desenchufa y vuelve a
   enchufar la corriente de la cámara.
3. **Revisa la IP.** Por cable el router puede darle otra dirección. Mírala en
   la app Tapo o en el router.
4. Si cambió, reserva la IP nueva en el router (sección 5), corrige
   `CAM_ENTRADA_IP` o `CAM_SALON_IP` en `.env` y reinicia Vigía.
5. Comprueba con `python -m vigia validar -c config.comercio.yaml` y en el
   panel que la cámara vuelve a estar en línea.

En Vigía no hay que cambiar nada más: la dirección RTSP es la misma por Wi-Fi
o por cable.

Si más adelante quitas el cable, comprueba en la app que la cámara volvió al
Wi-Fi. Ese regreso no está confirmado en la documentación de TP-Link.

Si la cámara está a la intemperie, usa el sello impermeable que trae para la
ficha de red.

## 10. Si algo falla

| Lo que ves | Causa probable | Qué hacer |
|---|---|---|
| `validar` muestra `rtsp://:@:554/stream1` | Falta el `.env` o los nombres de las variables no coinciden | Crea `.env` junto a `config.comercio.yaml` con las cuatro variables `CAM_...` |
| Cámara «sin señal» y en la consola `401 Unauthorized` | Usuario o clave distintos de la «Cuenta de cámara» | Corrige `.env`. Si la clave tiene símbolos, vuelve a crearla solo con letras y números |
| Cámara «sin señal» y en la consola `Stream timeout triggered` | Vigía no llega a la cámara: IP equivocada, cámara apagada o computadora en otra red | Revisa la IP en la app o el router, y que la computadora no esté en la red de invitados |
| En la app Tapo se ve, pero por RTSP no | Tapo Care y microSD activos a la vez, modo de privacidad, o demasiados equipos mirando | Cancela Tapo Care, desactiva el modo de privacidad y cierra la app en los celulares |
| Nada de lo anterior | La cámara quedó trabada | Prueba con `/stream2` y reinicia la cámara, como sugiere TP-Link |
| Alertas de «Cámara sin señal» varias veces al día | Wi-Fi flojo | Acerca el router o pasa esa cámara a cable (sección 9) |
| La computadora va lenta o el video del panel se atrasa | Procesador al límite | Cambia `/stream1` por `/stream2` en `config.comercio.yaml`, o baja `fps_deteccion` a 3 |
| La imagen llega con menos resolución que 2560×1440 | Calidad de video baja en la app | Elige «Mejor calidad» en la app Tapo |
| «Persona en el local cerrado» por gente que pasa por la vereda | La cámara ve la calle por la vidriera | Dibuja la zona `ignorar_vidriera` (sección 8) |
| «Pérdida súbita de iluminación» al apagar las luces | La cámara tardó más de 3 s en pasar a infrarrojo | Es esperable al cerrar. Si molesta, en la regla `sabotaje` de esa modalidad agrega `detectar: [obstruida, desenfocada, movida, sin_senal]` |
| De noche no marca a las personas | Con infrarrojo el modelo duda más | Baja `deteccion.confianza` a 0.30 |
| La cámara dejó de verse después de un corte de luz | El router le cambió la IP | Reserva la IP (sección 5) |
| «Arma» detectada sobre una vitrina de cuchillos | El modelo ve los cuchillos en exhibición | Dibuja una zona `ignorar_...` sobre esa vitrina |

Cuando una cámara pierde la señal, Vigía reintenta sola cada pocos segundos y
avisa en cuanto vuelve. No hace falta reiniciar nada.

## 11. Cómo se probó

El 10/11/2026 se probó `config.comercio.yaml` contra dos cámaras simuladas:
un servidor RTSP que imita a una Tapo (puerto 554, rutas `/stream1` y
`/stream2`, autenticación con usuario y clave, H.264 por TCP y pista de
audio), una por cada IP. Equipo: Intel Core i5-11300H de 8 hilos, sin GPU.

| Prueba | Resultado |
|---|---|
| Conexión con el usuario, la clave y las IP tomados de `.env` | Las dos cámaras en línea en 2 a 4 s, a 2560×1440 y 15 fps |
| Persona a la vista en modalidad «Local cerrado» | Alerta crítica «Persona en el local cerrado» en las dos, con captura y clip |
| Clave equivocada | «Sin señal», `401 Unauthorized` en la consola y reintento cada 3 s |
| Cámaras desenchufadas en plena marcha | «Sin señal» a los 3 s, alerta «Cámara sin señal» a los 10 s |
| Cámaras enchufadas otra vez | Reconexión sola en 6 a 9 s, sin reiniciar Vigía |

Uso del procesador con las dos cámaras:

| Situación | Procesador | Memoria |
|---|---|---|
| `/stream1` (2560×1440), local vacío | 23 % | 0,7 GB |
| `/stream1`, con personas a la vista todo el tiempo | 48 % | 0,7 GB |
| `/stream2` (640×360), con personas a la vista todo el tiempo | 35 % | 0,5 GB |

Con personas a la vista, Vigía analizó entre 7 y 9 cuadros por segundo de los
10 configurados.

**Lo que no se probó:** las cámaras reales. Faltan confirmar con el equipo en
la mano los menús de la app Tapo, el cambio de Wi-Fi a cable, la resolución
real de `/stream2` y cómo detecta el modelo de noche con infrarrojo.

## 12. Otras marcas

Para otra cámara con RTSP solo cambia el final de `fuente`:

| Marca | Imagen completa | Imagen chica |
|---|---|---|
| TP-Link Tapo | `/stream1` | `/stream2` |
| Hikvision | `/Streaming/Channels/101` | `/Streaming/Channels/102` |
| Dahua | `/cam/realmonitor?channel=1&subtype=0` | `/cam/realmonitor?channel=1&subtype=1` |
| Reolink | `/Preview_01_main` | `/Preview_01_sub` |

En las Reolink el RTSP suele venir apagado y se activa en los ajustes de red
de la cámara.

---

Fuentes: TP-Link, [cómo ver una cámara Tapo por RTSP/ONVIF](https://www.tp-link.com/es/support/faq/2680/);
TP-Link, [preguntas frecuentes sobre RTSP/ONVIF en cámaras Tapo](https://www.tp-link.com/cl/support/faq/4465);
TP-Link, [Tapo C320WS](https://www.tp-link.com/ar/products/details/tapo-c320ws.html) y
[Tapo C310](https://www.tp-link.com/ar/products/details/tapo-c310.html);
comunidad de TP-Link, [cambio entre Ethernet y Wi-Fi en la C320WS](https://community.tp-link.com/en/smart-home/forum/topic/597148);
Reolink, [cómo ver las cámaras por RTSP](https://support.reolink.com/hc/en-us/articles/360007010473-How-to-Set-up-Reolink-Cameras-via-RTSP/).
