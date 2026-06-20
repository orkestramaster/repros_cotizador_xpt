# Bot de cotización de reprogramaciones por WhatsApp

Automatización que recibe por WhatsApp `marca, modelo, año`, identifica la
motorización y el ECU/MCU con Gemini, verifica compatibilidad contra la lista
oficial de AutoTuner y responde con disponibilidad y precio en MXN.

## Cómo funciona

1. El cliente escribe por WhatsApp (ej: `Volkswagen Golf 2019`).
2. Gemini interpreta el mensaje y busca las motorizaciones del vehículo.
3. Si hay varias, el bot pregunta cuál (con opciones numeradas).
4. Determina marca de ECU + ECU + MCU.
5. **No BMW/MINI:** verifica que ECU+MCU estén en `data/compatibility.json`
   (extraído del PDF oficial de AutoTuner).
6. **BMW/MINI:** aplica reglas propias por motor (MHD / Bootmod3) + desbloqueo 2020+.
7. Responde: `Sí la hay` + datos + precio, o `No la hay` + motivo.

## Estructura

```
autotuner-bot/
├── app/
│   ├── main.py            # FastAPI + webhook WhatsApp
│   ├── config.py          # variables de entorno
│   ├── whatsapp.py        # enviar / parsear mensajes (Cloud API)
│   ├── gemini.py          # cerebro IA (motor, ECU/MCU) con búsqueda web
│   ├── compatibility.py   # consulta el dataset de AutoTuner
│   ├── pricing.py         # tabla de precios y reglas (BMW/MINI incluidas)
│   ├── conversation.py    # máquina de estados de la conversación
│   └── state.py           # estado por usuario (en memoria, TTL 30 min)
├── data/compatibility.json  # 767 ECUs compatibles (AutoTuner)
├── tests/test_logic.py    # tests de precios y compatibilidad
├── Dockerfile
├── render.yaml / railway.json
├── requirements.txt
└── .env.example
```

## Tabla de precios (MXN)

| Grupo | Stage 1 | Stage 2 | Marcas |
|---|---|---|---|
| A | 12,000 | 14,000 | VW, Fiat, Ford, Subaru, Seat, Suzuki, Honda, Toyota, Chirey, Chevrolet, Chrysler, RAM, GMC, Dodge, GAC, Geely, Haval, Hyundai, Renault, JAC, Jaecoo, Jeep, Kia, Mazda, MG, Mitsubishi, Nissan, Peugeot |
| B | 14,000 | 16,000 | Audi, Mercedes, Buick, Cadillac, Abarth, Cupra, Acura, Infiniti, Mustang, Volvo |
| C | 18,000 | 20,000 | Porsche |

**No soportadas:** Aston Martin, McLaren, Ferrari, Bentley, Jaguar, Lamborghini, Land Rover, Maserati.

**BMW / MINI** (reglas propias, sin AutoTuner):

| Motores | Método | Precio |
|---|---|---|
| N13, N54, N55, B58, S55, S58 | MHD | 16,000 |
| S63 | MHD | 20,000 |
| N20, N26, B46, B48 (BMW y MINI) | Bootmod3 | 15,000 |

Recargo **desbloqueo** para BMW/MINI año **2020+**: **+16,500** (siempre).

## Probar la lógica en local

```bash
python3 tests/test_logic.py
```

## Variables de entorno

Copia `.env.example` a `.env` y rellena:

| Variable | Qué es | Dónde obtenerla |
|---|---|---|
| `WA_VERIFY_TOKEN` | Token que tú inventas | Lo defines tú; debe coincidir en Meta |
| `WA_ACCESS_TOKEN` | Token de acceso de WhatsApp | Meta > WhatsApp > API Setup (usa token permanente de System User) |
| `WA_PHONE_NUMBER_ID` | ID del número | Meta > WhatsApp > API Setup |
| `GEMINI_API_KEY` | API key de Gemini | https://aistudio.google.com/apikey |
| `GEMINI_MODEL` | Modelo (def. `gemini-2.5-flash`) | — |

## Despliegue en Railway (recomendado)

1. Sube esta carpeta a un repositorio de GitHub.
2. Entra en https://railway.app → **New Project** → **Deploy from GitHub repo**.
3. Railway detecta el `Dockerfile` y construye automáticamente.
4. En **Variables**, añade todas las del `.env.example` con tus valores reales.
5. En **Settings → Networking → Generate Domain**: obtienes una URL pública HTTPS,
   ej: `https://bot-reprogramaciones.up.railway.app`.
6. Comprueba que responde: abre `https://TU-URL/health` → debe devolver
   `{"status":"ok","compatibility_entries":767}`.

### Alternativa: Render
1. https://render.com → **New → Web Service** → conecta el repo.
2. Render lee `render.yaml` (runtime Docker). Añade las variables de entorno.
3. Te da una URL HTTPS y un healthcheck en `/health`.

## Conectar el webhook de WhatsApp (Meta)

1. En https://developers.facebook.com crea una app de tipo **Business** y añade
   el producto **WhatsApp**.
2. En **WhatsApp → Configuration → Webhook**:
   - **Callback URL:** `https://TU-URL/webhook`
   - **Verify token:** el mismo valor que pusiste en `WA_VERIFY_TOKEN`.
   - Pulsa **Verify and save** (Meta llamará al GET `/webhook`).
3. **Webhook fields:** suscríbete a `messages`.
4. En **API Setup** copia `Phone number ID` y genera el `Access token`
   (para producción, crea un **System User** con token permanente).
5. Envía un WhatsApp de prueba al número y verifica la respuesta.

## Notas y limitaciones

- **Fiabilidad del ECU/MCU:** Gemini lo deduce con búsqueda web; el ECU exacto
  no siempre es público. Si no hay certeza, el bot pide el dato o deriva a un
  asesor en lugar de inventar un precio.
- **Lista de AutoTuner:** `data/compatibility.json` es una foto del PDF oficial
  (fecha de export incluida en el JSON). Conviene **regenerarla periódicamente**
  descargando el PDF actualizado desde
  `https://www.autotuner.com/cdn/shop/files/compatibility-list.pdf`.
- **Estado en memoria:** funciona con una sola instancia. Si escalas a varias
  réplicas, cambia `app/state.py` por Redis (misma interfaz `get/set/clear`).
- El bot responde el webhook en background porque la IA tarda varios segundos
  y Meta exige respuesta rápida (HTTP 200 inmediato).
