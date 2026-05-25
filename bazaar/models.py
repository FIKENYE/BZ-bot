from dataclasses import dataclass


@dataclass
class BazaarFlip:
    item_id: str

    # Prices used internally for calculation
    buy_order_price: float
    sell_offer_price: float
    spread: float
    profit_per_unit: float
    roi: float

    # Raw Hypixel volume data
    buy_volume: float
    sell_volume: float
    buy_moving_week: float
    sell_moving_week: float
    moving_week: float

    # Estimated useful liquidity
    buy_order_fill_volume_per_hour: float
    sell_offer_fill_volume_per_hour: float
    bottleneck_volume_per_hour: float
    volume_balance_ratio: float

    # Purse-based sizing
    max_units_affordable: int
    recommended_units_to_buy: int
    realistic_units_per_hour: float
    realistic_units_per_minute: float

    # Profit estimates
    capital_required: float
    profit_per_hour: float
    profit_per_minute: float
    total_estimated_profit_if_sold: float

    purse_percent_used: float