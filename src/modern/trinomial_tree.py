import numpy as np
import logging

logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')
logger = logging.getLogger(__name__)

class HullWhiteTrinomialTree:
    """
    Hull-White Trinomial Tree for pricing Bermudan Interest Rate Derivatives.
    """
    def __init__(self, r0: float, kappa: float, theta: float, sigma: float, 
                 T: float, n_steps: int):
        self.r0 = r0
        self.kappa = kappa
        self.theta = theta
        self.sigma = sigma
        self.T = T
        self.n_steps = n_steps
        self.dt = T / n_steps
        
        # Hull-White Trinomial Tree spacing (Hull & White 1994)
        self.dr = sigma * np.sqrt(3 * self.dt)
        
        # Build the tree grid and transition probabilities
        self._build_tree()

    def _build_tree(self):
        """Pre-computes the short rate grid and transition probabilities."""
        # Maximum number of nodes at any step (expands then contracts due to mean reversion)
        self.max_nodes = self.n_steps + 1 
        
        # Arrays to hold rates and probabilities at each time step
        self.rates = np.zeros((self.n_steps + 1, 2 * self.max_nodes + 1))
        self.pu = np.zeros_like(self.rates) # Prob Up
        self.pm = np.zeros_like(self.rates) # Prob Middle
        self.pd = np.zeros_like(self.rates) # Prob Down
        
        # Center index for the tree
        center = self.max_nodes 
        
        for i in range(self.n_steps + 1):
            # The number of active nodes at step i
            j_max = min(i, self.max_nodes - 1)
            
            for j in range(-j_max, j_max + 1):
                idx = center + j
                r = self.r0 + j * self.dr
                self.rates[i, idx] = r
                
                # Calculate transition probabilities based on mean reversion
                # m is the expected rate at the next step
                m = r * np.exp(-self.kappa * self.dt) + self.theta * (1 - np.exp(-self.kappa * self.dt))
                j_expected = (m - self.r0) / self.dr
                
                # Standard Hull-White probability matching
                var = self.sigma**2 * self.dt
                pu_val = 1/6 + 0.5 * (j_expected**2 + j_expected - j**2)
                pm_val = 2/3 - j_expected**2 + j**2
                pd_val = 1/6 + 0.5 * (j_expected**2 - j_expected - j**2)
                
                # Handle edge cases at the boundaries of the tree
                if j == j_max:
                    pu_val = 7/6 + 0.5 * (j_expected**2 + j_expected - j**2)
                    pm_val = -1/3 - j_expected**2 + j**2
                elif j == -j_max:
                    pd_val = 7/6 + 0.5 * (j_expected**2 - j_expected - j**2)
                    pm_val = -1/3 - j_expected**2 + j**2
                    
                self.pu[i, idx] = max(0, min(1, pu_val))
                self.pm[i, idx] = max(0, min(1, pm_val))
                self.pd[i, idx] = max(0, min(1, pd_val))

    def price_bermudan_swaption(self, exercise_times: np.ndarray, 
                                swap_cashflows: np.ndarray, 
                                swap_cf_times: np.ndarray, 
                                strike: float) -> float:
        """
        Prices a Bermudan Swaption using Backward Induction.
        swap_cashflows: Array of fixed leg cash flows (including notional).
        """
        center = self.max_nodes
        n_ex = len(exercise_times)
        
        # 1. Map exercise times and cash flow times to tree steps
        ex_steps = np.round(exercise_times / self.dt).astype(int)
        cf_steps = np.round(swap_cf_times / self.dt).astype(int)
        
        # 2. Initialize Option Value at maturity (T)
        # At maturity, the option expires. We must calculate the Swap Value at T.
        V = np.zeros(2 * self.max_nodes + 1)
        
        # Calculate PV of remaining swap cash flows at step T
        # (For simplicity, we discount from the cash flow steps back to T)
        # In a full implementation, we backward-induce the ZCBs. 
        # Here we use the analytical Vasicek ZCB formula conditional on r(T) for speed.
        for idx in range(2 * self.max_nodes + 1):
            r_T = self.rates[self.n_steps, idx]
            if r_T == 0.0 and idx != center: continue # Skip empty nodes
            
            swap_val = 0.0
            for k, cf in enumerate(swap_cashflows):
                tau = swap_cf_times[k] - self.T
                if tau > 0:
                    # Analytical ZCB P(T, T_k) conditional on r(T)
                    B = (1 - np.exp(-self.kappa * tau)) / self.kappa
                    A = (self.theta - self.sigma**2 / (2 * self.kappa**2)) * (B - tau) - (self.sigma**2 * B**2) / (4 * self.kappa)
                    P_T_Tk = np.exp(A - B * r_T)
                    swap_val += cf * P_T_Tk
            
            # Swaption Payoff at maturity: max(SwapValue - Strike, 0)
            # Note: Strike here represents the NPV of the fixed leg at the strike rate
            V[idx] = max(swap_val - strike, 0.0)

        # 3. Backward Induction
        logger.info("🔄 Running Backward Induction for Early Exercise...")
        for i in range(self.n_steps - 1, -1, -1):
            V_next = V.copy()
            V = np.zeros_like(V)
            
            j_max = min(i, self.max_nodes - 1)
            for j in range(-j_max, j_max + 1):
                idx = center + j
                r = self.rates[i, idx]
                
                # Continuation Value (Discounted Expected Value)
                cont_val = np.exp(-r * self.dt) * (
                    self.pu[i, idx] * V_next[idx + 1] + 
                    self.pm[i, idx] * V_next[idx] + 
                    self.pd[i, idx] * V_next[idx - 1]
                )
                
                # Check if this step is an exercise date
                if i in ex_steps:
                    # Calculate Swap Value at this node
                    swap_val = 0.0
                    for k, cf in enumerate(swap_cashflows):
                        tau = swap_cf_times[k] - (i * self.dt)
                        if tau > 0:
                            B = (1 - np.exp(-self.kappa * tau)) / self.kappa
                            A = (self.theta - self.sigma**2 / (2 * self.kappa**2)) * (B - tau) - (self.sigma**2 * B**2) / (4 * self.kappa)
                            P_t_Tk = np.exp(A - B * r)
                            swap_val += cf * P_t_Tk
                    
                    exercise_val = max(swap_val - strike, 0.0)
                    V[idx] = max(exercise_val, cont_val) # THE EARLY EXERCISE DECISION
                else:
                    V[idx] = cont_val

        # The price of the option is the value at the root node (t=0, j=0)
        return V[center]

if __name__ == "__main__":
    # Example: 5NC2 Bermudan Swaption (5Y option, underlying is a 2Y swap, exercised annually)
    # For simplicity, we model the cash flows of the underlying swap.
    hw_tree = HullWhiteTrinomialTree(r0=0.03, kappa=0.1, theta=0.03, sigma=0.01, T=5.0, n_steps=50)
    
    # Mock swap cash flows (Fixed leg payments + notional exchange at maturity)
    cf_times = np.array([1.0, 2.0, 3.0, 4.0, 5.0])
    cf_amounts = np.array([0.03, 0.03, 0.03, 0.03, 1.03]) # 3% fixed rate, 100 notional
    exercise_times = np.array([1.0, 2.0, 3.0, 4.0, 5.0])
    strike_npv = 1.0 # Par swap NPV
    
    price = hw_tree.price_bermudan_swaption(exercise_times, cf_amounts, cf_times, strike_npv)
    logger.info(f"✅ Bermudan Swaption Price: {price:.6f}")