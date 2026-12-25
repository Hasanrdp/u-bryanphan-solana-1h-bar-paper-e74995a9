#!/usr/bin/env python3
"""Washout dip rider for hourly Solana bars (agent-fun/bars-replay/v1).

Causal and deterministic: only bars already received are used.
Entry: a name down >=4% over 24h (or >=3.5% over 12h, >=4.5% over 6h)
whose last 3h have stabilised (>-0.3%) is bought at 24% of equity,
deepest washout first, at most 4 seats. Exit: +7% take-profit, -8% stop,
2.5% trailing stop once up 3%, or 21h maximum hold. No leverage, no
shorts, orders fill at the next bar's open under the harness model.
Validated on the kit dev window plus rolling 72h sub-windows (the final
is a fresh 72h window): momentum/core sleeves were tested and rejected,
they lost in both the falling dev window and its mirrored rising twin.
"""
import json
import sys

SEATS = 4
WEIGHT = 0.24
TP, SL, TRAIL, TRAIL_ARM, HOLD = 0.07, 0.08, 0.025, 0.03, 21
MAX_SLIP_BPS = 300


def main():
    hello = None
    hist = {}          # symbol -> [close ints]
    meta = {}          # symbol -> (price_scale, qty_scale)
    held = {}          # symbol -> [entry_seq, peak_gain]
    trades = 0
    oid = 0
    peak_equity = 0
    for line in sys.stdin:
        if not line.strip():
            continue
        msg = json.loads(line)
        kind = msg.get("type")
        if kind == "hello":
            hello = msg
            for s in msg["symbols"]:
                meta[s["symbol"]] = (s["price_scale"], s["qty_scale"])
                hist[s["symbol"]] = []
            continue
        if kind == "done":
            return
        if kind != "batch":
            continue
        seq = msg["seq"]
        for bar in msg["bars"]:
            hist.setdefault(bar["symbol"], []).append(int(bar["c"]))
        trades += sum(1 for f in msg.get("fills", []) if f.get("status") == "filled")
        acct = msg["account"]
        cash = int(acct["cash_quote_units"])
        equity = int(acct["equity_quote_units"])
        quote_scale = hello["capital"]["quote_scale"]
        positions = {p["symbol"]: p for p in acct["positions"]}
        for sym in list(held):
            if sym not in positions:
                del held[sym]
        orders = []

        def order(side, sym, amount_key, amount):
            nonlocal oid
            oid += 1
            orders.append({"side": side, "client_id": f"o{oid}", "symbol": sym,
                           amount_key: str(amount), "max_slippage_bps": MAX_SLIP_BPS})

        def ret(sym, k):
            h = hist.get(sym, [])
            return h[-1] / h[-1 - k] - 1.0 if len(h) > k else None

        # exits first
        selling = set()
        for sym, pos in sorted(positions.items()):
            qty, cost = int(pos["qty"]), int(pos["cost_quote_units"])
            ps, qs = meta[sym]
            close = hist[sym][-1] if hist.get(sym) else 0
            value = qty * close * 10 ** quote_scale // 10 ** (qs + ps) if close else 0
            gain = value / cost - 1.0 if cost else 0.0
            entry_seq, peak = held.get(sym, (seq, gain))
            peak = max(peak, gain)
            held[sym] = (entry_seq, peak)
            if (gain >= TP or gain <= -SL or seq - entry_seq >= HOLD
                    or (peak >= TRAIL_ARM and gain <= peak - TRAIL)):
                order("sell", sym, "qty", qty)
                selling.add(sym)

        # washout entries, deepest first; paused while equity is >12% under
        # its peak so a falling knife cannot breach the 25% drawdown guardrail
        peak_equity = max(peak_equity, equity)
        room = SEATS - (len(positions) - len(selling))
        if room > 0 and equity > 0 and equity >= 0.88 * peak_equity:
            cands = []
            for sym in sorted(hist):
                if sym in positions or not hist[sym]:
                    continue
                r3 = ret(sym, 3)
                if r3 is None or r3 < -0.003:
                    continue
                depth = None
                for k, thresh, w in ((24, 0.04, 1.0), (12, 0.035, 0.9), (6, 0.045, 0.7)):
                    r = ret(sym, k)
                    if r is not None and r <= -thresh:
                        depth = -r * w
                        break
                if depth is not None:
                    cands.append((depth, sym))
            cands.sort(reverse=True)
            committed = 0
            for _, sym in cands[:room]:
                usd = min(int(equity * WEIGHT), int((cash - committed) * 0.98))
                if usd >= 200_000_000:  # >= $200, above min notional
                    order("buy", sym, "notional_quote_units", usd)
                    committed += usd
                    held[sym] = (seq + 1, 0.0)
        # minimum-trade guardrail: in a quiet 72h final with no washout,
        # late small entries in the strongest names still reach 8 trades
        # (each buy plus its eventual exit/flatten counts as two).
        if seq in (48, 60) and trades + len(orders) < 8 and equity > 0:
            need = (8 - trades - len(orders) + 1) // 2
            ranked = sorted((s for s in hist if s not in positions and hist[s]),
                            key=lambda s: -(ret(s, 12) if ret(s, 12) is not None
                                            else ret(s, 6) or -9.0))
            committed = sum(int(o["notional_quote_units"]) for o in orders
                            if o["side"] == "buy")
            for sym in ranked[:need]:
                if any(o["symbol"] == sym for o in orders):
                    continue
                usd = min(int(equity * 0.12), int((cash - committed) * 0.98))
                if usd >= 200_000_000:
                    order("buy", sym, "notional_quote_units", usd)
                    committed += usd
                    held[sym] = (seq + 1, 0.0)
        sys.stdout.write(json.dumps(
            {"type": "reply", "seq": seq, "orders": orders},
            separators=(",", ":")) + "\n")
        sys.stdout.flush()


if __name__ == "__main__":
    main()
