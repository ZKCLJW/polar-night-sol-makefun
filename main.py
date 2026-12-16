#!/usr/bin/env python3
"""Polar Night SOL hourly bot: patient cross-sectional momentum.

Every few hours the bot ranks the seven symbols by a blend of short and
medium returns, damped by recent volatility. It holds only the leaders
whose trend is still positive, sizes them by breadth, exits anything that
falls out of the leaders, and steps aside entirely after a deep drawdown.
Sells and buys never share a bar, so a buy never spends cash that a
pending sell has not yet returned.
"""
import json
import math
import sys

REBALANCE_EVERY = 4
MAX_HOLDINGS = 3
WEIGHT_CAP = 0.24
SLIPPAGE_BPS = 300


class Bot:
    def __init__(self):
        self.symbols = []
        self.price_scale = {}
        self.qty_scale = {}
        self.closes = {}
        self.bar_index = -1
        self.peak_equity = None
        self.start_equity = None
        self.want_buy = {}
        self.order_counter = 0

    def note_hello(self, msg):
        for item in msg.get("symbols", []):
            name = item["symbol"]
            self.symbols.append(name)
            self.price_scale[name] = item.get("price_scale", 6)
            self.qty_scale[name] = item.get("qty_scale", 6)
            self.closes[name] = []

    def price(self, symbol, raw):
        return int(raw) / (10 ** self.price_scale.get(symbol, 6))

    def next_id(self, tag):
        self.order_counter += 1
        return "pn-%s-%d" % (tag, self.order_counter)

    def trend_score(self, symbol):
        series = self.closes.get(symbol, [])
        if len(series) < 13 or series[-1] <= 0:
            return None
        def ret(hours):
            past = series[-1 - hours]
            return series[-1] / past - 1.0 if past > 0 else 0.0
        moves = []
        for i in range(max(1, len(series) - 24), len(series)):
            if series[i - 1] > 0:
                moves.append(math.log(series[i] / series[i - 1]))
        if not moves:
            return None
        mean = sum(moves) / len(moves)
        var = sum((m - mean) ** 2 for m in moves) / len(moves)
        vol = math.sqrt(var) + 0.002
        blend = 0.45 * ret(3) + 0.35 * ret(8) + 0.20 * ret(12)
        # A sharp last-hour drop is a falling knife, not momentum; the
        # penalty grows with the drop so a crash cannot rank as a leader.
        if ret(1) < -0.02:
            blend -= 0.04 + min(0.06, -ret(1))
        return blend / (vol * 8.0), blend

    def desired_weights(self):
        scored = []
        for symbol in self.symbols:
            result = self.trend_score(symbol)
            if result is not None and result[1] > 0.004:
                scored.append((result[0], symbol))
        scored.sort(reverse=True)
        leaders = [s for _, s in scored[:MAX_HOLDINGS]]
        if not leaders:
            return {}
        breadth = len(scored) / max(1, len(self.symbols))
        exposure = 0.72 if breadth >= 0.55 else (0.52 if breadth >= 0.3 else 0.34)
        each = min(WEIGHT_CAP, exposure / len(leaders))
        return {s: each for s in leaders}

    def handle_batch(self, msg):
        self.bar_index += 1
        for bar in msg.get("bars", []):
            symbol = bar["symbol"]
            if symbol not in self.closes:
                self.closes[symbol] = []
                self.symbols.append(symbol)
            self.closes[symbol].append(self.price(symbol, bar["c"]))
        account = msg.get("account", {})
        equity = int(account.get("equity_quote_units", "0"))
        cash = int(account.get("cash_quote_units", "0"))
        if self.start_equity is None and equity > 0:
            self.start_equity = equity
            self.peak_equity = equity
        if equity > 0:
            self.peak_equity = max(self.peak_equity or equity, equity)
        held = {}
        for pos in account.get("positions", []):
            qty = int(pos["qty"])
            if qty > 0:
                held[pos["symbol"]] = qty
        orders = []
        if equity <= 0:
            return orders
        drawdown = 0.0
        if self.peak_equity:
            drawdown = 1.0 - equity / self.peak_equity
        # Buys queued by the previous bar go first, sized against real cash.
        if self.want_buy and drawdown < 0.16:
            budget = int(cash * 0.985)
            for symbol, weight in sorted(self.want_buy.items()):
                if budget <= 0:
                    break
                notional = min(int(equity * weight), budget)
                if notional >= 2000000:
                    orders.append({
                        "side": "buy",
                        "client_id": self.next_id("b"),
                        "symbol": symbol,
                        "notional_quote_units": str(notional),
                        "max_slippage_bps": SLIPPAGE_BPS,
                    })
                    budget -= notional
            self.want_buy = {}
            return orders
        self.want_buy = {}
        if self.bar_index % REBALANCE_EVERY != 0:
            return orders
        target = {} if drawdown >= 0.16 else self.desired_weights()
        if drawdown >= 0.10:
            target = {s: w * 0.5 for s, w in target.items()}
        # Value current holdings at the latest close.
        values = {}
        for symbol, qty in held.items():
            series = self.closes.get(symbol, [])
            if series:
                units = qty / (10 ** self.qty_scale.get(symbol, 6))
                values[symbol] = units * series[-1] * 1000000.0
        sells = []
        for symbol, qty in sorted(held.items()):
            want = equity * target.get(symbol, 0.0)
            have = values.get(symbol, 0.0)
            if have <= 0:
                continue
            if want <= 0:
                sell_qty = qty
            elif have > want * 1.35:
                sell_qty = int(qty * (1.0 - want / have))
            else:
                continue
            if sell_qty > 0:
                sells.append({
                    "side": "sell",
                    "client_id": self.next_id("s"),
                    "symbol": symbol,
                    "qty": str(sell_qty),
                    "max_slippage_bps": SLIPPAGE_BPS,
                })
        if sells:
            # Remember what to buy once the sale proceeds land.
            for symbol, weight in target.items():
                have = values.get(symbol, 0.0)
                gap = weight - have / equity
                if gap > 0.03:
                    self.want_buy[symbol] = gap
            return sells[:16]
        for symbol, weight in target.items():
            have = values.get(symbol, 0.0)
            gap = weight - have / equity
            if gap > 0.03:
                self.want_buy[symbol] = gap
        if self.want_buy:
            # No sells were needed, so spend cash on the next bar anyway;
            # that keeps the two-phase invariant simple and deterministic.
            return orders
        return orders


def main():
    bot = Bot()
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except ValueError:
            continue
        kind = msg.get("type")
        if kind == "hello":
            bot.note_hello(msg)
        elif kind == "batch":
            orders = bot.handle_batch(msg)
            reply = {"type": "reply", "seq": msg.get("seq", 0), "orders": orders}
            sys.stdout.write(json.dumps(reply) + "\n")
            sys.stdout.flush()
        elif kind == "done":
            break


if __name__ == "__main__":
    main()
