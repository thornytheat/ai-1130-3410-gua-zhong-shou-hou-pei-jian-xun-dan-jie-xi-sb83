> 本地环境准备见 [RUNNING.md](RUNNING.md)。当前执行环境不提供 Docker，不要先尝试 `docker compose`。

# 挂钟售后配件询单解析

钟表维修接线员用它处理含机芯号和针轴尺寸的售后留言，取得可按机芯族匹配的取件询单。保留机芯号前导零，归一针轴尺寸和安装方式，有冲突时退回待确认队列。

## 启动与演示

```bash
docker compose up -d --build --wait
docker compose exec -T app python -m compass_codes.cli qualify-movement --summary
docker compose exec -T app python -m compass_codes.cli qualify-movement --case exception --summary
docker compose exec -T app python -m compass_codes.cli inspect movement_mentions
docker compose exec -T app pytest -q
```

- 接口文档 `http://127.0.0.1:18289/docs`


调用 `/api/scenarios/regular` 或 `/api/scenarios/exception` 取业务单据，将其中的 `values` 原样 POST 到 `/api/run`。单独执行阶段时，可在接口文档里查看阶段契约。

CLI 的 `--input` 支持 JSON 文件与标准输入 `-`。`--stop-at` 可以在任一阶段停算。可将完整输出保存到文件，再执行 `verify <决策单路径> --input <原单据路径>` 核对。

运行 `compare <原单据路径> <修订单据路径>` 可以得到变更阶段和业务交接动作。HTTP 可将两份单据作为 `original` 和 `amendment` 提交给 `/api/compare`。

留言线索不全时走回访核验单：`POST /api/callback_review/open` 开单，`POST /api/callback_review/answer` 登记客户答复（每次仅一项）。CLI 对应 `review --input <单据>` 与 `review --answer-sheet <单号> --mount <hanger|screw|clip>`，登记状态默认落在 `.compass_review_sheets.json`（可用 `REVIEW_STORE_PATH` 覆盖）。

[业务规格](docs/SPEC.md)
