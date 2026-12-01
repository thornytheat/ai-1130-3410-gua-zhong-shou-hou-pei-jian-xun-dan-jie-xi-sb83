# 挂钟售后配件询单解析 · 业务规格

保留机芯号前导零，归一针轴尺寸和安装方式，有冲突时退回待确认队列。

钟表维修接线员使用 `result.decision` 处理含机芯号和针轴尺寸的售后留言。最终交付为可按机芯族匹配的取件询单。

有效请求的业务拒绝在结果体保留原因与交接动作。格式错误返回 422。输入时间使用样例所列业务日序或相对分钟，窗口结束点采用各阶段声明的比较方式。运行凭证按规范化 UTF-8 JSON 计算摘要，可用 `verify` 核对。

## 决策阶段

### movement_mentions

抽取带井号的机芯标记，只把独立品牌词和安装词作为可消歧输入。`not/no` 修饰的安装词记入 `negated_mounts`，不得再作为可确认的安装方式。

输入字段 `note`。
  
对账字段 `model_tags`、`markings.0.start`、`mounts`、`mount_offsets.hanger`、`negated_mounts.screw`。

### spindle_measure

将轴径量化为整数微米（`ROUND_CEILING`），拒绝物理长度非正或两种不同的轴径。量化前的精确长度 `exact_axis_um` 与舍入余量 `rounding_gain_um` 同时留档，供容差判定复核：精确长度越界时，不能仅凭舍入后的整数误差放行。

输入字段 `note`。
  
对账字段 `axis_um`、`axis_state`、`diameters`、`exact_axis_um`、`rounding_gain_um`。

### brand_dictionary

品牌别名以独立词匹配。词相同但目录归属不同须保留品牌冲突。

输入字段 `words`、`aliases`。
  
对账字段 `families`、`brand_state`、`alias_evidence.0.word`。

### mechanism_match

核对完整的型号品牌与安装方式，只在同族机芯内按轴径误差排序。留言中明确否认的安装方式（`negated_mounts`）对应备件一律剔除，记为 `denied-mount`，在任何答复下都不进入候选范围。提供 `exact_axis_um` 时按精确长度判定容差，只靠舍入才落入容差的备件记为 `shaft-tolerance`，柜台不能据此签发取件单；缺省 `exact_axis_um` 时按整数轴径判定，旧单据可原样重放。

输入字段 `axis_um`、`model_tags`、`mounts`、`brand_state`、`families`、`catalog`、`tolerance_um`、`exact_axis_um`（可选）、`negated_mounts`（可选）。
  
对账字段 `movement_ready`、`candidates.0.reference`、`mismatch.0.reference`。

### watch_counter

只对唯一最近机芯签发取件，若并列或无现货转柜台核验。

输入字段 `candidates`、`movement_ready`、`counter`。
  
对账字段 `decision`、`handoff.reference`、`handoff.counter`。

## 回访核验单 callback_review

留言线索不全时开回访核验单，柜台凭客户答复缩小配件检索范围，确认能否取件。

- 型号、轴径、品牌任一缺失：核验单直接转柜台核验（`request-incomplete`），不发起回访。
- 仅缺安装方式：开 `awaiting-answer` 单，问题固定为 `mount`。客户挂电话前只来得及答一项，答复载荷只接受一个字段；多答、空答或非法安装方式一律拒收（`INVALID_ANSWER`）。
- 答复安装方式后仍存在同装法并列备件的，转柜台核验并附短名单（`ambiguous-pickup`），不签发取件单。
- 留言里明确否认的安装方式不得进入任何答复对应的备件范围；答复否认项被拒收（`ANSWER_DENIED`）。
- 同一源单据再次开单会替换旧单：旧单标记为 `superseded`，其迟到答复被拒收（`SHEET_SUPERSEDED`），不能改变当前单的柜台去向。
- 已路由（`routed` / `counter-review`）的核验单不再接受答复（`SHEET_CLOSED`）。
- 登记表持久化在 `REVIEW_STORE_PATH`（默认 `.compass_review_sheets.json`），CLI 跨进程回访使用同一份状态。

接口：`POST /api/callback_review/open` 开单，`POST /api/callback_review/answer` 登记答复，`GET /api/callback_review/schema` 查看契约。CLI：`review --input <单据>` 与 `review --answer-sheet <单号> --mount <hanger|screw|clip>`。

验收口径：拿缺安装方式的常规样例开单，客户确认挂装（hanger）后查柜台结果，应能开出原件取件单（`issue-ticket`，`handoff.reference` 为原件备件号）。
