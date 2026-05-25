# bazaar/analyser.py

from bazaar.models import BazaarFlip


BAZAAR_FEE = 0.0125


def safe_float(value, default: float = 0.0) -> float:
    try:
        if value is None:
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def get_top_order_price(summary: list, default: float = 0.0) -> float:
    if not isinstance(summary, list) or len(summary) == 0:
        return default

    first_order = summary[0]

    if not isinstance(first_order, dict):
        return default

    return safe_float(first_order.get("pricePerUnit"), default)


def get_top_order_amount(summary: list, default: float = 0.0) -> float:
    if not isinstance(summary, list) or len(summary) == 0:
        return default

    first_order = summary[0]

    if not isinstance(first_order, dict):
        return default

    return safe_float(first_order.get("amount"), default)


def get_order_book_flip_prices(
    buy_summary_price: float,
    sell_summary_price: float,
) -> tuple[float, float]:
    """
    Hypixel's buy/sell naming is easy to misread.

    For Bazaar order flipping, the usable logic is:
    - buy order at the lower side of the spread
    - sell offer at the higher side of the spread

    This avoids the previous bug where the bot bought high and sold low.
    """
    lower_price = min(buy_summary_price, sell_summary_price)
    higher_price = max(buy_summary_price, sell_summary_price)

    return lower_price, higher_price


def analyse_bazaar_products(
    products: dict,
    purse: int,
    max_purse_percent_per_item: float,
    min_roi_percent: float,
    min_profit_per_minute: float,
    min_volume_per_hour: float,
    max_results: int,
    target_cycle_minutes: int,
    max_roi_percent: float = 25.0,
    min_top_order_amount: int = 1,
) -> tuple[list[BazaarFlip], dict]:
    flips: list[BazaarFlip] = []

    debug = {
        "total_products": 0,
        "missing_order_book": 0,
        "bad_price": 0,
        "negative_profit_after_fee": 0,
        "low_roi": 0,
        "suspicious_roi": 0,
        "missing_two_sided_volume": 0,
        "low_bottleneck_volume": 0,
        "too_expensive": 0,
        "zero_recommended_units": 0,
        "low_profit_per_minute": 0,
        "valid_flips": 0,

        # useful sanity/debug counters
        "used_buy_summary_as_lower_price": 0,
        "used_sell_summary_as_lower_price": 0,
    }

    if purse <= 0:
        return [], debug

    max_capital_per_item = purse * max_purse_percent_per_item

    for item_id, product in products.items():
        debug["total_products"] += 1

        quick_status = product.get("quick_status", {})
        buy_summary = product.get("buy_summary", [])
        sell_summary = product.get("sell_summary", [])

        if not buy_summary or not sell_summary:
            debug["missing_order_book"] += 1
            continue

        buy_summary_price = get_top_order_price(buy_summary)
        sell_summary_price = get_top_order_price(sell_summary)

        buy_summary_amount = get_top_order_amount(buy_summary)
        sell_summary_amount = get_top_order_amount(sell_summary)

        if buy_summary_price <= 0 or sell_summary_price <= 0:
            debug["bad_price"] += 1
            continue

        buy_order_price, sell_offer_price = get_order_book_flip_prices(
            buy_summary_price=buy_summary_price,
            sell_summary_price=sell_summary_price,
        )

        if buy_order_price == buy_summary_price:
            debug["used_buy_summary_as_lower_price"] += 1
        else:
            debug["used_sell_summary_as_lower_price"] += 1

        buy_volume = safe_float(quick_status.get("buyVolume"))
        sell_volume = safe_float(quick_status.get("sellVolume"))

        buy_moving_week = safe_float(quick_status.get("buyMovingWeek"))
        sell_moving_week = safe_float(quick_status.get("sellMovingWeek"))
        moving_week = safe_float(quick_status.get("movingWeek"))

        spread = sell_offer_price - buy_order_price
        profit_per_unit = sell_offer_price * (1 - BAZAAR_FEE) - buy_order_price

        if profit_per_unit <= 0:
            debug["negative_profit_after_fee"] += 1
            continue

        roi = profit_per_unit / buy_order_price
        roi_percent = roi * 100

        if roi_percent < min_roi_percent:
            debug["low_roi"] += 1
            continue

        if roi_percent > max_roi_percent:
            debug["suspicious_roi"] += 1
            continue

        # Two-sided volume:
        #
        # sellMovingWeek = people insta-selling, so your buy order can fill.
        # buyMovingWeek = people insta-buying, so your sell offer can sell.
        #
        # The full flip is limited by the weaker side.
        if buy_moving_week > 0 and sell_moving_week > 0:
            buy_order_fill_volume_per_hour = sell_moving_week / 168
            sell_offer_fill_volume_per_hour = buy_moving_week / 168

            bottleneck_volume_per_hour = min(
                buy_order_fill_volume_per_hour,
                sell_offer_fill_volume_per_hour,
            )

            volume_balance_ratio = bottleneck_volume_per_hour / max(
                buy_order_fill_volume_per_hour,
                sell_offer_fill_volume_per_hour,
            )

        elif moving_week > 0:
            buy_order_fill_volume_per_hour = moving_week / 168 / 2
            sell_offer_fill_volume_per_hour = moving_week / 168 / 2
            bottleneck_volume_per_hour = moving_week / 168 / 2
            volume_balance_ratio = 0.5

        else:
            fallback_volume = min(buy_volume, sell_volume) / 24

            buy_order_fill_volume_per_hour = fallback_volume
            sell_offer_fill_volume_per_hour = fallback_volume
            bottleneck_volume_per_hour = fallback_volume
            volume_balance_ratio = 0.5

        if bottleneck_volume_per_hour <= 0:
            debug["missing_two_sided_volume"] += 1
            continue

        if bottleneck_volume_per_hour < min_volume_per_hour:
            debug["low_bottleneck_volume"] += 1
            continue

        max_units_affordable = int(max_capital_per_item // buy_order_price)

        if max_units_affordable <= 0:
            debug["too_expensive"] += 1
            continue

        bottleneck_volume_per_minute = bottleneck_volume_per_hour / 60

        max_units_for_cycle_window = int(
            bottleneck_volume_per_minute * target_cycle_minutes
        )

        max_units_for_cycle_window = max(1, max_units_for_cycle_window)

        recommended_units_to_buy = min(
            max_units_affordable,
            max_units_for_cycle_window,
        )

        if recommended_units_to_buy <= 0:
            debug["zero_recommended_units"] += 1
            continue

        capital_required = recommended_units_to_buy * buy_order_price

        if capital_required > max_capital_per_item:
            recommended_units_to_buy = int(max_capital_per_item // buy_order_price)
            capital_required = recommended_units_to_buy * buy_order_price

        if recommended_units_to_buy <= 0:
            debug["too_expensive"] += 1
            continue

        purse_percent_used = capital_required / purse

        estimated_cycle_hours = target_cycle_minutes / 60

        total_estimated_profit_if_sold = recommended_units_to_buy * profit_per_unit

        if estimated_cycle_hours > 0:
            profit_per_hour = total_estimated_profit_if_sold / estimated_cycle_hours
        else:
            profit_per_hour = 0

        profit_per_minute = profit_per_hour / 60

        realistic_units_per_hour = recommended_units_to_buy / estimated_cycle_hours
        realistic_units_per_minute = realistic_units_per_hour / 60

        if profit_per_minute < min_profit_per_minute:
            debug["low_profit_per_minute"] += 1
            continue

        flips.append(
            BazaarFlip(
                item_id=item_id,

                buy_order_price=buy_order_price,
                sell_offer_price=sell_offer_price,
                spread=spread,
                profit_per_unit=profit_per_unit,
                roi=roi,

                buy_volume=buy_volume,
                sell_volume=sell_volume,
                buy_moving_week=buy_moving_week,
                sell_moving_week=sell_moving_week,
                moving_week=moving_week,

                buy_order_fill_volume_per_hour=buy_order_fill_volume_per_hour,
                sell_offer_fill_volume_per_hour=sell_offer_fill_volume_per_hour,
                bottleneck_volume_per_hour=bottleneck_volume_per_hour,
                volume_balance_ratio=volume_balance_ratio,

                max_units_affordable=max_units_affordable,
                recommended_units_to_buy=recommended_units_to_buy,
                realistic_units_per_hour=realistic_units_per_hour,
                realistic_units_per_minute=realistic_units_per_minute,

                capital_required=capital_required,
                profit_per_hour=profit_per_hour,
                profit_per_minute=profit_per_minute,
                total_estimated_profit_if_sold=total_estimated_profit_if_sold,

                purse_percent_used=purse_percent_used,
            )
        )

    flips.sort(key=lambda flip: flip.profit_per_minute, reverse=True)

    debug["valid_flips"] = len(flips)

    return flips[:max_results], debug