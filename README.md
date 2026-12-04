# MacroCompass V2 (Macro-First & Metodología BofA Bull & Bear)

Brújula macroeconómica + sistema de alertas automáticas que pondera **70% fundamentos macroeconómicos puros** (liquidez Fed, política monetaria, crecimiento económico, inflación y estrés crediticio/financiero) y **30% mercado y posicionamiento estilo BofA Bull & Bear / 3Ps** (sobreextensión tech/semis, amplitud US y global, volatilidad Nasdaq y flujos cross-asset).

Convención única `0–100` (y escala equivalente `0.0–10.0` BofA): **`< 25` Capitulación (banda verde · compra escalonada)** → **`≥ 80` Euforia extrema (banda roja · toma parcial de beneficios)**.

---

## Arquitectura

- **Backend (`/backend`)**: Python 3.12+, FastAPI, `yfinance`, `fredapi` (con fallback automático al CSV público de FRED `fredgraph.csv`), `pandas`, `numpy` y caché local en **SQLite**. Ingesta **23 series de FRED** + **36 activos de Yahoo Finance** con retardos de publicación causales verificados por tests anti *look-ahead*.
- **Frontend (`/frontend`)**: Next.js (App Router), TypeScript, Tailwind CSS y Recharts con estética editorial clara: **Velocímetro semicircular BofA**, **Sub-Scores paralelos** (`Macro Puro 70%` vs `Mercado BofA 30%`), **Tabla de Componentes estilo BofA Table 1**, filtro rápido `Macro / Mercado`, zoom interactivo y resumen macro diario.
- **Configuración (`/config/weights.yaml`)**: Pesos de los 9 módulos, agrupación `macro` / `market`, retardos causales (`publication_lags`), umbrales y Playbook.
- **Alertas (`/backend/app/alerts.py`)**: Script diario programable al cierre de NY con envío por Telegram Bot y correo SMTP opcional, disparando únicamente ante cambios de régimen o activación de la *Alerta Temprana Tech*.

---

## Los 9 Módulos Agrupados (70% Macro Puro / 30% Mercado · BofA)

### 🏛️ Bloque A — Indicadores Macroeconómicos Puros (`70%` · Policy, Profits & Credit)
1. **M1 · Liquidez Neta y Condiciones Financieras (`18%`)**: `WALCL − WTREGEN − RRPONTSYD` ($B), tasa de cambio 3M y Chicago Fed `NFCI`.
2. **M2 · Política Monetaria y Tipos Reales (`16%`)**: `DFII10` (nivel + Δ 1M/3M pb), curva `T10Y2Y` y sesgo implícito Fed `DGS2 − EFFR` (pb).
3. **M3 · Crecimiento Económico, Actividad y Empleo (`14%`)**: `CFNAIMA3` (85 indicadores EE. UU.), `INDPRO` (% YoY), `PERMIT` (% YoY), peticiones semanales de paro `ICSA` (media 4S y vs. mín. 52S) y `SAHMREALTIME`.
4. **M4 · Inflación y Expectativas de Precios (`10%`)**: `PCEPILFE` (Core PCE % YoY y 3M anualizada), `CPILFESL` (Core CPI % YoY) vs. objetivo Fed `2.0%`, y breakevens diarios `T5YIE` / `T5YIFR`.
5. **M5 · Estrés Crediticio y Financiero — *"The Price of Risk"* (`12%`)**: OAS `US HY` (`BAMLH0A0HYM2`), `US BBB` (`BAMLC0A4CBBB`), `US CCC Distressed` (`BAMLH0A3HYC`), estrés financiero `STLFSI4` (1993+), encuesta bancaria Fed `DRTSCILM` (SLOOS, 1990+) y BofA Credit Market Technicals (`HYG/IEF`, `EMB/IEF`). Alerta prioritaria de compra si `HY > 500`, `BBB > 130`, `CCC > 1200` o `STLFSI4 > 1.5`.

### 📈 Bloque B — Indicadores de Mercado y Posicionamiento · Metodología BofA (`30%` · Positioning)
6. **M6 · Sobreextensión Tech, Semis y Factor Growth (`10%`)**: `QQQ` y `SMH` % vs. SMA 200 + `IWF / IWD` (0–100 a 2A).
7. **M7 · Amplitud US y Global — *"How Many Stocks Take Part"* (`7%`)**: `RSP/SPY` y `QQQE/QQQ` (base 100 + SMA 200), `% 11 sectores US > SMA 200`, divergencia bajista y **Amplitud Global BofA** (`% 12 mercados/regiones globales > SMA 200`: `SPY, EFA, EEM, VGK, EWJ, FXI, EWY, EWT, EWZ, EWC, EWA, INDA`).
8. **M8 · Volatilidad Nasdaq y Estructura Temporal (`6%`)**: `^VXN` y ratio `^VIX / ^VIX3M`.
9. **M9 · Posicionamiento Cross-Asset y Cíclicos/Defensivos (`7%`)**: Cesta cíclicos vs. defensivos (rango 2A, MA5) + proxies BofA Positioning (`SPY/TLT` Equity vs. Bonos, `EEM/SPY` flujos EM y `XLK/XLP` Tech vs. Consumo).

### Override Táctico: ⚠️ Riesgo de Techo Tech
Se activa independientemente del score global cuando coinciden al menos **3 de 4** condiciones:
1. `QQQ > +15%` o `SMH > +22%` sobre SMA 200.
2. `^VXN < 17.5`.
3. Liquidez neta cayendo en 3M (`< 0%`) o `DFII10` subiendo `> +30 pb` en 1–3M.
4. Divergencia negativa en `QQQE / QQQ` o `IWF / IWD > 85`.

---

## Puesta en Marcha Rápida (Copia Local)

### Arranque en 1 clic
```bash
git clone https://github.com/jameslamotta/macrocompass.git
cd macrocompass
cp .env.example .env   # Opcional: pega aquí tu FRED_API_KEY
./start.sh             # macOS / Linux (o doble clic en start.bat en Windows)
```

### Tests automatizados (`pytest`)
```bash
cd backend
source .venv/bin/activate
pytest -v
```

### Alertas automáticas y Dashboard 24/7 en GitHub Pages
- [`.github/workflows/daily_alerts.yml`](.github/workflows/daily_alerts.yml) evalúa `python -m app.alerts` de lunes a viernes tras el cierre de NY (`22:17 UTC` + respaldo `05:42 UTC`) usando GitHub Actions Secrets (`FRED_API_KEY`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`).
- [`.github/workflows/deploy_pages.yml`](.github/workflows/deploy_pages.yml) ejecuta `python -m app.export_static`, compila el frontend en modo estático (`output: "export"`) y lo publica en `https://jameslamotta.github.io/macrocompass/`.
