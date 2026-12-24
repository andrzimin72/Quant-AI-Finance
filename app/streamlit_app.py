# app/streamlit_app.py
"""
QuantAI-Finance-Engine: Interactive Streamlit Dashboard
========================================================
6-Tab Interface:
  1. Live Market Data (FRED/ECB)
  2. 3D SABR Volatility Surface
  3. Bermudan Swaption Pricing
  4. XVA & Counterparty Risk
  5. Real-Time AI Stream (Kafka)
  6. Redis Cache Dashboard

Author: Andre Zimin
Version: 2.0.0
Licence: Apache-2.0
"""

import sys
import json
import time
import logging
import requests
import numpy as np
import pandas as pd
import streamlit as st
import plotly.graph_objects as go
import torch
from pathlib import Path
import threading

# ==========================================
# PATH & IMPORT CONFIGURATION
# ==========================================
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# ==========================================
# PAGE CONFIG & CUSTOM CSS
# ==========================================
st.set_page_config(
    page_title="QuantAI Finance Engine",
    layout="wide",
    page_icon="🧠",
    initial_sidebar_state="expanded"
)

st.markdown("""
<style>
    .main .block-container {
        padding-top: 2rem;
        max-width: 1400px;
    }
    .stMetric {
        background-color: #f8f9fa;
        padding: 12px;
        border-radius: 6px;
        border-left: 5px solid #1E3D59;
        box-shadow: 0 2px 4px rgba(0,0,0,0.05);
    }
    h1, h2, h3 {
        color: #1E3D59;
        font-weight: 600;
    }
    .stTabs [data-baseweb="tab-list"] {
        gap: 8px;
    }
    .stTabs [data-baseweb="tab"] {
        height: 50px;
        padding: 10px 20px;
        background-color: #f0f2f6;
        border-radius: 8px 8px 0 0;
        font-weight: 500;
    }
    .stTabs [aria-selected="true"] {
        background-color: #1E3D59 !important;
        color: white !important;
    }
</style>
""", unsafe_allow_html=True)

# ==========================================
# SELF-CONTAINED PYTORCH SABR FORMULA
# ==========================================
def sabr_black_volatility(F, K, T, alpha, beta, rho, nu):
    """Calculates SABR implied vol. Fully vectorized in PyTorch."""
    eps = 1e-6
    F = torch.clamp(F, min=eps)
    K = torch.clamp(K, min=eps)
    alpha = torch.clamp(alpha, min=eps)
    
    log_FK = torch.log(F / K)
    FK_mid = (F * K).pow(1.0 - beta)
    
    z = (nu / alpha) * FK_mid.pow(0.5) * log_FK
    sqrt_term = torch.sqrt(1.0 - 2.0 * rho * z + z**2 + eps)
    x_z = torch.log((sqrt_term + z - rho) / (1.0 - rho + eps) + eps)
    
    ratio = torch.where(torch.abs(z) < 1e-4, torch.ones_like(z), z / (x_z + eps))
    
    denom_A = FK_mid.pow(0.5) * (
        1.0 + ((1.0 - beta)**2 / 24.0) * log_FK**2 
        + ((1.0 - beta)**4 / 1920.0) * log_FK**4
    )
    A = alpha / denom_A
    
    term1 = ((1.0 - beta)**2 / 24.0) * (alpha**2 / FK_mid)
    term2 = (rho * beta * nu * alpha) / (4.0 * FK_mid.pow(0.5) + eps)
    term3 = (2.0 - 3.0 * rho**2) / 24.0 * nu**2
    C = 1.0 + (term1 + term2 + term3) * T
    
    sigma_B = A * ratio * C
    return torch.clamp(sigma_B, min=eps)


# ==========================================
# SIDEBAR CONFIGURATION
# ==========================================
st.sidebar.title("🧠 QuantAI Finance Engine")
st.sidebar.markdown("### System Configuration")
api_url = st.sidebar.text_input("FastAPI Backend URL", "http://localhost:8000")
currency = st.sidebar.selectbox("Market Currency", ["USD", "EUR"], index=0)

st.sidebar.markdown("---")
st.sidebar.markdown("### 🚀 Features")
st.sidebar.markdown("""
- ✅ Redis Caching
- ✅ Celery Async Tasks
- ✅ Rate Limiting
- ✅ Prometheus Metrics
- ✅ Multi-Currency Support
""")

st.sidebar.markdown("---")
st.sidebar.info("Powered by PyTorch, QuantLib, and Mistral AI")


# ==========================================
# HELPER FUNCTIONS
# ==========================================
def call_api(endpoint, method="GET", payload=None, timeout=30):
    """Makes an API call with error handling."""
    try:
        url = f"{api_url}{endpoint}"
        if method == "GET":
            res = requests.get(url, timeout=timeout)
        else:
            res = requests.post(url, json=payload, timeout=timeout)
        res.raise_for_status()
        return res.json(), None
    except requests.exceptions.ConnectionError:
        return None, f"Cannot connect to API at {api_url}. Is the backend running?"
    except requests.exceptions.Timeout:
        return None, f"Request timed out after {timeout}s"
    except requests.exceptions.HTTPError as e:
        return None, f"HTTP Error: {e.response.status_code} - {e.response.text}"
    except Exception as e:
        return None, str(e)


# ==========================================
# MAIN DASHBOARD TABS
# ==========================================
tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs([
    "📈 Live Market Data",
    "🎨 3D SABR Surface",
    "🏦 Bermudan Pricing",
    "🛡️ XVA & Risk",
    "📡 Real-Time AI Stream",
    "📊 Redis Dashboard"
])

# ==========================================
# TAB 1: LIVE MARKET DATA
# ==========================================
with tab1:
    st.header(f"Real-Time {currency} Yield Curves")
    st.markdown("Fetching OIS (Discount) and IRS (Forward) curves from Central Bank APIs.")
    
    if st.button("🔄 Fetch Live Data", use_container_width=True):
        with st.spinner(f"Connecting to {'ECB' if currency == 'EUR' else 'FRED'} API..."):
            data, err = call_api(f"/api/v1/market/live?currency={currency}")
            if err:
                st.error(f"❌ {err}")
            else:
                st.success(f"✅ Data fetched! Timestamp: {data['timestamp']}")
                col1, col2 = st.columns(2)
                df_ois = pd.DataFrame(data['ois'])
                df_swap = pd.DataFrame(data['swap'])
                
                with col1:
                    st.subheader("OIS (Risk-Free) Curve")
                    st.dataframe(df_ois, use_container_width=True)
                with col2:
                    st.subheader("IRS (Forward) Curve")
                    st.dataframe(df_swap, use_container_width=True)
                
                fig = go.Figure()
                fig.add_trace(go.Scatter(
                    x=df_ois['maturity'], y=df_ois['rate'],
                    name='OIS', line=dict(color='green', width=3)
                ))
                fig.add_trace(go.Scatter(
                    x=df_swap['maturity'], y=df_swap['rate'],
                    name='IRS Swap', line=dict(color='blue', width=3, dash='dot')
                ))
                fig.update_layout(
                    title=f"{currency} Yield Curves",
                    xaxis_title="Maturity (Years)",
                    yaxis_title="Rate (%)",
                    height=400
                )
                st.plotly_chart(fig, use_container_width=True)

# ==========================================
# TAB 2: 3D SABR VOLATILITY SURFACE
# ==========================================
with tab2:
    st.header("3D SABR Volatility Surface")
    st.markdown("Adjust the stochastic volatility parameters to see the real-time implied volatility smile/skew.")
    
    col1, col2 = st.columns([1, 2])
    with col1:
        st.subheader("SABR Parameters")
        F = st.number_input("Forward Rate (F)", value=0.03, step=0.001, format="%.3f")
        alpha = st.slider("Alpha (Initial Vol)", 0.01, 0.20, 0.05, 0.01)
        beta = st.slider("Beta (Elasticity)", 0.0, 1.0, 0.5, 0.1)
        rho = st.slider("Rho (Correlation)", -0.9, 0.9, -0.3, 0.1)
        nu = st.slider("Nu (Vol of Vol)", 0.1, 1.0, 0.4, 0.1)
        
        # Calibration button
        if st.button("🎯 Calibrate to Market", use_container_width=True):
            with st.spinner("Running PyTorch gradient descent..."):
                payload = {
                    "F": F, "T": 5.0,
                    "strikes": [0.01, 0.02, 0.03, 0.04, 0.05],
                    "market_vols": [0.25, 0.22, 0.20, 0.21, 0.23]
                }
                result, err = call_api("/api/v1/calibrate/sabr", method="POST", payload=payload)
                if err:
                    st.error(f"❌ {err}")
                else:
                    st.success("✅ Calibration complete!")
                    st.json(result)
    
    with col2:
        # Generate 3D Surface locally using PyTorch
        strikes = np.linspace(0.01, 0.05, 40)
        expiries = np.linspace(0.5, 5.0, 40)
        K_grid, T_grid = np.meshgrid(strikes, expiries)
        
        F_tensor = torch.tensor(F, dtype=torch.float32)
        K_tensor = torch.tensor(K_grid, dtype=torch.float32)
        T_tensor = torch.tensor(T_grid, dtype=torch.float32)
        
        with torch.no_grad():
            Z_tensor = sabr_black_volatility(
                F_tensor, K_tensor, T_tensor,
                torch.tensor(alpha), torch.tensor(beta),
                torch.tensor(rho), torch.tensor(nu)
            )
            Z = Z_tensor.numpy() * 100  # Convert to %
        
        fig = go.Figure(data=[go.Surface(
            z=Z, x=K_grid*100, y=T_grid,
            colorscale='Viridis',
            contours_z=dict(
                show=True, usecolormap=True,
                highlightcolor="limegreen", project_z=True
            )
        )])
        fig.update_layout(
            title='SABR Implied Volatility Surface',
            scene=dict(
                xaxis_title='Strike (%)',
                yaxis_title='Expiry (Years)',
                zaxis_title='Black Vol (%)'
            ),
            margin=dict(l=0, r=0, b=0, t=40),
            height=550
        )
        st.plotly_chart(fig, use_container_width=True)

# ==========================================
# TAB 3: BERMUDAN SWAPTION PRICING
# ==========================================
with tab3:
    st.header("Bermudan Swaption Pricing (Trinomial Tree)")
    st.markdown("Price an early-exercise interest rate option using the Hull-White Trinomial Tree.")
    
    col1, col2 = st.columns(2)
    with col1:
        st.subheader("Hull-White Model")
        r0 = st.number_input("r0 (Initial Rate)", value=0.03, step=0.001, format="%.3f")
        kappa = st.number_input("Kappa (Mean Reversion)", value=0.1, step=0.01)
        theta = st.number_input("Theta (Long-term Mean)", value=0.03, step=0.001, format="%.3f")
        sigma = st.number_input("Sigma (Volatility)", value=0.01, step=0.001, format="%.3f")
    
    with col2:
        st.subheader("Option Specifications")
        opt_mat = st.number_input("Option Maturity (Years)", value=5.0, step=1.0)
        swap_tenor = st.number_input("Underlying Swap Tenor (Years)", value=5.0, step=1.0)
        fixed_rate = st.number_input("Fixed Strike Rate", value=0.03, step=0.001, format="%.3f")
        notional = st.number_input("Notional Amount ($)", value=1000000, step=100000)
    
    if st.button("🚀 Price Bermudan Swaption", use_container_width=True):
        with st.spinner("Running Backward Induction on Trinomial Tree..."):
            payload = {
                "r0": r0, "kappa": kappa, "theta": theta, "sigma": sigma,
                "option_maturity": opt_mat, "swap_tenor": swap_tenor,
                "fixed_rate": fixed_rate, "notional": notional
            }
            result, err = call_api("/api/v1/pricing/bermudan", method="POST", payload=payload)
            if err:
                st.error(f"❌ {err}")
            else:
                c1, c2, c3 = st.columns(3)
                c1.metric("Bermudan Price (bps)", f"{result['bermudan_price_per_unit'] * 10000:.2f}")
                c2.metric("Total NPV", f"${result['total_npv']:,.2f}")
                c3.metric("Notional", f"${result['notional']:,.0f}")
                st.success("✅ Pricing complete. Early exercise premium captured!")

# ==========================================
# TAB 4: XVA & RISK METRICS
# ==========================================
with tab4:
    st.header("Counterparty Credit Risk (XVA Engine)")
    st.markdown("Calculate the Expected Exposure (EE) hump and Credit Valuation Adjustment (CVA).")
    
    col1, col2 = st.columns(2)
    with col1:
        st.subheader("Market Dynamics (Vasicek)")
        x_r0 = st.number_input("r0", value=0.03, step=0.001, format="%.3f", key="x_r0")
        x_kappa = st.number_input("Kappa", value=0.8, step=0.1, key="x_kappa")
        x_theta = st.number_input("Theta", value=0.03, step=0.001, format="%.3f", key="x_theta")
        x_sigma = st.number_input("Sigma", value=0.01, step=0.001, format="%.3f", key="x_sigma")
    
    with col2:
        st.subheader("Credit & Contract Specs")
        x_mat = st.number_input("Swap Maturity (Years)", value=5.0, step=1.0, key="x_mat")
        x_fixed = st.number_input("Fixed Rate", value=0.03, step=0.001, format="%.3f", key="x_fixed")
        x_hazard = st.number_input("Hazard Rate (Default Prob)", value=0.015, step=0.001, format="%.3f")
        x_recovery = st.number_input("Recovery Rate", value=0.40, step=0.05)
        x_paths = st.number_input("Monte Carlo Paths", value=5000, step=1000)
    
    # Two pricing modes: sync and async
    sync_col, async_col = st.columns(2)
    
    with sync_col:
        if st.button("🛡️ Calculate CVA (Sync)", use_container_width=True):
            with st.spinner("Simulating market paths..."):
                payload = {
                    "r0": x_r0, "kappa": x_kappa, "theta": x_theta, "sigma": x_sigma,
                    "swap_maturity": x_mat, "fixed_rate": x_fixed,
                    "hazard_rate": x_hazard, "recovery_rate": x_recovery, "n_paths": x_paths
                }
                result, err = call_api("/api/v1/risk/xva", method="POST", payload=payload, timeout=120)
                if err:
                    st.error(f"❌ {err}")
                else:
                    st.session_state['xva_result'] = result
                    st.session_state['xva_mode'] = 'sync'
    
    with async_col:
        if st.button("⚡ Calculate CVA (Async)", use_container_width=True):
            payload = {
                "r0": x_r0, "kappa": x_kappa, "theta": x_theta, "sigma": x_sigma,
                "swap_maturity": x_mat, "fixed_rate": x_fixed,
                "hazard_rate": x_hazard, "recovery_rate": x_recovery, "n_paths": x_paths
            }
            result, err = call_api("/api/v1/risk/xva/async", method="POST", payload=payload)
            if err:
                st.error(f"❌ {err}")
            else:
                st.session_state['xva_task_id'] = result['task_id']
                st.session_state['xva_mode'] = 'async'
                st.info(f"📤 Task submitted: `{result['task_id']}`")
    
    # Display results
    if 'xva_mode' in st.session_state:
        if st.session_state['xva_mode'] == 'sync' and 'xva_result' in st.session_state:
            result = st.session_state['xva_result']
            st.metric("Credit Valuation Adjustment (CVA)", f"${result['cva_usd']:,.2f}")
            
            fig = go.Figure()
            fig.add_trace(go.Scatter(
                x=result['monitoring_times'], y=result['expected_exposure'],
                fill='tozeroy', name='Expected Exposure (EE)',
                line=dict(color='red', width=2), fillcolor='rgba(255,0,0,0.2)'
            ))
            fig.update_layout(
                title="Expected Exposure Profile (The 'Hump')",
                xaxis_title="Time (Years)",
                yaxis_title="Expected Exposure ($)",
                height=400
            )
            st.plotly_chart(fig, use_container_width=True)
        
        elif st.session_state['xva_mode'] == 'async' and 'xva_task_id' in st.session_state:
            task_id = st.session_state['xva_task_id']
            
            # Poll for result
            result, err = call_api(f"/api/v1/tasks/{task_id}")
            if err:
                st.error(f"❌ {err}")
            else:
                status = result.get('status')
                
                if status == 'SUCCESS':
                    st.success("✅ Task completed!")
                    task_result = result['result']
                    st.metric("Credit Valuation Adjustment (CVA)", f"${task_result['cva_usd']:,.2f}")
                    
                    fig = go.Figure()
                    fig.add_trace(go.Scatter(
                        x=task_result['monitoring_times'],
                        y=task_result['expected_exposure'],
                        fill='tozeroy', name='Expected Exposure (EE)',
                        line=dict(color='red', width=2), fillcolor='rgba(255,0,0,0.2)'
                    ))
                    fig.update_layout(
                        title="Expected Exposure Profile",
                        xaxis_title="Time (Years)",
                        yaxis_title="Expected Exposure ($)",
                        height=400
                    )
                    st.plotly_chart(fig, use_container_width=True)
                
                elif status == 'PROGRESS':
                    progress = result.get('progress', 0)
                    status_msg = result.get('status_message', 'Processing...')
                    st.info(f"⏳ Progress: {progress}% - {status_msg}")
                    st.progress(progress / 100)
                    if st.button("🔄 Refresh Status"):
                        st.rerun()
                
                elif status == 'PENDING':
                    st.warning("⏳ Task is waiting in queue...")
                    if st.button("🔄 Refresh Status"):
                        st.rerun()
                
                elif status == 'FAILURE':
                    st.error(f"❌ Task failed: {result.get('error', 'Unknown error')}")
                
                else:
                    st.info(f"Status: {status}")
                    if st.button("🔄 Refresh Status"):
                        st.rerun()

# ==========================================
# TAB 5: REAL-TIME KAFKA STREAM
# ==========================================
with tab5:
    st.header("Event-Driven AI Pricing Engine (Kafka)")
    st.markdown("Live Caplet prices updating in real-time as Central Bank news streams through Kafka & Mistral AI.")
    
    if 'live_data' not in st.session_state:
        st.session_state.live_data = []
    if 'kafka_running' not in st.session_state:
        st.session_state.kafka_running = False
    
    def kafka_listener():
        """Background thread to consume Kafka messages."""
        try:
            from confluent_kafka import Consumer
            consumer = Consumer({
                'bootstrap.servers': 'localhost:9092',
                'group.id': 'streamlit-ui-group',
                'auto.offset.reset': 'latest'
            })
            consumer.subscribe(['live-pricing'])
            
            while st.session_state.kafka_running:
                msg = consumer.poll(0.1)
                if msg and not msg.error():
                    event = json.loads(msg.value().decode('utf-8'))
                    st.session_state.live_data.append(event)
                    if len(st.session_state.live_data) > 15:
                        st.session_state.live_data.pop(0)
            consumer.close()
        except ImportError:
            st.error("❌ `confluent_kafka` not installed. Run: `pip install confluent_kafka`")
        except Exception as e:
            logger.error(f"Kafka error: {e}")
    
    col1, col2 = st.columns(2)
    with col1:
        if not st.session_state.kafka_running:
            if st.button("🔌 Connect to Kafka Stream", use_container_width=True):
                st.session_state.kafka_running = True
                threading.Thread(target=kafka_listener, daemon=True).start()
                st.rerun()
        else:
            if st.button("🔌 Disconnect", use_container_width=True, type="secondary"):
                st.session_state.kafka_running = False
                st.rerun()
    
    with col2:
        st.metric("Events Processed", len(st.session_state.live_data))
    
    if st.session_state.live_data:
        latest = st.session_state.live_data[-1]
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Source", latest.get('source', 'N/A'))
        c2.metric("Sentiment Score", f"{latest.get('sentiment_score', 0):.2f}")
        c3.metric("Jump Intensity (λ)", f"{latest.get('lambda_j', 0):.3f}")
        c4.metric("Live Caplet Price", f"${latest.get('caplet_price', 0):.6f}", delta="Live")
        
        st.subheader("Event Log")
        st.dataframe(pd.DataFrame(st.session_state.live_data), use_container_width=True)
    else:
        st.info("Waiting for events from the Kafka 'live-pricing' topic...")

# ==========================================
# TAB 6: REDIS DASHBOARD
# ==========================================
with tab6:
    st.header("📊 Redis Cache & Task Queue Dashboard")
    st.markdown("Real-time monitoring of cache performance and async task queue.")
    
    col_cfg1, col_cfg2 = st.columns([3, 1])
    with col_cfg2:
        auto_refresh = st.checkbox("Auto-refresh (5s)", value=False)
    
    def fetch_redis_stats():
        try:
            res = requests.get(f"{api_url}/api/v1/cache/stats", timeout=5)
            res.raise_for_status()
            return res.json()
        except Exception as e:
            return {"available": False, "error": str(e)}
    
    stats = fetch_redis_stats()
    
    if not stats.get("available", False):
        st.error(f"❌ Redis unavailable: {stats.get('error', 'Unknown error')}")
        st.info("Make sure Redis is running: `docker-compose up -d redis`")
    else:
        # TOP METRICS ROW
        st.subheader("🎯 Cache Performance")
        m1, m2, m3, m4, m5 = st.columns(5)
        
        hit_rate = stats.get('hit_rate', 0)
        with m1:
            st.metric(
                "Hit Rate",
                f"{hit_rate:.1f}%",
                delta="▲ Good" if hit_rate > 50 else "▼ Low"
            )
        with m2:
            st.metric("Total Hits", f"{stats.get('total_hits', 0):,}")
        with m3:
            st.metric("Total Misses", f"{stats.get('total_misses', 0):,}")
        with m4:
            st.metric("Cached Keys", f"{stats.get('quantai_keys', 0):,}")
        with m5:
            st.metric("Total Requests", f"{stats.get('total_requests', 0):,}")
        
        st.divider()
        
        # CHARTS ROW
        chart_col1, chart_col2 = st.columns(2)
        
        with chart_col1:
            st.subheader("📈 Hits vs Misses")
            hits = stats.get('total_hits', 0)
            misses = stats.get('total_misses', 0)
            
            fig_pie = go.Figure(data=[go.Pie(
                labels=['Hits', 'Misses'],
                values=[hits, misses],
                hole=0.4,
                marker_colors=['#2ecc71', '#e74c3c'],
                textinfo='label+percent'
            )])
            fig_pie.update_layout(
                height=300,
                margin=dict(l=20, r=20, t=30, b=20),
                showlegend=False
            )
            st.plotly_chart(fig_pie, use_container_width=True)
        
        with chart_col2:
            st.subheader("📊 Per-Function Performance")
            func_stats = stats.get('function_stats', {})
            
            if func_stats:
                df_funcs = pd.DataFrame([
                    {
                        'Function': k,
                        'Hits': v['hits'],
                        'Misses': v['misses'],
                        'Hit Rate': v['hit_rate']
                    }
                    for k, v in func_stats.items()
                ])
                
                fig_bar = go.Figure(data=[
                    go.Bar(
                        name='Hits', x=df_funcs['Function'],
                        y=df_funcs['Hits'], marker_color='#2ecc71'
                    ),
                    go.Bar(
                        name='Misses', x=df_funcs['Function'],
                        y=df_funcs['Misses'], marker_color='#e74c3c'
                    )
                ])
                fig_bar.update_layout(
                    barmode='group',
                    height=300,
                    margin=dict(l=20, r=20, t=30, b=80),
                    xaxis_tickangle=-45
                )
                st.plotly_chart(fig_bar, use_container_width=True)
            else:
                st.info("No cache activity yet. Make some API calls to see stats!")
        
        st.divider()
        
        # MEMORY & SYSTEM INFO
        st.subheader("💾 Redis Memory & System Info")
        mem_col1, mem_col2, mem_col3, mem_col4 = st.columns(4)
        
        memory = stats.get('memory', {})
        with mem_col1:
            st.metric("Memory Used", memory.get('used_memory_human', 'N/A'))
        with mem_col2:
            st.metric("Peak Memory", memory.get('used_memory_peak_human', 'N/A'))
        with mem_col3:
            frag = memory.get('mem_fragmentation_ratio', 0)
            st.metric("Fragmentation Ratio", f"{frag:.2f}")
        with mem_col4:
            st.metric("Connected Clients", stats.get('connected_clients', 0))
        
        uptime_secs = stats.get('uptime_seconds', 0)
        uptime_str = f"{uptime_secs // 3600}h {(uptime_secs % 3600) // 60}m"
        st.info(f"⏱️ Redis uptime: **{uptime_str}**")
        
        st.divider()
        
        # RECENT ACCESS LOG
        st.subheader("📜 Recent Cache Access Log")
        recent = stats.get('recent_access', [])
        
        if recent:
            df_log = pd.DataFrame(recent)
            if 'timestamp' in df_log.columns:
                df_log['timestamp'] = pd.to_datetime(df_log['timestamp'], unit='s')
                df_log = df_log.sort_values('timestamp', ascending=False)
            
            st.dataframe(df_log, use_container_width=True, height=300)
        else:
            st.info("No recent cache activity.")
        
        st.divider()
        
        # CACHE MANAGEMENT
        st.subheader("🛠️ Cache Management")
        mgmt_col1, mgmt_col2, mgmt_col3 = st.columns(3)
        
        with mgmt_col1:
            if st.button("🗑️ Clear All Cache", use_container_width=True, type="secondary"):
                try:
                    res = requests.delete(f"{api_url}/api/v1/cache", timeout=5)
                    if res.status_code == 200:
                        deleted = res.json().get('deleted_keys', 0)
                        st.success(f"✅ Cleared {deleted} cache entries")
                        st.rerun()
                    else:
                        st.error("Failed to clear cache")
                except Exception as e:
                    st.error(f"Error: {e}")
        
        with mgmt_col2:
            if st.button("🔄 Refresh Stats", use_container_width=True):
                st.rerun()
        
        with mgmt_col3:
            if st.button("📥 Download Stats (JSON)", use_container_width=True):
                st.download_button(
                    label="💾 Download",
                    data=json.dumps(stats, indent=2),
                    file_name=f"redis_stats_{int(time.time())}.json",
                    mime="application/json",
                    use_container_width=True
                )
    
    # Auto-refresh logic
    if auto_refresh:
        time.sleep(5)
        st.rerun()
