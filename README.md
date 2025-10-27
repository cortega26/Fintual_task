# Modelo de Portafolio

Este repositorio implementa un modelo de portafolio con posiciones actuales (`holdings`) y una asignación objetivo (`allocated`). A partir del precio vigente de cada acción, determina qué vender y qué comprar para volver a los pesos objetivo (por ejemplo 40 % META, 30 % AAPL, 30 % MSFT).

## Características

- Rebalanceo automático hacia pesos objetivo definidos por el usuario.
- Validaciones integradas para asegurar suma de pesos al 100 % y precios válidos.
- Cargador de precios desde fuentes JSON para simplificar la ingestión de datos.
- Umbral `MIN_TRADE_VALUE` que descarta trades marginales y reduce churn operativo.
- Demo ejecutable que muestra el flujo completo de cálculo y órdenes resultantes.

> Nota: el modelo ignora explícitamente costos de transacción, impuestos y otros cargos asociados que podrían aplicarse en escenarios reales.
> Nota 2: todos los cálculos monetarios usan `float` por simplicidad; en producción conviene migrar a `decimal.Decimal` o centavos enteros para evitar discrepancias por redondeo.

## Cómo ejecutarlo

1. Crear y activar un entorno virtual (opcional pero recomendado).
   ```bash
   python -m venv .venv
   .venv\Scripts\activate
   ```
2. Instalar dependencias básicas.
   ```bash
   pip install -r requirements.txt
   ```
3. Ejecutar la demo de rebalanceo.
   ```bash
   python portfolio_usage.py
   ```
4. Correr la batería de tests para validar el comportamiento.
   ```bash
   pytest
   ```

## Trabajo futuro

- Soportar efectivo (`cash`) como un activo más dentro de la asignación objetivo.
- Permitir redondeo a múltiplos mínimos de acciones u otros tamaños de lote.
- Vectorizar cálculos cuando el universo de posiciones crezca a decenas de miles.

## Casos límite (edge cases) cubiertos

- Validación de entrada: símbolos vacíos, precios negativos/NaN disparan `ValueError`.
- La suma de asignaciones debe ser 100 % (con tolerancia mínima); si falta o sobra peso se rechaza el rebalanceo.
- Portafolios vacíos o sin precio válido levantan error en `rebalance`.
- Diferencias inferiores a `TRADE_VALUE_TOLERANCE` o `MIN_TRADE_VALUE` se descartan para evitar micro trades.
- Asignaciones sin tenencia previa toman precios desde el target; posiciones extra se liquidan automáticamente.

## Mapa del repositorio

- `portfolio.py` — script central (Stock, Allocation, Portfolio, TradeInstruction) y lógica de rebalanceo/validación.
- `portfolio_usage.py` — script CLI reproducible que carga precios sintéticos y muestra el rebalanceo sugerido.
- `profile_portfolio.py` — generador de data sintética para perfilar `Portfolio.rebalance`.
- `tests/test_portfolio.py` — suite `pytest` con validaciones, casos normales y límites (tolerancias y mínimos).
- `data/synthetic_prices.json` — feed de precios sintéticos usado por demos y pruebas.
- `requirements.txt` — dependencias mínimas para instalar (`pytest`) verificadas en Python 3.14.0
- `llm_usage.md` — bitácora del uso del LLM con resumen y cronología.

## Descargo financiero

Este código no constituye una recomendación de inversión ni una promesa de rendimiento. Es un ejercicio técnico y un marco de disciplina.
