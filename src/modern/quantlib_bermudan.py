import QuantLib as ql
import logging

logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')
logger = logging.getLogger(__name__)

def price_bermudan_swaption_quantlib():
    # ==========================================
    # 1. THE "MESSY" REAL-WORLD DETAILS
    # ==========================================
    # Today's Date (Using your current system date!)
    today = ql.Date(18, 12, 2026)
    ql.Settings.instance().evaluationDate = today
    
    # Calendars & Conventions
    calendar = ql.TARGET() # Eurozone Target Calendar
    day_count_fixed = ql.Thirty360(ql.Thirty360.BondBasis) # 30/360 for Fixed Leg
    day_count_float = ql.Actual360()                       # Act/360 for Floating Leg
    freq_fixed = ql.Annual
    freq_float = ql.Semiannual
    
    # ==========================================
    # 2. YIELD CURVE & HULL-WHITE MODEL
    # ==========================================
    # Flat yield curve at 3% for demonstration
    flat_rate = ql.QuoteHandle(ql.SimpleQuote(0.03))
    yield_curve = ql.FlatForward(today, flat_rate, day_count_fixed)
    curve_handle = ql.YieldTermStructureHandle(yield_curve)
    
    # Hull-White Parameters (Calibrated)
    kappa_hw = 0.10
    sigma_hw = 0.01
    hw_model = ql.HullWhite(curve_handle, kappa_hw, sigma_hw)
    
    # The Pricing Engine (QuantLib's highly optimized C++ Trinomial Tree)
    tree_engine = ql.TreeSwaptionEngine(hw_model, 100) # 100 time steps

    # ==========================================
    # 3. THE UNDERLYING SWAP
    # ==========================================
    # 5-Year Tenor, starting in 1 Year
    start_date = calendar.advance(today, 1, ql.Years)
    end_date = calendar.advance(start_date, 5, ql.Years)
    
    # Create the Vanilla Swap
    fixed_schedule = ql.Schedule(start_date, end_date, ql.Period(freq_fixed),
                                 calendar, ql.Unadjusted, ql.Unadjusted, 
                                 ql.DateGeneration.Forward, False)
    float_schedule = ql.Schedule(start_date, end_date, ql.Period(freq_float),
                                 calendar, ql.Unadjusted, ql.Unadjusted, 
                                 ql.DateGeneration.Forward, False)
    
    swap = ql.VanillaSwap(ql.VanillaSwap.Payer, 1000000, # 1M Notional
                          fixed_schedule, 0.03, day_count_fixed, # Fixed Leg
                          float_schedule, ql.IborIndex("Euribor6M", curve_handle), 0.0, day_count_float) # Float Leg
    swap.setPricingEngine(ql.DiscountingSwapEngine(curve_handle))
    
    # ==========================================
    # 4. THE BERMUDAN EXERCISE DATES
    # ==========================================
    # The holder can exercise on the fixed leg payment dates
    exercise_dates = [fixed_schedule[i] for i in range(len(fixed_schedule)-1)]
    bermudan_exercise = ql.BermudanExercise(exercise_dates)
    
    # Create the Swaption
    swaption = ql.Swaption(swap, bermudan_exercise)
    swaption.setPricingEngine(tree_engine)
    
    # ==========================================
    # 5. EXECUTION
    # ==========================================
    logger.info("🚀 Pricing Bermudan Swaption via QuantLib C++ Engine...")
    npv = swaption.NPV()
    
    logger.info(f"✅ Bermudan Swaption NPV: €{npv:,.2f}")
    logger.info(f"Underlying Swap NPV: €{swap.NPV():,.2f}")
    logger.info(f"Fixed Leg BPS: {swap.fixedLegBPS():.2f}")

if __name__ == "__main__":
    price_bermudan_swaption_quantlib()