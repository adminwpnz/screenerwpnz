from datetime import datetime, timezone
import asyncio
import httpx
from app.models import Instrument, AppSettings

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Accept": "application/json",
}

PROXY_BASE = "https://" + "density-scanner" + ".onrender" + ".com/bi-proxy"
BINANCE_F = f"{PROXY_BASE}/f"
BINANCE_S = f"{PROXY_BASE}/s"

BYBIT_V5 = "https://" + "api.bybit" + ".com/v5/market"
OKX_V5 = "https://" + "www.okx" + ".com/api/v5/market"

class Catalog:
    def __init__(self):
        self.items: list[Instrument] = []
        self.updated_at: str | None = None

    async def refresh(self) -> int:
        found: list[Instrument] = []
        async with httpx.AsyncClient(timeout=15.0, headers=HEADERS) as client:
            async def load_bi_f():
                try:
                    r = await client.get(f"{BINANCE_F}/ticker/24hr")
                    if r.status_code == 200:
                        for x in r.json():
                            sym = x.get("symbol", "")
                            if sym.endswith("USDT"):
                                found.append(Instrument(
                                    exchange="binance",
                                    market="futures",
                                    symbol=sym,
                                    base=sym[:-4],
                                    quote="USDT",
                                    last_price=float(x.get("lastPrice", 0)),
                                    price_change_pct=float(x.get("priceChangePercent", 0)),
                                    quote_volume=float(x.get("quoteVolume", 0)),
                                ))
                except Exception as e:
                    print("BI-F error:", e)

            async def load_bi_s():
                try:
                    r = await client.get(f"{BINANCE_S}/ticker/24hr")
                    if r.status_code == 200:
                        for x in r.json():
                            sym = x.get("symbol", "")
                            if sym.endswith("USDT"):
                                found.append(Instrument(
                                    exchange="binance",
                                    market="spot",
                                    symbol=sym,
                                    base=sym[:-4],
                                    quote="USDT",
                                    last_price=float(x.get("lastPrice", 0)),
                                    price_change_pct=float(x.get("priceChangePercent", 0)),
                                    quote_volume=float(x.get("quoteVolume", 0)),
                                ))
                except Exception as e:
                    print("BI-S error:", e)

            async def load_bybit(cat: str, mk: str):
                try:
                    r = await client.get(f"{BYBIT_V5}/tickers", params={"category": cat})
                    if r.status_code == 200:
                        for x in r.json().get("result", {}).get("list", []):
                            sym = x.get("symbol", "")
                            if sym.endswith("USDT"):
                                found.append(Instrument(
                                    exchange="bybit",
                                    market=mk,
                                    symbol=sym,
                                    base=sym[:-4],
                                    quote="USDT",
                                    last_price=float(x.get("lastPrice", 0)),
                                    price_change_pct=float(x.get("price24hPcnt", 0)) * 100,
                                    quote_volume=float(x.get("turnover24h", 0)),
                                ))
                except Exception:
                    pass

            async def load_okx(inst_type: str, mk: str):
                try:
                    r = await client.get(f"{OKX_V5}/tickers", params={"instType": inst_type})
                    if r.status_code == 200:
                        for x in r.json().get("data", []):
                            sym = x.get("instId", "")
                            if sym.endswith("-USDT") or sym.endswith("-USDT-SWAP"):
                                last = float(x.get("last", 0))
                                open24 = float(x.get("open24h", 0)) or last
                                pct = ((last - open24) / open24 * 100) if open24 else 0.0
                                found.append(Instrument(
                                    exchange="okx",
                                    market=mk,
                                    symbol=sym,
                                    base=sym.split("-")[0],
                                    quote="USDT",
                                    last_price=last,
                                    price_change_pct=round(pct, 2),
                                    quote_volume=float(x.get("volCcy24h", 0)) * last,
                                ))
                except Exception:
                    pass

            await asyncio.gather(
                load_bi_f(),
                load_bi_s(),
                load_bybit("linear", "futures"),
                load_bybit("spot", "spot"),
                load_okx("SWAP", "futures"),
                load_okx("SPOT", "spot"),
            )

        if found:
            self.items = found
            self.updated_at = datetime.now(timezone.utc).isoformat()
        return len(self.items)

    def filtered(self, cfg: AppSettings) -> list[Instrument]:
        return self.items

catalog = Catalog()
