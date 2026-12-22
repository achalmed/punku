---
tipo: changelog
estado: activo
---
# CHANGELOG — punku

## [Unreleased]

- **Escaneos del teléfono por revisar** (2026-12-21, Edison; Fase 13 de Qillqa, M2). La app de Android escanea un
  documento en papel y deja su PDF en `POST /api/entradas/escaneos/subir` (`punku/escaneos.py`, tabla nueva
  `escaneos_por_revisar`, que se crea sola al arrancar; los PDF, en `recibidos/.escaneos/`). Solo lo ve quien lo escaneó;
  la cuenta de invitado no escanea. La ventana de registro se abre con él (`?subir=1&escaneo=<id>`) y lo lee por el camino
  de cualquier archivo: ficha, duplicados y OCR. Repetir un envío no lo duplica, y lo ya registrado se reconoce. Sale al
  registrarse, al descartarlo o a los 30 días; caben 50 por persona. En Recibidos, una línea recuerda lo que espera, en
  cualquier equipo. «Escanear con el teléfono» sale solo si el anfitrión ofrece el servicio «telefono.escanear».

- **Fotografiar páginas** (2026-12-19, Edison; Fase 13 de Qillqa, M1 paso 1). En «Registrar documentos recibidos», junto a
  la zona de soltar, la cámara del celular toma una foto por página; las páginas se ordenan, se giran y se quitan, y al
  terminar se arman en el equipo como UN PDF (`escaneo.ts`, sin dependencias: cada foto, orientada y acotada a 2200 px,
  va tal cual como JPEG). Antes, tres fotos del mismo oficio entraban como un documento con dos anexos. El PDF sigue el
  camino de cualquier escaneo: el servidor lee su ficha y le pone el texto (OCR). En la computadora, el mismo botón une
  varias imágenes en un PDF.

- **El evento que ya pasó no vence ni avisa** (2026-12-16, Edison: «ese encuentro ya no se puede agendar, ya pasó […] no
  podemos llenar de mensajes el Telegram»). La madrugada siguiente a una invitación, la pasada la daba por vencida (su
  límite era el propio día del evento) y avisaba antes de que la Agenda la cerrara: siete avisos inútiles del 1 al 16 de
  diciembre. Ahora `plazos.situacion` calla ante el evento pasado, salvo que una persona lo haya reabierto a mano.

- **La ficha de «recibidos.v1» trae su número de registro** (2026-12-15): `registro` («REC-2026-00262»), para que
  Gestión documental nombre el recibido en la revisión antes de numerar («Este oficio parece responder a REC-…»).

- **La Mesa de Partes, con su composición propia** (2026-12-13, el lenguaje del Inicio de Qillqa). En Recibidos, la franja
  dice cuánto hay por atender y cuánto vencido; «Por atender» va en tinta con sus partes (nueva, en atención, vencidas)
  y las demás cifras son teselas que filtran la lista. «Por agendar» y «para conocimiento» filtran ahora sobre lo que
  sigue abierto (nueva y en atención), para que la cifra y las filas cuadren. Casos, Agendas y Analítica toman las
  mismas superficies y estados vacíos.

- **El recibido muestra todo lo suyo en los otros paneles** (2026-12-13): además del remitente en el Directorio, el
  documento con que se responde (o el oficio de la casa que contesta) en Gestión documental, su actividad en la Agenda
  y su tarea en Tareas, cada uno en el panel de su módulo.
- **El remitente del recibido se ve en el Directorio** (2026-12-13): en la vista dividida, al abrir un recibido, el
  panel del Directorio va a la ficha de su remitente, si está vinculado (`rutaDelRemitente` y `mostrarRelacionado` de
  `web/src/componentes/entradas/apoyo.ts`).
- **La cabecera de la ficha del recibido se recoge** (2026-12-13, Edison, con la ficha en un panel de la vista dividida:
  «abajo no me queda mucho espacio para revisar»). Una flecha junto a cerrar deja el asunto en un renglón y oculta las
  acciones, el aviso de Telegram y las versiones del PDF; la misma flecha los devuelve. Se recuerda en el aparato.
- **«Nuevas» son las que acaban de llegar** (2026-12-13, Edison: «¿cuándo un recibido deja de ser nueva? Está
  considerando muchos nuevos»). La cifra contaba el estado de fábrica, que solo cambia al asignar responsable, vincular
  la respuesta o mover el recibido: 314 de 334, la mitad con más de un mes. Ahora cuenta lo que nadie ha tomado **y**
  llegó en los últimos 7 días (`DIAS_NUEVA` y `desdeNuevas` de `web/src/componentes/entradas/apoyo.ts`), en la franja de
  Recibidos y en la tarjeta del Inicio; lo anterior sin tomar sigue en «por atender». El estado guardado no cambia.
- **Recibidos: el plazo de un vistazo, cifras que filtran y un tablero por estado** (2026-12-13).
  El plazo se lee igual en la lista, el tablero y la ficha («vence en 3 días», «venció hace 4 días») con una barra fina
  de lo consumido; el color aparece solo en lo vencido y lo que vence pronto. Sale de una función pura,
  `lecturaPlazo` (`web/src/componentes/entradas/plazo.ts`, con pruebas), y se pinta con `BarraPlazo` (`Plazo.tsx`).
  La franja de cifras gana el grupo «Ahora» (nuevas, en atención, vencidas, a mi cargo): cada cifra filtra la lista,
  se quita de un toque y cuenta con el mismo listado, así que cuadra con las filas (`FranjaCifras.tsx`); al tocar una
  cifra se quitan los demás filtros. «Lista | Tablero» abre el tablero de cuatro columnas (`TableroRecibidos.tsx`):
  una tarjeta se arrastra solo a los estados que le corresponden (`tablero.ts`, con pruebas), la columna de destino
  se marca y el aviso trae «Deshacer»; mientras queden documentos por cargar, la cuenta de cada columna lo dice con un «+»; con el dedo no hay arrastre, se mueve por el menú «Mover a». El título lleva
  su línea de contexto («N por atender · M vencidos»), que pasa a una franja fina cuando el panel es angosto (vista
  dividida, celular). La lista se relee cuando llega la lectura viva del servidor. Barrido del módulo: letras a la
  escala (13 y 14 px) y botones de texto con 24 px de alto.

- **Casos: la lista de fichas se recoge** (2026-12-13) para dejarle todo el ancho a la ficha abierta, con el asa y el
  riel comunes de Tiqsi; se recuerda en el equipo (`web/src/paginas/Casos.tsx`).

- **Notas adhesivas en el recibido** (2026-12-13). Un icono en la barra del recibido, con el número de notas, abre los
  apuntes pegados a él: de cada quien o compartidos, sin tocar el registro. Es la pieza común de Tiqsi
  (`@qillqa/tiqsi/adhesivas`) y las guarda el anfitrión; con la Mesa sola no aparece (`DetalleEntrada.tsx`).

- **Un recibido que concede la reunión pedida la lleva a la Agenda ya confirmada** (2026-12-11, Edison: «no es
  solicitud, es reunión confirmada a nuestro documento»). Si el recibido responde con seguridad a un documento del
  despacho y lo concede (respuesta «autoriza» o «confirma»; o sin tipo, cuando el nuestro pedía la reunión), la
  actividad va a la Agenda con `responde_a` y `confirma` (`registro.actividad_de_respuesta`): se confirma la que el
  documento dejó por confirmar o, si no hay ninguna, nace confirmada. La ventana lo dice antes de registrar («La
  entidad la confirma…»). Lo que niega, deriva o pide plazo sigue igual, por confirmar.
- **Recibidos: la lista y el visor se ocultan** (2026-12-11, Edison: «ocultar y mostrar secciones… en todos los módulos»): con un recibido abierto, la lista de la izquierda se
  recoge, y el visor de la derecha se oculta aparte (el PDF vuelve entonces a la ficha).
  Cada elección se recuerda en el equipo; la pieza común es `usePanelRecogido`, `BotonRecoger` y `PestanaPanel` de Tiqsi
  (`tiqsi/web/src/recoger.tsx`). Solo en escritorio.
- **Las listas se abren al lado y se arrastran entre paneles** (2026-12-11, Edison: «revise los demás módulos»). Los accesos que abren un recibido o un caso (resumen, analítica, «responde a», casos)
  declaran su destino con `data-ruta`: en la vista dividida de Qillqa se arrastran a otro panel y, con los paneles
  enlazados, se abren en el de al lado (el mecanismo, en `qillqa/frontend/src/entrePaneles.ts`).
- **Atrás ya no vuelve a abrir la ficha que se acaba de cerrar** (2026-12-09, al ensayar la Mini App de Telegram).
  La ficha de un recibido vive en la dirección (`?ver=32`), y cerrarla APILABA la dirección sin `ver` encima: quien
  llegaba por un enlace directo, que es lo que escribe el bot en cada «Abrir en Qillqa», la cerraba con Atrás y el
  siguiente Atrás la abría otra vez, sin fin. Dentro de Telegram ese botón es la forma de salir, así que no se salía
  nunca; en la web pasaba lo mismo con el Atrás del navegador tras cerrar con la X. Ahora abrir una ficha apila y
  cerrarla reemplaza (`apilaEntrada`, `web/src/componentes/entradas/historialFicha.ts`). Queda un Atrás que no
  cambia la pantalla cuando la ficha se abrió desde la lista: la ficha deja dos entradas, la suya y la del diálogo.
- **Las fichas de caso se buscan como los recibidos** (2026-12-09, Edison, repasando qué buscadores quedaban:
  «¿y de los demás módulos también?»). El de Fichas de caso era el más tosco de todos: metía TODO lo escrito dentro
  de un solo `%…%`, así que «mina apurimac» no hallaba nada si las dos palabras no estaban pegadas y en ese orden, y
  «mina» salía en «determinación». Ahora usa lo mismo que la bandeja: cada palabra por su cuenta (todas, en
  cualquier orden), por el PRINCIPIO de una palabra, sin tildes y con las formas equivalentes de `punku/siglas.yml`
  —la sigla, el nombre entero, el sinónimo, la raíz—, sobre el título, la clave, la entidad, el resumen y el lugar.
  El patrón de palabra pasó a `punku/busqueda.py` (`patron`), que es donde ya vivía lo puro, porque ahora lo usan
  los dos buscadores. Una ficha de caso es toda ficha, así que no necesita la cascada de ámbitos de la bandeja.

- **El buscador de recibidos compara por PALABRA, y mira primero la ficha** (2026-12-09, Edison, con la mejora del
  mismo día ya en producción: «pongo una palabra y muestra documentos que nada tienen que ver; por ejemplo con agua, o
  mina o minería muestra documentos que nada tienen que ver»). El buscador comparaba por FRAGMENTO (`LIKE '%mina%'`),
  y medido contra la base de producción —328 recibidos— el resultado era este:

  | se busca | antes | ahora, en la ficha |
  |---|---|---|
  | «agua»  |  76 | 14 |
  | «mina»  | 221 | 12 (con «minera», «minero» y «minería») |

  Dos de cada tres recibidos salían al buscar «mina», porque esas cuatro letras están dentro de «deter**mina**r» (165
  veces en el acervo), «deter**mina**ción» (137), «indeter**mina**do», «discri**mina**ción», «cul**mina**ción»,
  «ter**mina**l» y «preli**mina**r»; y «agua», dentro de «par**agua**s». Cuatro cambios, los cuatro probados
  (`tests/test_busqueda.py`) y ensayados contra los datos de verdad antes de publicar:
  - **Se compara con el PRINCIPIO DE UNA PALABRA, no con un fragmento suelto** (`_patron`, expresión regular `\m` de
    PostgreSQL). Sigue siendo prefijo, que es lo que permite buscar a medias: «manri» halla a Manrique, «ayacu» a
    Ayacucho y «ayac» al «Oficio 1117-2026-DP-OD-AYAC», porque tras un guion empieza otra palabra.
  - **Cuatro intentos en vez de tres, y el primero NO mira el texto del PDF**: (1) todas las palabras en la FICHA
    —asunto, remitente, número, resumen, lugar, anexos—; (2) todas, dejando que alguna la diga solo el texto del
    documento; (3) las que cada uno cumpla; (4) lo que se le parece. Un oficio sobre plazas asistenciales que en su
    página 6 dice «agua» no es un documento sobre el agua, y ahora solo aparece si no hay ninguno que lo sea. La nota
    de la lista lo dice: «Ninguna ficha dice "enfermeras": esto lo dice el texto del documento».
  - **Al buscar, el orden de partida es la relevancia** («Lo más parecido a lo buscado», que solo aparece en el menú
    mientras hay algo escrito). Hasta ahora el puntaje de relevancia existía pero NO ordenaba nada: el orden
    predeterminado era «Fecha del documento», un criterio explícito, y con un criterio explícito el puntaje no se
    aplicaba nunca. Quien elija otro orden durante una búsqueda lo conserva mientras dure.
  - **Manda la palabra entera**: 4 la palabra entera tal como se escribió, 3 entera una forma equivalente, 2 lo que
    solo empieza igual, 1 en cualquier otra parte. Lo enseñaron los datos: buscando «mina», el ministerio «MINAN»
    salía por delante de la pequeña minería. Un prefijo coincide por azar; un sinónimo del `siglas.yml` lo escribió
    alguien a propósito. Y ahí están ahora «mina / minera / minero / minería» y «docente / profesor / maestro».

- **El buscador de recibidos halla por sigla, por raíz de la palabra y por parecido** (2026-12-09, Edison, sobre el
  buscador de la bandeja: «no encuentra lo que se está buscando; el usuario busca solo con palabras clave, porque no
  se acuerda de muchos datos: busca con siglas, asunto, número o nombre incompletos y no logra ubicar el documento»).
  Exigir todas las palabras y aflojar a «las que más cumpla» (2026-12-03) no alcanzaba: comparaba el término LETRA POR
  LETRA, así que «MINEDU» no hallaba nunca al «Ministerio de Educación» y «Manrrique» no hallaba nada. Tres capas
  nuevas, las tres probadas (`tests/test_busqueda.py`, 18 pruebas):
  - **Cada término vale por sus formas equivalentes** (`punku/busqueda.py`, nuevo): su sigla o su nombre entero, sus
    sinónimos y su raíz. «MINEDU» busca también «ministerio de educacion» y al revés; «UGEL», «GORE», «PL», «CUI» y
    otras noventa siglas públicas están en `punku/siglas.yml`, que es donde se agrega la que falte —una línea, sin
    tocar código—. Basta UNA forma por término (o); entre términos se siguen exigiendo todos (y).
  - **El nombre de una sigla es UNA exigencia, no varias.** «gobierno regional de ayacucho» pide el gobierno regional
    junto, no «gobierno» en un sitio y «regional» en otro.
  - **La raíz halla la palabra escrita de otro modo.** «invitaciones» busca además «invit», que está en «invitación»,
    «invitamos» e «invitado»; «interculturales» halla «intercultural». Solo si la raíz queda con cinco letras o más:
    de «andes» no se saca «and», que estaría dentro de media lista.
  - **Y si no hay nada, lo que se PARECE** (tercer intento, `hay_parecido`): «Manrrique» trae a «Manrique Puelles» y
    «Lombardy» a «Lombardi». Se mide con trigramas de PostgreSQL (`pg_trgm`, que `punku/db.py` instala si la base lo
    permite y cuya falta no rompe nada) sobre lo que identifica al recibido —asunto, remitente, cargo, número de
    documento y nombre del archivo—, nunca sobre el texto entero del PDF, y solo con términos de cuatro letras o más.
  - **Lo que se le dice a quien busca se lee como se escribe.** Visto en pantalla: la nota mostraba «ministerio de
    educacion» sin tildes y, peor, «puell» o «fernand», que son las raíces del motor y a nadie le dicen nada. Ahora
    `siglas.yml` guarda los nombres con sus tildes («Ministerio de Educación»), se normalizan solo para comparar, y
    la nota omite las raíces. Fuera de la tabla quedan las siglas que son palabras corrientes («ANA» es la Autoridad
    Nacional del Agua y también media bandeja de remitentes; «UNI» está dentro de «universidad» y «comunidad»).
  - **La lista dice con cuál de los tres halló.** «También se buscó «ministerio de educacion».» cuando la sigla
    aportó; «Nada decía «manrrique»: esto se le parece.» cuando hubo que recurrir al parecido. El orden pone arriba lo
    que trae la palabra TAL COMO se escribió (3 puntos), luego lo que trae una forma equivalente (2) y luego el resto
    (1); si se halló por parecido, manda el parecido.


- **Juntar tres archivos en un recibido ya no borra lo que el prompt leyó de cada uno** (2026-12-08, Edison, con un
  envío de un oficio y dos informes: «cuando son documentos distintos el resultado del prompt aplica bien sus datos a
  cada doc, pero cuando es un documento con tres archivos los anexos no tienen datos»). El resultado listaba los tres
  como documentos distintos y cada uno quedaba con su ficha en SU fila; al tocar «Un documento con 3 archivos», la
  ficha del anexo se leía de otro sitio (`fichas_anexos`) y salían once líneas vacías —«Sin número», «Sin tipo», «Sin
  asunto»—. No era solo la pantalla: al registrar, el anexo viajaba con `ficha: {}` y lo leído se perdía.
  - Ahora la ficha de un archivo del envío sale de **lo que el prompt ya leyó de él**, esté donde esté: la suya manda
    y lo que falte sale de los campos de su fila y de su `ficha_extra` (a quién va, qué pide, las observaciones).
    Vale igual para «Pegar para este anexo», que ya no pisa lo leído antes. Lo vacío nunca viaja: no borra lo escrito
    a mano. La regla es pura y se prueba (`envio.ts::fichaDeLoLeido`, `web/pruebas/ordenEnvio.test.ts`).
  - **Y encabeza el que remite a los demás** (Edison: «este es el doc principal pero lo puso como anexo 2»). El orden
    de partida lo da `registro.puntaje_principal`, que puntúa por el NOMBRE del archivo antes de leer nada, y
    «Informe-1052-2022-EF-53.04-LPDerecho.pdf» ganaba por decir «informe», mientras el oficio llegaba de tercero con
    un nombre que no dice qué es. Al juntarlos se decide otra vez, ya con la CLASE que el prompt leyó de cada uno:
    oficio, carta o solicitud encabezan; informe, resolución o acta son lo remitido. Sin clase leída no se mueve nada
    y las flechas siguen mandando (`envio.ts::principalDelEnvio`).
- **El orden de partida mira el membrete, no solo el nombre del archivo** (2026-12-08, el mismo envío). El oficio de la
  confederación llegó como «DIPUTADO RAMOS TINEO, CÉSAR AUGUSTO.pdf» —el nombre del DESTINATARIO, que no dice qué
  es— y sacaba cero, mientras «Informe-1052-2022-EF-53.04-LPDerecho.pdf» ganaba +3 por decir «informe». Quedaba de
  anexo antes de que nadie pegara nada. Tres correcciones a `registro.puntaje_principal`:
  - **Lo que remite pesa más que lo remitido.** Oficio, carta, solicitud, memorando, invitación, citación y
    requerimiento valen 3; informe y escrito, 1. Antes valían lo mismo los nueve.
  - **El membrete cuenta.** Un documento dice su código en su primera plana: se lee en los primeros 400 caracteres y
    **manda el PRIMERO**, así que un informe que cita un oficio en su «Referencia» sigue siendo el informe —su propio
    código va antes— y un oficio llamado con el nombre de su destinatario ya no sale de cero.
  - **Las fórmulas de cortesía, también en plural.** Una confederación escribe «De nuestra mayor consideración» y «Le
    hacemos llegar nuestros saludos»; la regla solo conocía «de mi consideración» y «me dirijo a usted». Con eso el
    oficio pasa a 7 puntos y el informe a 6: encabeza desde que se suben los PDF, sin tocar las flechas. Sigue siendo
    el orden de PARTIDA; el resultado del prompt y la persona lo corrigen.

- **Descartar borra todo menos el nombre** (2026-12-07, Edison: «toma la mejor decisión»). Lo que CITA a un recibido le
  sobrevive: un evento de la Agenda ligado a uno eliminado dibujaba «entrada:268», su identificador interno. A los 30
  días la papelera lo descartaba de verdad y entonces ya no había a quién preguntar. Ahora `papelera.descartar` borra
  la carpeta, los anexos, las versiones y las columnas, y deja una fila mínima con el número del documento y el asunto.
  Lo que queda **no se lista ni se restaura**, y se nombra «(eliminado)», no «(en la papelera)»: de la papelera se
  vuelve y de esto no, y quien lea «en la papelera» irá a buscarlo allí.
  - Se eligió frente a las otras dos salidas que había sobre la mesa. «No descartar lo citado» le quita a la papelera
    su oficio, que es vaciarse. «Que cada vínculo guarde el nombre» obligaba a escribir en un camino de LECTURA —la
    Agenda resuelve esos nombres al listar—, a sincronizar la misma cadena en cada vínculo que cite al recibido, y a
    copiar los 55 existentes antes del 2 de enero. Ese reparo lo trajo la sesión de la Agenda y cambió la decisión:
    tres problemas nuevos para que un nombre sobreviva a un borrado, cuando bastaba con que el nombre no se borrara.
  - **Y desaparece la fecha límite.** El trabajo ocurre en el momento del descarte, cuando el nombre todavía se sabe,
    así que los 14 vínculos en riesgo se arreglan solos entre el 2 y el 6 de enero, sin pasada previa sobre los datos
    de producción. Retiene además menos que la otra salida: una fila corta por recibido, en vez de N copias repartidas.

- **Lo que está en la papelera vuelve a decir qué era** (2026-12-07, visto en la Agenda mientras se revisaba el lote
  con Edison). Un evento vinculado a un recibido que se había eliminado dibujaba **`entrada:268`** en crudo —el
  identificador interno, que no le dice nada a nadie y no lleva a ninguna parte— porque quien nombra preguntaba por
  el recibido y aquí no salía nada. La papelera sí guarda su etiqueta de registro, su asunto y sus datos, así que
  callar era fingir que no lo sabemos. De la papelera se VUELVE: mientras el recibido pueda restaurarse, quien lo
  cita merece leer qué es. Ahora el chip dice «Recibido: REC-2026-00265 — Citación a la Séptima Sesión… (en la
  papelera)», comprobado en pantalla.
  - La puerta es `contrato.fichas(ids, con_papelera=True)`, por donde pregunta «etiquetas.v1» de Qillqa. **Por
    omisión no sale**, que es el oficio de una papelera: lo eliminado no se cuela en una lista ni en una cuenta por
    descuido. Solo se abre para ponerle nombre a un vínculo que YA existe.
  - El primer intento fue el resolutor de referencias, y no sirvió: el chip no pasa por ahí. Se vio al desplegar y
    mirar la pantalla, no antes. `resolver_entrada` entra ahora por la misma puerta, para que haya un solo camino a
    la papelera y un solo formador de nombres.
  - Medido en la base: de 54 recibidos citados desde Tareas y Agenda, **14 estaban así**, todos eliminados el 3 de
    diciembre en una misma limpieza. Se descartan de verdad entre el 2 y el 6 de enero (`vaciar_viejos`, 30 días);
    qué hacer entonces está planteado y sin decidir.
  - **Y el nombre de un recibido se decide en un solo sitio**: la ficha lo trae ya puesto (`titulo`). Qillqa lo tenía
    escrito a mano en `etiquetas.py`, carácter por carácter igual que aquí, y el sufijo «(en la papelera)» nació hoy
    duplicado en los dos lados —la misma trampa, recién puesta—. El día que una copia cambiara, el mismo recibido se
    llamaría de dos maneras según desde dónde se mirara, que es el peor de los síntomas: nadie se entera. Qillqa
    conserva su versión a mano solo como respaldo para un Punku anterior a `titulo`.

- **Dos agujeros que salieron de revisar el lote a detalle** (2026-12-07, Edison: «revisar a detalle, por favor, y
  soluciona»). Ninguno se veía en pantalla; los dos se encontraron leyendo el camino completo de lo que se acaba de
  añadir, no la pantalla.
  - **Cerrar desde la ficha no se lo decía al remitente.** Las tres fases escriben el estado por `PUT /{id}`, y ese
    camino —a diferencia de los botones «Archivar» y «Reabrir», que nadie se salteaba antes— no tocaba el
    SEGUIMIENTO PÚBLICO de la mesa virtual ni borraba las fechas de cierre. Un trámite marcado «Atendido» seguía
    diciéndole «En revisión» al ciudadano que lo consulta, y uno devuelto a «Por atender» se quedaba con su fecha de
    archivo puesta, mintiendo a las cifras. Ahora `aplicar_cambio` hace lo mismo que aquellos botones, y hay una
    prueba que cae si se deshace.
  - **Un evento que se repite salía como «Falta agendar».** El indicativo de la agenda se apoyaba en la fecha, y un
    evento recurrente (o sin fin) no da fecha: el icono pedía agendar un recibido que YA estaba en la agenda. Lo que
    manda ahora es que el evento exista; sin fecha, el globo dice «En la agenda» a secas y lleva igual al evento.

- **«Por atender» contaba de más: 257 de 326** (2026-12-07, Edison: «estoy viendo que tenemos 257 por atender, ¿eso
  será verdad? Corroborar, por favor… es demasiado que tengamos esa cantidad»). Corroborado en la base: la cifra era
  exacta según la regla de entonces, pero la regla contaba cosas que nadie tiene que atender. De los 326 recibidos, 309
  seguían en «nueva» porque nada los sacaba de ahí.
  - **Lo que no hay que hacer deja de ser «nos toca»** (`atencion.nada_que_hacer`): lo marcado «para conocimiento»
    lo que el análisis anota sin acción del despacho, y lo que pide agendar y YA está en la agenda. Son las MISMAS
    tres razones por las que un plazo vencido no se avisa: hasta hoy solo las miraba el aviso de vencidos, así que la
    cifra y el aviso decían cosas distintas del mismo documento. Ahora es una sola regla, y «Requiere atención: Sí» de
    una persona sigue mandando sobre ella.
  - **Corrido y aplicado sobre los 327 recibidos, con respaldo previo de las cuatro columnas: «Por atender» pasó de
    257 a 199.** El desglose de los que SALEN de la cifra, 59 en total: 55 «Es para conocimiento», 2 «Ya está en la
    agenda» —los dos de la regla nueva— y 2 «El evento ya pasó», que es una regla anterior que nadie había vuelto a
    pasar. Otros 48 abiertos solo cambian de razón, 6 cerrados cambian sin efecto en la cifra, y **ninguno** pasa de
    «no» a «sí»: la regla solo quita. Repetida la simulación después de aplicar, 0 cambios: es idempotente. Queda un
    solo «para conocimiento» contando, y lo marcó una persona a mano —que es exactamente lo que debe pasar—.
  - **El número que se lee antes de aplicar el cambio masivo decía casi el doble.** `recalcular_todo --dry-run`
    contaba como «dejan de estar por atender» a todos los que terminan en «no», incluidos los que ya estaban en «no» y
    solo cambian de razón: sobre los 327 decía 107 donde eran 59. Un número que decide un cambio masivo no puede estar
    inflado, así que `atencion.resumen_de` dice cada cosa por su nombre —cuántos salen, cuántos entran, cuántos solo
    cambian de razón— y no las suma nunca. Es pura y tiene su prueba, comprobada por mutación.
    Esto lo encontró y lo arregló la sesión de la Agenda, al correr el recálculo que Edison le pidió; su código entró
    en el commit `167ef7e`, cuyo mensaje habla de otra cosa, porque un `git add -A` mío barrió su árbol de trabajo
    mientras ella estaba por commitearlo. En un repositorio con dos o tres sesiones escribiendo a la vez, se añade por
    ruta y nunca con `-A`.
  - **Tres fases en la ficha** (Edison: «debe haber una opción para marcar como atendido, por atender, o en atención;
    algo así también puede ser en tres fases»): **Por atender · En atención · Atendido**, siempre visibles, también
    cuando ya está cerrado. Lo que la regla no puede saber —se atendió por teléfono, en una reunión, con una gestión—
    lo dice aquí una persona; marcar por error se deshace volviendo a «Por atender».
  - **Y lo que ya tiene respuesta firmada se cierra solo** aunque nadie hubiera pulsado «En atención» antes
    (`entradas.py`, la pasada que vincula los documentos: cualquier estado abierto, no solo «en atención»).

- **La agenda y la tarea viven en su icono** (2026-12-07, Edison: «me dice que está en agenda y, cuando hago clic, me
  crea una nueva agenda; me debería llevar a esa agenda que existe… esa información debe ser como una notificación en
  el icono, no aparte en el cuadro, porque nadie va a leer»). La línea de texto «En la agenda el 11/12 · Sin tarea»
  desaparece y su contenido pasa a los dos iconos de la cabecera:
  - **un distintivo** que se ve de lejos: ámbar lo pendiente (falta agendar, tareas abiertas, con su número), verde la
    tarea hecha, el acento lo que ya está en la agenda;
  - **el globo** dice el estado entero al pasar el puntero, y dice también a dónde lleva tocarlo;
  - **tocar lleva a lo que existe** (`/agenda?abrir=…`, `/tareas?abrir=…`) y solo crea uno nuevo si no hay ninguno.
    Para eso `plazos.lo_vinculado` devuelve ahora el `id` del evento en pie y el de la primera tarea pendiente.

- **El aviso de Telegram de cada fila, con su avioncito y sin la barra encima** (2026-12-07, Edison: «la barra está
  tapando los puntos; ese punto puede tener comportamiento tipo WhatsApp, vistos de WhatsApp pero con logito de
  Telegram, que cambie de acuerdo a su estado»). El punto, el aro y la raya pasan a ser el avión de Telegram: apagado
  si el mensaje está en el grupo, **tachado** y en tinta si se quitó, y una raya si nunca salió (`tiqsi`). Y la marca
  deja de colgar fuera del relleno de la fila, donde caía justo en el carril de la barra de desplazamiento; la lista
  reserva ese carril (`scrollbarGutter: stable`), así que ya no se pisan.

- **El remitente, en una sola tarjeta llana** (2026-12-07, Edison: «esa información de arriba ponerla en el cuadro de
  abajo, incluso su opción de copiar, porque parecen duplicados cuando son dos partes; que sea una tarjeta llana»). El
  nombre, el cargo y la institución —con su botón de copiar— y la elección del cargo del Directorio eran dos cajas que
  repetían el mismo cargo, una vez suelto arriba y otra bajo el rótulo «Este documento». Ahora es una tarjeta con una
  sola rejilla: el cargo se lee una vez y debajo, solo cuando discrepan, los dos del Directorio con sus acciones.

- **«Enviar otro aviso», no «Volver a enviar»** (2026-12-07, Edison: «no se entiende: se va a volver a enviar uno nuevo
  o solo va a editar uno existente»). Sale un mensaje NUEVO al grupo y el anterior no se edita ni se borra; ahora lo
  dicen el rótulo, el globo y la primera línea de la ventana.

- **Y el prompt del envío completo declara lo que no alcanzó a leer** (prompt 13, 6.5.0): el paso 8 abre con el recuento
  del envío y, si un anexo quedó a medias, lo dice por su nombre de archivo en vez de entregar una ficha vacía sin
  explicación. La ficha de un anexo con la mitad del núcleo en blanco lo nota y ofrece «Pegar para este anexo».

- **Un anexo largo se completa pegando su propio resultado** (2026-12-07, Edison: «podemos tener una opción aquí de
  pegar prompt… para documentos específicos… cuando son demasiado extensos y no fueron leídas por completo y faltaron
  datos»). La ficha de cada anexo tiene **«Pegar para este anexo»**: una ventana donde se pega el resultado del prompt
  corrido sobre ESE archivo solo. Llena únicamente esa ficha; ni el documento principal ni los demás anexos se tocan.
  - Es **el mismo prompt de siempre**, el de recepción (`documento-recibido`), y la ventana lo dice y lo copia: lo
    único que cambia es sobre cuántos documentos se corre. No hay un «prompt específico» aparte que aprender.
  - `POST /api/entradas/pegar/anexo` lee el bloque con el puerto de pegado y devuelve la ficha del archivo. Lo pegado
    manda sobre lo que trajo la corrida del envío —que es justo lo que se viene a corregir—, y lo que el resultado no
    trae se queda como estaba, para no borrar lo que una persona ya escribió a mano.
  - Si el resultado nombra otro archivo, **avisa y aplica igual** (`entradas.parecen_el_mismo_archivo`): el prompt a
    veces llama al adjunto por su documento («Informe N° 0587-2025-EF») y no por su archivo, así que dudar no puede
    costar el pegado. Lo que no es el formato no se aplica y la ventana dice por qué.

- **La ficha de un anexo venía vacía porque el contrato no la pedía entera** (2026-12-07, Edison: «mira el resultado
  del prompt, no está siendo completo… debería dar toda la información»). No era que la IA leyera solo las primeras
  páginas: `ficha_anexo` del esquema `documento-recibido` declaraba **seis** claves y la pantalla muestra **quince**,
  así que quien firma, el cargo, la entidad, a quién va dirigido, la referencia, qué pide, el plazo y las
  observaciones del anexo se descartaban al validar. El esquema pasa a la **versión 17** con las quince (sin
  `categoria`: la categoría es la relación del ENVÍO con el despacho, y la de un anexo es ser anexo) y el prompt 13
  sube a **6.4.0** para entregarlas, leídas en el anexo mismo y nunca copiadas del principal.

- **La ficha ya no repite lo del aviso de Telegram** (2026-12-07): `avisos_chat` salió de la ficha y del modelo; quien
  lo dice es la línea de Telegram, que además sabe si la copia se quitó del grupo.

- **La ficha dice qué tiene este recibido en Telegram, y lo gobierna** (2026-12-07). En Telegram Desktop, al querer
  borrar UN aviso del bot, se marcó «Delete all from Qillqa»: la casilla de moderación que borra TODOS los mensajes del
  bot en TODOS los temas. Ese menú es de Telegram y no se puede cambiar, así que lo que Qillqa manda al grupo se
  gobierna desde aquí (decisión de Edison; nada de botones dentro de los mensajes de Telegram).
  - **Una línea tenue en la ficha** (`EstadoTelegram.tsx`, con sus reglas puras en `estadoTelegram.ts` y su prueba):
    en qué tema está el aviso y desde cuándo, cuántos anteriores hay, el envío programado si lo hay, o que no hay
    ninguno. Y qué fue de su copia en el grupo cuando el chat lo informa: «ya sin copia en Telegram» si se quitó, «no
    salió al grupo» si nunca salió; si el chat no sabe decirlo, no se afirma nada de la copia.
  - **Quitar de Telegram** (`POST /api/entradas/{id}/aviso/quitar`, `aviso.quitar_de_telegram`): saca del grupo la
    copia de ese aviso y NO TOCA NADA del recibido —el aviso sigue en el chat y el documento, igual—; se confirma
    antes y queda en la bitácora. Solo se quita un aviso DE ESE recibido (si no, 422): cualquier id sacaría del grupo
    la copia de un aviso ajeno.
  - **Volver a enviar** (2026-11-15) sale de la cabecera y vive en esa misma línea: una sola orientación por pantalla.
  - Lo hace el anfitrión por «redaccion.v1» (`telegram_gobernable`, `quitar_de_telegram`, y `avisos_de_recibido` con
    el estado de cada copia), como todo lo del chat. Cuando no hay copia que quitar, la acción se ve apagada con el
    motivo de ESE aviso («nunca salió al grupo») antes que con el general («el puente está apagado»); mientras el chat
    no sepa quitarla, con su motivo. Nunca da error.

- **La bandeja dice de cuáles se fue el mensaje del grupo** (2026-12-07, Edison: «un indicador sutil que diga, registro
  por registro, si tiene mensaje en Telegram y cuál, de manera que cuando se elimine el mensaje pueda saber de cuáles se
  eliminó»). Ese mismo día una secretaria quiso borrar UN aviso del bot desde Telegram Desktop y marcó «Delete all
  from …», la casilla de moderación que borra todos los mensajes del bot en todos los temas del grupo; después nadie
  supo qué recibidos se habían quedado sin su aviso. El dato estaba anotado desde noviembre y nunca había llegado a la
  pantalla.
  - **Una lectura por página, nunca una por fila**: `puertos.copias_telegram(entidades)` pide al chat
    («conversaciones.v1», que pasa a `aprovecha`) las copias de TODOS los recibidos de la página de una vez y las
    reparte por entidad (`entrada:<id>`); `GET /api/entradas` las devuelve en `copias_telegram` de cada ítem.
  - **«No se sabe» no es «no tiene»**: sin el chat, sin esa operación todavía o si falla, el puerto devuelve `None`, el
    campo NO viaja y la fila no pinta marca alguna. Con el chat, una lista vacía sí es una respuesta («nunca salió»).
    De esa distinción depende que la bandeja no afirme algo falso cuando el chat está apagado (`tests/test_copias_telegram.py`).
  - **La marca es de Tiqsi** (`MarcaCopiaTelegram` de `@qillqa/tiqsi/estilo`, lógica pura en `copiasTelegram.ts`), para
    que Gestión documental y Agenda la dibujen igual: un punto apagado si el mensaje está en el grupo, un ARO HUECO en
    tinta si lo tuvo y se quitó, una raya apagada si nunca salió. Ni pastillas, ni colores, ni emojis; qué dice cada
    signo, al pasar el ratón o al mantener el dedo.
  - **Fuera del flujo de la fila**, dentro del `pr` que ya reservaba: así queda alineada de fila en fila (se recorre la
    lista de un vistazo) y NINGUNA fila crece un renglón por llevarla. Probado el 2026-12-07 con los 53 recibidos de la
    instancia de prueba a 1440, 768 y 375 px: en el flujo apretaba lo de al lado («Respon der») y a 375 px el borde la
    cortaba, así que las palabras del rótulo quedaron para el detalle y para listas anchas (`palabras`).

- **«recibidos.v1» sabe corregir la ficha de un recibido con un resultado de prompt pegado** (2026-12-07, pedido de
  Edison a Qillqa: «actualizar la información de documentos recibidos con prompts para no eliminar un registro y
  subir de nuevo»). `actualizar_por_pegado(entrada_id, campos, usuario_id, pegado, de_donde)` guarda solo los campos
  que recibe por la misma puerta que usa la web al volver a pegar (`aplicar_cambio`, 2026-11-17) y anota en la nota
  del recibido y en la bitácora quién lo hizo, cuándo y qué datos cambiaron. Lo que el sistema asignó al recibir o lo
  que decide una persona por su propia puerta (`NO_DESDE_PEGADO`: el número de registro, la serie, el estado, el
  expediente, los vínculos, el responsable, la fecha de recepción, el canal) se **rechaza aunque el llamador lo
  mande**, sin escribir nada: Qillqa ya lo filtra y esta es la segunda línea. `buscar(…)` acepta además `registro`,
  para hallar un recibido por su número de la Mesa de Partes («REC-2026-00224»), que es como la persona lo nombra en
  el bloque. Quien decide y enseña el antes y el después es Qillqa (`app/servicios/pegado/actualizar.py` y
  `POST /api/pegar/corregir-recibido`); aquí solo está la escritura.

- **La lista dice qué toca y qué falta** (2026-12-07, Edison, sobre la pantalla de recibidos: «en este cuadro deben ser
  dos grupos creo, primero nuestras acciones o de nosotros, segundo las acciones de otro, para que sea más ordenado»;
  «aquí podemos agregar una sección que diga por agendar, para ver las que faltan agendar, y otro también para
  conocimiento, otro atendidos»; «aquí podemos filtrar por un rango de fecha»). La franja era una ristra de cifras sin
  orden: ahora se lee en dos grupos, **nos toca** (por atender, vencidos, demorados, por agendar, para conocimiento, por
  confirmar, atendidos) y **de otros** (respuestas, respuestas faltan), y suma las tres cifras que faltaban. Cada una
  sigue filtrando la lista; `por agendar` y `atendidos` traen filtros nuevos a `GET /api/entradas` (`sin_agendar`,
  `estado=atendidas`), y la lista acepta además `hasta`, que con `desde` arma el **rango de fechas** del botón nuevo
  (`RangoFechas.tsx`, con «Este mes», «Mes pasado» y «Este año»).
  - **Qué falta se ve sin abrir nada** (Edison: «si falta por agendar, un indicativo»; «un indicativo que me permita
    saber si ya está en Telegram o fue removido»; «que haya un indicativo que me haga entender que ya están en la agenda
    o en la tarea, para saber si ya está en agenda o todavía falta»). En la lista, el recibido que pide fecha y no la
    tiene se lee «falta agendar» en el color de aviso (`plazos.falta_agendar`, sobre lo que `al_dia` apunta en
    `ficha_extra.agenda_evento`: barato para cientos de filas). En la ficha, una línea bajo los botones dice lo que ya
    tiene —«En la agenda el 12/12/2026», «1 tarea pendiente», «Avisado el 05/12/2026»— preguntándolo EN VIVO
    (`plazos.lo_vinculado`, por «vinculos.v1», «agenda.v1» y «tareas.v1»), porque quien acaba de agendar mira ahora.
    Lo que no se pudo saber no se dice: sin Tareas y Agenda montada la línea calla, en vez de afirmar que falta.
    Sin aviso vigente en el chat se lee «Sin aviso en el chat»: la Mesa de Partes no guarda el envío, así que no
    distingue «nunca se envió» de «lo borraron», y dice lo único que es cierto.
  - **El detalle marca el tipo de remitente dudoso** (lo que faltaba del 2026-12-07): la ficha ya recibe
    `remitente_tipo_confianza` y `remitente_evidencia`, así que «Por confirmar» y la cita del membrete se leen también
    al revisar un recibido ya registrado, no solo al subirlo.

- **Registrar un recibido se lee, ya no se llena** (2026-12-07, Edison: «está demasiado abrumado, lleno de formularios,
  etc., que no permite trabajar, revisar correctamente los datos… lo único que hace es pegar prompt, subir archivo y
  registrar, y eso no está bien… de manera que permita revisar los datos correctos de cada PDF»). La pantalla estaba
  hecha para ESCRIBIR una ficha; el trabajo es REVISAR la que el prompt ya escribió. Cada dato es ahora una línea de
  texto que un toque vuelve su control (`web/src/componentes/entradas/FichaRevisable.tsx`), con «Por confirmar» arriba
  —y solo lo que reclama una decisión—, el PDF grande y quieto a la izquierda con una pestaña por archivo, y la ficha
  a la derecha. La misma gramática rige la subida y el detalle: `FormularioFicha` es uno solo.
  - **Quién envía se corrige** (Edison: «para Telegram sale la organización, pero arriba en las opciones no tengo para
    actualizar esa data, con el correcto; las opciones de arriba deberían mostrarme las opciones completas que entrega
    el resultado del prompt»). El aviso al chat y a Telegram nombra la entidad del membrete, el tipo de remitente y su
    sede; los tres viven en `ficha_extra` y solo el prompt los escribía, así que un oficio de una confederación salía
    como «Organización: Ministerio de Trabajo y Promoción del Empleo · Lima» —la entidad que el documento MENCIONA— sin
    dónde enmendarlo. Ahora abren la ficha en su grupo, con las listas del backend (`GET /api/entradas/tipologia` da
    `remitente.tipos` y `remitente.departamentos`), la cita del membrete bajo el tipo y «Por confirmar» si la IA lo
    propuso con poca confianza; elegirlo es confirmarlo, como la categoría. El `PUT` suma `remitente_institucion`, y
    vaciar cualquiera de los tres ahora lo BORRA (`remitente.del_pegado` no devuelve lo vacío: la clave no viajaba y el
    dato equivocado se quedaba).
  - **El anexo a la vista muestra lo suyo** (Edison: «cuando vaya eligiendo el PDF en el cuadro 1, la información del
    cuadro 2 me debería mostrar la información respectiva; en este caso solo me muestra info del documento principal»).
    Es la decisión que el detalle tomó el 2026-11-07 (`FichaArchivo`), ahora también antes de registrar: con un anexo en
    el visor, al lado va SU ficha —la que el prompt trae en `fichas_anexos`, en `FichaAnexo.tsx`— y no la del envío, que
    sigue a un toque. Lo de la recepción (canal, plazo, responsable, aviso) es del envío y así se dice.

- **El buscador halla lo que se busca** (2026-12-03, Edison: «este buscador no me parece eficiente, no encuentra lo que
  quiero; por ejemplo quiero frente de defensa del agua pero nada, no encuentra»). La búsqueda del 2026-11-13 exigía
  TODAS las palabras, «del» incluida, y solo miraba nueve campos de la ficha: un recibido del «Frente de Defensa de la
  Vida y el Agua» quedaba fuera por una preposición, y uno firmado por el frente en un ANEXO no salía nunca.
  - **Las palabras que no deciden nada no se exigen** (`entradas.VACIAS`): «de», «del», «la», «y»… se descartan
    mientras quede otra cosa que buscar, y la lista dice cuáles no exigió. «de» a secas sigue buscando «de».
  - **Lo entrecomillado viaja entero**: `"frente de defensa"` es un solo término, con sus espacios, para la frase exacta.
  - **Dónde se busca**: a los nueve campos se suman el nombre original, la nota, la señal del pedido, el tipo
    documental y el lugar (departamento, provincia, distrito) y, sobre todo, el NOMBRE, la DESCRIPCIÓN y el TEXTO de
    cada anexo —el membrete y la firma suelen estar ahí, no en el campo «remitente»—. Hasta diez términos (antes seis).
  - **Si nada cumple todo, no se calla**: se vuelve a buscar con lo que cada uno cumpla y se ordenan por cuántas
    palabras cumplen (`puntaje_de_busqueda`: 3 si está en lo que lo identifica, 1 en cualquier otra parte), con el
    aviso «Ninguno tiene todo lo buscado: primero los que más se acercan» en vez de una lista vacía.
  - **Con búsqueda y sin un orden elegido manda la relevancia**, no el plazo. `GET /api/entradas` trae `busqueda`
    ({modo, palabras, ignoradas}) y `web/src/componentes/entradas/busqueda.ts` la convierte en esa línea.

- **Lo que deja de servir caduca y se va solo** (2026-12-03, Edison: «las invitaciones, que se eliminen
  automáticamente; archivos de agendas y otros que no tiene relevancia mantener en Qillqa… sube una agenda con sus
  documentos, eso podemos mantener un tiempo prudente y luego que se elimine automáticamente… para no llenar de
  información nuestro Qillqa, para no ocupar espacio por gusto y solo mantener la información realmente importante»).
  `punku/caducidad.py`, puro salvo la pasada, decide QUÉ caduca, CUÁNDO y por qué, sin clasificar nada de nuevo: usa la
  semántica que ya existía en `punku/plazos.py` (`es_evento`, `fecha_evento`, `evento_pasado`, del 2026-11-25).
  - **Caducar no es borrar**: lo caduco va a la PAPELERA (`punku/papelera.py`), se restaura allí con su número, su
    huella y sus archivos, y a los 30 días la papelera lo descarta sola. Dos puertas, con aviso antes de cada una.
  - **Tres reglas**, con los días que fija el despacho en su `.env` (los elegidos el 2026-12-03, viendo la simulación
    sobre los 332 recibidos): «evento» (`CADUCIDAD_EVENTO_DIAS`, 7) desde el día del acto, no desde que llegó;
    «agenda» (`CADUCIDAD_AGENDA_DIAS`, 3) desde el día de la sesión; «masivo» (`CADUCIDAD_MASIVO_DIAS`, 14) desde la
    recepción, y solo para una distribución masiva de una familia que no sigue ningún asunto —una masiva de control,
    inversión, presupuesto o legislativo se sigue igual.
  - **Las anclas**: nada de la mesa de partes virtual caduca (su expediente es la constancia del remitente, por
    `papelera.por_que_no`), ni lo que tiene respuesta o responde a un documento propio, ni lo que está en atención,
    tiene responsable, lo tocó una persona (`origen_campos`), alimenta un caso, un análisis, una agenda de pedidos, un
    proyecto de ley o un enlace público, ni lo que se unió a otro recibido. La puerta de salida a mano es la etiqueta
    nueva **«Conservar»**: con ella puesta, ese recibido se queda. La pantalla dice por qué se queda cada uno, en vez
    de callarlo.
  - **La fecha de una agenda está en su título, y es la primera**: `fecha_evento` toma la MAYOR del asunto y del
    resumen, y el resumen de una agenda enumera los proyectos de la sesión con sus fechas (`REC-2026-00306`, «Agenda
    del Pleno — Martes 1 de diciembre de 2026», daba 2027-11-26 por un «26 de noviembre» sin año, que `fechas_en` manda
    al futuro ante la duda, y así no caducaba nunca). `_base_de_agenda` usa la primera fecha del asunto.
  - **Corre solo** una vez al día (`tareas` del manifiesto; se apaga con `CADUCIDAD_AUTOMATICA=false` y entonces solo
    mira y avisa) y de paso **descarta lo viejo de la papelera**, que hasta hoy solo se descartaba cuando alguien
    ABRÍA la papelera (`GET /papelera`): si nadie la abría, lo eliminado se quedaba para siempre. Una pasada nunca
    manda más de `TOPE_POR_VUELTA` = 25: si una regla se equivoca, se equivoca en veinticinco recuperables.
  - **Qué se ve y por dónde**: `GET /api/entradas/caducidad` (solo lee) y `POST /api/entradas/caducidad/aplicar` (solo
    quien administra), el panel «Qué deja de servir» al pie de «Análisis y cuadros», junto a «Almacenamiento»
    (`web/src/componentes/entradas/Caducidad.tsx`), y `caducidad` en «recibidos.v1» para «Datos y almacenamiento» de
    Qillqa. A mano: `python -m punku.caducidad [--aplicar] [--hoy AAAA-MM-DD] [--tope N]`, que SIMULA por omisión.
  - **Primera pasada sobre la Mesa de Partes del despacho** (2026-12-03): de 332 recibidos, 21 los alcanzaba la regla
    del evento, 5 los conservaba un ancla (responsable, ficha escrita a mano, caso, pedidos de agenda) y 9 caducaron
    (2.4 MB): dos citaciones al Pleno, una a comisión, cinco invitaciones a actos que ya pasaron y la cancelación de
    una mesa técnica. Los nueve están en la papelera hasta el 2027-01-02.
  - Pruebas en `tests/test_caducidad.py` (22), con los recibidos reales que descubrieron cada caso.

- **Pocos vencidos van cada uno por su cuenta; de cinco en adelante, juntos** (2026-12-03, Edison, por el diputado:
  «eso aplicaría solo cuando son 5 vencimientos a más acumulados; si son menos de 5 sería bueno que mande por separado
  con sus documentos adjuntos»). `avisar_vencidas` cuenta primero y después emite: cada «entrada.vencida» lleva ahora
  `aparte` («si» cuando en la pasada vencieron menos de `MINIMO_PARA_EL_RESUMEN` = 5), y el resumen «entrada.vencidas»
  solo se emite cuando van juntos. La campana y la bandeja no cambian: los hechos se emiten igual en los dos casos, lo
  que cambia es cuál regla de Qillqa publica. Pruebas en `tests/test_vencidos.py`.

- **El asunto de un recibido vencido viaja entero al aviso** (2026-12-03, Edison, por el diputado: «quiere esas
  notificaciones completas… parece que el asunto también está poniendo resumido»). `resumen_de_vencidas` recortaba el
  asunto en 200 caracteres antes de emitir «entrada.vencidas»; ahora va tal cual, como en «entrada.registrada», y quien
  escribe el aviso (Qillqa, `redaccion_chat.vencidos`) es el único que decide cuánto cabe en un mensaje de Telegram.
  Prueba en `tests/test_vencidos.py`.

- **Un envío es un recibido: lo que se sube junto no se parte en varias fichas** (2026-12-03, Edison: «no sé cuál haya
  sido el criterio de separar estos documentos en dos; la secretaria dice que subió como un solo conjunto; ya son varias
  veces, y en otro salieron más separaciones»). `REC-2026-00330` y `REC-2026-00331` eran el mismo trámite `2544426` del
  STD, registrados en el mismo segundo y salidos del MISMO pegado; `REC-2026-00310` y `REC-2026-00311`, el mismo trámite
  `2540341`. El criterio era el bloque `documentos:` del resultado del prompt (esquema v8), que se obedecía tal cual.
  Ahora, antes de obedecerlo, `punku/entradas.py` lo revisa contra los archivos del envío (`documentos_a_anexos`,
  `un_solo_tramite`, pruebas en `tests/test_un_envio_un_recibido.py`), con dos reglas de «los archivos que llegan juntos
  deben estar en un solo lugar»:
  - **Todos los archivos del envío llevan el mismo n.º de trámite del STD → el trámite es UN recibido**: ninguno de sus
    documentos se registra aparte, por más que el prompt los liste. Cada uno pasa a `fichas_anexos`, así que el anexo
    sigue diciendo qué documento es, y la ficha avisa por qué no se separó.
  - **Un documento sin archivo propio no es un recibido aparte**: viene dentro del PDF de otro, y la separación
    automática (`punku/separar.py`) lo saca como anexo al registrar.
  - **Arreglado el parecido de la descarga repetida**: el STD descarga los archivos de un trámite con el mismo nombre y
    el navegador le pone «(1)» al segundo; `indice_principal` los daba por parecidos, así que un documento se llevaba el
    archivo de su vecino y nacía la segunda ficha. Ahora casa primero el nombre tal cual, después el nombre sin ese
    sufijo, y un archivo ya tomado nunca lleva a otro (`reparto_de_documentos`).
  - En la subida, dos archivos del mismo trámite separados a mano («Documentos distintos») ya no se anuncian con un
    tranquilizador «No es un duplicado»: se avisa que son del mismo trámite y se ofrece **«Juntar en uno»**.
  - Lo que NO cambia: varios documentos que llegan en archivos propios de trámites distintos se siguen registrando cada
    uno con su ficha (el caso del esquema v8, 2026-11-03).

- **Cuánto ocupa lo que entró, para decidir qué comprimir** (2026-11-30, Edison: «que la mesa de partes me indique
  sutilmente el tamaño de todos los archivos que entraron a Qillqa; necesitamos revisar para comprimir»). El tamaño sale
  en la línea tenue de cada archivo de la ficha («Principal · PDF · 1.2 MB») y junto al rótulo «Archivos (4) · 8.6 MB»,
  sin columna nueva ni colores: el 2026-11-08 Edison pidió que esas filas fueran limpias. El diálogo del expediente dice
  cuánto va a pesar antes de armarlo. Y en «Análisis y cuadros», al pie, «Almacenamiento» mide a pedido todo lo recibido
  (`GET /api/entradas/almacenamiento`, `punku/almacenamiento.py`): el total, el desglose por año y por tipo de archivo,
  los envíos más pesados y **qué conviene comprimir** con su motivo y sus ejemplos (los originales intactos, los
  escaneos de más de 400 KB por página, las imágenes de más de 1 MB y lo que espera en la papelera). Solo LEE: pesa con
  `stat()`, no abre el contenido de ningún documento y no comprime, mueve ni borra nada; lo que sugiere lo decide una
  persona. Lo ofrece también «recibidos.v1» como `almacenamiento`, para «Datos y almacenamiento» de Qillqa.
  - **El peso que se muestra es el de disco, no el de la base.** `entradas.bytes` guarda el tamaño con que llegó el
    archivo y el OCR lo hace crecer, así que la ficha lo mide al abrirla (`api_entradas._pesar_en_disco`) y deja el de la
    base en `bytes_base`. Lo que una ficha nombra y no está en disco dice «falta en disco» y pesa 0: no se inventa.
  - **Arreglado**: tras el OCR solo el documento principal ponía su tamaño al día; el anexo al que el OCR también añade
    capa de texto se quedaba con el de antes (`punku/archivo.py`).
  - Un **enlace duro** (la norma que ya estaba en la biblioteca Calibre) no suma: son los mismos bytes del libro. Cada
    archivo se cuenta una vez, por su inodo. El peso se dice con el mismo texto en todas partes (`almacenamiento.peso`,
    que ahora usa también el cargo de la mesa virtual, y `web/src/componentes/peso.ts`).
  - Del **recorrido en el navegador** (la Mesa de Partes sola, con un oficio, un escaneo y una foto): el original de
    `.original/` son DOS cosas, el PDF de antes del OCR y el archivo que no llegó en PDF (`archivo.ruta_original`), así
    que se llama «Originales tal como llegaron» y se dice que no se vuelven a codificar, porque son la constancia de lo
    que llegó; el pie decía que no incluía lo que ninguna ficha nombra y sí lo incluye (por eso un envío pesa ahí más que
    en su ficha, que solo lista sus piezas); y con un solo archivo el rótulo ya no repite el peso de su propia fila.

- **Vencido es lo que venció de verdad** (2026-11-25, Edison: «99 vencidos»; de ellos, 92 con el plazo que puso la regla).
  `punku/plazos.py` decide, en un solo lugar, para la pantalla, la campana, el chat y los cuadros: la invitación o citación
  cuyo evento ya pasó deja de requerir atención (la fecha, de la Agenda o del documento; «Requiere atención: Sí» la reabre);
  la reunión o audiencia pedida sigue vencida hasta que una persona decida; lo que solo pasó un plazo sugerido es «demorado»
  (`?demoradas=1`), no vencido; un evento cuenta por su día. Lo propuesto en la Agenda ya no da por atendido un recibido.
  `resumen`, `estadisticas`, la lista y «recibidos.v1» traen demoradas, `plazo_limite` y `plazo_origen`. Se retiran
  `entradas.vencida` y `por_vencer`. No cambia el estado de ningún recibido ni avisa al remitente.

- **Lo de recibidos/ que ninguna fila nombra** (2026-11-23, «Datos y almacenamiento» de Qillqa). «recibidos.v1» suma
  `archivos_sin_ficha`: los archivos de la carpeta de recibidos que no nombra ninguna columna de ruta de Punku (por su
  nombre, así una tabla nueva entra sola) ni como original del OCR. Siempre con certeza «revisar»: solo lee.

- **Los vencidos, solo los que importan y en un resumen** (2026-11-23, Edison: 15 a 25 avisos de vencidos de golpe tapaban
  lo importante). `entradas.avisar_vencidas` avisa solo lo que vence de verdad (`atencion.vence_sin_respuesta`): no lo que es
  para conocimiento, ni lo que el análisis anota sin acción del despacho, ni lo que pedía agendar y ya tiene su actividad
  (por «vinculos.v1»). Cada vencido sigue con su aviso a la campana y su `entrada.vencida`; además sale UN evento
  `entrada.vencidas` por pasada con la lista (hasta 30), que Qillqa publica como un solo mensaje. En la ficha, un vencido
  dice cómo dejar de avisarlo: «Requiere atención: No».

- **Los recibidos, por año, mes y número** (2026-11-21, Edison: «verlos ordenados por año, mes y número de expediente»).
  La carpeta de un envío pasa de `recibidos/AAAA/<número>/` a `recibidos/AAAA/MM/<número>/`. El mes es el de la fecha de
  recepción de la ficha (sin ella, el del registro, en la hora del despacho); el año sigue siendo el del número. Cambiar la
  fecha de recepción muda la carpeta con `ordenar`. Lo ya registrado pasa con `python -m punku.archivo migrar`, que simula sin
  `--aplicar` y, al aplicar, respalda, pone al día las rutas de la base y deja `UNDO.sh`.

- **El principal de un envío es el documento que remite, y el resultado del prompt se busca en todos sus archivos**
  (2026-11-18, Edison: llegaron la matriz de aportes de EsSalud, una resolución, la Ley 32568 y el oficio que los remitía;
  la matriz quedó de principal por llegar primero y el resultado del prompt, que era del oficio, se rechazó como «de otro
  documento», con lo que los anexos quedaron sin describir). Al subir varios archivos juntos, el que se dirige a alguien
  (oficio, carta, solicitud, con su saludo y su «Atentamente») va primero y la norma, la matriz, el cuadro o el anexo
  después (`registro.puntaje_principal`, `web/.../envio.ts`). Al pegar, si el resultado no se lee en el principal pero sí
  en un anexo (`registro.archivo_del_resultado`: su número, su remitente o la mitad de su asunto), ese pasa a principal, el
  remitente y la firma se comprueban contra su texto y los demás reciben su descripción; solo se rechaza si no se lee en
  ninguno. Un principal escaneado sin texto no se busca en los demás.

- **La norma que llega como anexo se enlaza a la de la biblioteca Calibre** (2026-11-18, Edison, con un envío de EsSalud
  que traía la Ley 32568 de El Peruano y la Resolución Ministerial 179-2026-TR: «que busque en Calibre la ley adjunta y, si
  ya está, la enlace sin ocupar espacio»). Al analizar, `punku/normas.py` reconoce si el archivo ES una norma (su
  encabezado solo en su línea al comienzo, o en una página de El Peruano; el nombre del archivo lo confirma; un oficio que
  la cita no cuenta) y la busca en la biblioteca por «biblioteca.v1» (Qillqa; por la huella, el identificador `norma:` y el
  título). La fila del anexo dice «Ya está en la biblioteca: <título> (Calibre #N)» con una sola acción: el MISMO archivo se
  enlaza solo, la misma norma con otro archivo lo elige la persona (por omisión, la copia recibida). Al registrar, el anexo
  es un ENLACE DURO al PDF de Calibre (cero espacio, los mismos bytes; columna `entrada_archivos.calibre_id`); si la
  biblioteca está en otro disco no se enlaza y se dice por qué. Nada escribe dentro de lo enlazado: el OCR y la separación
  automática lo saltan, y lo que pone un PDF nuevo en el lugar de otro (`archivo.reemplazar`, usado por el OCR y por
  separar) lo hace con un nombre nuevo y un rename, nunca copiando encima. Sin la capacidad, todo sigue igual. Lo que no es
  norma no se busca. Ensayado en una instancia aislada con una biblioteca de ensayo (el enlace en disco, el mismo inodo y
  el caso «otro disco»).

- **Agendas de pedidos: lo que piden para el Presupuesto 2027 y lo que dicen de ello las autoridades** (2026-11-18, Edison:
  «un consolidado de todos los tipos de pedido relacionados al presupuesto público 2027 de todos los gremios u
  organizaciones… para luego contrastar con la oralización que están haciendo los ministros y altos funcionarios de
  organismos autónomos… que la Mesa de Partes pueda identificar ello con etiquetas, de manera que más adelante también nos
  pueda servir para otros casos similares»). Una AGENDA (`punku/agendas.py`, tablas `agendas`, `agenda_pedidos`,
  `agenda_cargas`, `agenda_pronunciamientos`) es un asunto público con su etiqueta, su año, su ventana, sus palabras y sus
  tipos de pedido; se crea desde la pantalla y la del Presupuesto del año nace sola con ocho tipos (remuneraciones,
  nombramiento, deuda social, presupuesto institucional, inversión, reglas de gasto, pensiones, transferencias). Al
  registrar, la regla reconoce lo que pide (palabra y verbo de pedir en el asunto, el año, el tipo documental del prompt,
  nunca una respuesta), lo clasifica, dice quién pide (sindicato, gremio, municipalidad, gobierno regional…) y le pone la
  etiqueta; lo que solo vio dentro del documento queda «por revisar». Una persona incluye, excluye con motivo o corrige los
  tipos, y la regla no vuelve a tocarlo; poner a mano la etiqueta lo hace entrar. «Cargar lo que dijo una autoridad» parte
  una transcripción (texto, SRT, VTT, acta con oradores, PDF o Word) en pronunciamientos con orador, minuto, tipos, postura
  (compromete, condiciona, descarta, menciona) y montos, que se revisan antes de guardar con su fuente APA 7. El contraste
  cruza cada pedido con lo que lo nombra (su entidad, su ley, su CUI) y su tema, por tipo y en la matriz autoridad × tipo,
  con su Excel. Nuevas fuentes del motor de consolidados: `agenda_pedidos` y `agenda_pronunciamientos`. Vista
  `/recibidos?vista=agendas`; API `/api/entradas/agendas/…` (`punku/api_agendas.py`). Con los 238 recibidos reales la regla
  reúne 42 pedidos y deja 6 por revisar.

- **Volver a pegar el resultado reemplaza la ficha, no la suma** (2026-11-17, Edison: «corrige tú el 224»). Al pegar el
  resultado bueno sobre el REC-2026-00224 se guardaron el remitente, el asunto y la ubicación nuevos, pero quedaron el plazo,
  la institución, las personas, quién envió el correo, los pedidos, las observaciones y dos leyes del resultado equivocado, y
  la nota sumó las líneas de los dos («Prioridad: media» y «Prioridad: baja»): la web solo guardaba los campos del
  formulario. Ahora `PUT /api/entradas/{id}` recibe `pegado` (lo que la lectura propone y no es del formulario) y lo
  REEMPLAZA: `ficha_extra` sin lo del pegado anterior (`registro.extra_repegado`; se quedan lo que la Mesa de Partes guarda
  por su cuenta, el aviso ajustado y lo que fijó una persona), los códigos de origen «pegado» y la ficha de cada anexo por su
  id (sin pisar lo de una persona). `/pegar` sobre una ficha registrada rehace la nota sin sus líneas viejas
  (`registro.nota_repegada`), vacía el plazo, la referencia, el n.º STD y la ubicación que el bloque ya no trae (nunca la
  fecha de recepción ni el canal) y suelta la persona y la entidad del directorio si el remitente es otro. Probado en la
  instancia aislada con una copia del 224 de antes: pegar dos veces lo mismo no cambia nada.
- **El remitente es quien firma; un resultado de otro documento ya no se aplica** (2026-11-17, Edison, con el REC-2026-00224:
  el Oficio N° 002600-2026 de una dirección regional de salud salió con remitente «senadora», asunto, número y departamento
  de OTRO documento, porque se pegó el resultado de la IA de un correo distinto). `POST /api/entradas/pegar` compara el
  bloque con el texto del PDF (`registro.coherencia`): si el texto es legible y no se lee nada de lo que identifica al
  documento (ni un tercio del asunto, ni el número, ni el remitente), responde 422 `pegado_ajeno` y no se aplica ni se
  guarda, en la subida y en la ficha ya registrada (`forzar` lo aplica a sabiendas). Quien firma se lee primero del sello de
  firma digital con «Motivo: Soy el autor del documento» (no el V° B°) y del pie «DOCUMENTO FIRMADO DIGITALMENTE POR:»,
  con su cargo y en el orden del texto (`registro.firmante`, `firmas_digitales`), sin contar al destinatario que declara el
  bloque; si dice otro nombre que el remitente del prompt, la ventana avisa «no es quien firma» aunque el nombre se lea en
  el texto, y «Usar» pone el nombre y su cargo. En la ficha ya registrada, el aviso va con lo guardado. Calibrado con los
  216 recibidos de ese día: solo el REC-2026-00224 sale ajeno.

- **Los escaneos también se revisan, después del OCR** (2026-11-17, Edison: «¿y qué pasa con los documentos escaneados que
  no tienen OCR?»): al pegar, un escaneo aún no tiene texto y no se puede comprobar. Tras registrar, cuando terminan el OCR y
  la separación (`archivo.ocr_despues`), `archivo.revisar_ficha` compara la ficha guardada con el texto del principal
  (`registro.revision_de_ficha`): si es de otro documento o el remitente no es quien firma, lo deja en
  `ficha_extra.revision_ficha` y «Por revisar», sin cambiar ningún dato; «Recepción» lo dice sobre el remitente y ofrece
  «Usar» a quien firma con su cargo, y el aviso se va cuando la ficha se corrige. Lo que puso una persona no se discute.
  Quien firma solo se busca en el principal: se saltan las páginas cuyo encabezado lleva las siglas del despacho (su oficio
  adjunto; citarlo en la referencia no cuenta), se para en el encabezado de otro documento y, si la primera página no
  tiene firma digital (una carta en tinta), no se toman los sellos de lo que adjunta. Para lo ya registrado,
  `python -m punku.archivo revisar [--ids …] [--aplicar]` (simula por omisión): en el ensayo del 2026-11-17, 6 de 223.

- **La consulta del MEF y la fuente de la situación, en APA 7** (2026-11-16, Edison: «las fuentes deben ser estrictamente
  en sistema APA, en todo el sistema Qillqa y sus brazos»; qillqa/docs/decisiones.md §Toda fuente, en APA 7): la fuente
  que da «Consultar en el MEF» (y la que deja la importación con `--resolver`) es la referencia de la página del SSI del CUI,
  con «Recuperado el …» y la URL entera (`mef.referencia_mef`, con `tiqsi.apa`); el laboratorio del CUI cita lo mismo y
  lo que calcula Qillqa como «Elaboración propia (regla de Qillqa) con datos de …». La fuente de la situación, que escribe
  una persona, enseña un ejemplo APA al escribirla y avisa sin bloquear si no tiene la forma (`pareceApa`).

- **Mesa de partes sin letras ocultas** (2026-11-16, Edison: «revisa en todo Qillqa las letras ocultas y alineaciones»): en la lista, el remitente y la línea de datos van en hasta dos líneas; en el resumen del Inicio, el asunto y el remitente también.

- **Responder con IA** (2026-11-16, Edison): «Responder» abre `ResponderConIA`, que copia el prompt 35 con el contexto
  del recibido (`GET /api/entradas/{id}/respuesta-ia`, `punku/respuesta_ia.py`: el bloque actual del borrador, la ficha, lo
  que pide y sus plazos, el oficio propio al que responde, los casos y códigos, los archivos del envío con su texto, lo
  actuado y el texto leído) y lo ya actuado en el seguimiento, y abre el borrador con la caja de pegado lista; si Qillqa no
  leyó el texto, pide adjuntar el PDF. Con la respuesta ya creada, «Con IA» junto a «Abrir». `_campos_respuesta` reúne lo
  que «Responder» pone en el borrador.

- **«Yachay» donde la Mesa de Partes nombra al módulo de normas y estudios** (2026-11-15, fase H de `yachay/docs/propuesta-escritura-en-qillqa.md` §6): el bloque «En Yachay» de «Casos», «Estudiar en Yachay», «Abrir el proyecto en Yachay», el rótulo de los análisis que vienen de él, la ficha del Congreso enlazada y lo que el contexto del prompt dice saber. Solo el nombre: rutas y API siguen en `/inteligencia`.
- **Ajustes al registro** (2026-11-15, Edison; qillqa docs/plataforma/propuesta-registro-recibidos.md §9): el remitente se
  comprueba contra el texto del PDF y, si no está, la ventana lo dice junto al campo y ofrece a quien firma
  (`registro.remitente_en_texto`, `firmante_del_texto`); quien envió el correo va con el canal (`enviado_por`, esquema 15);
  crear o vincular el contacto del Directorio con los datos del documento antes de registrar (`POST /api/entradas/contacto`
  y `/contacto/propuesta`). La zona de soltar y el resultado del prompt ya aplicado quedan en una línea, con «Volver a leer»
  y «Copiar el prompt» discretos. El aviso tiene la prioridad, la acción y el plazo como botones a la vista, con la
  automática nombrada. «Más plazo» ya no se monta en «Versiones del PDF». El visor completo lista el documento, sus anexos y
  los recibidos del mismo trámite (`GET /api/entradas/{id}/relacionados`). En la cabecera de la ficha, «Telegram» (volver a
  enviar el aviso, ahora o programado, citando uno anterior: `POST /api/entradas/{id}/aviso/reenviar`, la tarea
  `_avisos_programados`) y «Compartir» (el diálogo de Caso completo, con `que_es: documento`).

- **El registro revisado antes de registrar** (2026-11-14, Edison; qillqa docs/plataforma/propuesta-registro-recibidos.md):
  en la ventana de registro, el PDF junto a la ficha (lado a lado; en el celular, «Datos · Documento»); «Cómo llegó y para
  quién», con el canal y a quién va dirigido que propone el prompt y la persona confirma (columnas `dirigido` y
  `destinatarios_total`; 80 destinatarios o más es distribución masiva); «Aviso al chat y a Telegram», la vista previa del
  aviso con su naturaleza, prioridad, acción, tema y texto ajustables (`POST /api/entradas/aviso/vista-previa`, por
  «redaccion.v1»; lo ajustado va a `ficha_extra` y el aviso sale así). El anexo olvidado de un recibido ya registrado se
  ofrece «Agregar a REC-…» (`duplicados.pertenece_a`, `POST /api/entradas/{id}/anexos-en-espera`). El archivo de Descargas
  va a la papelera tras registrar, solo en la computadora donde corre Qillqa (`punku/descargas.py`: la huella SHA-256 en
  `DESCARGAS_DIR` y `gio trash`; se apaga en la ventana o con `DESCARGAS_A_PAPELERA=false`). El esquema 14 trae la
  evidencia del canal, la finalidad, la naturaleza, el tipo de respuesta y la delegación (`punku/registro.py`), y el
  pegado avisa si dos documentos del envío traen el mismo código. «Relaciones» dice quién respondió por delegación.
  «Quitar filtros» solo aparece con un filtro puesto y vuelve a la vista con que se abre la lista.

- **Tipos de caso para los próximos cinco años** (2026-11-14, Edison; qillqa docs/plataforma/propuesta-tipos-de-caso.md):
  diez tipos nuevos en `tipologia.yml` (control político, pedido de ley o moción sin número, ley en implementación, demanda
  laboral, servicio público, emergencia, conflicto social, demarcación territorial, derechos humanos y financiamiento sin
  proyecto) con sus campos agrupados, su perfil, sus señales y los temas del Observatorio; cinco perfiles de análisis
  nuevos (prompts 27 a 31). La regla `casos.proponer_casos` pesa el `tipo_caso` del registro (esquema 13), la materia y las
  señales: los códigos del asunto son la clave y los del texto, antecedentes. La sección «Casos» del recibido dice qué tipo
  se propone y por qué; `POST /api/entradas/casos/reclasificar` simula lo ya registrado y, con `aplicar=1` (un
  administrador), crea y vincula. En «Fichas de caso», el tipo se elige en una lista ordenada con su cuenta (las pestañas no
  escalaban). «recibidos.v1»: `temas` y etiquetas de caso en `listar`, los casos en `mencionan`, `temas_caso` en
  `vocabulario` y `mapa_casos` para el Mapa.
- **Caso completo y compartir una respuesta** (2026-11-14, qillqa/docs/plataforma/propuesta-compartir-respuestas.md):
  pestaña «Caso completo» (el pedido, nuestros oficios, lo que respondió cada destinatario con su resumen y compromisos, el
  caso y la Semana, lo ya compartido) y «Compartir» (contacto del Directorio, mensaje editable, WhatsApp con enlace temporal,
  el PDF por el menú del celular, correo, su mesa de partes); `envios_recibido`, `enlaces_compartidos`, `api_hilo.py`.
- **Diseño medido en la Mesa de Partes** (2026-11-14, qillqa/docs/plataforma/rediseno-macos.md §Todas las disciplinas):
  medidas la lista, las seis vistas, el detalle con sus ocho pestañas, la ficha de caso con las suyas, los diálogos y la
  mesa virtual pública, a 1280 y 375 px, sin fallos de contraste, escala, pesos ni objetivos. Fuera las rayas como
  inciso: «Cargo de recepción de la mesa de partes virtual» (en la página y en el PDF del cargo), «N.º: asunto» al
  elegir un documento, «proponente, cargo» en la ficha del proyecto de ley y su mensaje, «Págs. 3 a 5».
- **Nada se recibe «mañana»** (2026-11-14, «Qillqa recibió documentos de mañana»): el 13/11 por la tarde se registraron 16
  recibidos por correo con fecha de recepción 14/11, que el pegado tomó del nombre del escáner («Scan14-11-2026-…», con el
  reloj adelantado). Al registrar o corregir, una fecha de recepción posterior a hoy (la del despacho) queda en la de hoy
  (`entradas.recepcion_no_futura`, en `_validar`).
- **Cuál entidad envía**: `_remitente_de` da también `remitente_membrete` (la entidad del membrete que leyó el prompt), y
  con él la ficha de «recibidos.v1»; el aviso de Qillqa la nombra cuando el recibido no está vinculado al Directorio.

- **Mesa de Partes del Inicio en la columna lateral** (2026-11-14, Edison: «llevar esas cajas a la parte derecha y
  organizarlas»). `ResumenRecibidos` es una tarjeta con la gramática de la columna (encabezado de 44 px con la cifra a
  la derecha; el encabezado lleva a la lista y reemplaza a «Ver todo»), las cifras en una línea tenue y cada recibido con
  su asunto en una línea con «…» y debajo, tenue, el plazo y el remitente: el plazo ya no tapa el asunto.
- **El seguimiento de un recibido con su prompt** (2026-11-13, Edison: «debe tener su prompt y su ventana de seguimiento
  como la de Gestión documental»). En la pestaña Seguimiento, «Copiar el prompt» copia el prompt 29 con la ficha del
  recibido y lo ya registrado, y «Pegar el resultado» abre la caja en línea: se lee al pegar, marca lo nuevo y deja lo ya
  registrado atenuado; «Registrar» crea las actuaciones (por confirmar) y la tarea de revisión. El bloque también se puede
  pegar en cualquier parte de la ficha (`SeguimientoRecibido.tsx`, `lectura.ts`).
- **Celular, fase 5**: la ficha de caso 101 ya no queda en blanco (`textoDato`); la ficha del recibido ordenada en 375 px;
  Análisis en lista en el celular.

- **Celular, fase 1 en la Mesa de Partes** (2026-11-13, un día solo con el celular: no se hallaba lo buscado y los
  toques no respondían). La búsqueda de la lista va palabra por palabra, todas y en cualquier orden, sin tildes ni
  mayúsculas (`translate(lower(col), …)` con el término normalizado por `entradas.palabras_de_busqueda`), sobre asunto,
  remitente y cargo, documento, n.º STD, referencia, campaña, resumen, texto, el expediente MPV, el número de registro
  («REC-2026-00012», «2026-12») y la institución o persona vinculada del directorio (`puertos.en_el_directorio`;
  `tests/test_busqueda.py`). Lo buscado, las etiquetas del filtro y «sobre todo» viven en la dirección (`?q=`, `?etq=`,
  `?universo=1`, con replace) y la lista vuelve a su desplazamiento al regresar (`sessionStorage` por ruta, con las
  filas que había; `memoriaLista.ts` y su prueba). «Quitar el código» es un botón de verdad; «quitar del caso» y
  «copiar fila» se ven siempre sin ratón (`hover: none`); el diálogo de la pasada de pedidos reacciona al girar
  (`useMediaQuery`); el visor de la ficha mide `70dvh`; el estado de los datos abiertos no consulta con la pestaña
  oculta; los enlaces del resumen del Inicio miden 36 px con el dedo.

- **Diseño medido** (2026-11-13, qillqa/docs/plataforma/rediseno-macos.md §Todas las disciplinas): una sola acción
  rellena por pantalla (en la ficha, «Responder»; Asignar, Crear contacto y el filtro de etiquetas, delineados;
  «Registrar documentos», delineado con una ficha abierta al lado). `tonos()` pasa a `etiquetas.ts` y lleva el texto de
  una etiqueta a ≥ 4,5:1 sobre su pastel (`web/pruebas/etiquetas.test.ts`). Semáforo, hitos y barras, con roles de la
  paleta en vez de hex a mano. La línea de datos de cada recibido termina en «…».

- **El tema del chat se elige en la ficha** (2026-11-13, «Estructura de temas · lo que falta» de Qillqa): «Tema del chat»
  junto a la línea que dice por qué va a su tema, con «Según la regla: …» y los siete temas de lo recibido por su nombre
  (`remitente.NOMBRE_TEMA`, el de la región con el departamento del despacho). Lo elegido manda sobre la regla
  (`ficha_extra.tema_chat`, que la reclasificación no toca); «Según la regla» lo devuelve a ella. `POST
  /api/entradas/{id}/tema` (`temas.elegir`) deja constancia en la bitácora y, si el tema cambia, el aviso pasa al tema
  nuevo; el tema de antes se mira antes de anotar la elección (en un recibido sin `tema_aviso` la regla vieja ya leería
  el nuevo). La ficha trae `tema_elegido`, `tema_nombre`, `tema_regla`, `tema_regla_nombre` y `temas_chat`.

### 2026-11-12 · Escala de diseño de Qillqa

- Tamaños y pesos escritos a mano llevados a la escala de `qillqa/frontend/src/diseno.ts` (letra 11 a 24 px; pesos
  400, 600 y 700; el 500 pasa a 400); colores fijos y controles de menos de 24 px corregidos donde la medición los
  encontró (qillqa/docs/plataforma/rediseno-macos.md §Tercera fase).

- **Las fechas de los filtros, en AAAA-MM-DD** (2026-11-12, «Asistente · funciones que faltan en los contratos» de
  Qillqa): `Filtros.de` guarda `desde` y `hasta` normalizadas; «20261110» se aceptaba tal cual y, comparado como texto
  con `fecha_recepcion`, dejaba fuera días del rango. `fecha_recepcion <= hasta` con fechas ISO sí incluye el último día.

- **El expediente por departamento** (2026-11-12, auditoría de integraciones de Qillqa, pendiente 12): los recibidos, los
  casos y las inversiones del territorio declaran el enlace «departamento» (cruzan con las cifras del Observatorio).

- **`mismo_nombre` es el criterio común** (2026-11-12, auditoría de integraciones de Qillqa, pendiente 10):
  `tiqsi.nombres_de_persona.mismo_nombre`, con prueba de que da lo mismo que antes y respaldo con un Tiqsi anterior.

- **El resolutor de `entrada`** (2026-11-12, auditoría de integraciones de Qillqa, pendiente 9): la referencia
  `recibidos:entrada:<id>` se resuelve (`contrato.resolver_entrada`: «Recibido: …», con su estado).

- **Un recibido de vuelta de la papelera se cuenta** (2026-11-12, auditoría de integraciones de Qillqa, pendiente 8):
  «entrada.restaurada» al restaurarlo; «entrada.eliminada» y «entrada.restaurada» llevan la fila de la papelera en su
  clave (eliminar, restaurar y volver a eliminar cuenta las dos veces).

- **El número de un proyecto de ley, el canónico de Tiqsi** (2026-11-12): `identificadores.normalizar("pl")` usa
  `tiqsi.consolidados.numero_pl`, la misma forma con que el expediente cruza la Mesa de Partes con Proyectos de ley e
  Inteligencia Legislativa (sin año, solo las cifras, como antes).

- **Sin «Cerrar» abajo donde está la X** (2026-11-12, Edison: «quita el botón Cerrar de abajo donde ya está la X»): las ventanas con título ya no repiten el cierre abajo; la X de la barra de arriba (Tiqsi web, `ventanaZen`) hace lo mismo. Donde el botón decía «Cerrar» o «Cancelar» según el caso, queda solo «Cancelar».

- **Los recibidos de un documento propio, por «recibidos.v1»** (2026-11-12): la sección «Documentos recibidos y
  relacionados» de Gestión documental es una extensión de la Mesa de Partes. `de_documento`, `buscar_para_vincular`,
  `vincular_documento` / `desvincular_documento` (el mismo servicio que la ficha), `registrar_para_documento` (la misma
  puerta de entrada, con anexos, ya vinculado; un archivo ya registrado vuelve como `duplicado`) y `por_huellas`.
  `registrar_archivo` pasa por el mismo núcleo (`_registrar_envio`).
- **El remitente con un nombre que llevan varias entidades** (2026-11-12): «Dirección Ejecutiva», «Oficina de Asesoría
  Jurídica» y otras unidades homónimas ya no se asignan a la primera de la lista. Rige la regla de la mesa de partes de
  Qillqa (`institucion_nombrada`): un homónimo solo vale si el membrete nombra también su entidad; una cadena gana por la
  unidad más específica; entidades sin parentesco se desempatan por la que va en el membrete. Si no hay forma segura, la
  ficha queda «por revisar» y el pegado ofrece las candidatas con su ruta («Dirección Ejecutiva · Red de Salud · DIRESA»)
  para elegir. La persona del directorio, si aparece, dice su entidad. Necesita Qillqa con `parent_id` en `para_cruzar`.
  Una unidad homónima bajo otra genérica («Secretaría General · Despacho Ministerial · MEF») vale con nombrar el ministerio.
- **El nombre con que descarga el STD tampoco es asunto** (2026-11-12): «2469499-OFICIO-001102-2026-JEF-20261015.pdf» lo
  pone una máquina, como «Scan…»; si el prompt lo devuelve como asunto, no se aplica y la ficha queda «por revisar» (REC 41,
  42, 63, 67 y 68 tenían ese asunto).
- `recibidos.v1.institucion_unida(desde, hacia, simular)`: cuando el directorio une instituciones repetidas, los recibidos y
  los casos que las nombran pasan a la que queda.

- **Lo que la ficha del SSI arma con otras consultas y Qillqa ignoraba** (2026-11-12, segunda revisión): el decreto de emergencia
  se lee de DES_EXCEPCION, como el SSI («Sí» y el decreto, o «No»; antes DS_EMERGENCIA, que el SSI no usa); el avance financiero
  acumulado (%) y el saldo por ejecutar acumulado sobre el costo total (a+b+c+d), con las fórmulas del SSI; el primer y el último
  devengado (año-mes); la alerta de pérdida de vigencia o de viabilidad (traeAlertaPerdViab, que nunca se llamaba) y el aviso de
  cierre (DES_GLOSA_PEND y NUM_DIAS_PEND del servicio de brechas). Cada uno en su sección de la ficha. Las obras paralizadas, las
  brechas, INFObras, el control y las alertas de riesgo ya se guardaban completas en el detalle.

- **Lo que la ficha del SSI muestra y Qillqa ignoraba, y la ficha ordenada por fase y periodo** (2026-11-12, Edison: «no puede
  ser que esos datos se estén ignorando… que muestre a qué fase corresponde cada dato»). Inventario de los 246 campos de la
  consulta (traeDetInvSSI) contra lo que se guarda, y de la página del SSI (script_ssi01.js) contra sus rótulos: se suman el
  costo total viable (a+b) y su control concurrente (b) de la fase de formulación y evaluación, el control concurrente (b),
  las controversias (c) y la carta fianza (d) de la fase de ejecución y el código SNIP. El «Costo total de la inversión
  actualizado (a+b+c+d)» se calcula como la página: MTO_F8_C (que ya es a+b) + controversias + carta fianza (`mef.costo_total_actualizado`;
  antes faltaban las controversias, p. ej. el CUI 2194679: S/ 34,808.89). Comprobado en 34 CUI: a+b+c+d cuadra en todos. La ficha
  agrupa como el SSI: Datos generales, I. Institucionalidad, II. Formulación y evaluación, III. Ejecución, IV a VII, la ejecución
  financiera del año fiscal y la acumulada, Contrataciones e INFObras. Tras publicar, «Actualizar del MEF».

- **El costo total de la inversión actualizado (a+b+c+d), con su fase** (2026-11-12, Edison: «los montos que estamos usando en
  documentos son estos… que los datos y filtros muestren a qué fase corresponden»): la ficha de un CUI guarda
  `costo_total_actualizado` (MTO_F8_C del SSI, III. Datos de la fase ejecución) y es el monto de los oficios con varios CUI
  (`oficios_cui._monto_de`; sin formato 8, la relación del despacho o el costo según el MEF). Los rótulos y el filtro dicen la
  fase: «Costo de inversión actualizado (a)», «Costo total… (a+b+c+d)» en ejecución y el viable en formulación y evaluación.
  Comprobado: los 32 montos del oficio 0215 son ese costo. Tras publicar, «Actualizar del MEF» de los CUI para llenarlo.

- **Las columnas del cuadro del oficio en la fuente «casos»** (2026-11-12): `monto_oficio`, `entidad_oficio` y `proyecto_oficio`
  con la regla de `oficios_cui._valor_columna` (`columnas_oficio`), para que la tabla vinculada del anfitrión salga igual que el cuadro.

- **El oficio con varios CUI entrega su cuadro al anfitrión** (2026-11-12): `alCrear(id, ruta, {ids, columnas})` de
  `OficioVariosCui`; Qillqa vincula la tabla del oficio al consolidado de donde salió y desde entonces se pone al día sola.

- **Un solo panel de filtros para los CUI, con la jerarquía oficial** (2026-11-12, Edison: «uno solo, no dos lugares… con los
  nombres oficiales estrictos»). `punku/catalogo_mef.py`: el catálogo de filtros de un CUI en el orden y con los nombres de la
  ficha del SSI del MEF (Datos Generales y sus secciones I a VII, Ejecución Financiera I a IV, Contrataciones, INFObras), luego
  lo que calcula Qillqa, lo del despacho y el lugar. La fuente «casos» lo declara (`Fuente.facetas` de Tiqsi) y corrige el tipo
  de los montos, números y fechas del catálogo que iban como texto. El oficio con varios CUI ya no filtra: lleva lo que deja
  el panel de la izquierda y se desmarca a mano; se retiraron su panel, `POST /casos/cui-atributos` y `atributos_para_elegir`.
  `filtrosCui.ts` (la lista de casos) dice lo mismo (tests/test_catalogo_mef.py). Las secciones que faltaban salen del detalle
  del SSI (`mef_detalle.py`: servicios de específicas, unidades ejecutoras, FONIPREL y Obras por Impuestos; `para_filtros`):
  III. HISTÓRICO DE DEVENGADO POR ESPECÍFICA, IV. DETALLE POR UNIDAD EJECUTORA PRESUPUESTAL, la fuente de financiamiento,
  IV. CONTRIBUCION AL CIERRE DE BRECHAS, V. CONVOCATORIAS FONIPREL, el objeto de la contratación y los convenios de OxI.

- **La ficha de caso, lectura primero** (2026-11-12, Edison: «no una montaña de formularios»): `web/src/componentes/casos/FichaCaso.tsx`
  y `datosFicha.tsx` (nuevo). Los datos en secciones de lectura, una fila por dato con «Copiar», más «Copiar» por sección y
  «Copiar ficha» (texto plano con los documentos y los pendientes); se edita al tocar el dato y se guarda desde la barra al
  pie; lo vacío no se muestra («Completar n datos vacíos», «Sin datos aún: …»); estado y semáforo en un menú; Expediente,
  MEF y descargas en «⋮»; vincular y agregar una acción se abren al tocar. En un CUI siguen plegados bajo el laboratorio. Una, dos o
  tres columnas según el ancho. Sin cambios en la API.
- **El tema del chat de un recibido se decide con varias pruebas** (2026-11-11, contrato común de los temas): `punku/remitente.py`
  (regla pura) y `punku/temas.py`. «Internos» solo con dos pruebas del Congreso (tipo leído, dependencia o cargo parlamentario,
  el Congreso nombrado en remitente, cargo o membrete, siglas del número) y ninguna en contra; «En físico» solo con
  `recibido_impreso` confirmado por una persona; «Región» por la sede de quien envía (respaldo: `departamento`); lo demás,
  «Nacional». Lo dudoso queda «por revisar» con su motivo (`ficha_extra.tema_motivo`). Se guardan en `ficha_extra` el tipo
  de remitente, su sede, su evidencia, el membrete, `indicio_impreso` (esquema 10; el 9 se lee tal cual) y `recibido_impreso`.
  Lo que el prompt no dijo se deduce del membrete, el remitente, su cargo y el directorio (solo si el texto confirma el vínculo).
  Etiquetas automáticas «Entidad pública», «Organización», «Empresa» y «Particular» (grupo «Remitente»); filtro
  `tipo_remitente` en el listado y en `recibidos.v1.listar`; `recibidos.v1.parece_escaneo` y `confirmar_impreso`;
  `POST /api/entradas/{id}/impreso` y `POST /api/entradas/temas/reclasificar` (simula; `?aplicar=1`, un administrador). La
  subida y la ficha preguntan «¿Este documento se recibió impreso?» cuando parece un escaneo.

- **Un recibido que reprograma, suspende, cancela o actualiza una actividad la actualiza en la Agenda** (2026-11-11, Edison):
  lo pegado trae `propuestas.agenda_cambio` («agenda.v1».cambio_propuesto) y el `evento_existente` que actualiza (las
  pestañas viejas lo vinculan en vez de crear otro). La propuesta de la subida y del detalle dice qué cambia, o pide
  elegir entre las actividades que pueden ser; al registrar, `proponerEvento` lo aplica por «agenda.aplicar_cambio».

### Corregido

- **El PIM, el PIA y el devengado del año ya no se suman entre años fiscales** (2026-11-11): cada ficha trae los del último
  año con ejecución, así que el Generador sumaba el PIM de 2019 con el de 2026 (S/ 88.4 M en la prueba, contra S/ 59.5 M
  de 2026). Esos campos declaran `periodo` = `datos_anio_fiscal` (`_DEL_ANIO` en `consolidados.py`) y solo suman los del
  año más reciente, la misma cifra del tablero.

- **Registrar un recibido ya no da error 500 cuando la IA lee el número citado entero** (2026-11-10): «0202-2026-2027-ABC-CD/CRP» se tomaba como 20220262027, fuera del rango de la base. Ahora el número es el primer grupo de cifras y el año, el primero de cuatro cifras que le sigue (`entradas.numero_y_anio_citados`).

### Añadido

- **Las inversiones del territorio se ponen al día solas** (2026-11-11). La tarea del manifiesto (`mef_abiertos.bucle`)
  pregunta cada hora al MEF la fecha de su archivo (una consulta HEAD, sin descargar) y lo trae solo si es nuevo. Se
  apaga con `DATOS_ABIERTOS_DIARIO=false`; la línea de estado del Generador lo dice («se pone al día sola…»).
- **La ficha muestra también los oficios vinculados sin seguimiento** (2026-11-11). Un oficio que Gestión documental no
  sigue (sin «espera respuesta») ya no desaparece del laboratorio de la ficha: sale con su estado, las respuestas que
  llegaron a la Mesa de Partes y la alerta informativa «Sin seguimiento de respuesta en Gestión documental»
  (`laboratorio_registros.oficio_sin_seguimiento`).

- **El pedido de información trae su oficio** (2026-11-11, Edison: «vincúlalas»). `oficio_del_pedido` busca el documento
  propio cuyo número es la clave del pedido, con la serie que nombra el título («Pedido Oficio Múltiple N°0011-…»):
  la cita debe ser segura (serie, número, año y siglas) y el documento debe tener ese número completo; si la búsqueda por
  número trae el de otro emisor, se busca entre los oficios que esperan respuesta. Un pedido nuevo nace vinculado y
  `POST /casos/pedidos/vincular-oficios` vincula los que ya existen (simula por omisión; `aplicar=true`, con origen
  «regla» y su motivo). Así el laboratorio de la ficha muestra el oficio con sus respuestas. Pruebas en
  `tests/test_laboratorio_registros.py`.
- La tarjeta «Días hasta atender» dice «de 1 atendido» en singular.

- **El mismo laboratorio para lo que no es un CUI** (2026-11-11; etapa 4 del laboratorio: «el mismo patrón en otros
  casos: proyectos de ley, pedidos de información y recibidos por entidad»).
  - `laboratorio_registros.py` (puro, con las MISMAS filas del Generador): el tablero de los oficios enviados que esperan
    respuesta (respondidos, vencidos sin respuesta con su mediana de atraso, por vencer; por entidad, situación, caso y
    estado; los vencidos hace más tiempo) y el de los recibidos (por atender, plazo vencido, días hasta atender, con CUI;
    por entidad que envía, tipo, estado, responsable, mes, vía y caso; los abiertos hace más tiempo). Cada alerta, barra y
    fila lleva sus registros.
  - `POST /casos/tablero-registros` (los de un consolidado) y `GET /casos/{id}/laboratorio-caso` (los oficios, recibidos y
    acciones vinculados a una ficha que no es un CUI).
  - `TableroRegistros.tsx` (se exporta en `entradas/publico.ts`) y `LaboratorioCaso.tsx`: en la ficha de un pedido de
    información, una solicitud o una fiscalización, sus acciones (pendientes, con el plazo pasado) y los tableros de sus
    oficios y recibidos. `TableroCuis` exporta `Tarjeta`, `Leyenda` y `COLOR_NIVEL` para que se vean igual.
  - Los proyectos de ley siguen en Qillqasqa (Proyectos de ley); aquí no hay fichas de ese tipo todavía.
  - Pruebas: `tests/test_laboratorio_registros.py`.

- **Las inversiones del territorio, de los datos abiertos del MEF** (2026-11-11; etapa 3 del laboratorio: «los datos
  abiertos del MEF para tener los catálogos completos»).
  - `mef_abiertos.py` lee en flujo `DETALLE_INVERSIONES.csv` del Portal de Datos Abiertos del MEF (todas las inversiones
    activas del país, unos 250 MB que se ponen al día cada día; nunca se guarda el archivo) y se queda con las del
    departamento del despacho (`REGION_DESPACHO`, `DEPARTAMENTO_DESPACHO` o el de la mayoría de las fichas de CUI). Van a
    la tabla nueva `inversiones_territorio`, con las mismas claves que la ficha del CUI. Si la descarga falla, lo que había
    se conserva.
  - `GET /casos/territorio` (qué hay y de qué fecha) y `POST /casos/territorio/actualizar` (descarga en segundo plano,
    una a la vez).
  - La fuente nueva del Generador «Inversiones del territorio (datos abiertos del MEF)», con «Con ficha en Qillqa»: lleva
    a la ficha si la tiene y, si no, a la consulta del MEF. El PIM, el devengado y lo demás del año suman en un solo año
    fiscal.
  - `EstadoTerritorio.tsx` (se exporta en `entradas/publico.ts`): de qué fecha es el archivo, cuántas inversiones hay y
    «Actualizar», con el avance mientras se lee.
  - Ensayado con el archivo real del 10 de noviembre: 150 670 inversiones del país leídas en 45 s; 7845 de Ayacucho, 25
    con ficha. El PIM 2026 de esas 25 suma lo mismo que el tablero de las fichas.
- **Los contratistas del SEACE** (2026-11-11; etapa 3: «SEACE para contratos y proveedores»). `mef_detalle.contratistas_de`
  (uno por RUC) y el campo `contratistas` de la ficha: filtro «Contratista» en las fichas y en el Generador (cada uno
  cuenta aparte) y dimensión «Contratista (SEACE)» en el tablero. Las fichas consultadas antes los sacan del detalle que ya
  tienen.
- Pruebas: `tests/test_mef_abiertos.py`.

- **El tablero de varios CUI** (2026-11-11; etapa 2 del plan del laboratorio: el Generador como laboratorio de varios
  proyectos de inversión).
  - `laboratorio_cui.tablero(fichas, hoy)` (puro) y `POST /casos/tablero` (los id de las fichas que muestra el
    consolidado) suman lo que ve la ficha de cada CUI:
    - los totales con cuántos CUI tienen el dato: costo actualizado, devengado acumulado, monto contratado, beneficiarios
      y el PIM, el devengado, el saldo y el avance de un solo año fiscal, el último con datos, para no sumar presupuestos
      de años distintos;
    - las alertas de la ficha agrupadas por clave, cada una con sus CUI;
    - ocho dimensiones (provincia, función, fase, estado, nivel de gobierno, sector, unidad ejecutora, tipo de
      inversión) con PIM, devengado, costo y avance de cada valor;
    - el PIM y el devengado por año de todos y los diez de menor avance financiero del año.
  - Las alertas llevan una `clave` estable para agruparse.
  - `TableroCuis.tsx` (se exporta en `entradas/publico.ts`): las tarjetas, las alertas que se abren en sus CUI, las
    barras de cada dimensión con «Filtrar el consolidado por …», las barras por año y el ranking; cada CUI abre su ficha.
  - Pruebas: el tablero cuadra con la ficha y no mezcla años fiscales (`tests/test_laboratorio_cui.py`).

- **El laboratorio de la inversión en la ficha del CUI** (2026-11-11; etapa 1 del plan del laboratorio que aprobó Edison:
  «no una ficha estática, sino un laboratorio que permita comprender qué está ocurriendo realmente con cada inversión»).
  - `mef_detalle.py`: el detalle que muestra la ficha pública del SSI, pedido en paralelo en cada consulta del MEF. Trae
    la ejecución por año, por mes y por fuente de financiamiento, los contratos del SEACE (con el PDF), las obras de
    INFOBRAS, los informes de control, la brecha, las paralizaciones y las alertas. Se guarda en la ficha
    (`datos.mef_detalle`) y lo que no responde no dice «No».
  - Filtros nuevos con las mismas claves: con contratos en el SEACE, monto contratado, con obra en INFOBRAS y con
    informes de control.
  - `laboratorio_cui.py` (puro) y `GET /casos/{id}/laboratorio` arman:
    - los indicadores con su fuente;
    - las alertas: las del MEF y las reglas de Qillqa con su dato y su umbral (sobrecosto, plazo vencido, PIM sin
      devengado, físico muy por detrás del financiero, 12-B sin actualizar, paralizada);
    - la línea de tiempo con los contratos, las obras y los documentos;
    - los grupos a los que pertenece, con cuántos CUI tiene cada uno.
  - `LaboratorioCui.tsx`: las tarjetas de indicadores, las alertas y las pestañas (ejecución con barras por año y
    columnas por mes; contratos; obras; línea de tiempo; brecha; grupos con «Consolidar», que abre el Generador con ese
    filtro). Los campos de la ficha quedan plegados en «Todos los datos de la ficha».
  - Tildes y siglas de los clasificadores del MEF (FONCOR, SEACE, INFOBRAS…). La lista de fichas no carga el detalle.

- **El catálogo de filtros de la inversión, con los datos reales del MEF** (2026-11-11, Edison: «catálogo maestro de
  filtros… las opciones deben proceder de los registros reales»).
  - `mef.separados` guarda además, de lo que la consulta trae lleno:
    - el tipo de inversión, la fecha de registro y el decreto de emergencia;
    - el subprograma (grupo funcional), la OPMI, la UF y la UEI;
    - el costo actualizado y los beneficiarios;
    - el formato 8, la última actualización del 12-B y la convocatoria en el SEACE;
    - el certificado y el comprometido del año.
  - Con tildes en los clasificadores (`con_tildes`) y la modalidad separada en una lista (`modalidades`).
  - Los indicadores que calcula Qillqa van con su rótulo: saldo por devengar, PIM sin devengado y costo actualizado
    mayor que el viable con su variación. Un 0 que el MEF usa como «no hay» no se toma.
  - `FACETAS_CUI` por grupos, en el orden del ciclo:
    - identificación;
    - ciclo de inversión;
    - programación multianual;
    - institucionalidad;
    - clasificación funcional;
    - formulación y evaluación;
    - expediente técnico y ejecución;
    - seguimiento (12-B);
    - presupuesto;
    - contrataciones;
    - cierre;
    - indicadores de Qillqa;
    - lugar.
  - Las mismas claves en la ficha (tipología, con sus grupos), la lista de casos, el oficio y el Generador.

### Corregido

- **El oficio con varios CUI lleva lo que dejan los filtros** (2026-11-11, Edison: «filtré y quedaron 34, pero el oficio
  sale con los 54»): van los CUI que dejan los filtros, menos los desmarcados a mano; el paso 1 dice «van N de M».

- **La lista de recibidos filtra con el panel común de Tiqsi, contado en el servidor** (2026-11-10; fase 4 del plan).
  - `GET /api/entradas?f=` aplica lo elegido con las claves de la fuente «recibidos» de los consolidados y devuelve
    `panel` con sus facetas y conteos, que no aplican la propia (`consolidados.panel_de_la_mesa`, `facetas_de_la_mesa`,
    `PANEL_MESA`). La lista sigue llegando por partes.
  - Las facetas por grupos:
    - CUI;
    - el documento: estado, por atender, plazo vencido, atención, respuesta a pedido, tipo documental, vía, si trae
      CUI, acciones pendientes y campaña;
    - quién: entidad y responsable;
    - el lugar en cascada;
    - las fechas.
  - Al abrir, todo menos lo archivado. Lo elegido va en la URL (`&f=`) y se guarda como consulta (vista «recibidos»).
  - Los filtros de los enlaces de siempre (el Inicio, la franja de cifras, un pedido) siguen valiendo; el panel los dice
    aparte («Del enlace: por atender») y se quitan juntos.
  - «Abrir en Consolidados» lleva lo elegido al Generador, con la fuente «recibidos» y las mismas facetas, por el
    servicio del anfitrión `consolidados.ruta` (sin él, el botón no aparece).

- **La lista de casos filtra con el panel común de Tiqsi** (2026-11-10; fase 3 del plan de los filtros).
  - `facetasCasos.ts` (puro, con pruebas):
    - la ficha: su estado (por defecto, abiertas y en seguimiento), si tiene acciones pendientes o documentos, y cuándo se
      actualizó;
    - en los proyectos de inversión, los datos del MEF con sus términos y los montos por rango (los de `FACETAS_CUI`);
    - en los demás tipos, sus datos propios con pocas opciones;
    - el lugar en cascada.
  - Las pestañas cuentan con los filtros de la ficha y del lugar; al cambiar de tipo se sueltan los filtros que el otro
    tipo no tiene. Lo elegido viaja en la URL (`&f=`) y se guarda como consulta (vista «casos»).
  - Copiar y descargar (Excel, CSV) salen de lo que se ve. El semáforo del equipo ya no es un filtro: los filtros usan los
    términos del MEF.
  - `GET /casos` lee de su resumen en texto los datos del MEF de la ficha que aún no se actualizó con el MEF
    (`separados_de_resumen`), solo para la lista.

- **El oficio con varios CUI filtra con el panel común de Tiqsi** (2026-11-10; fase 2 del plan de los filtros).
  - `FACETAS_CUI` (`filtrosCui.ts`) agrupa las facetas:
    - Identificación: CUI pegados;
    - Ciclo de inversión (MEF): estado, situación, fase, expediente técnico y paralizada, en el orden y con los términos
      del MEF;
    - Presupuesto: rangos de monto, PIM, devengado y avance financiero;
    - Lugar: región del despacho, y departamento → provincia → distrito en cascada.
  - Cada opción dice cuántos CUI quedan con los demás filtros. Las consultas se guardan con la vista
    `oficio_varios_cui`.
  - `atributos_para_elegir` entrega además el CUI, el título, el monto, el PIM, el devengado, el avance financiero y el año
    fiscal, como números o vacíos (sin dato no es 0).

- **Los datos del MEF de cada CUI, por separado y con su tipo** (2026-11-10; fase 1 del plan de los filtros que aprobó
  Edison: «fase, estado y situación no se mezclan; el cero y la falta de dato son distintos»).
  - `mef.separados` guarda cada dato aparte:
    - el estado (Activo, Desactivado temporal…), la situación (Viable, Aprobado), si está paralizada y la fase del ciclo
      (Programación multianual, Formulación y evaluación, Ejecución, Funcionamiento);
    - si tiene expediente técnico registrado y las fechas de aprobación y de viabilidad;
    - el nivel de gobierno, el sector, la función, el programa y el marco (Invierte.pe o SNIP);
    - si está en la programación multianual o en la cartera priorizada, el cierre y el formato 12-B;
    - PIA, PIM y devengado del mismo año fiscal, el devengado acumulado, los avances en número y el plazo en fechas.
  - Lo que el MEF no dice queda vacío: «No» solo si el MEF dice NO, y «S/ 0.00» solo si el año existe.
  - La ficha los muestra en tres grupos (El proyecto, Ciclo de inversión, Presupuesto); el resumen en texto, al final.
  - La fuente «casos» los da con su tipo (monto, número, fecha).
  - Una ficha que aún no se actualizó toma estado, situación, paralizada, fase y expediente de su resumen
    (`mef.separados_de_resumen`).
- **Términos del MEF en vez de colores** (2026-11-10, Edison: «con las palabras técnicas y precisas que usa el sistema del
  MEF»). Los filtros de «Oficio con varios CUI» son Estado, Situación, Fase del ciclo de inversión, Expediente técnico
  registrado y Paralizada, todos del MEF, en el orden del MEF; ya no hay «Semáforo».

### Corregido

- **El avance físico** se tomaba de `PORC_AVANCE_FIS`, que el MEF manda en 0. Ahora sale de `AVAN_FISICO` (por ejemplo
  7.55 %; -1 = sin dato) (`mef.avance_fisico`).

- **El nombre del archivo nunca es el asunto** (2026-11-10, Edison: REC-2026-00110 salió con el asunto
  «Scan20261110123940»). Un escaneo sin rótulo «Asunto» tomaba el nombre del archivo; en un envío de tres escaneos, el
  resultado del prompt describía dos y el tercero (la proposición legislativa) se registró con esa ficha automática.
  Ahora el asunto queda vacío y el recibido «por revisar» (`entradas.asunto_es_nombre`, en la ficha automática, al leer
  el pegado y como último filtro al registrar, para la web, /subir y el chat); el aviso del chat dice «Asunto por
  completar»; la lista y la ficha, «Sin asunto, por completar»; y la subida avisa del archivo que el resultado no describe.
- **Sin «CUI por consolidar» en lo que no pide nada sobre sus CUI** (2026-11-10, REC-2026-00078, la citación al Pleno: el
  CUI 2192844 venía de una moción de la agenda adjunta). La etiqueta de CUI sigue la regla del paso al consolidado
  (`priorizacion.pide_sus_cui`): una citación o algo para conocimiento no la lleva; un pedido con muchos CUI, sí.
- **La etiqueta ya no se repite junto al título de la ficha** (Edison la marcó con una X): queda en la lista y en el
  botón «Etiquetas».

- **La tarjeta de un recibido sin remitente ya no dice «S/N»** (2026-11-10, Edison: «está saliendo S/N»). Dos borradores
  en Word sin remitente (REC-2026-00095 y 00096) mostraban el número del documento, «S/N». Ahora la tarjeta pone el
  remitente, si no la institución, si no el número del documento salvo «S/N», y al final «Sin remitente» (`quienDe`, con
  su prueba en web/pruebas/ordenRecibidos.test.ts).

### Añadido

- **Etiquetas que se ponen solas al registrar** (2026-11-10, `etiquetas.poner_por_regla`; ETIQUETAS_AL_REGISTRAR=false
  las apaga): «Inversión pública» si el tipo documental es de inversión o el recibido pide algo sobre un CUI, y «Para la
  Semana» si es un documento de la Semana de representación (nunca una citación). Las demás no tienen regla sin IA y las
  pone una persona. `POST /api/entradas/etiquetas/por-regla` las pone a lo ya recibido sin etiquetas (simula; `?aplicar=1`).

- **Qué CUI pasan solos al consolidado** (2026-11-10, al revisar lo ya recibido: una citación al Pleno y un informe de
  liquidación que nombra de paso dieciséis proyectos no piden nada).
  - Pasan los de un pedido (interceder, responder, emitir opinión, agendar) o de una respuesta a un pedido del despacho,
    hasta ocho por recibido (`priorizacion.cuis_para_consolidar`).
  - Lo «para conocimiento», una citación o un documento con más CUI quedan con su etiqueta «N CUI por consolidar».
  - `POST /casos/cui-de-recibidos` dice por recibido su asunto y si pasaría (`pasaria`). Con `ids=` pasa los elegidos
    por una persona, con todos sus CUI.

- **Etiquetas en la Mesa de Partes** (2026-11-10, Edison: «una etiqueta sutil que le indique a la secretaria que esos CUI
  ya están en el consolidado… como las del modo Word de Gestión documental, con colorcito, breves y exactas; que la
  secretaria también pueda ponerlas; ya preparadas»).
  - El catálogo `etiquetas_recibidos` nace con 12 etiquetas preparadas en tres grupos: Prioridad (Urgente, Importante),
    Trámite (Para el diputado, Para asesoría, Espera documentos, Para la Semana) y Tema (Inversión pública, Salud,
    Educación, Agricultura, Transportes, Trabajo). El equipo agrega más.
  - El recibido guarda sus ids en `entradas.etiquetas` y las automáticas apagadas en `entradas.etiquetas_apagadas`.
  - Las automáticas se calculan al leer (`punku/etiquetas.py`): «CUI en el consolidado», «2 de 3 CUI en el
    consolidado» o «CUI por consolidar», «PL en seguimiento» y «Responde a un oficio».
  - En la web se ven como en Gestión documental (la puesta a mano con su punto; la automática con borde punteado). La
    lista las muestra en cada ficha, el detalle tiene el botón para ponerlas y la barra de la lista filtra por ellas.
  - API: `GET/POST/PUT/DELETE /api/entradas/etiquetas` y `PUT /api/entradas/{id}/etiquetas`.
- **Los CUI que llegan pasan solos al consolidado** (2026-11-10, Edison).
  - Al registrar un recibido, aparte (consulta el MEF), cada CUI que trae se agrega como «Agregar un CUI» confirmado
    (`consolidados.cui_de_recibido`): la ficha que falta se crea con los datos del MEF y el lugar de su nombre, y una de
    otra región se marca de interés.
  - El historial dice «regla:REC-…» y el recibido queda vinculado.
  - Se apaga con `CUI_AL_CONSOLIDADO=false`. Lo ya recibido pasa con `POST /api/entradas/casos/cui-de-recibidos` (simula
    sin `aplicar`).
- **Ordenar la lista de recibidos** (2026-11-10, Edison: «por omisión con la fecha del documento principal; el usuario
  puede ordenar por la fecha de subido»).
  - `GET /api/entradas?orden=documento|subido|remitente` (vacío: lo por atender y el plazo, como antes) y
    `?etiqueta=`.
  - En la barra «N documentos», el botón «Ordenar» y el filtro de etiquetas. Cada ficha muestra la fecha que
    corresponde al orden (`fechaSegunOrden`, web/pruebas/ordenRecibidos.test.ts), y el orden se recuerda en el navegador.
- **El oficio con varios CUI elige a quién va y qué columnas lleva el cuadro** (2026-11-10, Edison: «me sale como
  destinatario MEF pero ellos quieren enviar a la Comisión de Presupuesto de la Cámara de Diputados… elegir las columnas,
  por defecto número, distrito, proyecto de inversión, código único de inversión y monto»).
  - «Para», de una lista: la Comisión de Presupuesto de la Cámara de Diputados (ahora la del modelo «Priorización en el
    Presupuesto»), el MEF, la Comisión de Economía, el Gobierno Regional, la Contraloría, la entidad común u otro.
    También en el oficio de un CUI.
  - «Columnas», de un selector múltiple (`oficios_cui.COLUMNAS_CUADRO`: provincia, costo según el MEF, PIM, entidad,
    fase, situación, expediente, semáforo), con el cuadro a la vista: las primeras filas y el total.
  - La cabecera del cuadro se repite en cada página del PDF (longtable `\endhead`).

- **Agregar un CUI a un consolidado escribiendo su código** (2026-11-10; un asesor: «con solo poner el código del CUI se
  agrega a la tabla con todos sus datos y se ordena por prioridad»). La fuente «casos» declara `agregar="CUI"` y la
  capacidad, `agregar(clave, texto, confirmar, extra, usuario_id)` (contrato en tiqsi/consolidados.py). Sin confirmar no
  escribe: dice qué hará. Si la ficha es de la región o ya es de interés, entra tal cual; si es de otra región, al
  confirmar se marca «de interés del despacho»; si no hay ficha, se crea con los datos del MEF y el lugar que el MEF puso en
  el nombre del proyecto (`priorizacion.lugar_del_nombre`; el MEF no da el lugar en otro campo), que la persona revisa.
  Cada cambio, a su historial y a la bitácora. Lo puro (`al_agregar`, `lugar_del_nombre`), en tests/test_priorizacion.py.
  Tras practicarlo con la relación de un asesor:
  - la ficha nueva pide también el monto según la relación del despacho y el año del Presupuesto para el que se propone
    (`datos_de_la_relacion`; sin el año, la urgencia no suma);
  - `lugar_del_nombre` lee las formas de esa relación: «distrito de puquio de la provincia de Lucanas del departamento
    de…», «San Juan Bautista-Huamanga-Ayacucho», «Alcamenca - Victor Fajardo - Ayacucho», «región Ayacucho»;
  - un código de cinco o seis cifras dice que puede ser un SNIP antiguo o faltarle una cifra (`mensaje_codigo_invalido`).
- **Filtros al elegir los CUI de un oficio con varios CUI** (2026-11-10; «solo los verdes, rojos o ambos u otros
  filtros… complementario a la selección múltiple»). `POST /casos/cui-atributos` da por ficha su semáforo, bloque, lugar,
  fase y expediente técnico (`consolidados.atributos_para_elegir`); el paso 1 los ofrece en selectores de varios valores
  (Semáforo, Región, Provincia, Distrito, Fase, Expediente técnico; nada de pastillas), con cuántos CUI tiene cada opción.
  Filtrar cambia lo que se ve; «Solo estos», «Sumar» y «Quitar» lo llevan a la selección (web/.../casos/filtrosCui.ts,
  web/pruebas/filtrosCui.test.ts). En el celular la ventana ya no aplasta los filtros sobre la lista.

- **El contrato «recibidos.v1», para el bot del despacho** (2026-11-10; consulta y gestión por tema desde Telegram y el
  chat). Consulta: `listar(filtros, limite, orden)` (estado, responsable o sin responsable, vencidos, por vencer,
  entidad, materia, lugar, vía, fechas, tipo de atención, texto y tema del chat), `exportar_filas` y `exportar_csv`,
  `ficha_completa(id)` (materia, lugar, plazo, responsable, nota, historia, casos, acciones pendientes y archivos con su
  ruta), `casos(filtros)`, `casos_de(id)`, `acciones_pendientes(...)` y `vocabulario()`. Gestión, cada una con el
  `usuario_id` de quien la pide y un `ValueError` legible si no procede: `asignar_responsable`, `clasificar_atencion`,
  `cambiar_plazo`, `cambiar_materia`, `anotar`, `archivar`, `reabrir` y `registrar_accion` (de un caso). Eliminar un
  recibido no se ofrece. Pruebas en `tests/test_contrato_consulta.py` y `tests/test_contrato_gestion.py`.
  En `archivar`, el `motivo` es interno; lo que lee el remitente de la mesa virtual va aparte, en `motivo_publico`
  (`ficha_completa(id)["seguimiento_publico"]` dice si lo tiene). Los filtros de sí o no entienden «no» y «false»
  (`entradas.si_no`), los números son solo cifras del 0 al 9 (`entradas.es_numero`) y el CSV que se adjunta no lleva
  fórmulas (`exportar.celda_segura`).
- **Filtros nuevos de la analítica** (2026-11-10): `atencion`, `responsable` (el número de una cuenta o «sin») y
  `por_vencer`; cada fila dice además `responsable_id`, `por_vencer` y `tema_chat`. `Filtros.de(dict)` los arma fuera
  de una petición y rechaza lo que no existe. `tipologia.resolver_materia(texto)` halla la materia que escribió una
  persona (clave, etiqueta o un trozo que solo una tenga).

- **Lo archivado para conocimiento, en el chat** (2026-11-09; el tema «Atendidos · Para conocimiento»): archivar un
  recibido cuya atención es «conocimiento» (el botón, el estado en la ficha o la acción de la mesa virtual) emite
  `entrada.archivada` con {asunto, remitente}, una vez por recibido (clave `entrada:N:archivada`).

### Cambiado

- **Un solo servicio para la web y para el contrato** (2026-11-10): el cuerpo de `PUT /api/entradas/{id}`, de
  `POST …/archivar` y de `POST …/reabrir` vive en `aplicar_cambio`, `archivar_recibido` y `reabrir_recibido`
  (`punku/api_entradas.py`); el de la sección «Casos» de un recibido y el de añadir una acción a un caso, en
  `casos_de` y `registrar_accion` (`punku/api_casos.py`, donde `acciones_pendientes` es una lectura nueva, sin punto
  de entrada todavía). Los puntos de entrada responden lo mismo que antes.

- Los archivos de lo recibido se nombran por el tipo y el número del documento, cortos y con pocas rayas
  (`REC-2026-00039_OF-11-CGGP.pdf`, `ADJ-REC-2026-00039_01_OF-411-GRA.pdf`; 60 caracteres como mucho), y su aviso en
  Telegram lleva ese nombre, no el que traía el archivo (2026-11-09).
- En el nombre del archivo, el número del registro va junto, sin rayas (`REC202600039_OF-11-CGGP.pdf`; la carpeta
  sigue `REC-2026-00039`), y las siglas de los tipos que emite el despacho son las de Gestión documental
  (`entradas.SERIES_PROPIAS`); un documento sin número queda `SN` (2026-11-09).

### Añadido

- **El resumen del Inicio, compacto** (2026-11-09; Edison: ocupaba tanto que ocultaba los módulos de Qillqa).
  `ResumenRecibidos` deja las cuatro cifras en cajas: van en una línea de texto tenue junto al título (por vencer y
  vencidas solo si hay), con tres recibidos de una línea (asunto · remitente y el plazo en texto) y «Ver todo» a `/recibidos`.
- **«Por atender» de verdad: una respuesta que no pide nada no es trabajo** (2026-11-09, Edison: «muchos recibidos son
  respuestas a documentos nuestros: nos contestan y con eso el asunto queda cerrado»). `punku/atencion.py` decide si un
  recibido REQUIERE ATENCIÓN: lo que fija una persona manda; lo que no es respuesta, como siempre; una respuesta (vinculada a
  un documento propio, de categoría «respuesta» o con tipo de respuesta a un pedido) no la requiere salvo que pida algo al
  despacho, según el análisis pegado (`pedidos_al_despacho`, `accion_requerida`), lo que marcó una persona en «Atención» o,
  sin análisis, un pedido en primera persona en el texto (reunión, opinión, gestión, información que se nos pide), quitadas
  las fórmulas de cortesía. Quien pide más plazo, deriva o atiende en parte se sigue en «Seguimiento de enviados». Columnas
  nuevas `requiere_atencion`, `requiere_atencion_razon` y `requiere_atencion_fijada`, recalculadas en cada guardado (eventos
  del mapeo de `Entrada`); `python -m punku.atencion` recalcula lo ya registrado (simula; `--aplicar` escribe). «Por
  atender», «vencidos», el filtro de la lista, el aviso de plazo vencido, la tarjeta del Inicio, la analítica y
  «recibidos.v1» (`por_atender`, `resumen`) cuentan solo lo abierto que requiere atención. `PUT /api/entradas/{id}/atencion`
  lo fija a mano (`valor` null lo devuelve a la regla). En la ficha, «Requiere atención» Sí/No con la razón en una línea
  tenue y «Que lo decida la regla»; en la lista, «sin acción» en lugar del plazo. «Responder» sigue siempre a la mano.
  Medido en producción (solo lectura) antes de escribir el código: con 30 días, de 24 por atender quedan 4. Pruebas:
  `tests/test_atencion.py`.
- **«Todo» en las cifras de Recibidos y la lista por partes** (2026-11-09): el selector suma «Todo» (todo el historial, por
  mes; `GET /api/entradas/estadisticas?periodo=todo`, que ahora lee solo las columnas que cuenta y nunca el texto), y la
  lista trae 100 por vez con «Cargar más» (antes cortaba en 200 sin avisar). «Respuestas faltan» dice al pasar el ratón que
  no depende del periodo.

- **Un oficio con varios CUI** (2026-11-09; Edison, con el oficio de otro despacho que pide financiar decenas de proyectos de
  una región en el crédito suplementario): `modelos_oficio.yml` `varios` (financiamiento en el crédito suplementario, a la
  Comisión de Presupuesto; priorización en el Presupuesto, al MEF; pedido de información, a la entidad común) y
  `oficios_cui.py` (`cuadro`: N°, distrito, proyecto, CUI, monto y el total; `datos_varios`; `modelos_varios_para`).
  `POST /api/entradas/casos/modelos-oficio-varios` y `POST /api/entradas/casos/oficio-varios`: el cuadro lo arma el sistema
  con las fichas, en el orden de la tabla, y el borrador queda vinculado a cada caso. En la web, `OficioVariosCui` (elegir los
  CUI, el modelo y revisar), exportado en `publico.ts`. Barra arriba y flechas (`TablaDesplazable`) en las tablas de la
  analítica. Pruebas: `tests/test_oficios_cui.py`.
- **Una persona con copia puede responder** (2026-11-08, Edison: «incluso nos puede responder una persona de la con
  copia»): el control «quién respondió y quién falta» trae las copias del documento (`copias`, de «documentos.v1»). Una
  respuesta es de una copia si una persona lo fija («Esta respuesta es de», con las copias marcadas «con copia») o si
  quien la firma se reconoce sin duda en esa copia y no en un destinatario; si no, la regla de siempre. Las copias no
  suman a «faltan» ni a «respondieron»; `respuestas_por_destinatario` las incluye, para que el mapa una la respuesta al
  cargo de esa copia.

- **La priorización de los CUI** (2026-11-08, el pedido del asesor por Edison; criterio aprobado ese día, `qillqa/docs/decisiones.md`
  §Priorización de los CUI): `punku/priorizacion.py` (puro) calcula el semáforo de viabilidad de cada ficha de proyecto de
  inversión con lo que dejó la consulta del MEF (verde: viable con expediente técnico y sin paralización; ámbar: sin expediente,
  en formulación o sin consulta; rojo: desactivado, cerrado, no viable o paralizado; el semáforo del equipo manda), su urgencia
  (propuesto para un Presupuesto vigente, PIM del año poco devengado, paralizada, acciones pendientes) y su lugar en el cuadro:
  primero la región del despacho (REGION_DESPACHO o la de la mayoría de las fichas), luego otras regiones marcadas con el campo
  nuevo «De interés del despacho» (`interes_despacho`, en «Seguimiento»); las demás quedan sin prioridad. Viaja como campos de
  la fuente `casos` del motor de consolidados (`prioridad`, `bloque`, `viabilidad`, `viabilidad_motivo`, `urgencia`,
  `urgencia_motivo`, `interes`). Pruebas: `tests/test_priorizacion.py`.
- **Los modelos de oficio de un CUI** (2026-11-08): `punku/modelos_oficio.yml` (ocho: crédito suplementario, Presupuesto,
  financiamiento, pedido de información, seguimiento, reactivación de obra paralizada, acción de control, reiterativo) y
  `punku/oficios_cui.py`, que los llena con la ficha (el lugar con su artículo, el monto en letras, lo que dice el MEF; un
  párrafo sin su dato no se escribe) y pone primero los que sugiere la situación del CUI, con su motivo.
  `GET /api/entradas/casos/{id}/modelos-oficio` sirve la lista; `POST …/oficio` acepta además `con_copia` y `modelo` (para la
  bitácora del borrador), y la ficha expone `numero` y `estado` de sus documentos propios. En la web, `OficioCui` (la lista de
  modelos y el oficio armado para revisar; pantalla completa en el celular), exportado en `publico.ts` para las tablas de
  Consolidados de Qillqa y usado por la ficha de un CUI («Generar oficio»). Pruebas: `tests/test_oficios_cui.py`.
- **«recibidos.v1» ofrece `respuestas_por_destinatario` y `anexos`** (2026-11-08): de qué destinatario de nuestro oficio es
  cada respuesta (la regla o la elección del control «quién respondió y quién falta») y los anexos de cada recibido con el
  nombre de su documento; el mapa de relaciones de Qillqa dibuja cada respuesta saliendo del cargo de su destinatario y sus
  anexos después de ella.
- **Separar un PDF que trae varios documentos** (2026-11-08, Edison: «una entidad envía el original y los adjuntos en un
  solo PDF: que se separen solos al subir»; `separar.py`; `GET …/archivos/{aid}/separacion`, `POST …/archivos/{aid}/separar`): cada
  documento empieza donde aparece su encabezado de tipo y número (tolera el «N*» del OCR; una cita del cuerpo no corta); el
  primero queda en su lugar y los demás entran como anexos con su número por nombre; un oficio del despacho que viene dentro no
  se suma (ya está vinculado) y lo que sigue sin encabezado va como un anexo aparte; el PDF tal como llegó queda en Versiones
  («Recibido completo»). Se hace sola tras registrar (y tras el OCR), una vez, y a mano con «⋯ › Separar documentos…».
- **El expediente en un PDF** (`GET /api/entradas/{id}/expediente?ids=…`; «Expediente…» en Archivos): el principal y los
  anexos que se marquen, en su orden, en un solo PDF.
- **El remitente nunca es el destinatario ni el despacho** (Edison: «¿cómo va a salir como remitente el propio diputado?»):
  `cruzar_remitente` salta el bloque «Señor: …» y deja fuera a las personas e instituciones con las siglas del despacho; un
  contacto enlazado que no es quien firma no se muestra como remitente (`remitente_contacto_distinto`, con aviso).
- **Cada archivo se llama por el documento que es** (2026-11-08, Edison: «el prompt ya identifica el número y el tipo, y eso es el
  nombre del documento»): la pastilla del visor, la lista y el nombre en disco dicen lo mismo («Informe Externo N°
  D000193-2025-JUS/PGE-PPES»; `texto.nombre_documento`: el tipo con mayúscula inicial y sus tildes, el número tal cual). El
  principal que no es el oficio de envío guarda su identidad en `ficha_extra.ficha_principal`; «Hacer principal» la intercambia.
- **El visor ya no abre el diálogo de impresión** (`pdf_vista.py`; `GET …/pdf?vista=1`): algunos PDF del Estado traen
  `this.print()` al abrirse; para ver se sirve una copia sin esas acciones y se descarga el original firmado. PyMuPDF pasa a ser
  dependencia declarada (la versión de Qillqa).
- **La lista de archivos, en columnas** (número, documento, una línea, páginas, descargar y «⋯»), con dos avisos: un oficio
  nuestro devuelto como anexo y ya vinculado («no hace falta como anexo») y un principal que es solo un enlace.

### Corregido

- **Un Word, un Excel o una foto se sube tal cual; su PDF, aparte** (2026-11-09; la secretaria, después de la publicación
  de las 13:54: «sigue demorando registrar documentos en Mesa de Partes»; Edison: «no debe convertir a PDF, debe subir el
  documento original», y eligió «subir tal cual, PDF aparte»). No era OCR: un Excel de 27 MB tenía 16 380 columnas con
  formato y vacías (175 MB de XML), y al subirlo LibreOffice tardaba 23 s en pasarlo a PDF y openpyxl 25 s en leerlo, casi
  un minuto de barra antes de ver la fila. Ahora `formatos.reconocer` solo comprueba el archivo (instantáneo, y un formato
  malo se dice al subir); el original queda a la espera como llegó y la fila vuelve con la ficha de su nombre (el n.º STD,
  el tipo «hoja de cálculo»): 0,15 s. La copia de lectura en PDF (`formatos.copia_de_lectura`, para el visor, el cargo,
  unir y separar) se hace en segundo plano, una sola vez por archivo; la vista previa, registrar, unir y «Buscar parecidos
  por texto» la esperan si aún no está (`_en_espera`), y si la API se reinició a medias se vuelve a lanzar. Además, una
  hoja inflada se lee de una COPIA sin las celdas vacías de más (`formatos.aligerar_xlsx`): el mismo PDF y el mismo texto
  en unos 5 s en lugar de 48; el original queda intacto. Los PDF se leen como antes. Pruebas: `tests/test_formatos.py`.
- **Leer los PDF al registrar ya no congela Qillqa** (2026-11-09; la secretaria: «está un poco lento»). Al analizar, cada
  archivo se comparaba por texto con los 600 últimos recibidos dentro del bucle de la API: de 1,5 a 11 s en que nadie más
  recibía respuesta. Ahora la comparación y la ficha por reglas corren en segundo plano, las tejas de cada recibido se
  guardan entre lecturas (`_TEJAS` en `api_entradas.py`; se recalculan si su texto cambia) y `duplicados.cota` salta el
  cruce cuando el tamaño ya impide el parecido. Mismos parentescos (lo prueba `test_la_cota_no_cambia_ningun_parentesco`);
  en caliente, de 0,02 a 0,1 s por lectura.

- **Dos oficios en un registro, aunque la IA no nombre los archivos** (2026-11-09): un documento del resultado que trae
  `archivos: null` toma, en orden, el archivo del envío que nadie nombró (`reparto_de_documentos`); antes quedaba «no casó
  con ningún archivo». La caja «Respuesta lista» reconoce también dos bloques sueltos como varios documentos. El lector
  tolerante (una agenda sin fecha ya no impide registrar) vive en Qillqa, `servicios/pegado`.
- **Cada columna con su barra de desplazamiento** (2026-11-09, Edison: «ninguna muestra barra de desplazamiento
  vertical»): la lista y la ficha de Recibidos y de Fichas de caso, y Análisis y cuadros y Seguimiento de enviados, se
  desplazan con `Desplazable` de Tiqsi web, una barra fina y tenue que se ve aunque el navegador esconda la suya (Zen y
  Firefox en Linux). En la PC, Fichas de caso, Análisis y Seguimiento ocupan justo la ventana (antes Fichas restaba 120 px
  fijos y las otras dos desplazaban la página entera); en el celular, como antes, la página entera y sin barra.
- Quitar un oficio de traslado ya enviado reabre el recibido (antes solo lo hacía quitar la respuesta directa).
- «Hacer principal» dejaba en el anexo la ficha del documento que había subido.
- **Cómo se atiende un recibido** (2026-11-08, Edison: «no le respondimos: enviamos a otras instituciones para que le respondan»):
  cada oficio nuestro vinculado lleva un rol, «responde al remitente», «traslado a otra entidad» o «consulta antes de responder»
  (`ficha_extra.roles_vinculo`; `PUT /api/entradas/{id}/vincular/{doc}/rol`; `POST …/vincular` acepta `rol`). Un traslado firmado o
  enviado deja el recibido atendido; una consulta, nunca (falta responder). La cabecera dice «Traslado en curso» o «En consulta…;
  falta responder al remitente»; la bandeja, «Trasladado» o «En consulta»; la pestaña «Relaciones», «Cómo lo atendemos», con el
  rol de cada oficio y quién de sus destinatarios ya respondió.
- **El cargo del remitente en la institución o en la organización** (2026-11-08): si el del documento no coincide con ninguno de
  los dos del Directorio, la ficha los muestra lado a lado para elegir, guardar el del documento en uno u otro, o mantener los dos
  (`PUT /api/mesa-virtual/entradas/{id}/contacto` con `campo` y `sentido: mantener`); lo elegido pasa a los demás recibidos de la
  misma persona con el mismo cargo.
- **Lo que la Mesa de Partes aporta al motor de consolidados de Qillqa** (2026-11-08; `punku/consolidados.py`, `recibidos.v1.fuentes()` y
  `consolidado()`): cinco fuentes con sus campos y su procedencia (recibidos; fichas de caso con los campos de toda la tipología
  como `datos_<campo>`, sus documentos, oficios y acciones pendientes; acciones y compromisos; análisis especializados; oficios
  enviados con sus respuestas y los casos a que pertenecen). `Filtros.vacios()` y `filas_seguimiento()` en la analítica.
- **Una relación de proyectos (CUI) entra a las fichas** (`punku/importar_casos.py`; `POST /api/entradas/casos/importar`;
  `python -m punku.importar_casos relacion.csv --presupuesto 2027 --fuente "…" [--aplicar] [--mef]`): CSV, TSV o tabla Markdown;
  una ficha por CUI (la que existe se reutiliza y solo se le llena lo vacío); el monto de la relación en `monto_despacho`, lo
  propuesto en `presupuesto_propuesto` y la condición en `observaciones`; cada cambio al historial con la fuente `lista:<fuente>`;
  con `--mef`, la consulta del MEF que ya existe y las discrepancias de nombre, estado y monto anotadas, nunca corregidas; la
  provincia y el departamento del distrito por `directorio.v1.ubigeo` del anfitrión. Con `--resolver "<decisión>"` manda el MEF:
  la situación oficial de cada ficha queda con el estado del Banco de Inversiones y esa decisión como fuente, el nombre oficial
  es el del MEF y cada discrepancia queda anotada como resuelta (Edison, 2026-11-08). Tres campos nuevos en la tipología del
  proyecto de inversión (`monto_despacho`, `presupuesto_propuesto`, `observaciones`); `monto_inversion` dice que es del MEF.
- **«Expediente» en la ficha de un caso con clave** lleva al expediente consolidado de Qillqa (`/consolidados?expediente=cui:…`).

### Cambiado

- **Duplicados: metadatos primero, el texto solo si hace falta** (2026-11-09, Edison: «comparar cada PDF sería muy
  tedioso… de forma predeterminada debe identificar duplicados con los metadatos»). Al subir, lo registrado se compara por
  sus metadatos (huella del archivo y del texto, número del documento, remitente, fecha, páginas, STD y códigos) y solo los
  CANDIDATOS (`duplicados.candidato`: mismo número, STD o código; o remitente con la misma fecha o páginas; o fecha y
  páginas) traen su texto para confirmar «otra versión». Al pegar el resultado del prompt, sus metadatos se cruzan con lo
  registrado (`propuestas.parentescos`); si aparece «Puede ser otra versión», la casilla se desmarca. Comparar con todo lo
  reciente por texto queda como opción en cada archivo: «Buscar parecidos por texto» (`POST /api/entradas/parecidos`).

- **La Mesa de Partes, rediseñada** (2026-11-08, Edison: «interactivo, intuitivo, limpio y fácil de usar tanto en celular, tableta
  y PC, y que sea muy moderno»; `web/src/componentes/entradas/estilo.tsx` reúne las piezas comunes). Bandeja: la inicial de
  quien escribe en un círculo, la fila elegida con una barra de acento, buscador redondeado y un solo botón «Filtros» con su
  cuenta (selectores e interruptores en un panel), estados vacíos con su icono. Las cifras de arriba se tocan para filtrar y el
  periodo se elige en un control segmentado (Hoy, 7 días, 30 días). Ficha: «Responder» a la vista, «Más plazo», agendar y crear
  tarea como iconos, y copiar, archivar y eliminar en «⋯». Fichas de caso: un icono por tipo con el semáforo en su borde, los
  filtros en un panel y la barra propia (búsqueda, filtros, actualizar y «⋯»). Analítica: buscador, «Filtros» con los puestos
  como pastillas que se quitan de un toque y las cifras en una tarjeta que filtra al tocarlas. Seguimiento: la situación en un
  control segmentado y, en el celular, una tarjeta por oficio. El error de la mesa virtual en un recibido que no llegó por ella
  se lee en el panel y ya no salta como aviso rojo.
- **Recepción más limpia** (2026-11-08, Edison, con tres capturas): el archivo se llama igual en la lista y en el visor (el de la
  convención; el nombre con que llegó, al pasar el ratón); fuera la vía y «registrado por» de arriba (los dice la historia); el
  responsable junto a «Asignar»; **«Enlazar con un contacto existente»** busca en el Directorio y vincula la persona (con su
  institución) o la institución; fuera las marcas de origen («a mano», «del resultado del prompt», «leídos del PDF»); en
  «Análisis», una línea por descripción, sin «También suelen caber» y el contexto en una línea. Las finalidades del catálogo de
  prompts (26 perfiles, 11 del anfitrión, 44 miradas de Inteligencia Legislativa) caben en una frase de 90 caracteres.
- **Tres campos sin cruces** (2026-11-08, Edison: «definir bien qué es cada formulario para no duplicar»): **tipo documental**
  (`clase`, la forma), **relación con el despacho** (`categoria`: comunicación nueva, respuesta a un oficio, seguimiento,
  complementa otro documento; el pedido de información solo si responde) y **materia** (`tipo_documental`, solo temas:
  `tipologia.MATERIAS`); `perfil_de` y `caso_de` miran también el pedido y la clase. Los 28 recibidos se releyeron: fecha que
  lleva el documento, referencia literal, departamento, provincia y distrito, relación y materia (con deshacer).
- **El cargo acordado con el Directorio pasa a todos los recibidos de la misma persona** (Edison: «si en uno ya lo actualicé, debe
  actualizarse en los demás»).
- **Alineado**: los códigos en dos columnas (rótulo | valores); las filas de «Fichas de caso» con columnas fijas (clave · lugar;
  documentos · situación); las secciones de la ficha con aire; cada ficha dice de dónde nació (la relación del despacho, un
  análisis, una persona) y si aún no la sustenta un documento.
- **Nada de nubes de pastillas** (2026-11-08, Edison; `../qillqa/docs/decisiones.md` §Nada de nubes de pastillas): al registrar documentos, los datos de cada archivo van en una línea y sus avisos uno por línea; en el proyecto de ley recibido, el pedido, el plazo, la prioridad y el número en una línea; los análisis recomendados y las normas que cita un recibido son listas (`ListaCatalogo`), con su finalidad o su vigencia a la vista.

- **Nada en mayúsculas** (2026-11-08, Edison: «nada de pura mayúscula en ninguna parte de la Mesa de Partes»): `punku/texto.py::sin_gritos`
  baja a mayúscula inicial lo escrito todo en mayúsculas (modo oración para asuntos, nombres de proyecto y situaciones; modo título
  para entidades y unidades), conservando siglas, códigos y los nombres propios que siguen a «distrito de», «I.E.», «UGEL»…; se
  aplica al leer el PDF, al guardar una ficha de caso y al traer el MEF, y la web lo repite en pantalla (`sinGritos`).
- **Bandeja**: la tercera línea de cada fila empieza por el plazo en una columna fija (alineado), sigue el estado y lo que importa de
  un vistazo (cómo atiende el pedido, «responde al 0014», por revisar); el asunto, sin gritar.
- **«Fichas de caso»** (antes «Casos y CUI»; Edison: «no solo recibimos casos o CUI»): pestañas por tipo con su cuenta; cada fila con el
  título, la clave, la entidad, el lugar, cuántos documentos la sustentan (o desde cuándo existe sin ellos) y la situación; la ficha
  dice de dónde viene (creada el…, N documentos, con datos de análisis) y agrupa sus campos por secciones declaradas en
  `tipologia.yml` (`grupos:` del tipo de caso: «El proyecto», «Según el MEF», «Lo que pide el despacho», «Seguimiento»).
- **Tipo documental = la forma; materia = de qué trata** (2026-11-08, Edison: «“respuesta a un pedido de información” no es un tipo
  documental como oficio o memorando; es otro dato del documento»): la `clase` es el tipo documental en sentido estricto (oficio,
  memorando, carta, solicitud, invitación, citación, informe, informe técnico, acta, resolución, expediente técnico, contrato,
  proyecto de ley, hoja de cálculo, presentación, fotografía, otro) y `tipo_documental` pasa a llamarse **Materia** en la ficha, la
  ficha del anexo, la analítica y el contexto de los prompts; los tipos que solo dicen la forma (`tipologia.FORMAS`) no se ofrecen
  como materia (`forma: true` en `GET /api/entradas/tipologia`).
- **Asunto literal sin gritar**: `entradas.normalizar_asunto` baja a mayúscula inicial un asunto escrito todo en mayúsculas
  (siglas y códigos intactos) al leerlo del PDF y al guardarlo; la categoría «Respuesta a un oficio» (sin «propio») y la ayuda de
  las listas solo en el desplegable, no bajo lo elegido.
- **Pantallas breves** (Edison: «precisas, concisas y entendibles, no extensas ni abrumadoras»): «Respuestas y relaciones» muestra
  el número del documento nuestro y, en una línea, cómo atiende el pedido y el estado (el asunto, al pasar el ratón); cada
  respuesta, solo fecha y tipo; «Casos» sin «vinculado puesto a mano» y con los códigos en una línea por tipo, las normas una vez
  y «Agregar un código» detrás de un botón.
- **El remitente, como lo dice el documento, de acuerdo con el Directorio** (2026-11-08, Edison, con captura: «el cargo no concuerda
  con el documento… los datos del remitente deben sincronizar con el módulo de Directorio»): la ficha muestra el cargo que firma el
  documento (antes lo pisaba el cargo vigente de la persona del directorio: `remitente_cargo` es el del documento y
  `remitente_cargo_directorio`, el del directorio); en «Recepción», la sección Remitente (nombre, cargo, institución) avisa cuando
  difieren y los pone de acuerdo con un toque en el sentido que se elija (`PUT /api/mesa-virtual/entradas/{id}/contacto`, por
  `directorio.v1.actualizar_persona`, que respeta lo que dicta una cuenta de Qillqa y deja bitácora).
- El gráfico de barras de la analítica es el de Tiqsi web (`GraficoBarras`), con copia de la imagen al portapapeles.

- **Segunda entrega del laboratorio** (noche del 2026-11-07, Edison: «una colección organizada de prompts especializados… la Mesa
  de Partes debe permitir utilizar el sistema de análisis de Inteligencia Legislativa»; `../qillqa/docs/arquitectura.md` §40 K–P):
  - **veintiséis perfiles** en `tipologia.yml` (categoría, finalidad, qué establece, qué necesita, qué ficha alimenta, su prompt
    en `prompts/06 legislativo/analisis/`) y `recibidos.v1.prompts()` los aporta al catálogo de prompts de Qillqa; siete tipos
    documentales nuevos (proyecto de inversión, ejecución presupuestal, informe de control, documento judicial, contrato,
    emergencia, servicio público);
  - el **contexto** del análisis lleva los anexos, el pedido original del despacho y lo que sabe Inteligencia Legislativa según el
    perfil; el caso del análisis es el del tipo que el perfil alimenta; `GET /api/entradas/{id}/inteligencia` (acervo, normas
    citadas con vigencia, el proyecto del Congreso de cada código) y la ficha del caso de proyecto de ley enlaza la del Congreso;
  - cada respuesta vinculada a un documento propio lleva el número del pedido como código `pedido` y entra al caso «Pedido de
    información» de ese oficio (`codigo_del_pedido`); la clave del caso del pedido empieza en la primera cifra;
  - el **MEF** trae la ejecución por año (`traeDevengSSIBI`: PIA, PIM, certificado, devengado, girado), el avance financiero, el
    plazo, la modalidad y los beneficiarios; sin «S/ 0.00» cuando el dato no existe;
  - **OCR** también cuando la capa de texto es ilegible (`texto_ilegible`, `--force-ocr`);
  - web: «Análisis» elige del catálogo (recomendados por tipo y códigos; los de Inteligencia Legislativa abren su laboratorio con
    el documento), copia el análisis entero o por secciones y su tabla de datos; «Casos» muestra lo que sabe Inteligencia
    Legislativa; el cuadro de casos y las tablas de la analítica se copian (Excel, Calc, Word, Markdown) y se exportan.

### Cambiado

- **Un dato, un solo lugar en la web** (2026-11-08, Edison: «hay mucha duplicidad… abrumador… revisa toda la mesa de partes»):
  la cabecera del recibido es el único sitio que dice el estado, el registro, el STD, el documento con sus páginas, el
  remitente y las fechas (los números se copian con un toque en su pastilla; «respuesta a pedido» y «responde a» en una
  sola); «Recepción» deja de repetirlos y queda con la vía, quién registró y atiende, Asignar / En atención, cargo e
  institución del remitente, referencia, resumen, archivos e historia; «Ficha» no repite la línea del documento ni los chips
  de archivos cuando el visor está a la vista, ni las notas «Archivo: …» y «se gestionan en…»; «Mesa virtual» sin expediente,
  nombre ni su propia lista de archivos (la pinta una vez `GestionArchivos`); «Eliminar» y «Descargar el PDF» una sola vez;
  los títulos de caso sin el «Tipo clave» que ya se pinta aparte (`sinPrefijo`); las descargas de la analítica solo junto a
  su tabla. La misma mañana, con otra captura («hay mucha información en la cabecera; esos datos, mover donde
  correspondan»): la cabecera queda con el asunto y las acciones; el estado, el plazo, el registro o el expediente, el STD,
  la campaña, el documento con sus páginas, sus fechas y su remitente van una vez al principio de «Recepción» / «Mesa
  virtual» (`datosRecibido`), y el tipo de respuesta a pedido con «responde a», en «Respuestas y relaciones».

### Corregido

- Al hacer principal a un anexo no se intercambiaban el texto, su huella, el formato ni el original: el recibido quedaba con el texto
  del otro archivo (lo sufrió el REC-2026-00010: su búsqueda, sus códigos y el contexto de los prompts leían el memorando y no el
  oficio). Se intercambian todos (2026-11-08).
- El `PUT /api/entradas/{id}` dejaba caer `tipo_documental`, `departamento`, `provincia` y `distrito`: el tipo que elegía la
  secretaria no se guardaba (2026-11-07).

- **La Mesa de Partes como laboratorio documental** (2026-11-07, Edison con dos audios del equipo; `../qillqa/docs/arquitectura.md` §40):
  - **duplicados de verdad** (`duplicados.py`): solo el MISMO archivo (por su original) impide registrar; el mismo
    registro del STD es el mismo envío (la causa de que cinco archivos de una respuesta salieran «repetidos»); mismo
    contenido y otra versión se avisan y la persona decide; compartir un CUI es estar relacionados;
  - **cualquier formato** (`formatos.py`): PDF, Word, Excel, CSV, PowerPoint, OpenDocument, texto e imágenes (también TIFF
    de varias páginas), por su firma de bytes; el original se conserva en `.original/` y se descarga; las hojas y el CSV
    se leen como tabla; 60 MB por archivo;
  - **identificadores** (`identificadores.py`, tabla `entrada_identificadores`): CUI, SNIP, proyecto de ley, expediente,
    pedido, resolución, norma, RUC y hoja de ruta, rotulados; también tras el OCR de un escaneo;
  - **tipología abierta** (`tipologia.yml`): tipos documentales por su contenido, perfiles de análisis y tipos de caso con
    sus campos; un tipo nuevo no toca el código;
  - **casos** (`casos.py`, `api_casos.py`): la ficha del proyecto por su CUI, del proyecto de ley, del pedido, de la
    actividad; vínculos por regla verificable, acciones, historial con fuente, situación oficial con su fuente, oficio del
    caso, exportación a Excel y Markdown; **la consulta de inversiones del MEF** (`mef.py`) para el cuadro de los CUI;
  - **análisis especializado** (`analisis.py`, `api_analisis.py`, prompt 26): el contexto del caso para la IA, el resultado
    guardado íntegro y aplicado fila por fila;
  - **la ficha de cada archivo** (`EntradaArchivo.ficha`, `PUT …/archivos/{aid}/ficha`): el visor y la ficha muestran el
    mismo archivo; la lista de archivos vive en «Recepción»;
  - **analítica** (`api_analitica.py`, `exportar.py`): indicadores, gráfico por dimensión, tabla dinámica, registros
    filtrados y el seguimiento de lo enviado, con descarga en Excel y CSV;
  - «No podrá asistir»: el oficio de agradecimiento y excusa de una invitación;
  - `recibidos.v1.resumen` y `caso_por_clave` para los canales externos (Telegram);
  - `python -m punku.laboratorio rellenar [--aplicar]`: lo ya registrado, al día (simula; registro para deshacer).
- **Lo que se pega de la IA llega a la ficha** (2026-11-03, Edison: «la secretaria pega los resultados de la IA pero no se
  reflejan en los formularios»; el registro de la API no tenía ni una llamada a `/pegar`): «Pegar la respuesta» abría la
  subida sin caja y lo pegado se perdía; ahora hay una caja antes de subir los PDF y lo pegado se aplica solo al leerlos.
  Pegar el resultado en CUALQUIER parte de la subida o de la ficha (un campo, el cuerpo) lo lee y lo aplica
  (`lectura.ts::formatoPegado`); en la ficha de un recibido ya registrado, pegar lee, aplica y GUARDA de una vez (antes
  había que «Leer», «Aplicar» y además «Guardar cambios»). El resultado del prompt 25 pegado en la ficha va a «Proyecto de ley».
- **Varios documentos en un envío** (2026-11-03, Edison: «ese señor ha enviado oficios, memorandos, informes: el prompt debe
  reconocer cada documento y registrarlo con sus datos»): con el esquema `documento-recibido` v8, `/pegar` lee cada
  documento (`documentos`) con sus cruces y dice qué archivos son de cada uno (`propuestas.reparto`,
  `entradas.reparto_de_documentos`); la subida pasa a «Documentos distintos», da a cada documento su ficha y deja sus
  anexos dentro de él («Registrarlo aparte» los separa). Un recibido por documento, con su número, su plazo y su respuesta.
- **Eliminar cualquier recibido** desde la cabecera de su ficha (2026-11-03): ya no solo el último número del año; el de uno
  intermedio queda reservado en la papelera y vuelve con él al restaurarlo.
- La clase `memorando` y la categoría `proyecto_ley`; un escaneo cuyo nombre es el del documento («OFICIO 000382 2026 IN DM
  20261027.pdf») da el tipo, el número y la fecha, y ya no queda de asunto (`entradas.documento_de_nombre`).
- **«Proyecto de ley» en cada recibido** (2026-11-03, Edison: «nos llegan varias proposiciones de proyectos de ley al
  correo, al STD o por WhatsApp; identificar los datos y compartir a Telegram, y que la mesa de partes ya tenga esa
  capacidad»): la pestaña copia el prompt 25 de `06 legislativo` con la ficha del recibido debajo, lee lo que devuelve
  la IA (`POST /api/entradas/{id}/proyecto-ley/leer`, bloque `proyecto-ley-recibido` por «pegado.v1») y lo guarda en
  el recibido (`PUT /api/entradas/{id}/proyecto-ley`, columna `entradas.proyecto_ley`; `DELETE` lo quita). «Guardar y
  compartir» emite `entrada.proyecto_ley` por la bandeja: Qillqa lo cuenta en el canal Proyectos de ley y en el grupo de
  Telegram; «Guardar sin compartir», no. «Copiar el mensaje» lleva el texto del grupo a WhatsApp o Telegram. La lista
  marca los recibidos que traen uno (`proyecto_ley`). Pruebas: `tests/test_punku.py`, `web/pruebas/proyectoLey.test.ts`.
- **La Mesa de Partes en orden: «Recepción», OCR en el mismo PDF, nombres y carpetas, papelera y el principal que dice
  el prompt** (2026-10-31, Edison):
  - **«Recepción»** para lo registrado a mano (subido, por correo, por el STD, en mano), con la gramática de «Mesa
    virtual»: estado y por dónde llegó, el número de registro y el del STD con «copiar», «Asignar» / «En atención» /
    «Eliminar», el remitente con «¿Guardar al remitente en el directorio?» (ahora también sin trámite de la mesa
    virtual: propone el remitente de la ficha), el documento, sus archivos y su historia (`entradas.historia`). Abre ahí
    lo que no llegó por la mesa virtual;
  - **fuera la pestaña «Texto»**: el OCR se aplica al MISMO PDF (`archivo.ocr_en_sitio`, ocrmypdf `--skip-text`, solo a
    los escaneos, en el fondo tras registrar); el original queda intacto en `.original/` y la mesa virtual sigue
    entregando al remitente lo que presentó, con su huella. El texto alimenta el buscador, los cruces y Yachay como
    antes; lo vacío de la ficha se llena con lo que se lee. Raphi ya no sugiere OCR;
  - **la convención de lo recibido** (`punku/archivo.py`): número de registro `REC-AAAA-NNNNN` (correlativo por año; lo
    de la mesa virtual lleva su `MPV-AAAA-NNNNN`), una carpeta por recibido `recibidos/AAAA/<número>/`, principal
    `<número>_Remitente_Asunto.pdf`, anexos `ADJ-<número>_NN-Que-contiene.pdf`, subsanaciones `SUB-`, respuesta de la
    mesa `RESP-`, versiones `VER-`. El nombre sigue a la ficha (corregir el asunto, describir u ordenar un anexo
    renombra). `python -m punku.archivo migrar [--aplicar]` lo aplica a lo ya registrado: simula, respalda en
    `$RESPALDOS_DIR/punku/`, numera lo de antes con los números que tenía reservados (en el orden en que llegó), mueve,
    ordena los restos sin fila (`.retirados/`, `.sin-registro/`), verifica y deja `UNDO.sh`; `python -m punku.archivo
    ocr [--aplicar]`, la capa de texto de lo ya registrado. Las carpetas de trabajo pasan a `recibidos/.por-confirmar/`
    y `recibidos/.recepcion/`;
  - **eliminar a la papelera** (`punku/papelera.py`, `DELETE /api/entradas/{id}`, `GET /api/entradas/papelera`,
    `POST …/papelera/{id}/restaurar`): con confirmación, «Deshacer» en el aviso y «Filtros → Papelera»; 30 días para
    restaurar con su número y sus archivos, después se descarta sola. Como en Gestión documental, solo el último número
    de su año (el siguiente que se suba lo vuelve a tomar); nunca lo de la mesa virtual ni lo que ya tiene respuesta;
    lo que se volvió a subir no se restaura encima;
  - **el principal que dice el prompt** (esquema `documento-recibido` v7, `principal`): al subir, ese archivo pasa
    adelante con la ficha del pegado y los demás quedan como sus anexos, descritos; en la ficha, «Hacer principal»
    (la estrella de cada anexo y el aviso del pegado; `PUT /api/entradas/{id}/archivos/{aid}/principal`);
  - **el visor recorre todo**: lo que el remitente presentó por la mesa virtual (anexos, subsanaciones, también
    imágenes) y la respuesta que se le entregó; eso se ve y no se edita.
- **Un recibido con varios archivos; el resultado del prompt, en una sola acción** (2026-10-31, Edison: «cuando subo
  un documento no se están reconociendo o no se están guardando los resultados del prompt… llegan 3, 4, 5 o más
  archivos y esos archivos deben estar en un solo lugar»):
  - un recibido tiene un principal y sus anexos, en orden, en una sola carpeta (`entrada_archivos`; nombres
    `02_Informe-tecnico.pdf`, hoy `ADJ-<número>_02-…`); el visor los recorre con una pastilla por archivo, en la ficha, en la tercera columna y
    en el celular; la lista dice «N archivos»;
  - al subir, varios archivos son por omisión un solo documento con anexos («Documentos distintos» los separa); en la
    ficha se agregan más, se reordenan, se describen y se quitan (`/api/entradas/{id}/archivos`; lo quitado va a
    `entradas/_retirados/`);
  - «Unir otros recibidos…» junta lo que ya se registró por separado: simula por omisión con la vista de cómo
    quedaría; al unir, los otros pasan a anexos y quedan archivados con `unida_a` y una nota (`POST /api/entradas/{id}/unir`);
  - el resultado del prompt se aplica al pegarlo (`PegadoDirecto`), sin «Leer» ni «Aplicar»; lo que quedó sin aplicar
    se aplica al registrar, y si no se puede leer no se registra nada y se dice por qué; las descripciones de los
    anexos llegan del prompt (`anexos`, por nombre de archivo o por orden).
- **Las respuestas, vinculadas solas a nuestro documento; quién respondió y quién falta; las cifras** (2026-10-28,
  Edison: «que cada respuesta que llega por Mesa de Partes quede vinculada sola a nuestro documento enviado, con un
  mapa de quién respondió y quién falta»; la secretaria: «un panel pequeño para ver cómo van los recibidos»):
  - al registrar, la Referencia que cita nuestro documento con serie, número, año y siglas lo vincula
    (`responde_a_documento_id`, con la relación y la actuación de `documentos.v1.respuesta_recibida`); sin año, sin
    siglas o solo por expediente o STD queda como propuesta (`responde_a_propuesto`, `responde_a_motivo`) que se
    confirma o se descarta en la ficha (`POST/DELETE /api/entradas/{id}/responde-a`); corregir el vínculo por `PUT`
    también avisa a Gestión documental (`documentos.v1.respuesta_retirada`);
  - quién respondió y quién falta por destinatario (`GET /api/entradas/control/{doc}`, `entradas.asignar_destinatario`
    por las palabras propias de cada uno; `PUT /api/entradas/{id}/destinatario` lo fija a mano), en la ficha con el
    mapa centrado en el documento y en la pestaña «Respuesta» del documento enviado;
  - la franja de cifras sobre la lista (`GET /api/entradas/estadisticas`: hoy, 7 o 30 días, por tipo, entidad y estado,
    respuestas, las que faltan y lo por confirmar), con filtros `responde`, `propuesta` y `desde`;
  - la pasada que vincula lo ya registrado (`POST /api/entradas/respuestas/vincular`, simula por omisión;
    `/respuestas/deshacer`).
- **Respuestas a los pedidos de información del despacho** (2026-10-27, la misma noche; Edison: «eran las respuestas a
  los pedidos de información que nosotros hacíamos»): `pedido` pasa a ser el tipo de respuesta (atiende, parcial,
  deriva, prorroga), para conocimiento y sin plazo; se reconoce también por el oficio propio que pedía información
  (`entradas.es_pedido_de_informacion`, al registrar y en la pasada); los valores de la primera versión se migran al
  arrancar. La vista pasa a «Respuestas a pedidos» con «Sin revisar» y el oficio que responde en cada fila; el
  resumen trae `sin_revisar` en vez de `sin_responder`, `respondidos` y `vencidos`. Reemplaza la entrada de abajo.
- **Pedidos de información** (2026-10-27, Edison: «el diputado quiere tener acceso a toda esa documentación»): el
  recibido lleva `pedido` (acceso a la información, respuesta de entidad, pedido ciudadano) y `pedido_senal`; una sola
  regla, `entradas.pedido_de`, al registrar un PDF y en la mesa virtual, con su plazo (10 o 15 días hábiles) y su
  interruptor (`GET/PUT /api/entradas/pedidos/ajuste`); `GET /api/entradas?pedido=&institucion=`,
  `GET /api/entradas/pedidos/resumen` y la pasada sobre lo ya registrado (`POST /api/entradas/pedidos/clasificar`, que
  simula por omisión, y `/pedidos/deshacer`). En la web, la vista «Pedidos de información» con sus pastillas
  (`PedidosInformacion.tsx`), el subtipo en la fila, en la ficha y en el formulario («Automático: …»).
- «Raphi ▸» junto al PDF de un recibido (OCR, sello, comprimir, foliar), si Raphi está montada; solo descarga (Raphi R6, 2026-10-27).
- **Los recibidos que contestan un oficio, por su id** (2026-10-26): `GET /api/entradas?responde_a=<id>` lista los que
  responden ese oficio propio, archivados incluidos; el visor del oficio en Gestión documental los muestra en su
  pestaña «Respuesta».

### Añadido

- **El plazo de un recibido en días hábiles y «Pedir ampliación»** (2026-10-22, Edison: «tenemos de 7 a 15 días para
  responder, cuando corresponda; un botón para ampliar el plazo creando un documento, similar a reiterar»): junto al
  plazo, «7 hábiles» y «15 hábiles» desde la recepción (`GET /api/entradas/plazo`); «Responder» sin plazo propone 15.
  «Pedir ampliación» (`POST /api/entradas/{id}/ampliacion`) crea el borrador del oficio al remitente con 5, 7, 10 o 15
  días hábiles más y corre el plazo; queda en `entradas.ampliaciones` y la conciliación no lo toma por respuesta.
- **La bandeja de recibidos, menos abrumadora** (2026-10-22, Edison): cada fila como en una bandeja de correo (punto de
  nuevo, remitente, fecha, asunto y una línea tenue con estado, atención, plazo, responsable y lo demás; solo el plazo
  vencido o por vencer y «por revisar» llevan color) y los filtros bajo «Filtros», con su conteo.
- **Punku nace** (2026-10-22, fase 10.3 de Qillqa): la Mesa de Partes sale de Qillqa (commit `3100190`) con su backend
  (`punku/`: sus API, la mesa virtual pública con su cargo en PDF, su base propia, sus puertos, su contrato
  «recibidos.v1», sus eventos y el arranque solo), sus pruebas, su paquete web `@qillqa/punku` (con su página pública y
  su superficie pública) y las pruebas de su lógica, su página sola y la receta de su demo (`demo/`, sobre
  `tiqsi.demo`); su prueba de fronteras exige que no importe nada de Qillqa.
