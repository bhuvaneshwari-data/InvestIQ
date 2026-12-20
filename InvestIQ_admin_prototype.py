"""InvestIQ review prototype. Install Streamlit, then run:
python -m streamlit run InvestIQ_admin_prototype.py
All examples are fictional. No login or database; admin trace is visible in demo.
"""
import math
import random
from datetime import datetime, timezone


def analyze_budget(income, expenses):
    if not math.isfinite(income) or not math.isfinite(expenses) or income <= 0 or expenses < 0:
        raise ValueError("Income must be positive and expenses must be non-negative.")
    balance = income - expenses
    return {"monthly_balance": balance, "savings_rate": balance / income * 100,
            "status": "Positive balance" if balance > 0 else
            "Balanced budget" if balance == 0 else "Expenses exceed income"}


def risk_trace(balance, reserve_months, horizon, tolerance):
    """Hand-authored illustrative decision tree; NOT a fitted ML model."""
    path = [f"Monthly balance > 0? {'Yes' if balance > 0 else 'No'}"]
    if balance <= 0:
        return "Conservative", path
    path.append(f"Reserve covers at least 3 months? {'Yes' if reserve_months >= 3 else 'No'}")
    if reserve_months < 3:
        return "Conservative", path
    path.append(f"Stated tolerance is Low? {'Yes' if tolerance == 'Low' else 'No'}")
    if tolerance == "Low":
        return "Conservative", path
    path.append(f"Horizon is at least 5 years? {'Yes' if horizon >= 5 else 'No'}")
    if horizon < 5:
        return "Moderate", path
    path.append(f"Stated tolerance is High? {'Yes' if tolerance == 'High' else 'No'}")
    return ("Aggressive" if tolerance == "High" else "Moderate"), path


def project(sip, years, annual_return, step_up=0.0, missed_months=0, returns=None):
    """Monthly recurrence; returns expressed as decimal, deposits at month end."""
    n = years * 12
    balance = contributed = 0.0
    timeline = []
    for m in range(1, n + 1):
        planned = sip * (1 + step_up) ** ((m - 1) // 12)
        # Illustrative interruption starts in month 13 (or month 1 for one-year goals).
        start = 13 if n > 12 else 1
        deposit = 0.0 if start <= m < start + missed_months else planned
        r = annual_return / 12 if returns is None else returns[m - 1]
        balance = balance * (1 + r) + deposit
        contributed += deposit
        if m % 12 == 0:
            timeline.append({"Year": m // 12, "Balance (INR)": round(balance, 2),
                             "Paid in (INR)": round(contributed, 2)})
    return balance, contributed, timeline


def monte_carlo(sip, years, annual_return, annual_vol, step_up, missed, goal,
                simulations=2000, seed=42):
    """Toy independent monthly normal-return model; not calibrated to fund data."""
    rng = random.Random(seed)
    with_payments, interrupted = [], []
    for _ in range(simulations):
        returns = [max(-0.999, rng.gauss(annual_return / 12, annual_vol / math.sqrt(12)))
                   for _ in range(years * 12)]
        with_payments.append(project(sip, years, annual_return, step_up, 0, returns)[0])
        interrupted.append(project(sip, years, annual_return, step_up, missed, returns)[0])
    def summarize(values):
        ordered = sorted(values)
        def quantile(p):
            i = (len(ordered) - 1) * p
            lo, hi = math.floor(i), math.ceil(i)
            return ordered[lo] + (ordered[hi] - ordered[lo]) * (i - lo)
        return {"P10": quantile(.10), "P50": quantile(.50), "P90": quantile(.90),
                "goal_reach_pct": 100 * sum(v >= goal for v in values) / len(values)}
    return summarize(with_payments), summarize(interrupted)


def run_app():
    import streamlit as st
    st.set_page_config(page_title="InvestIQ | Review prototype", layout="wide")
    st.title("InvestIQ")
    st.markdown("**Investment planning and explainable goal analysis**")
    st.info("Academic prototype: fictional inputs and assumed returns. No investment advice. "
            "The admin trace is visible for review; production authentication and storage are not implemented.")
    user, admin = st.tabs(["User dashboard", "Admin / processing trace"])
    with user:
        with st.form("analysis"):
            st.subheader("Financial profile")
            a, b, c = st.columns(3)
            income = a.number_input("Monthly income (INR)", min_value=0.0, value=30000.0, step=1000.0)
            expenses = b.number_input("Monthly expenses (INR)", min_value=0.0, value=20000.0, step=1000.0)
            reserve = c.number_input("Emergency reserve (months of expenses)", min_value=0.0, value=4.0)
            a, b, c = st.columns(3)
            sip = a.number_input("Example monthly SIP (INR)", min_value=0.0, value=5000.0, step=500.0)
            years = b.number_input("Horizon (years)", 1, 30, 5)
            goal = c.number_input("Goal amount (INR, future value)", min_value=1.0, value=500000.0, step=50000.0)
            a, b, c = st.columns(3)
            rate = a.slider("Assumed annual return (%)", -20, 25, 8)
            vol = b.slider("Assumed annual volatility (%)", 0, 40, 15)
            step = c.slider("Annual SIP increase (%)", 0, 30, 10)
            tolerance = st.selectbox("Self-reported tolerance for losses", ["Low", "Medium", "High"], index=1)
            missed = st.slider("Hypothetical missed monthly payments", 0, 6, 3)
            submitted = st.form_submit_button("Analyze My Finances", type="primary")
        if submitted:
            # Discard stale results when a new analysis starts.
            st.session_state.pop("trace", None)
            inputs = dict(income=income, expenses=expenses, reserve_months=reserve, sip=sip,
                          years=years, goal=goal, annual_return_pct=rate, annual_volatility_pct=vol,
                          annual_step_up_pct=step, tolerance=tolerance, missed_months=missed)
            trace = {"run_id": datetime.now(timezone.utc).isoformat(), "raw_inputs": inputs}
            try:
                budget = analyze_budget(income, expenses)
                trace["validation"] = "PASS"
                trace["budget"] = budget
                cls, path = risk_trace(budget["monthly_balance"], reserve, years, tolerance)
                trace["risk"] = {"class": cls, "path": path}
                trace["warning"] = ("Example SIP exceeds current positive monthly balance."
                                    if sip > max(0, budget["monthly_balance"]) else
                                    "A positive balance alone does not establish investment capacity.")
                normal = project(sip, years, rate/100)
                stepped = project(sip, years, rate/100, step/100)
                skipped = project(sip, years, rate/100, step/100, missed)
                mc = monte_carlo(sip, years, rate/100, vol/100, step/100, missed, goal)
                trace["projections"] = {"normal": normal, "step_up": stepped, "interrupted": skipped}
                trace["simulation"] = {"complete": mc[0], "interrupted": mc[1]}
                trace["status"] = "COMPLETE"
            except ValueError as e:
                trace.update(validation="FAIL", error=str(e), status="REJECTED")
            st.session_state["trace"] = trace
        t = st.session_state.get("trace")
        if t:
            if t["status"] == "REJECTED":
                st.error(t["error"])
            else:
                b = t["budget"]
                a, c, d = st.columns(3)
                a.metric("Monthly balance", f"INR {b['monthly_balance']:,.2f}")
                c.metric("Savings rate", f"{b['savings_rate']:.2f}%")
                d.metric("Illustrative risk class", t["risk"]["class"])
                st.warning(t["warning"])
                st.subheader("Goal projections")
                p = t["projections"]
                a, c, d = st.columns(3)
                a.metric("Fixed SIP", f"INR {p['normal'][0]:,.0f}")
                c.metric("Step-Up SIP", f"INR {p['step_up'][0]:,.0f}")
                d.metric("Step-Up with missed payments", f"INR {p['interrupted'][0]:,.0f}")
                st.caption("Scenario values use constant assumed monthly returns and month-end contributions.")
                mc = t["simulation"]
                a, b = st.columns(2)
                a.metric("Goal reached in simulated paths (no missed payments)",
                         f"{mc['complete']['goal_reach_pct']:.1f}%")
                b.metric("Goal reached in simulated paths (with missed payments)",
                         f"{mc['interrupted']['goal_reach_pct']:.1f}%")
                st.caption("2,000 toy scenarios using assumed independent normal monthly returns. "
                           "These percentages are conditional on assumptions, not real-world probabilities.")
    with admin:
        st.subheader("Trace of the most recent analysis")
        t = st.session_state.get("trace")
        if not t:
            st.write("Click Analyze My Finances on the User dashboard to create a trace.")
            return
        st.code(t["run_id"], language=None)
        st.write("**1. Raw inputs**")
        st.json(t["raw_inputs"], expanded=True)
        st.write("**2. Input validation**")
        st.write(t["validation"])
        if t["status"] == "REJECTED":
            st.error(t["error"])
            st.write("Processing stopped. No financial output or model result generated.")
            return
        i, b = t["raw_inputs"], t["budget"]
        st.write("**3. Feature engineering and budget calculation**")
        st.code(f"balance = {i['income']:,.2f} - {i['expenses']:,.2f} = {b['monthly_balance']:,.2f}\n"
                f"savings_rate = balance / income * 100 = {b['savings_rate']:.2f}%")
        st.write("**4. Illustrative decision-tree path**")
        for k, decision in enumerate(t["risk"]["path"], 1):
            st.write(f"{k}. {decision}")
        st.success("Leaf: " + t["risk"]["class"])
        st.caption("Rules are hand-authored for the prototype. A trained DecisionTreeClassifier and SHAP "
                   "explanations require labeled survey data and validation; neither is claimed here.")
        st.write("**5. Monthly SIP recurrence**")
        st.code("deposit = SIP * (1 + annual_step_up) ** ((month - 1) // 12)\n"
                "balance = previous_balance * (1 + monthly_return) + deposit")
        st.dataframe(t["projections"]["step_up"][2], use_container_width=True)
        st.write("**6. Monte Carlo and missed-payment scenario**")
        st.write("2,000 matched return paths; seed = 42; month-end deposits. Same return path for each pair.")
        st.json(t["simulation"])
        st.write("**7. Return results**")
        st.success("COMPLETE: budget, illustrative risk class, projections and scenario results sent to User dashboard.")
        st.caption("Future admin controls: role-based access, anonymized audit records, model and dataset versions.")


if __name__ == "__main__":
    run_app()
