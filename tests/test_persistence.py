from __future__ import annotations

from datetime import datetime

from quant_lab.core.contracts import BacktestResult
from quant_lab.domain.models import Side, Trade
from quant_lab.storage.sqlalchemy_repo import SqlAlchemyResultRepository


def test_sqlalchemy_repository_save_and_get(tmp_path) -> None:
    db_url = f"sqlite+pysqlite:///{tmp_path}/test.db"
    repo = SqlAlchemyResultRepository(db_url)
    result = BacktestResult(
        run_id="bt_test_1",
        symbol="600000.SH",
        total_return=0.12,
        annual_return=0.18,
        max_drawdown=-0.08,
        sharpe=1.2,
        equity_curve=[("2024-01-01T00:00:00", 100000.0), ("2024-01-02T00:00:00", 101000.0)],
        trades=[
            Trade(
                symbol="600000.SH",
                side=Side.BUY,
                quantity=100,
                price=10.0,
                commission=0.3,
                traded_at=datetime(2024, 1, 1),
            )
        ],
    )
    repo.save(result)
    loaded = repo.get("bt_test_1")
    assert loaded is not None
    assert loaded.total_return == 0.12
    assert len(loaded.trades) == 1
