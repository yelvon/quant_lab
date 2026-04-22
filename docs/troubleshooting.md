# 常见问题

1. **`source: no such file or directory: .venv/bin/activate`**  
   尚未创建虚拟环境：在仓库根执行 `bash scripts/setup.sh`，或 `python3 -m venv .venv` 后再激活。

2. **`ModuleNotFoundError: quant_lab`**  
   未安装依赖：执行 `bash scripts/setup.sh`，或手动 `pip install -e ".[dev]"`（先激活 venv）。

3. **导入 `quant_lab` 报错**  
   当前目录应是**仓库根**（含 `pyproject.toml`），不要与包目录 `quant_lab/` 混淆。

4. **前端能打开但接口失败**  
   先确认后端已启动：`curl http://127.0.0.1:8000/health`。分终端启动时**先起 API 再起 Vite**。

5. **同步超时、失败或 `ProxyError` / 东财相关错误**  
   多为网络或数据源限流；检查本机 VPN/系统代理。项目会尝试将东财域名写入 `NO_PROXY`；也可在代理软件中对 `*.eastmoney.com` 使用直连。

6. **回测返回 422（缺行情）**  
   先在「同步」页对**相同代码与区间**拉齐日线。

7. **回测结果全 0、无成交、净值一字**  
   先确认本地 K 线已同步；若数据正常仍全 0，可能与策略参数、风控裁剪有关（见版本内 `BacktestEngine` / 均线策略逻辑）。

8. **`alembic upgrade` 报 `table ... already exists`**  
   `create_all` 与迁移可能重叠。可只用其一，或按项目提供的迁移脚本操作；PostgreSQL/SQLite 重建库/删库文件前请备份。

9. **Ctrl+C 停不掉或端口占用**  
   优先使用 `bash scripts/dev.sh` / `npm run dev`（避免旧的 concurrent 启动方式）。仍残留时按端口查 PID 结束进程；慎用大范围 `pkill`。

## 运行测试

仓库根、已激活 venv：

```bash
pytest -q
```

测试默认将 `QLAB_DATABASE_URL` 指向内存 SQLite；详见 `tests/conftest.py`。对真实 PostgreSQL 做集成测试时可设置 `QLAB_TEST_DATABASE_URL`。
