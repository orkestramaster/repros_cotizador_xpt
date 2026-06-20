# Despliegue en DigitalOcean (sin dominio propio)

Droplet: **206.189.224.33** · Hostname HTTPS: **206-189-224-33.nip.io**
Webhook final: **https://206-189-224-33.nip.io/webhook**

> nip.io resuelve ese hostname a tu IP automáticamente, sin configurar DNS.
> Caddy emite el certificado SSL (Let's Encrypt) solo. WhatsApp lo acepta.

---

## Paso 1 — Subir el proyecto al servidor (desde tu Mac)

Abre la Terminal de tu Mac, ve a la carpeta donde está `autotuner-bot/` y copia
todo al droplet (incluye el `.env` con tus llaves):

```bash
# Ajusta la ruta a donde guardaste la carpeta autotuner-bot
scp -r autotuner-bot root@206.189.224.33:/opt/
```

(Si tu usuario no es `root`, usa `tu_usuario@206.189.224.33` y luego `sudo`.)

## Paso 2 — Entrar al servidor y desplegar

```bash
ssh root@206.189.224.33
cd /opt/autotuner-bot
chmod +x deploy.sh
./deploy.sh
```

El script instala Docker (si falta), abre los puertos 80/443, y levanta dos
contenedores: la app (FastAPI) y Caddy (HTTPS). La primera vez Caddy tarda
~30 segundos en emitir el certificado.

## Paso 3 — Comprobar que funciona

```bash
curl -s https://206-189-224-33.nip.io/health
```

Debe responder: `{"status":"ok","compatibility_entries":767}`

Si ves error de certificado, espera 1 minuto (Caddy aún lo está emitiendo) y
reintenta. Revisa logs con: `docker compose logs -f caddy`

## Paso 4 — Conectar el webhook en Meta

1. https://developers.facebook.com → tu app → **WhatsApp → Configuration**.
2. En **Webhook** pulsa **Edit**:
   - **Callback URL:** `https://206-189-224-33.nip.io/webhook`
   - **Verify token:** `xpt_verify`
   - **Verify and save** (Meta llamará al GET y debe validar).
3. En **Webhook fields** suscríbete a **messages**.

## Paso 5 — Probar de punta a punta

Manda un WhatsApp a tu número de prueba, por ejemplo:

```
Volkswagen Golf 2019
```

El bot debería identificar el motor, verificar compatibilidad y responder con
precio (o pedir el motor si hay varios).

---

## Operación

| Acción | Comando (en /opt/autotuner-bot) |
|---|---|
| Ver logs de la app | `docker compose logs -f app` |
| Reiniciar | `docker compose restart` |
| Parar | `docker compose down` |
| Actualizar tras cambiar código | `docker compose up -d --build` |
| Cambiar llaves | edita `.env` y `docker compose up -d` |

## Importante

- **Token de WhatsApp temporal:** el actual (`EAA...`) caduca en ~24h. Para
  producción, en Meta crea un **System User** y genera un token permanente;
  luego pégalo en `.env` y `docker compose up -d`.
- **Seguridad:** el `.env` tiene tus llaves. No lo subas a repos públicos
  (ya está en `.gitignore`). Si lo expusiste, rota las llaves.
- **Puertos:** si usas el firewall de DigitalOcean (Cloud Firewall), abre
  también ahí los puertos **80** y **443** además de ufw.
- **Actualizar lista AutoTuner:** vuelve a generar `data/compatibility.json`
  desde el PDF oficial cada cierto tiempo y redepliega.
