from pathlib import Path
from urllib.parse import quote
import json
import pandas as pd
import streamlit as st

def tradingview(ticker):
    # Do not assign NYSE securities to NASDAQ. Unqualified symbol lets TradingView resolve it.
    return "https://www.tradingview.com/chart/?symbol=" + quote(str(ticker).replace("-", ".")) + "&interval=D"

def show_reversal():
    st.subheader("Bollinger Reversal — Daily")
    try:
        summary = json.loads(Path("scan_summary.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        summary = {}
    if not isinstance(summary, dict):
        summary = {}
    st.caption(f"Bollinger {summary.get('bollinger_periodo',20)}/{summary.get('bollinger_dev',2)} · Pin Bar / Engulfing · Ultima candela chiusa")
    path = Path("reversal_signals.csv")
    if not path.exists():
        st.info("Esegui GitHub Actions dopo l'aggiornamento: i risultati Bollinger non sono ancora disponibili.")
        return
    try:
        df = pd.read_csv(path, dtype={"Ticker": str, "Data": str})
    except (OSError, ValueError) as exc:
        st.error(f"Errore lettura dei risultati: {exc}")
        return
    required = {"Ticker","Segnale","Pattern","Data","Estensione σ","RSI2","Volume relativo","Controvalore medio 20G (M$)"}
    if not required.issubset(df.columns):
        st.error("File Bollinger con colonne mancanti: riesegui la scansione.")
        return
    cols = st.columns(4)
    cols[0].metric("Titoli analizzati", summary.get("analizzati", "N/D"))
    cols[1].metric("LONG", int(df.Segnale.eq("LONG").sum()))
    cols[2].metric("SHORT", int(df.Segnale.eq("SHORT").sum()))
    cols[3].metric("Errori dati", summary.get("errori","N/D"))
    st.write("**Seduta:**", summary.get("seduta","N/D"))
    if not df.empty and summary.get("seduta") and not df.Data.eq(str(summary["seduta"])).all():
        st.warning("Date CSV e riepilogo non corrispondenti: verifica il workflow.")
    direction = st.radio("Direzione", ["Tutti","LONG","SHORT"], horizontal=True)
    pattern = st.radio("Pattern", ["Tutti","Pin Bar","Engulfing"], horizontal=True)
    rsi = st.checkbox("Filtro RSI2 (LONG ≤ 10 / SHORT ≥ 90)")
    vol = st.checkbox("Filtro volume relativo ≥ 1")
    if direction != "Tutti":
        df = df[df.Segnale.eq(direction)]
    if pattern != "Tutti":
        df = df[df.Pattern.str.contains(pattern, regex=False, na=False)]
    if rsi:
        df = df[(df.Segnale.eq("LONG") & df.RSI2.le(10)) | (df.Segnale.eq("SHORT") & df.RSI2.ge(90))]
    if vol:
        df = df[df["Volume relativo"].ge(1)]
    order = st.selectbox("Ordina per", ["Estensione σ","Volume relativo","Controvalore medio 20G (M$)","Ticker"])
    df = df.sort_values(order, ascending=order == "Ticker", kind="stable").copy()
    df["Grafico TradingView"] = df.Ticker.map(tradingview)
    st.metric("Segnali visualizzati",len(df))
    if df.empty:
        st.info("Nessun segnale con questi filtri.")
    st.dataframe(df, hide_index=True, use_container_width=True, column_config={
        "Grafico TradingView": st.column_config.LinkColumn("TradingView", display_text="📊 Apri"),
        "Estensione σ": st.column_config.NumberColumn("Estensione σ",format="%.2f"),
        "Volume relativo": st.column_config.NumberColumn("Volume relativo",format="%.2f"),
    })
    st.caption("L’estensione misura quanto l’estremo si allontana dalla media in deviazioni standard; non è una probabilità di successo. Verifica mercato USA e timeframe Daily nel grafico.")
    st.download_button("Scarica segnali Bollinger CSV",df.to_csv(index=False).encode("utf-8"),"segnali_bollinger.csv","text/csv")
