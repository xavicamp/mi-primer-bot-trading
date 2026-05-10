from dotenv import load_dotenv
import os
import ccxt
import pandas as pd
import time

# ==========================================
# --- 1. CONFIGURACIÓN Y CONEXIÓN ---
# ==========================================
print("🚀 Iniciando Bot de Trading Profesional...")


# Cargar las variables del archivo .env
load_dotenv()

# Configurar el exchange usando las variables de entorno
exchange = ccxt.binance({
    'apiKey': os.getenv('BINANCE_API_KEY'),
    'secret': os.getenv('BINANCE_SECRET_KEY'),
    'enableRateLimit': True,
})
exchange.set_sandbox_mode(True)

# Variables de control (Memoria del Bot)
en_posicion = False
precio_de_compra = 0.0
cantidad_comprada = 0.0

# Parámetros de la Estrategia
simbolo = 'BTC/USDT'
stop_loss_pct = 0.02   # 2% de pérdida máxima
take_profit_pct = 0.04  # 4% de ganancia objetivo
porcentaje_inversion = 0.50  # Usar el 50% del saldo libre

# ==========================================
# --- 2. BUCLE EN PILOTO AUTOMÁTICO ---
# ==========================================
print(f"🤖 Monitoreando {simbolo} en tiempo real. Presiona Ctrl+C para salir.")

while True:
    try:
        # --- A. OBTENER DATOS ACTUALIZADOS ---
        velas = exchange.fetch_ohlcv(simbolo, '5m', 100)
        df = pd.DataFrame(velas, columns=[
                          'Timestamp', 'Apertura', 'Maximo', 'Minimo', 'Cierre', 'Volumen'])

        # Calcular indicadores
        df['SMA_9'] = df['Cierre'].rolling(window=9).mean()
        df['SMA_21'] = df['Cierre'].rolling(window=21).mean()
        df.dropna(inplace=True)

        # Referencias de precio
        vela_actual = df.iloc[-1]
        vela_anterior = df.iloc[-2]
        precio_actual = vela_actual['Cierre']

        print(
            f"\n[ {pd.Timestamp.now().strftime('%H:%M:%S')} ] Precio: {precio_actual:.2f} USDT")

        # --- B. GESTIÓN DE RIESGO (Si estamos comprados) ---
        if en_posicion:
            precio_sl = precio_de_compra * (1 - stop_loss_pct)
            precio_tp = precio_de_compra * (1 + take_profit_pct)

            print(f"👁️ En posición. SL: {precio_sl:.2f} | TP: {precio_tp:.2f}")

            if precio_actual <= precio_sl:
                print("🚨 STOP-LOSS: Vendiendo por caída de precio...")
                exchange.create_market_sell_order(simbolo, cantidad_comprada)
                en_posicion = False

            elif precio_actual >= precio_tp:
                print("🎉 TAKE-PROFIT: Asegurando ganancias...")
                exchange.create_market_sell_order(simbolo, cantidad_comprada)
                en_posicion = False

        # --- C. ESTRATEGIA DE COMPRA (Si no estamos comprados) ---
        if not en_posicion:
            # Cruce de Medias hacia arriba
            if vela_anterior['SMA_9'] <= vela_anterior['SMA_21'] and vela_actual['SMA_9'] > vela_actual['SMA_21']:
                print("🟢 SEÑAL DE COMPRA: Calculando saldo disponible...")

                balance = exchange.fetch_balance()
                usdt_libre = balance['free'].get('USDT', 0)

                # Calcular cuánto comprar dinámicamente
                usdt_a_invertir = usdt_libre * porcentaje_inversion
                cantidad_a_comprar = round(usdt_a_invertir / precio_actual, 5)

                if cantidad_a_comprar > 0:
                    print(
                        f"💰 Comprando {cantidad_a_comprar} BTC con {usdt_a_invertir:.2f} USDT")
                    exchange.create_market_buy_order(
                        simbolo, cantidad_a_comprar)

                    en_posicion = True
                    precio_de_compra = precio_actual
                    # Guardamos cuánto compramos para la venta
                    cantidad_comprada = cantidad_a_comprar
                else:
                    print("⚠️ Saldo insuficiente para la compra mínima.")
            else:
                print("⚪ Buscando cruce alcista...")

        # --- D. VENTA POR CAMBIO DE TENDENCIA ---
        elif en_posicion:
            # Cruce de Medias hacia abajo (Venta técnica)
            if vela_anterior['SMA_9'] >= vela_anterior['SMA_21'] and vela_actual['SMA_9'] < vela_actual['SMA_21']:
                print("🔴 SEÑAL DE VENTA: Cambio de tendencia detectado...")
                exchange.create_market_sell_order(simbolo, cantidad_comprada)
                en_posicion = False

        # Esperar 1 minuto para el siguiente ciclo
        time.sleep(60)

    except KeyboardInterrupt:
        print("\n👋 Bot detenido manualmente por el usuario.")
        break
    except Exception as e:
        print(f"⚠️ Error inesperado: {e}")
        print("Reintentando en 30 segundos...")
        time.sleep(30)
