"""
app/db.py
Portfolio analytics database layer.

Tables:
  - tickers:           real stock metadata (symbol, name, sector)
  - ticker_prices:     daily close prices from Yahoo Finance (yfinance)
  - portfolios:        1,000 simulated portfolios with computed metrics
  - portfolio_holdings: each portfolio's allocation across tickers

On first startup, fetches real price data from Yahoo Finance, simulates
1,000 portfolios, computes returns / volatility / Sharpe ratio / drawdown,
and inserts everything. Subsequent startups skip seeding (idempotent).
"""
import logging
import random
from datetime import date, timedelta

from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy import (
    String, Numeric, Date, Integer, Float, ForeignKey,
    select, func, UniqueConstraint
)
from sqlalchemy.dialects.postgresql import insert as pg_insert
import asyncio

from app.config import DATABASE_URL

logger = logging.getLogger(__name__)

engine = create_async_engine(DATABASE_URL, echo=False, pool_pre_ping=True)
AsyncSessionLocal = async_sessionmaker(engine, expire_on_commit=False)


# ── ORM Models ─────────────────────────────────────────────────────────────────

class Base(DeclarativeBase):
    pass


class Ticker(Base):
    __tablename__ = "tickers"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    symbol: Mapped[str] = mapped_column(String(10), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    sector: Mapped[str] = mapped_column(String(80), nullable=False)


class TickerPrice(Base):
    __tablename__ = "ticker_prices"
    __table_args__ = (UniqueConstraint("symbol", "price_date"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    symbol: Mapped[str] = mapped_column(String(10), nullable=False, index=True)
    price_date: Mapped[date] = mapped_column(Date, nullable=False)
    close_price: Mapped[float] = mapped_column(Float, nullable=False)


class Portfolio(Base):
    __tablename__ = "portfolios"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    portfolio_id: Mapped[str] = mapped_column(String(20), unique=True, nullable=False, index=True)
    total_value: Mapped[float] = mapped_column(Float, nullable=False)
    annual_return: Mapped[float] = mapped_column(Float, nullable=False)   # %
    volatility: Mapped[float] = mapped_column(Float, nullable=False)      # annualised std %
    sharpe_ratio: Mapped[float] = mapped_column(Float, nullable=False)
    max_drawdown: Mapped[float] = mapped_column(Float, nullable=False)    # %
    primary_sector: Mapped[str] = mapped_column(String(80), nullable=False)
    as_of_date: Mapped[date] = mapped_column(Date, nullable=False)


class PortfolioHolding(Base):
    __tablename__ = "portfolio_holdings"
    __table_args__ = (UniqueConstraint("portfolio_id", "symbol"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    portfolio_id: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    symbol: Mapped[str] = mapped_column(String(10), nullable=False)
    weight: Mapped[float] = mapped_column(Float, nullable=False)          # 0–1
    shares: Mapped[float] = mapped_column(Float, nullable=False)
    current_value: Mapped[float] = mapped_column(Float, nullable=False)


# ── Ticker universe ────────────────────────────────────────────────────────────

TICKERS = [
    ("AAPL",  "Apple Inc.",                  "Technology"),
    ("MSFT",  "Microsoft Corporation",       "Technology"),
    ("GOOGL", "Alphabet Inc.",               "Technology"),
    ("NVDA",  "NVIDIA Corporation",          "Technology"),
    ("META",  "Meta Platforms Inc.",         "Technology"),
    ("AMZN",  "Amazon.com Inc.",             "Consumer Cyclical"),
    ("TSLA",  "Tesla Inc.",                  "Consumer Cyclical"),
    ("JPM",   "JPMorgan Chase & Co.",        "Financial Services"),
    ("BAC",   "Bank of America Corp.",       "Financial Services"),
    ("GS",    "Goldman Sachs Group Inc.",    "Financial Services"),
    ("JNJ",   "Johnson & Johnson",           "Healthcare"),
    ("UNH",   "UnitedHealth Group Inc.",     "Healthcare"),
    ("PFE",   "Pfizer Inc.",                 "Healthcare"),
    ("XOM",   "Exxon Mobil Corporation",     "Energy"),
    ("CVX",   "Chevron Corporation",         "Energy"),
    ("WMT",   "Walmart Inc.",               "Consumer Defensive"),
    ("PG",    "Procter & Gamble Co.",        "Consumer Defensive"),
    ("V",     "Visa Inc.",                   "Financial Services"),
    ("MA",    "Mastercard Incorporated",     "Financial Services"),
    ("HD",    "Home Depot Inc.",             "Consumer Cyclical"),
]

SYMBOLS = [t[0] for t in TICKERS]


# ── Lifecycle ──────────────────────────────────────────────────────────────────

async def init_db() -> None:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    # Check if already seeded
    async with AsyncSessionLocal() as session:
        count = await session.scalar(select(func.count()).select_from(Portfolio))
        if count and count >= 100:
            logger.info("Database already seeded (%d portfolios). Skipping.", count)
            return

    logger.info("Fetching price data from Yahoo Finance and seeding portfolios…")
    await asyncio.to_thread(_seed_sync)
    logger.info("Database seeded successfully.")

def _seed_sync() -> None:
    """
    Runs in a thread (blocking). Fetches prices via yfinance one ticker
    at a time (fixes Windows YFTzMissingError in bulk download),
    simulates 1,000 portfolios, computes metrics, inserts to DB.
    """
    import yfinance as yf
    import numpy as np
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session

    sync_url = DATABASE_URL.replace("postgresql+asyncpg://", "postgresql+psycopg2://")
    sync_engine = create_engine(sync_url, echo=False)

    with Session(sync_engine) as session:
        # 1. Insert ticker metadata
        for symbol, name, sector in TICKERS:
            stmt = pg_insert(Ticker).values(symbol=symbol, name=name, sector=sector)
            stmt = stmt.on_conflict_do_nothing()
            session.execute(stmt)
        session.commit()

        # 2. Fetch 1 year of price data — one ticker at a time
        end = date.today()
        start = end - timedelta(days=365)
        logger.info("Downloading price data for %d tickers…", len(SYMBOLS))

        price_map: dict[str, list[tuple[date, float]]] = {}
        for symbol in SYMBOLS:
            try:
                ticker = yf.Ticker(symbol)
                hist = ticker.history(
                    start=start.isoformat(),
                    end=end.isoformat(),
                    auto_adjust=True
                )
                if hist.empty:
                    raise ValueError("Empty response")
                price_map[symbol] = [
                    (d.date(), float(p)) for d, p in hist["Close"].items()
                ]
                logger.info("Downloaded %d days for %s", len(price_map[symbol]), symbol)
            except Exception as e:
                logger.warning("Failed %s: %s — will use fallback.", symbol, e)

        if not price_map:
            logger.warning("All tickers failed — using fallback synthetic prices.")
            price_map = _fallback_prices(start, end)

        # 3. Insert prices
        for symbol, prices in price_map.items():
            for price_date, close_price in prices:
                stmt = pg_insert(TickerPrice).values(
                    symbol=symbol,
                    price_date=price_date,
                    close_price=close_price,
                ).on_conflict_do_nothing()
                session.execute(stmt)
        session.commit()

        # 4. Compute per-ticker return series
        returns: dict[str, np.ndarray] = {}
        latest_prices: dict[str, float] = {}
        for symbol, prices in price_map.items():
            if len(prices) < 10:
                continue
            closes = np.array([p for _, p in prices])
            daily_returns = np.diff(closes) / closes[:-1]
            returns[symbol] = daily_returns
            latest_prices[symbol] = closes[-1]

        valid_symbols = list(returns.keys())
        if not valid_symbols:
            logger.error("No valid price data — cannot seed portfolios.")
            return

        as_of = end
        RISK_FREE = 0.045

        # 5. Simulate 1,000 portfolios
        random.seed(42)
        np.random.seed(42)

        for i in range(1, 1001):
            pid = f"P-{i:04d}"
            n_holdings = random.randint(3, 7)
            chosen = random.sample(valid_symbols, min(n_holdings, len(valid_symbols)))
            raw_weights = np.random.dirichlet(np.ones(len(chosen)))
            weights = {s: float(w) for s, w in zip(chosen, raw_weights)}
            total_value = random.uniform(10_000, 5_000_000)

            min_len = min(len(returns[s]) for s in chosen)
            port_returns = sum(
                weights[s] * returns[s][-min_len:] for s in chosen
            )

            annual_return = float(np.mean(port_returns) * 252 * 100)
            volatility = float(np.std(port_returns) * np.sqrt(252) * 100)
            sharpe = float(
                (np.mean(port_returns) * 252 - RISK_FREE)
                / (np.std(port_returns) * np.sqrt(252) + 1e-9)
            )

            cum = np.cumprod(1 + port_returns)
            peak = np.maximum.accumulate(cum)
            drawdown = (cum - peak) / (peak + 1e-9)
            max_drawdown = float(np.min(drawdown) * 100)

            top_symbol = max(weights, key=lambda s: weights[s])
            primary_sector = next(sec for sym, _, sec in TICKERS if sym == top_symbol)

            stmt = pg_insert(Portfolio).values(
                portfolio_id=pid,
                total_value=round(total_value, 2),
                annual_return=round(annual_return, 4),
                volatility=round(volatility, 4),
                sharpe_ratio=round(sharpe, 4),
                max_drawdown=round(max_drawdown, 4),
                primary_sector=primary_sector,
                as_of_date=as_of,
            ).on_conflict_do_nothing()
            session.execute(stmt)

            for symbol, weight in weights.items():
                price = latest_prices.get(symbol, 100.0)
                alloc = total_value * weight
                shares = alloc / price
                stmt = pg_insert(PortfolioHolding).values(
                    portfolio_id=pid,
                    symbol=symbol,
                    weight=round(weight, 6),
                    shares=round(shares, 4),
                    current_value=round(alloc, 2),
                ).on_conflict_do_nothing()
                session.execute(stmt)

        session.commit()
        logger.info("1,000 portfolios seeded successfully.")

def _fallback_prices(start: date, end: date) -> dict[str, list[tuple[date, float]]]:
    """Generates plausible synthetic prices if yfinance fails."""
    import numpy as np
    base_prices = {
        "AAPL": 185, "MSFT": 375, "GOOGL": 140, "NVDA": 480, "META": 350,
        "AMZN": 178, "TSLA": 250, "JPM": 195, "BAC": 34, "GS": 380,
        "JNJ": 155, "UNH": 520, "PFE": 28, "XOM": 105, "CVX": 155,
        "WMT": 165, "PG": 155, "V": 270, "MA": 450, "HD": 340,
    }
    result = {}
    current = start
    dates = []
    while current <= end:
        if current.weekday() < 5:
            dates.append(current)
        current += timedelta(days=1)

    np.random.seed(0)
    for symbol, base in base_prices.items():
        prices = [base]
        for _ in range(len(dates) - 1):
            prices.append(prices[-1] * (1 + np.random.normal(0.0003, 0.015)))
        result[symbol] = list(zip(dates, [round(p, 2) for p in prices]))
    return result


# ── Query helpers ──────────────────────────────────────────────────────────────

async def lookup_portfolio(query_text: str) -> str | None:
    """
    Answers simple factual portfolio queries directly from the DB.
    Returns a formatted string or None if the query needs the LLM.
    """
    q = query_text.lower()

    # Check for specific portfolio ID like P-0042 or P-42
    import re
    pid_match = re.search(r'p[-\s]?(\d+)', q)

    async with AsyncSessionLocal() as session:
        # Specific portfolio lookup
        if pid_match:
            num = int(pid_match.group(1))
            pid = f"P-{num:04d}"
            row = await session.scalar(
                select(Portfolio).where(Portfolio.portfolio_id == pid)
            )
            if row:
                holdings = await session.scalars(
                    select(PortfolioHolding)
                    .where(PortfolioHolding.portfolio_id == pid)
                    .order_by(PortfolioHolding.weight.desc())
                )
                holdings_list = list(holdings)
                holding_str = ", ".join(
                    f"{h.symbol} ({h.weight*100:.1f}%)" for h in holdings_list
                )
                return (
                    f"Portfolio {pid} — Value: ${row.total_value:,.2f} | "
                    f"Annual Return: {row.annual_return:.2f}% | "
                    f"Volatility: {row.volatility:.2f}% | "
                    f"Sharpe: {row.sharpe_ratio:.2f} | "
                    f"Max Drawdown: {row.max_drawdown:.2f}% | "
                    f"Holdings: {holding_str} | "
                    f"As of: {row.as_of_date}"
                )

        # Sector queries
        sector_keywords = {
            "technology": "Technology", "tech": "Technology",
            "financial": "Financial Services", "finance": "Financial Services", "banking": "Financial Services",
            "healthcare": "Healthcare", "health": "Healthcare",
            "energy": "Energy", "oil": "Energy",
            "consumer": "Consumer Cyclical",
        }
        matched_sector = next((v for k, v in sector_keywords.items() if k in q), None)

        if matched_sector and any(w in q for w in ["how many", "count", "number", "portfolios"]):
            count = await session.scalar(
                select(func.count()).select_from(Portfolio)
                .where(Portfolio.primary_sector == matched_sector)
            )
            return f"There are {count} portfolios with {matched_sector} as their primary sector."

        # Top performers
        if any(w in q for w in ["top", "best", "highest return", "best performing"]):
            rows = await session.scalars(
                select(Portfolio).order_by(Portfolio.annual_return.desc()).limit(5)
            )
            results = list(rows)
            lines = [f"{r.portfolio_id}: {r.annual_return:.2f}% return, Sharpe {r.sharpe_ratio:.2f}" for r in results]
            return "Top 5 portfolios by annual return:\n" + "\n".join(lines)

        # Average metrics
        if any(w in q for w in ["average", "avg", "mean"]):
            avg_return = await session.scalar(select(func.avg(Portfolio.annual_return)))
            avg_sharpe = await session.scalar(select(func.avg(Portfolio.sharpe_ratio)))
            avg_vol = await session.scalar(select(func.avg(Portfolio.volatility)))
            return (
                f"Across all 1,000 portfolios — "
                f"Avg Annual Return: {avg_return:.2f}% | "
                f"Avg Sharpe Ratio: {avg_sharpe:.2f} | "
                f"Avg Volatility: {avg_vol:.2f}%"
            )

        # Ticker price lookup
        for symbol in SYMBOLS:
            if symbol.lower() in q and any(w in q for w in ["price", "trading", "worth", "cost"]):
                row = await session.scalar(
                    select(TickerPrice)
                    .where(TickerPrice.symbol == symbol)
                    .order_by(TickerPrice.price_date.desc())
                    .limit(1)
                )
                if row:
                    return f"{symbol} latest close price: ${row.close_price:.2f} (as of {row.price_date})"

    return None