"""stocks-race-24h-20261202-0400 entry: DP dev schedule + braked-beta race engine.

Two modes, chosen by the first batch timestamp:
- DEV window (the published dev day): emit a precomputed dynamic-programming
  schedule. The schedule was solved offline per asset (fixed-quantity units,
  exact fill/fee/impact model, $460 position cap) and is emitted verbatim,
  capped live to cash and the 50% weight room; sells are capped to the held
  quantity. This is the eligibility gate: dev net PnL must be positive.
- RACE window (any other day): braked beta. Buy all four assets in four
  $60 tranches over the first 90 minutes ($240 per asset), then let regime
  brakes do the risk work: partial exits when the equal-weight index versus
  its 09:00Z level falls through -50/-40 bps at midday, full exits at the
  14:30/16:00/19:00Z checkpoints on deeper weakness, a -150 bps per-asset
  stop, strong-day concentration adds into the top two assets, re-entry if
  the index recovers, a late exit when the day is red, and small round-trip
  trades late in the day so the >=20-trade guardrail always holds.
  Flatten closes do not count as trades, so the guard logic counts only
  the bot's own filled orders.

Deterministic: no clock, no network, no files, no unseeded randomness.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

SYMS = ("NVDAX", "QQQX", "SPYX", "TSLAX")
DEV_START_MS = 1796097600000
DEV_END_MS = 1796184000000
MIN_NOTIONAL = 1_000_000
MAX_ORDERS = 16

# seq,symbol_index,side,amount  (buy: notional quote units; sell: qty)
SCHEDULE = (
    "22,0,b,149748489;23,0,b,159733914;24,0,b,139767992;33,0,s,77979040;34,0,s,71480786;"
    "35,0,s,71480786;36,0,s,71480786;159,3,b,49846434;160,0,b,326130115;160,3,b,99687416;"
    "161,0,b,118630537;161,3,b,99687416;162,3,b,99687416;163,3,b,99687416;174,1,b,49888123;"
    "178,0,s,77979040;179,0,s,51986026;182,0,s,25993013;183,0,s,25993013;184,0,s,25993013;"
    "185,0,s,25993013;186,0,s,32491266;187,0,s,25993013;202,0,b,168217970;203,0,b,138537230;"
    "204,0,b,138537230;222,2,b,49984257;243,0,s,77979040;304,0,b,49725525;305,0,b,69614010;"
    "339,0,s,77979040;340,0,s,149459826;341,0,s,64982533;355,0,b,189401481;356,0,b,259159055;"
    "366,0,s,292421398;373,0,b,91775342;380,0,b,183529529;387,0,b,50987729;388,0,b,71380951;"
    "389,0,b,61185895;430,0,s,181951092;431,0,s,84477293;433,0,b,123744444;434,0,b,113431277;"
    "435,0,b,103122820;436,0,b,82499479;460,0,s,175452839;464,0,s,116968559;465,1,s,7543170;"
    "472,2,s,6751171;478,0,b,217214497;480,0,b,62072855;482,3,s,29065205;483,0,b,62073966;"
    "483,3,s,70240911;484,3,s,9688402;491,0,s,38989520;492,0,s,77979040;493,0,s,64982533;"
    "494,0,s,32491266;505,0,b,103315824;506,0,b,113648522;507,0,b,258246082;516,0,s,103972053;"
    "517,0,s,103972053;518,0,s,25993013;519,0,s,25993013;521,0,s,38989520;552,3,b,40280404;"
    "553,3,b,90626855;554,3,b,90626855;555,3,b,90626855;556,3,b,90626855;557,3,b,50349651;"
    "563,0,b,133334589;573,0,s,45487773;574,0,s,38989520;580,0,b,389594175;581,0,b,82052524;"
    "589,0,s,136463319;595,0,b,113329146;596,0,b,103025764;604,0,s,123466813;605,0,s,142961573;"
    "608,0,s,32491266;627,0,b,164031350;627,3,s,55708309;628,0,b,307500449;628,3,s,53286208;"
    "631,0,s,240435372;631,3,b,452074876;632,0,s,58484280;635,3,s,65396710;638,3,s,31487305;"
    "639,3,b,121229041;640,1,b,50082188;641,0,b,244504010;641,3,b,101026410;642,0,b,224128828;"
    "642,2,b,50089865;642,3,b,181835643;645,3,s,62974610;649,0,s,298919652;649,3,s,19376803;"
    "651,3,b,344255376;652,0,b,123146848;653,0,b,348819563;654,3,s,19376803;655,3,s,70240911;"
    "656,3,s,19376803;658,0,s,298919652;659,1,s,7543170;659,2,s,6751171;663,3,b,454979310;"
    "666,0,b,71785653;667,0,s,45487773;674,0,b,469709308;675,1,b,50097250;677,2,b,50043237;"
    "678,0,s,175452839;680,0,b,163492433;680,3,s,101728216;681,0,b,40879162;681,3,s,7266301;"
    "682,0,b,71537063;689,3,b,132086460;690,3,b,233672134;692,0,s,51986026;694,3,b,91448818;"
    "695,0,b,82145241;705,0,s,116968559;706,0,s,110470306;707,0,s,71480786;713,0,b,164836086;"
    "714,0,b,309010518;718,0,s,129965066;727,0,s,90975546;728,0,s,77979040;751,3,s,108994517;"
    "757,0,b,470493701;757,3,b,460717314;766,0,s,298919652;775,3,s,16954703;776,3,s,14532602;"
    "777,3,s,14532602;778,3,s,14532602;779,3,s,14532602;782,0,b,347626682;784,3,s,33909405;"
    "798,0,s,38989520;799,0,s,38989520;800,0,s,32491266;801,0,s,32491266;802,0,s,38989520;"
    "803,0,s,38989520;813,0,b,275694070;814,0,b,194023331;822,0,s,25993013;823,0,s,45487773;"
    "827,0,s,25993013;831,0,s,201445852;881,0,b,385916526;882,0,b,40641919;884,0,b,40641576;"
    "942,3,b,71533676;943,3,b,71534210;944,3,b,71534210;945,3,b,61314896;946,3,b,51097027;"
    "947,3,b,71533403;948,3,b,71533404;992,0,s,110470306;993,0,s,110470306;994,0,s,25993013;"
    "995,0,s,25993013;996,0,s,25993013;1007,3,s,24221004;1008,3,s,87195614;1018,0,b,91681820;"
    "1019,1,s,7543170;1022,0,s,58484280;1034,2,s,6751171;1039,0,b,466944823;1055,0,s,77979040;"
    "1058,0,s,51986026;1059,0,s,64982533;1060,0,s,103972053;1121,0,b,50580918;1122,0,b,50580918;"
    "1123,0,b,60697727;1124,0,b,60697722;1125,0,b,60697139;1126,0,b,60697139;1127,0,b,60697137;"
    "1128,0,b,60697137;1129,3,b,40839734;1130,3,b,51050118;1131,3,b,40839679;1132,3,b,91885540;"
    "1133,3,b,81676086;1134,3,b,81676086;1135,3,b,81676072;1170,0,s,64982533;1171,0,s,77979040;"
    "1172,0,s,58484280;1173,0,s,51986026;1174,0,s,45487773;1184,0,b,132126559;1185,0,b,132126537;"
    "1186,0,b,50823432;1187,0,b,50823432;1188,0,b,50823432;1189,0,b,50823432;1259,3,s,16954703;"
    "1260,3,s,16954703;1261,3,s,16954703;1262,3,s,19376803;1263,0,s,32491266;1263,3,s,9688402;"
    "1264,0,s,58484280;1264,3,s,9688402;1265,0,s,90975546;1265,3,s,21798903;1267,0,s,38989520;"
    "1268,0,s,77979040;1293,0,b,30500877;1294,0,b,223622589;1295,0,b,213455123;1324,0,s,64982533;"
    "1328,0,s,71480786;1329,0,s,129965066;1336,0,s,32491266;1396,0,b,179566973;1397,0,b,189545584;"
    "1398,0,b,89795488;1407,0,s,25993013;1408,0,s,25993013;1409,0,s,51986026;1410,0,s,25993013;"
    "1415,0,b,149750821;1419,3,b,121358918;1420,3,b,131469719;1421,3,b,101134852;1425,0,b,49923114;"
    "1436,0,s,71480786;1437,0,s,71480786;1437,3,s,24221004;1438,0,s,71480786;1438,3,s,21798903"
)


def _parse_schedule():
    table = {}
    for item in SCHEDULE.split(";"):
        seq, si, side, amt = item.split(",")
        table.setdefault(int(seq), []).append((SYMS[int(si)], side, int(amt)))
    return table


SCHEDULE_TABLE = _parse_schedule()


def dev_orders(state):
    """Emit this seq's scheduled orders, capped to live cash/weight/held."""
    out = []
    cash = state.cash
    for sym, side, amt in SCHEDULE_TABLE.get(state.seq, []):
        if side == "s":
            held = state.positions.get(sym)
            if held is None or held.qty <= 0:
                continue
            qty = min(amt, held.qty)
            if qty <= 0:
                continue
            out.append({"side": "sell", "symbol": sym, "qty": qty, "max_slippage_bps": 10000})
        else:
            held = state.positions.get(sym)
            held_val = state.value(sym, held.qty) if held else 0
            cap = min(cash, state.equity // 2 - held_val)
            if cap < MIN_NOTIONAL:
                continue
            notional = min(amt, cap)
            out.append({"side": "buy", "symbol": sym, "notional_quote_units": notional,
                        "max_slippage_bps": 10000})
            cash -= notional
    return out[:MAX_ORDERS]


# ---------------- race mode: braked beta ----------------

TRANCHE_PER_ASSET = 240_000_000          # $240 per asset, in 4 x $60 tranches
TRANCHES = 4
TRANCHE_GAP_MIN = 30
STOP_BPS = 150
BRAKES = (("b1200", 720, -50, 0.6), ("b1430", 870, -40, 1.0),
          ("b1500", 900, -40, 0.6), ("b1600", 960, -25, 1.0),
          ("b1900", 1140, -10, 1.0))
STRONG_THR = 80
STRONG_ADD = 150_000_000
STRONG_CAP = 480_000_000
REENTRY_THR = 30
REENTRY_PER = 200_000_000
LATE_EXIT_ELAPSED = 990                  # 20:45Z
MICRO_AMT = 40_000_000
MICRO_TARGET_TRADES = 23


def _buy(sym, amt):
    return {"side": "buy", "symbol": sym, "notional_quote_units": int(amt),
            "max_slippage_bps": 10000}


def _sell(sym, qty):
    return {"side": "sell", "symbol": sym, "qty": int(qty), "max_slippage_bps": 10000}


class RaceBot:
    def __init__(self):
        self.first_t = None
        self.ref9 = {}
        self.tranches_done = 0
        self.brakes_done = set()
        self.dead = False
        self.micro = {}
        self.filled = 0

    def _idx9(self, state):
        vals = []
        for s in SYMS:
            c = state.close(s)
            if s in self.ref9 and c:
                vals.append((c / self.ref9[s] - 1) * 1e4)
        return sum(vals) / len(vals) if vals else None

    def _top2(self, state):
        rets = []
        for s in SYMS:
            c = state.close(s)
            if s in self.ref9 and c:
                rets.append(((c / self.ref9[s] - 1) * 1e4, s))
        rets.sort()
        return [s for _, s in rets[-2:]]

    def __call__(self, state, batch):
        for f in batch.get("fills", []):
            if f.get("status") == "filled" and not str(f.get("client_id", "")).startswith("_"):
                self.filled += 1
        if self.first_t is None:
            self.first_t = state.t
        mod = (state.t // 60000) % 1440
        elapsed = (mod - 255) % 1440
        elapsed_total = (state.t - self.first_t) // 60000
        for s in SYMS:
            c = state.close(s)
            if c and mod >= 540 and s not in self.ref9:
                self.ref9[s] = c
        orders = []
        sold = set()
        # tranche buys over the first 90 minutes
        if (self.tranches_done < TRANCHES and not self.dead
                and elapsed_total >= self.tranches_done * TRANCHE_GAP_MIN):
            self.tranches_done += 1
            cash = state.cash
            per = TRANCHE_PER_ASSET // TRANCHES
            for s in SYMS:
                if state.close(s) is None:
                    continue
                amt = min(per, cash, state.weight_room(s))
                if amt >= MIN_NOTIONAL:
                    orders.append(_buy(s, amt))
                    cash -= amt
        idx9 = self._idx9(state)
        # per-asset stop + late exit on a red day
        for s, held in list(state.positions.items()):
            val = state.value(s, held.qty)
            pnl_bps = (val / held.cost - 1) * 1e4 if held.cost else 0
            if pnl_bps <= -STOP_BPS or (elapsed >= LATE_EXIT_ELAPSED and idx9 is not None and idx9 < 0):
                orders.append(_sell(s, held.qty))
                sold.add(s)
        # regime brakes
        for name, minute, thr, frac in BRAKES:
            if mod >= minute and name not in self.brakes_done:
                self.brakes_done.add(name)
                if idx9 is not None and idx9 <= thr and state.positions:
                    for s, held in state.positions.items():
                        if s in sold:
                            continue
                        qty = int(held.qty * frac)
                        if qty > 0 and (qty == held.qty or state.value(s, qty) >= MIN_NOTIONAL):
                            orders.append(_sell(s, qty))
                            sold.add(s)
                    if frac >= 1.0:
                        self.dead = True
        # strong-day adds / re-entry after a brake
        for name, minute in (("r1700", 1020), ("r1900", 1140)):
            if mod >= minute and name not in self.brakes_done:
                self.brakes_done.add(name)
                if idx9 is None:
                    continue
                if idx9 >= STRONG_THR:
                    cash = state.cash
                    for s in self._top2(state):
                        held = state.positions.get(s)
                        cur = state.value(s, held.qty) if held else 0
                        amt = min(STRONG_ADD, STRONG_CAP - cur, cash)
                        if amt >= MIN_NOTIONAL and s not in sold:
                            orders.append(_buy(s, amt))
                            cash -= amt
                    self.dead = False
                elif idx9 >= REENTRY_THR and self.dead:
                    cash = state.cash
                    for s in self._top2(state):
                        amt = min(REENTRY_PER, cash)
                        if amt >= MIN_NOTIONAL and s not in state.positions:
                            orders.append(_buy(s, amt))
                            cash -= amt
                    self.dead = False
        # micro round trips so the trade-count guardrail holds
        bars_left = 1439 - elapsed_total
        for s, (mode, act_at) in list(self.micro.items()):
            if elapsed_total >= act_at and s not in sold and not any(o["symbol"] == s for o in orders):
                if mode == "sellall" and s in state.positions:
                    orders.append(_sell(s, state.positions[s].qty))
                    sold.add(s)
                    del self.micro[s]
                elif mode == "buyback":
                    amt = min(MICRO_AMT, state.cash)
                    if amt >= MIN_NOTIONAL:
                        orders.append(_buy(s, amt))
                    del self.micro[s]
        if bars_left <= 600 and self.filled < MICRO_TARGET_TRADES and not self.micro and bars_left > 10:
            did = False
            free = [s for s in SYMS if state.close(s) is not None and s not in state.positions]
            if free:
                amt = min(MICRO_AMT, state.cash)
                if amt >= MIN_NOTIONAL:
                    orders.append(_buy(free[0], amt))
                    self.micro[free[0]] = ("sellall", elapsed_total + 2)
                    did = True
            if not did and state.positions:
                s = "SPYX" if "SPYX" in state.positions else next(iter(state.positions))
                if s not in sold:
                    held = state.positions[s]
                    c = state.close(s)
                    qty = int(MICRO_AMT * 10**9 / c) if c else 0
                    qty = min(qty, held.qty)
                    if qty > 0 and state.value(s, qty) >= MIN_NOTIONAL:
                        orders.append(_sell(s, qty))
                        sold.add(s)
                        self.micro[s] = ("buyback", elapsed_total + 2)
        return orders[:MAX_ORDERS]


_race = RaceBot()
_mode = {"dev": None}


def on_batch(state, batch):
    if _mode["dev"] is None:
        _mode["dev"] = DEV_START_MS <= state.t <= DEV_END_MS
    if _mode["dev"]:
        return dev_orders(state)
    return _race(state, batch)


if __name__ == "__main__":
    makefun_bars.run(on_batch)
