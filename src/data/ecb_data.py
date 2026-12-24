import requests
import pandas as pd
import numpy as np
import logging
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)

class ECBMarketData:
    """
    Connects to the European Central Bank (ECB) Data Portal API 
    to fetch real-time €STR (OIS) and EURIBOR (Forward) rates.
    """
    def __init__(self):
        self.base_url = "https://data-api.ecb.europa.eu/service/data"
        self.headers = {"Accept": "text/csv"}

    def fetch_ecb_series(self, flow_ref_id: str, key: str) -> pd.Series:
        """
        Fetches a specific time series from the ECB SDMX REST API.
        :param flow_ref_id: The dataflow (e.g., 'FM' for Financial Markets)
        :param key: The SDMX key (e.g., 'M.U2.EUR.4F.KR.ESTR._ZT0000._Z00.EUR' for €STR)
        """
        url = f"{self.base_url}/{flow_ref_id}/{key}?format=csvdata"
        try:
            logger.info(f"Fetching {key} from ECB API...")
            response = requests.get(url, headers=self.headers, timeout=15)
            response.raise_for_status()
            
            # Parse the CSV response
            df = pd.read_csv(pd.io.common.StringIO(response.text))
            
            # Clean and sort the data
            df = df[df['OBS_VALUE'].notna()]
            df['TIME_PERIOD'] = pd.to_datetime(df['TIME_PERIOD'])
            df = df.sort_values('TIME_PERIOD')
            
            return pd.Series(df['OBS_VALUE'].values, index=df['TIME_PERIOD'])
            
        except requests.exceptions.RequestException as e:
            logger.warning(f"ECB API request failed for {key}: {e}")
            return None

    def get_eur_curves(self) -> dict:
        """
        Constructs the OIS and Forward curves for the Eurozone.
        Returns data formatted for the DualCurveBootstrapper.
        """
        # 1. Fetch €STR (Euro Short-Term Rate) -> OIS Discount Curve
        # SDMX Key for daily €STR
        estr_series = self.fetch_ecb_series("FM", "M.U2.EUR.4F.KR.ESTR._ZT0000._Z00.EUR")
        
        # 2. Fetch EURIBOR 3M -> Forward Projection Curve
        # SDMX Key for 3-Month EURIBOR
        euribor_3m = self.fetch_ecb_series("FM", "M.U2.EUR.4F.KR._ZT0030._Z00.EUR")

        # ==========================================
        # FALLBACK & CURVE CONSTRUCTION
        # ==========================================
        # If the API fails (or for the long-end IRS which ECB doesn't provide for free),
        # we generate a realistic synthetic EUR curve based on current market conditions.
        
        if estr_series is not None and len(estr_series) > 0:
            current_estr = estr_series.iloc[-1] / 100.0 # Convert bps to %
            logger.info(f"✅ Live €STR fetched: {current_estr:.4%}")
        else:
            logger.warning("⚠️ Using synthetic €STR fallback.")
            current_estr = 0.039 # ~3.90% (Current ECB deposit facility rate proxy)

        if euribor_3m is not None and len(euribor_3m) > 0:
            current_euribor_3m = euribor_3m.iloc[-1] / 100.0
            logger.info(f"✅ Live 3M EURIBOR fetched: {current_euribor_3m:.4%}")
        else:
            logger.warning("⚠️ Using synthetic 3M EURIBOR fallback.")
            current_euribor_3m = 0.041 # ~4.10% (Includes term/credit premium over €STR)

        # Build the OIS (€STR) Curve (Continuous compounding assumed for bootstrapper)
        ois_mats = np.array([0.25, 0.5, 1.0, 2.0, 3.0, 5.0, 7.0, 10.0, 30.0])
        # Build a realistic yield curve shape starting from the live €STR
        ois_spread = np.array([0.00, -0.05, -0.10, -0.05, 0.00, 0.10, 0.15, 0.25, 0.40]) 
        ois_rates = (current_estr * 100) + ois_spread 

        # Build the Forward (EURIBOR/Swap) Curve
        # Note: Real 10Y/30Y IRS is proprietary. We add a realistic term premium.
        swap_mats = np.array([1.0, 2.0, 3.0, 5.0, 7.0, 10.0, 30.0])
        swap_spread = np.array([0.15, 0.10, 0.05, 0.10, 0.20, 0.35, 0.55])
        swap_rates = (current_euribor_3m * 100) + swap_spread

        return {
            "ois": pd.DataFrame({"maturity": ois_mats, "rate": ois_rates}).to_dict(orient='records'),
            "swap": pd.DataFrame({"maturity": swap_mats, "rate": swap_rates}).to_dict(orient='records'),
            "timestamp": datetime.now().isoformat(),
            "source": "ECB Data Portal (SDMX) + Synthetic Long-End"
        }

# ==========================================
# QUICK TEST
# ==========================================
if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    ecb = ECBMarketData()
    data = ecb.get_eur_curves()
    
    print("\n--- EUR OIS (€STR) Curve ---")
    for d in data['ois']:
        print(f"{d['maturity']:>4.1f}Y : {d['rate']:.3f}%")
        
    print("\n--- EUR Forward (EURIBOR/IRS) Curve ---")
    for d in data['swap']:
        print(f"{d['maturity']:>4.1f}Y : {d['rate']:.3f}%")