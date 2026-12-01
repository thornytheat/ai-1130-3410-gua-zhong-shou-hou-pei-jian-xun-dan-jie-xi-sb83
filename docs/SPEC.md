# 挂钟售后配件询单解析 · 业务规格

保留机芯号前导零，归一针轴尺寸和安装方式，有冲突时退回待确认队列。

钟表维修接线员使用 `result.decision` 处理含机芯号和针轴尺寸的售后留言。最终交付为可按机芯族匹配的取件询单。

有效请求的业务拒绝在结果体保留原因与交接动作。格式错误返回 422。输入时间使用样例所列业务日序或相对分钟，窗口结束点采用各阶段声明的比较方式。运行凭证按规范化 UTF-8 JSON 计算摘要，可用 `verify` 核对。

## 决策阶段

### movement_mentions

抽取带井号的机芯标记，只把独立品牌词和安装词作为可消歧输入。

输入字段 `note`。
  
对账字段 `model_tags`、`markings.0.start`、`mounts`、`mount_offsets.hanger`。

### spindle_measure

将轴径量化为整数微米，拒绝物理长度非正或两种不同的轴径。

输入字段 `note`。
  
对账字段 `axis_um`、`axis_state`、`diameters`。

### brand_dictionary

品牌别名以独立词匹配。词相同但目录归属不同须保留品牌冲突。

输入字段 `words`、`aliases`。
  
对账字段 `families`、`brand_state`、`alias_evidence.0.word`。

### mechanism_match

核对完整的型号品牌与安装方式，只在同族机芯内按轴径误差排序。

输入字段 `axis_um`、`model_tags`、`mounts`、`brand_state`、`families`、`catalog`、`tolerance_um`。
  
对账字段 `movement_ready`、`candidates.0.reference`、`mismatch.0.reference`。

### watch_counter

只对唯一最近机芯签发取件，若并列或无现货转柜台核验。

输入字段 `candidates`、`movement_ready`、`counter`。
  
对账字段 `decision`、`handoff.reference`、`handoff.counter`。
