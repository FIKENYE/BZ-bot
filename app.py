import pandas as pd
import streamlit as st

from api.hypixel_bazaar import fetch_bazaar_data
from bazaar.analyser import analyse_bazaar_products


st.set_page_config(
    page_title="SkyBlock Bazaar Flip Dashboard",
    page_icon="💰",
    layout="wide",
)


def format_coin(value: float) -> str:
    return f"{value:,.0f}"


def flips_to_dataframe(flips) -> pd.DataFrame:
    rows = []

    for flip in flips:
        rows.append(
            {
                "Item": flip.item_id,

                "Recommended Units To Buy": flip.recommended_units_to_buy,
                "Max Affordable Units": flip.max_units_affordable,
                "Capital Needed": flip.capital_required,
                "Purse Used %": flip.purse_percent_used * 100,

                "Profit / Unit": flip.profit_per_unit,
                "Total Profit If Sold": flip.total_estimated_profit_if_sold,
                "Profit / Min": flip.profit_per_minute,
                "Profit / Hour": flip.profit_per_hour,
                "ROI %": flip.roi * 100,

                "Bottleneck Vol / Hour": flip.bottleneck_volume_per_hour,
                "Units / Min": flip.realistic_units_per_minute,

                "Buy-Side Fill / Hour": flip.buy_order_fill_volume_per_hour,
                "Sell-Side Fill / Hour": flip.sell_offer_fill_volume_per_hour,
                "Volume Balance %": flip.volume_balance_ratio * 100,

                "Buy Order Price": flip.buy_order_price,
                "Sell Offer Price": flip.sell_offer_price,
                "Spread": flip.spread,

                "Buy Moving Week": flip.buy_moving_week,
                "Sell Moving Week": flip.sell_moving_week,
            }
        )

    return pd.DataFrame(rows)


st.title("Hypixel SkyBlock Bazaar Flip Dashboard")

st.write(
    "This ranks Bazaar flips by estimated profit per minute, using order-book prices, "
    "two-sided volume, and your purse size."
)

with st.sidebar:
    st.header("Settings")

    purse = st.number_input(
        "Your purse",
        min_value=1_000,
        max_value=10_000_000_000,
        value=20_000_000,
        step=100_000,
    )

    max_purse_percent = st.slider(
        "Max purse % per item",
        min_value=1,
        max_value=100,
        value=100,
        step=1,
    )

    target_cycle_minutes = st.slider(
        "Target cycle time minutes",
        min_value=1,
        max_value=60,
        value=10,
        step=1,
    )

    min_roi_percent = st.slider(
        "Minimum ROI %",
        min_value=0.0,
        max_value=20.0,
        value=0.0,
        step=0.1,
    )

    max_roi_percent = st.number_input(
        "Maximum ROI % filter",
        min_value=1.0,
        max_value=500.0,
        value=25.0,
        step=1.0,
    )

    min_top_order_amount = st.number_input(
        "Minimum top order amount",
        min_value=1,
        value=10,
        step=1,
    )

    min_profit_per_minute = st.number_input(
        "Minimum profit per minute",
        min_value=0,
        value=0,
        step=1_000,
    )

    min_volume_per_hour = st.number_input(
        "Minimum bottleneck volume per hour",
        min_value=0,
        value=50,
        step=50,
    )

    max_results = st.slider(
        "Number of results",
        min_value=5,
        max_value=100,
        value=50,
        step=5,
    )

    force_refresh = st.button("Force refresh API data")


try:
    data = fetch_bazaar_data(force_refresh=force_refresh)
    products = data.get("products", {})

    flips, debug = analyse_bazaar_products(
        products=products,
        purse=int(purse),
        max_purse_percent_per_item=max_purse_percent / 100,
        min_roi_percent=min_roi_percent,
        min_profit_per_minute=min_profit_per_minute,
        min_volume_per_hour=min_volume_per_hour,
        max_results=max_results,
        target_cycle_minutes=target_cycle_minutes,
        max_roi_percent=max_roi_percent,
        min_top_order_amount=min_top_order_amount,
    )

    st.subheader("Top Bazaar Flips")

    if not flips:
        st.error(
            "No flips found. Try lowering minimum ROI, minimum top order amount, "
            "bottleneck volume, or profit filters."
        )

        with st.expander("Debug info"):
            st.write(f"Products loaded: {len(products)}")
            st.write(f"Last updated: {data.get('lastUpdated')}")
            st.json(debug)

    else:
        best = flips[0]

        col1, col2, col3, col4, col5 = st.columns(5)

        col1.metric("Best item", best.item_id)
        col2.metric("Units to buy", f"{best.recommended_units_to_buy:,}")
        col3.metric("Capital needed", format_coin(best.capital_required))
        col4.metric("Profit / min", format_coin(best.profit_per_minute))
        col5.metric("ROI", f"{best.roi * 100:.2f}%")

        st.subheader("Recommended action")

        st.write(f"**Item:** `{best.item_id}`")
        st.write(f"**Buy quantity:** `{best.recommended_units_to_buy:,}` units")
        st.write(f"**Capital needed:** `{best.capital_required:,.0f}` coins")
        st.write(
            f"**Max affordable units with current settings:** "
            f"`{best.max_units_affordable:,}` units"
        )
        st.write(
            f"**Estimated total profit if sold:** "
            f"`{best.total_estimated_profit_if_sold:,.0f}` coins"
        )
        st.write(
            f"**Estimated profit per minute:** "
            f"`{best.profit_per_minute:,.0f}` coins/min"
        )
        st.write(
            f"**Estimated profit per hour:** "
            f"`{best.profit_per_hour:,.0f}` coins/hour"
        )
        st.write(f"**Target cycle time:** `{target_cycle_minutes}` minutes")
        st.write(
            f"**Bottleneck volume:** "
            f"`{best.bottleneck_volume_per_hour:,.0f}` units/hour"
        )
        st.write(
            f"**Volume balance:** "
            f"`{best.volume_balance_ratio * 100:.1f}%`"
        )

        st.info(
            "Recommended quantity is capped by your purse, max purse percentage, "
            "top order depth, and the amount that can realistically cycle within "
            "your selected target time window."
        )

        df = flips_to_dataframe(flips)

        st.dataframe(
            df,
            use_container_width=True,
            hide_index=True,
            column_config={
                "Recommended Units To Buy": st.column_config.NumberColumn(format="%d"),
                "Max Affordable Units": st.column_config.NumberColumn(format="%d"),
                "Capital Needed": st.column_config.NumberColumn(format="%.0f"),
                "Purse Used %": st.column_config.NumberColumn(format="%.1f%%"),

                "Profit / Unit": st.column_config.NumberColumn(format="%.1f"),
                "Total Profit If Sold": st.column_config.NumberColumn(format="%.0f"),
                "Profit / Min": st.column_config.NumberColumn(format="%.0f"),
                "Profit / Hour": st.column_config.NumberColumn(format="%.0f"),
                "ROI %": st.column_config.NumberColumn(format="%.2f%%"),

                "Bottleneck Vol / Hour": st.column_config.NumberColumn(format="%.0f"),
                "Units / Min": st.column_config.NumberColumn(format="%.2f"),

                "Buy-Side Fill / Hour": st.column_config.NumberColumn(format="%.0f"),
                "Sell-Side Fill / Hour": st.column_config.NumberColumn(format="%.0f"),
                "Volume Balance %": st.column_config.NumberColumn(format="%.1f%%"),

                "Buy Order Price": st.column_config.NumberColumn(format="%.1f"),
                "Sell Offer Price": st.column_config.NumberColumn(format="%.1f"),
                "Spread": st.column_config.NumberColumn(format="%.1f"),

                "Buy Moving Week": st.column_config.NumberColumn(format="%.0f"),
                "Sell Moving Week": st.column_config.NumberColumn(format="%.0f"),
            },
        )

        with st.expander("Debug info"):
            st.write(f"Products loaded: {len(products)}")
            st.write(f"Last updated: {data.get('lastUpdated')}")
            st.json(debug)

except Exception as error:
    st.exception(error)